import json
from urllib.error import HTTPError
from io import BytesIO

import pytest

import tomtom_traffic
from tomtom_traffic import TomTomTrafficError, fetch_traffic_flow


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_fetch_traffic_flow_parses_segment_data(monkeypatch):
    payload = {"flowSegmentData": {
        "currentSpeed": 32,
        "freeFlowSpeed": 50,
        "currentTravelTime": 120,
        "freeFlowTravelTime": 75,
        "confidence": 0.91,
        "roadClosure": False,
    }}
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return FakeResponse(payload)

    monkeypatch.setattr(tomtom_traffic, "urlopen", fake_urlopen)
    result = fetch_traffic_flow("secret-test-key", 16.69167, 74.23333)

    assert result["currentSpeed"] == 32
    assert result["freeFlowSpeed"] == 50
    assert result["confidence"] == 0.91
    assert result["roadClosure"] is False
    assert "point=16.69167%2C74.23333" in captured["url"]
    assert "secret-test-key" in captured["url"]


def test_fetch_traffic_flow_rejects_missing_key():
    with pytest.raises(TomTomTrafficError, match="key is missing"):
        fetch_traffic_flow("", 16.69167, 74.23333)


def test_fetch_traffic_flow_rejects_invalid_coordinates():
    with pytest.raises(TomTomTrafficError, match="Invalid latitude"):
        fetch_traffic_flow("test-key", 120, 74.23333)


def test_fetch_traffic_flow_does_not_leak_key_on_http_error(monkeypatch):
    def fake_urlopen(request, timeout):
        raise HTTPError(request.full_url, 403, "Forbidden", {}, BytesIO(b""))
    monkeypatch.setattr(tomtom_traffic, "urlopen", fake_urlopen)

    with pytest.raises(TomTomTrafficError) as exc:
        fetch_traffic_flow("private-secret", 16.69167, 74.23333)

    assert "private-secret" not in str(exc.value)
    assert "403" in str(exc.value)



def test_fetch_city_traffic_tiles_stitches_one_tile(monkeypatch):
    from io import BytesIO
    from PIL import Image

    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["timeout"] = timeout
        tile = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        buffer = BytesIO()
        tile.save(buffer, format="PNG")
        return FakeResponseBytes(buffer.getvalue())

    class FakeResponseBytes(FakeResponse):
        def read(self):
            return self.payload

    monkeypatch.setattr(tomtom_traffic, "urlopen", fake_urlopen)
    image_bytes, bounds, tile_count = tomtom_traffic.fetch_city_traffic_tiles(
        "private-key", (16.70, 74.23, 16.701, 74.231), zoom=13
    )

    assert tile_count == 1
    assert len(bounds) == 4
    assert Image.open(BytesIO(image_bytes)).size == (256, 256)
    assert "/maps/orbis/traffic/flow/raster/tile/13/" in captured["url"]
    assert "apiVersion=2" in captured["url"]
    assert captured["headers"].get("Tomtom-api-key") == "private-key"
    assert "private-key" not in captured["url"]


def test_fetch_city_traffic_tiles_rejects_large_area():
    with pytest.raises(TomTomTrafficError, match="too large"):
        tomtom_traffic.fetch_city_traffic_tiles(
            "test-key", (16.0, 74.0, 18.0, 76.0), zoom=15
        )
