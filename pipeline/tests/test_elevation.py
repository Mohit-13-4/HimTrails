import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from himtrails_pipeline import dem as dem_module
from himtrails_pipeline.dem import Dem, tile_name, tiles_for
from himtrails_pipeline.elevation import (
    climb,
    densify,
    difficulty,
    make_profile,
    max_grade,
    trail_profiles,
)
from himtrails_pipeline.graph import length_m
from himtrails_pipeline.osm import Way


def write_tile(folder, tile, heights):
    """Write a tile laid out like Copernicus: first pixel centred on the north-west corner."""
    south, west = tile
    size = heights.shape[0]
    pixel = 1 / size
    transform = from_origin(west - pixel / 2, south + 1 + pixel / 2, pixel, pixel)
    folder.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        Dem(folder).path(tile), "w", driver="GTiff", width=size, height=size, count=1,
        dtype="float32", crs="EPSG:4326", transform=transform,
    ) as dataset:  # fmt: skip
        dataset.write(heights.astype("float32"), 1)


def sloping_tile(folder, tile, base):
    """10 x 10 pixels; height rises 10 m per column eastwards and 1 m per row northwards."""
    rows, cols = np.mgrid[0:10, 0:10]
    write_tile(folder, tile, base + cols * 10 - rows)
    return folder


def test_tile_names():
    assert tile_name((32, 77)) == "Copernicus_DSM_COG_10_N32_00_E077_00_DEM"
    assert tile_name((-1, -8)) == "Copernicus_DSM_COG_10_S01_00_W008_00_DEM"
    assert tiles_for([77.5, 77.9, 78.1], [32.2, 31.9, 32.0]) == {(32, 77), (31, 77), (32, 78)}


def test_heights_reads_the_right_pixels_across_tiles(tmp_path):
    write_tile(tmp_path, (31, 77), np.arange(100).reshape(10, 10))
    write_tile(tmp_path, (31, 78), np.full((10, 10), 500))
    lons = np.array([77.01, 77.96, 77.04, 78.5])
    lats = np.array([31.99, 31.04, 31.96, 31.5])
    # Near the north-west corner is row 0, col 0; past the last pixel centre in the south-east
    # corner, row 10 and col 10 are clamped to 9.
    assert Dem(tmp_path).heights(lons, lats).tolist() == [0, 99, 0, 500]


def test_densify_keeps_vertices_and_spacing():
    coordinates = [(77.0, 31.0), (77.0, 31.001), (77.001, 31.001)]
    lons, lats, distances = densify(coordinates, step_m=30)
    assert (lons[0], lats[0]) == coordinates[0]
    assert (lons[-1], lats[-1]) == coordinates[-1]
    assert (77.0, 31.001) in set(zip(lons.tolist(), lats.tolist(), strict=True))
    assert np.diff(distances).max() <= 30
    assert distances[-1] == pytest.approx(length_m(coordinates))


def test_climb_ignores_noise_but_counts_real_climbs():
    assert climb(np.array([100, 103, 99, 102, 100])) == (0, 0)
    assert climb(np.array([100, 110, 105, 130, 120])) == (35, 15)
    assert climb(np.array([100, 102, 104, 106, 108])) == (8, 0)  # a slow steady climb still counts


def test_max_grade_uses_the_steepest_stretch():
    distances = np.arange(0, 1001, 50.0)
    heights = np.where(distances < 500, 0.0, (distances - 500) * 0.5)  # flat, then 50%
    assert max_grade(distances, heights, window_m=200) == pytest.approx(50)
    short = np.array([0.0, 50.0, 100.0])
    assert max_grade(short, np.array([0.0, 5.0, 10.0]), window_m=200) == pytest.approx(10)


def profile(length_m=1000, gain_m=0, top_m=2000, grade=0):
    distances = np.linspace(0, length_m, 50)
    heights = top_m - gain_m + distances * (gain_m / length_m)
    if grade:
        heights = top_m - grade / 100 * (length_m - distances)
    return make_profile(distances, heights)


@pytest.mark.parametrize(
    ("kwargs", "sac_scale", "expected"),
    [
        ({}, None, 1),
        ({"length_m": 6000}, None, 2),
        ({"length_m": 4000, "gain_m": 500}, None, 2),  # 9 km of effort
        ({"length_m": 4000, "gain_m": 700}, None, 3),  # 11 km of effort
        ({"length_m": 10000, "gain_m": 900}, None, 3),
        ({"length_m": 15000, "gain_m": 1500}, None, 4),
        ({"grade": 30}, None, 2),
        ({"grade": 45}, None, 3),
        ({"top_m": 4200}, None, 3),
        ({}, "mountain_hiking", 2),
        ({}, "demanding_alpine_hiking", 4),
        ({}, "mountain_hiking;hiking", 2),
        ({"length_m": 25000}, "hiking", 4),  # sac_scale never lowers the rating
        ({}, "unknown_value", 1),
    ],
)
def test_difficulty(kwargs, sac_scale, expected):
    assert difficulty(profile(**kwargs), sac_scale) == expected


def test_trail_profiles(tmp_path, monkeypatch):
    sloping_tile(tmp_path, (31, 77), base=1000)
    monkeypatch.setattr(Dem, "download", lambda self, tiles: None)
    nodes = {1: (77.12, 31.52), 2: (77.52, 31.52), 3: (77.1, 30.5), 4: (77.2, 30.5)}
    ways = [Way(10, (1, 2), {}), Way(11, (3, 4), {})]  # way 11 is outside the tiles we have

    with pytest.raises(rasterio.errors.RasterioIOError):
        trail_profiles(ways, nodes, Dem(tmp_path))
    profiles = trail_profiles(ways[:1], nodes, Dem(tmp_path))
    p = profiles[10]
    assert p.length_m == pytest.approx(length_m([nodes[1], nodes[2]]))
    assert p.heights[0] == 1005 and p.heights[-1] == 1045  # columns 1 to 5, row 5
    assert p.gain_m == 40 and p.loss_m == 0


def test_trail_profiles_skips_ways_with_gaps_in_the_dem(tmp_path, monkeypatch):
    heights = np.full((10, 10), 1000.0)
    heights[4, 6:] = np.nan
    write_tile(tmp_path, (31, 77), heights)
    monkeypatch.setattr(Dem, "download", lambda self, tiles: None)
    nodes = {1: (77.1, 31.55), 2: (77.9, 31.55), 3: (77.1, 31.95), 4: (77.2, 31.95)}
    profiles = trail_profiles([Way(1, (1, 2), {}), Way(2, (3, 4), {})], nodes, Dem(tmp_path))
    assert list(profiles) == [2]


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.content


def test_download_keeps_only_files_that_open(tmp_path, monkeypatch):
    source = tmp_path / "source"
    write_tile(source, (31, 77), np.zeros((10, 10)))
    good = Dem(source).path((31, 77)).read_bytes()
    requested = []

    def get(url, **kwargs):
        requested.append(url)
        return FakeResponse(good if "N31" in url else b"not a tiff")

    monkeypatch.setattr(dem_module.requests, "get", get)
    dem = Dem(tmp_path / "dem")
    dem.download({(31, 77)})
    dem.download({(31, 77)})
    assert len(requested) == 1
    assert dem.path((31, 77)).read_bytes() == good

    with pytest.raises(rasterio.errors.RasterioIOError):
        dem.download({(32, 77)})
    assert not dem.path((32, 77)).exists()
