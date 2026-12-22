"""What we take from OpenStreetMap, and how to get small areas from the Overpass API."""

import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import requests

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "python-osm-pipeline/0.1"
RETRY_STATUSES = {429, 502, 503, 504}

TRAIL_HIGHWAYS = ("path", "track", "footway", "steps", "bridleway")

# (tag key, tag value) -> kind stored in the pois table. The first match wins, so passes come
# first: a pass may also be tagged as a viewpoint.
POI_KINDS = {
    ("mountain_pass", "yes"): "pass",  # usually a node on the trail that crosses the pass
    ("natural", "saddle"): "pass",  # the low point of a ridge, often mapped without a trail
    ("natural", "peak"): "peak",
    ("natural", "spring"): "water",
    ("amenity", "drinking_water"): "water",
    ("man_made", "water_well"): "water",
    ("man_made", "water_tap"): "water",
    ("tourism", "camp_site"): "camp_site",
    ("tourism", "viewpoint"): "viewpoint",
}

# Bounding boxes as (south, west, north, east)
AREAS = {
    "shimla": (31.04, 77.08, 31.16, 77.30),  # Shimla town, Mashobra and Kufri
    "jakhu": (31.095, 77.175, 31.110, 77.195),  # Jakhu Hill only; source of the test sample
}

Coordinate = tuple[float, float]  # (lon, lat)


class OverpassError(RuntimeError):
    """Overpass did not return a complete result."""


@dataclass(frozen=True)
class Way:
    id: int
    node_ids: tuple[int, ...]
    tags: dict[str, str]


@dataclass(frozen=True)
class Poi:
    osm_type: str
    osm_id: int
    kind: str
    coordinate: Coordinate
    tags: dict[str, str]


@dataclass(frozen=True)
class Route:
    """A named hiking route, which OpenStreetMap stores as a relation grouping several ways."""

    id: int
    tags: dict[str, str]
    lines: dict[int, tuple[Coordinate, ...]]  # way id -> shape, including any road sections
    complete: bool  # False if some of its ways are missing from the source file


@dataclass(frozen=True)
class OsmData:
    timestamp: str  # when Overpass last synced with OpenStreetMap
    nodes: dict[int, Coordinate]
    ways: list[Way]
    pois: list[Poi]
    routes: list[Route] = field(default_factory=list)


def build_query(bbox: tuple[float, float, float, float]) -> str:
    """Overpass query for every trail and point of interest touching the bounding box.

    Ways crossing the edge of the box are returned whole, so trails are never cut short.
    """
    box = ",".join(str(value) for value in bbox)
    poi_filters = "".join(f'nwr["{key}"="{value}"]({box});' for key, value in POI_KINDS)
    return (
        "[out:json][timeout:180];"
        f'way["highway"~"^({"|".join(TRAIL_HIGHWAYS)})$"]({box})->.trails;'
        ".trails out body;"
        "node(w.trails);out body;"
        f"({poi_filters});out center;"
    )


def check_complete(raw: dict) -> None:
    """Raise if Overpass failed part-way: it reports that in a remark, with HTTP status 200."""
    remark = raw.get("remark", "")
    if "error" in remark.lower():
        raise OverpassError(f"Overpass returned an incomplete result: {remark}")


def fetch(query: str, attempts: int = 4, wait_seconds: float = 15) -> dict:
    """Run an Overpass query, retrying with growing waits while the server is busy."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.post(
                OVERPASS_URL,
                data={"data": query},
                headers={"User-Agent": USER_AGENT},
                timeout=(15, 200),
            )
            if response.status_code not in RETRY_STATUSES:
                response.raise_for_status()
                raw = response.json()
                check_complete(raw)
                return raw
            problem = f"HTTP {response.status_code}"
        except (requests.ConnectionError, requests.Timeout) as error:
            problem = type(error).__name__
        if attempt < attempts:
            time.sleep(wait_seconds * attempt)
    raise OverpassError(f"Overpass unavailable after {attempts} attempts (last problem: {problem})")


def download(area: str, path: Path, refresh: bool = False) -> dict:
    """Return raw data for an area, reusing the copy at `path` unless `refresh` is set."""
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    raw = fetch(build_query(AREAS[area]))
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write then rename, so an interrupted run never leaves a truncated cache file.
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    partial.replace(path)
    return raw


def is_trail(tags: Mapping[str, str]) -> bool:
    # area=yes marks a surface such as a plaza, whose outline is not a walkable line.
    return tags.get("highway") in TRAIL_HIGHWAYS and tags.get("area") != "yes"


def poi_kind(tags: Mapping[str, str]) -> str | None:
    for (key, value), kind in POI_KINDS.items():
        if tags.get(key) == value:
            return kind
    return None


def parse(raw: dict) -> OsmData:
    """Sort Overpass elements into nodes, trail ways and points of interest."""
    nodes: dict[int, Coordinate] = {}
    ways: dict[int, Way] = {}
    pois: dict[tuple[str, int], Poi] = {}

    for element in raw["elements"]:
        osm_type, osm_id = element["type"], element["id"]
        tags = element.get("tags", {})

        if osm_type == "node":
            coordinate = (element["lon"], element["lat"])
            nodes[osm_id] = coordinate
        elif "center" in element:
            coordinate = (element["center"]["lon"], element["center"]["lat"])
        else:
            coordinate = None

        if osm_type == "way" and is_trail(tags) and "nodes" in element:
            ways[osm_id] = Way(osm_id, tuple(element["nodes"]), tags)

        kind = poi_kind(tags)
        if kind and coordinate:
            pois[osm_type, osm_id] = Poi(osm_type, osm_id, kind, coordinate, tags)

    timestamp = raw["osm3s"]["timestamp_osm_base"]
    return OsmData(timestamp, nodes, list(ways.values()), list(pois.values()))
