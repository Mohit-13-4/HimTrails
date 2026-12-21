from xml.etree import ElementTree as ET

import pytest
from conftest import NO_ELEVATION, ROUTE_WAYS

from himtrails_api.gpx import interpolate

NS = {"g": "http://www.topografix.com/GPX/1/1"}


def test_interpolate():
    profile = [(0, 100), (30, 130), (60, 100)]
    assert interpolate(0, profile) == 100
    assert interpolate(15, profile) == 115
    assert interpolate(45, profile) == 115
    assert interpolate(-5, profile) == 100
    assert interpolate(99, profile) == 100


def gpx(client, trail_id):
    response = client.get(f"/trails/{trail_id}/gpx")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/gpx+xml"
    assert f'filename="trail-{trail_id}.gpx"' in response.headers["content-disposition"]
    return ET.fromstring(response.content)


def test_gpx_track_matches_the_trail(client):
    trail = client.get("/trails/87018278").json()
    root = gpx(client, 87018278)
    assert root.find("g:trk/g:name", NS).text == "Tibetan Market"
    points = root.findall("g:trk/g:trkseg/g:trkpt", NS)
    coordinates = trail["geometry"]["coordinates"]
    assert len(points) == len(coordinates)
    for point, (lon, lat) in zip(points, coordinates, strict=True):
        assert float(point.get("lon")) == pytest.approx(lon, abs=1e-7)
        assert float(point.get("lat")) == pytest.approx(lat, abs=1e-7)
    elevations = [float(p.find("g:ele", NS).text) for p in points]
    assert elevations[0] == pytest.approx(trail["profile"][0][1], abs=0.5)
    assert elevations[-1] == pytest.approx(trail["profile"][-1][1], abs=0.5)
    assert "Copernicus" in root.find("g:metadata/g:desc", NS).text


def test_gpx_names_unnamed_trails(client):
    assert gpx(client, ROUTE_WAYS[0]).find("g:trk/g:name", NS).text == "Jakhu Temple Walk"
    root = gpx(client, NO_ELEVATION)
    assert root.find("g:trk/g:name", NS).text == f"Trail {NO_ELEVATION}"
    assert root.find("g:trk/g:trkseg/g:trkpt/g:ele", NS) is None
