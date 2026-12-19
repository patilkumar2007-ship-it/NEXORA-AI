"""TomTom traffic helpers for segment diagnostics and city-wide raster tiles."""
from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image


class TomTomTrafficError(RuntimeError):
    """Raised when TomTom traffic data cannot be retrieved or parsed."""


def fetch_traffic_flow(api_key: str, latitude: float, longitude: float, timeout: int = 10) -> dict:
    """Return live flow for the road segment nearest the supplied WGS84 point."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise TomTomTrafficError("TomTom API key is missing.")
    if not (-90 <= float(latitude) <= 90 and -180 <= float(longitude) <= 180):
        raise TomTomTrafficError("Invalid latitude or longitude.")

    params = urlencode({
        "key": api_key.strip(),
        "point": f"{float(latitude):.5f},{float(longitude):.5f}",
        "unit": "KMPH",
    })
    url = (
        "https://api.tomtom.com/traffic/services/4/"
        f"flowSegmentData/absolute/10/json?{params}"
    )
    request = Request(url, headers={"User-Agent": "NEXORA-AI/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise TomTomTrafficError("TomTom rejected the key or this API is not enabled for it (HTTP 401/403).") from None
        if exc.code == 429:
            raise TomTomTrafficError("TomTom request limit reached (HTTP 429).") from None
        raise TomTomTrafficError(f"TomTom returned HTTP {exc.code}.") from None
    except URLError:
        raise TomTomTrafficError("Could not reach TomTom. Check the internet connection and try again.") from None
    except (TimeoutError, json.JSONDecodeError, UnicodeDecodeError):
        raise TomTomTrafficError("TomTom response timed out or was not valid JSON.") from None

    flow = payload.get("flowSegmentData") if isinstance(payload, dict) else None
    if not isinstance(flow, dict):
        raise TomTomTrafficError("TomTom response did not contain flow-segment data.")

    required = (
        "currentSpeed", "freeFlowSpeed", "currentTravelTime",
        "freeFlowTravelTime", "confidence", "roadClosure",
    )
    if any(field not in flow for field in required):
        raise TomTomTrafficError("TomTom response is missing expected traffic fields.")

    try:
        return {
            "currentSpeed": float(flow["currentSpeed"]),
            "freeFlowSpeed": float(flow["freeFlowSpeed"]),
            "currentTravelTime": float(flow["currentTravelTime"]),
            "freeFlowTravelTime": float(flow["freeFlowTravelTime"]),
            "confidence": float(flow["confidence"]),
            "roadClosure": bool(flow["roadClosure"]),
        }
    except (TypeError, ValueError):
        raise TomTomTrafficError("TomTom returned traffic fields in an unexpected format.") from None


def _lon_to_tile(longitude: float, zoom: int) -> float:
    return (longitude + 180.0) / 360.0 * (2 ** zoom)


def _lat_to_tile(latitude: float, zoom: int) -> float:
    latitude = max(min(latitude, 85.05112878), -85.05112878)
    latitude_rad = math.radians(latitude)
    return (1.0 - math.asinh(math.tan(latitude_rad)) / math.pi) / 2.0 * (2 ** zoom)


def _tile_to_lon(x: int, zoom: int) -> float:
    return x / (2 ** zoom) * 360.0 - 180.0


def _tile_to_lat(y: int, zoom: int) -> float:
    n = math.pi - 2.0 * math.pi * y / (2 ** zoom)
    return math.degrees(math.atan(math.sinh(n)))


def fetch_city_traffic_tiles(
    api_key: str,
    bounds: tuple[float, float, float, float],
    zoom: int = 13,
    timeout: int = 15,
) -> tuple[bytes, tuple[float, float, float, float], int]:
    """Fetch and stitch TomTom Orbis traffic tiles for (south, west, north, east)."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise TomTomTrafficError("TomTom API key is missing.")
    if not isinstance(bounds, (tuple, list)) or len(bounds) != 4:
        raise TomTomTrafficError("Invalid city map bounds.")
    south, west, north, east = map(float, bounds)
    if not (-85 <= south < north <= 85 and -180 <= west < east <= 180):
        raise TomTomTrafficError("Invalid city map bounds.")
    if type(zoom) is not int or not 5 <= zoom <= 18:
        raise TomTomTrafficError("Traffic tile zoom must be between 5 and 18.")

    x0, x1 = math.floor(_lon_to_tile(west, zoom)), math.floor(_lon_to_tile(east, zoom))
    y0, y1 = math.floor(_lat_to_tile(north, zoom)), math.floor(_lat_to_tile(south, zoom))
    tile_count = (x1 - x0 + 1) * (y1 - y0 + 1)
    if tile_count > 64:
        raise TomTomTrafficError("Requested map area is too large; reduce the city map extent or zoom.")

    def fetch_one(x: int, y: int) -> tuple[int, int, Image.Image]:
        url = (
            "https://api.tomtom.com/maps/orbis/traffic/flow/raster/tile/"
            f"{zoom}/{x}/{y}?{urlencode({'apiVersion': 2, 'style': 'light', 'tileSize': 256})}"
        )
        request = Request(url, headers={
            "TomTom-Api-Key": api_key.strip(),
            "User-Agent": "NEXORA-AI/0.1",
        })
        try:
            with urlopen(request, timeout=timeout) as response:
                tile_bytes = response.read()
            tile = Image.open(BytesIO(tile_bytes)).convert("RGBA")
            if tile.size != (256, 256):
                raise TomTomTrafficError("TomTom returned a traffic tile with an unexpected size.")
            return x, y, tile
        except HTTPError as exc:
            if exc.code in (401, 403):
                message = "TomTom rejected the key or city traffic tiles are not enabled (HTTP 401/403)."
            elif exc.code == 429:
                message = "TomTom traffic tile request limit reached (HTTP 429)."
            else:
                message = f"TomTom traffic tile request failed (HTTP {exc.code})."
            raise TomTomTrafficError(message) from None
        except URLError:
            raise TomTomTrafficError("Could not reach TomTom traffic tiles. Check the internet connection.") from None
        except (TimeoutError, OSError):
            raise TomTomTrafficError("TomTom traffic tile timed out or returned an invalid image.") from None

    tiles: dict[tuple[int, int], Image.Image] = {}
    try:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(fetch_one, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
            for future in as_completed(futures):
                x, y, tile = future.result()
                tiles[(x, y)] = tile
    except TomTomTrafficError:
        raise
    except Exception:
        raise TomTomTrafficError("Could not assemble the Kolhapur traffic tiles.") from None

    mosaic = Image.new("RGBA", (256 * (x1 - x0 + 1), 256 * (y1 - y0 + 1)), (0, 0, 0, 0))
    for (x, y), tile in tiles.items():
        mosaic.alpha_composite(tile, ((x - x0) * 256, (y - y0) * 256))

    buffer = BytesIO()
    mosaic.save(buffer, format="PNG")
    tile_bounds = (
        _tile_to_lat(y1 + 1, zoom),
        _tile_to_lon(x0, zoom),
        _tile_to_lat(y0, zoom),
        _tile_to_lon(x1 + 1, zoom),
    )
    return buffer.getvalue(), tile_bounds, tile_count
