"""Download a Geofabrik extract and read the trails of Himachal Pradesh from it."""

import hashlib
from pathlib import Path

import osmium
import requests
import shapely
from osmium.filter import EntityFilter, IdFilter, TagFilter
from osmium.osm import AREA, NODE, RELATION, WAY
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry

from himtrails_pipeline.osm import (
    POI_KINDS,
    TRAIL_HIGHWAYS,
    USER_AGENT,
    Coordinate,
    OsmData,
    Poi,
    Route,
    Way,
    is_trail,
    poi_kind,
)

# Geofabrik has no file for Himachal Pradesh alone; this is the smallest one that covers it.
URL = "https://download.geofabrik.de/asia/india/northern-zone-latest.osm.pbf"
STATE_CODE = "IN-HP"  # ISO 3166-2


def _get(url: str, **options) -> requests.Response:
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60, **options)
    response.raise_for_status()
    return response


def download(path: Path, refresh: bool = False) -> None:
    """Download the extract to `path` and verify its checksum, unless it is already there."""
    if path.exists() and not refresh:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    expected = _get(f"{URL}.md5").text.split()[0]
    digest = hashlib.md5(usedforsecurity=False)
    partial = path.with_suffix(".part")
    with _get(URL, stream=True) as response, partial.open("wb") as file:
        for chunk in response.iter_content(chunk_size=1 << 20):
            file.write(chunk)
            digest.update(chunk)
    if digest.hexdigest() != expected:
        partial.unlink()
        raise ValueError("The Geofabrik download is damaged (checksum mismatch); try again")
    partial.replace(path)


def read_boundary(path: Path) -> BaseGeometry:
    """Build the state's boundary polygon from its OpenStreetMap relation."""
    state = TagFilter(("ISO3166-2", STATE_CODE))
    areas = (
        osmium.FileProcessor(path)
        .with_areas(state)
        .with_filter(EntityFilter(AREA))
        .with_filter(state)
    )
    factory = osmium.geom.WKBFactory()
    for area in areas:
        if area.tags.get("boundary") == "administrative":
            return shapely.from_wkb(factory.create_multipolygon(area))
    raise ValueError(f"No complete boundary for {STATE_CODE} in {path}")


def read_routes(path: Path, boundary: BaseGeometry) -> list[Route]:
    """Read named hiking routes that enter the state, including their road sections.

    Like trails, routes that cross the state boundary are kept whole.
    """
    hiking = TagFilter(("route", "hiking"), ("route", "foot"))
    relations = [
        # dict.fromkeys drops repeats, e.g. the way back along the same path, but keeps the order
        (r.id, dict(r.tags), list(dict.fromkeys(m.ref for m in r.members if m.type == "w")))
        for r in osmium.FileProcessor(path, RELATION).with_filter(hiking)
        if "name" in r.tags
    ]
    members = {way_id for _, _, way_ids in relations for way_id in way_ids}
    if not members:
        return []

    shapes: dict[int, tuple[Coordinate, ...]] = {}
    in_state = set()
    ways = (
        osmium.FileProcessor(path, NODE | WAY)
        .with_locations()
        .with_filter(EntityFilter(WAY))
        .with_filter(IdFilter(members))
    )
    for way in ways:
        if len(way.nodes) < 2 or not all(n.location.valid() for n in way.nodes):
            continue
        shapes[way.id] = tuple((n.lon, n.lat) for n in way.nodes)
        if boundary.intersects(LineString(shapes[way.id])):
            in_state.add(way.id)

    return [
        Route(
            route_id,
            tags,
            {way_id: shapes[way_id] for way_id in way_ids if way_id in shapes},
            complete=all(way_id in shapes for way_id in way_ids),
        )
        for route_id, tags, way_ids in relations
        if not in_state.isdisjoint(way_ids)
    ]


def read(path: Path) -> OsmData:
    """Read trails, hiking routes and points of interest in the state.

    Trails crossing the state boundary are kept whole, so they are never cut short.
    """
    boundary = read_boundary(path)
    shapely.prepare(boundary)

    nodes: dict[int, Coordinate] = {}
    ways: list[Way] = []
    pois: list[Poi] = []

    # The filter runs in C++, so Python only sees the few objects we might want.
    wanted = TagFilter(*(("highway", value) for value in TRAIL_HIGHWAYS), *POI_KINDS)
    for item in osmium.FileProcessor(path, NODE | WAY).with_locations().with_filter(wanted):
        tags = dict(item.tags)
        kind = poi_kind(tags)

        if item.is_node():
            coordinate = (item.location.lon, item.location.lat)
            if kind and boundary.intersects(Point(coordinate)):
                pois.append(Poi("node", item.id, kind, coordinate, tags))
            continue

        # Locations are missing only for nodes outside the extract, far from Himachal Pradesh.
        located = {n.ref: (n.lon, n.lat) for n in item.nodes if n.location.valid()}
        if len(located) < 2:
            continue
        line = LineString(located.values())

        if is_trail(tags) and boundary.intersects(line):
            node_ids = tuple(n.ref for n in item.nodes)
            if missing := set(node_ids) - located.keys():
                raise ValueError(f"Way {item.id} has {len(missing)} nodes missing from {path}")
            ways.append(Way(item.id, node_ids, tags))
            nodes.update(located)

        if kind:
            min_lon, min_lat, max_lon, max_lat = line.bounds
            centre = ((min_lon + max_lon) / 2, (min_lat + max_lat) / 2)
            if boundary.intersects(Point(centre)):
                pois.append(Poi("way", item.id, kind, centre, tags))

    with osmium.io.Reader(path) as reader:
        timestamp = reader.header().get("osmosis_replication_timestamp")
    if not timestamp:
        raise ValueError(f"{path} does not say when its data was exported")
    return OsmData(timestamp, nodes, ways, pois, read_routes(path, boundary))
