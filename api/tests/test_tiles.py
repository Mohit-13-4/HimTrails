import math

import pytest

MVT = "application/vnd.mapbox-vector-tile"


def tile_at(lon, lat, z):
    """The x, y of the web map tile containing a point."""
    n = 2**z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def get(client, z, lon=77.18, lat=31.103):
    x, y = tile_at(lon, lat, z)
    response = client.get(f"/tiles/{z}/{x}/{y}.mvt")
    assert response.status_code == 200
    assert response.headers["content-type"] == MVT
    assert "max-age" in response.headers["cache-control"]
    return response.content


def test_tile_with_trails_and_points_of_interest(client):
    tile = get(client, 14)
    # Layer names and property values are stored as plain strings in the tile.
    assert b"trails" in tile and b"pois" in tile
    assert b"Tibetan Market" in tile
    assert b"Jakhu Temple Walk" in tile  # an unnamed trail takes its route's name
    assert b"highway" in tile and b"difficulty" in tile and b"gain_m" in tile
    assert b"peak" in tile
    assert b"osm_type" in tile and b"osm_id" in tile  # to look a place up when it is clicked


def test_points_of_interest_start_at_zoom_10(client):
    tile = get(client, 9)
    assert b"trails" in tile
    assert b"pois" not in tile


def test_no_trails_below_zoom_8(client):
    assert get(client, 7) == b""


def test_tile_without_data_is_empty(client):
    assert get(client, 14, lon=0, lat=0) == b""


@pytest.mark.parametrize("path", ["/tiles/2/4/0.mvt", "/tiles/2/0/4.mvt"])
def test_tile_outside_the_world(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("path", ["/tiles/23/0/0.mvt", "/tiles/-1/0/0.mvt", "/tiles/a/0/0.mvt"])
def test_bad_tile_coordinates(client, path):
    assert client.get(path).status_code == 422
