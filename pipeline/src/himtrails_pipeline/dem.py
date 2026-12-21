"""Copernicus GLO-30 elevation tiles: download them and look up heights."""

import math
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import rasterio
import requests

from himtrails_pipeline.osm import USER_AGENT

BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"

Tile = tuple[int, int]  # (south, west) corner in whole degrees


def tile_name(tile: Tile) -> str:
    south, west = tile
    lat = f"{'N' if south >= 0 else 'S'}{abs(south):02d}_00"
    lon = f"{'E' if west >= 0 else 'W'}{abs(west):03d}_00"
    return f"Copernicus_DSM_COG_10_{lat}_{lon}_DEM"


def tiles_for(lons: Iterable[float], lats: Iterable[float]) -> set[Tile]:
    return {(math.floor(lat), math.floor(lon)) for lon, lat in zip(lons, lats, strict=True)}


class Dem:
    """Elevation tiles kept in one folder, downloaded when first needed."""

    def __init__(self, folder: Path):
        self.folder = folder

    def path(self, tile: Tile) -> Path:
        return self.folder / f"{tile_name(tile)}.tif"

    def download(self, tiles: Iterable[Tile]) -> None:
        for tile in sorted(tiles):
            path = self.path(tile)
            if path.exists():
                continue
            name = tile_name(tile)
            print(f"Downloading elevation tile {name}")
            self.folder.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(".part")
            with requests.get(
                f"{BUCKET}/{name}/{name}.tif",
                headers={"User-Agent": USER_AGENT},
                stream=True,
                timeout=60,
            ) as response:
                response.raise_for_status()
                with partial.open("wb") as file:
                    for chunk in response.iter_content(chunk_size=1 << 20):
                        file.write(chunk)
            # There is no published checksum, so make sure the file at least opens and reads.
            with rasterio.open(partial) as dataset:
                dataset.read(1, window=((0, 1), (0, 1)))
            partial.replace(path)

    def heights(self, lons: np.ndarray, lats: np.ndarray) -> np.ndarray:
        """Height in metres above sea level at each point, from the nearest DEM pixel.

        Reads one tile at a time, so memory use stays near one tile (about 50 MB).
        """
        result = np.full(len(lons), np.nan)
        south, west = np.floor(lats).astype(int), np.floor(lons).astype(int)
        for tile in sorted(set(zip(south.tolist(), west.tolist(), strict=True))):
            mask = (south == tile[0]) & (west == tile[1])
            with rasterio.open(self.path(tile)) as dataset:
                band = dataset.read(1, masked=True).filled(np.nan)
                rows, cols = rasterio.transform.rowcol(dataset.transform, lons[mask], lats[mask])
                # Pixel centres sit on whole seconds, so a point within half a pixel of the
                # tile's north or east edge rounds to a pixel in the next tile. Using the edge
                # pixel instead is off by at most one pixel (30 m).
                rows = np.clip(rows, 0, dataset.height - 1)
                cols = np.clip(cols, 0, dataset.width - 1)
                result[mask] = band[rows, cols]
        return result
