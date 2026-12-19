"""Small, safe client for TomTom's Flow Segment Data API."""
from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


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
        # Do not include the response URL: it contains the API key.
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
