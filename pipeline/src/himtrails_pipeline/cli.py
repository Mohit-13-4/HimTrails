"""Command line entry point: download an area, build its trail graph and load it."""

import argparse
import sys
from collections import Counter
from pathlib import Path

import psycopg
import requests

from himtrails_pipeline import db, elevation, geofabrik, osm
from himtrails_pipeline.dem import Dem
from himtrails_pipeline.graph import Segment, count_components, node_degrees, split_ways

STATE = "himachal"


def get_data(area: str, raw_dir: Path, refresh: bool) -> osm.OsmData:
    """The whole state comes from a Geofabrik file, small test areas from the Overpass API."""
    if area == STATE:
        path = raw_dir / "northern-zone.osm.pbf"
        geofabrik.download(path, refresh)
        return geofabrik.read(path)
    return osm.parse(osm.download(area, raw_dir / f"{area}.json", refresh))


def summarise(
    data: osm.OsmData, segments: list[Segment], profiles: dict[int, elevation.Profile]
) -> str:
    degrees = node_degrees(segments)
    total = len(data.ways)

    def tagged(key: str) -> str:
        return f"{sum(key in way.tags for way in data.ways)} of {total}"

    highways = Counter(way.tags["highway"] for way in data.ways)
    pois = Counter(poi.kind for poi in data.pois)
    incomplete = sum(not route.complete for route in data.routes)
    levels = Counter(
        elevation.difficulty(p, way.tags.get("sac_scale"))
        for way in data.ways
        if (p := profiles.get(way.id))
    )
    difficulties = ", ".join(
        f"{elevation.DIFFICULTY_LABELS[level]} {levels[level]}" for level in sorted(levels)
    )
    rows = [
        ("OSM data from", data.timestamp),
        ("Ways", f"{total} ({', '.join(f'{k} {n}' for k, n in highways.most_common())})"),
        ("Segments", len(segments)),
        ("Total length", f"{sum(s.length_m for s in segments) / 1000:.1f} km"),
        ("Junctions", sum(degree >= 3 for degree in degrees.values())),
        ("Separate networks", count_components(segments)),
        ("Ways with a name", tagged("name")),
        ("Ways with surface", tagged("surface")),
        ("Ways with sac_scale", tagged("sac_scale")),
        ("Hiking routes", f"{len(data.routes)} ({incomplete} incomplete)"),
        ("With elevation", f"{len(profiles)} of {total}"),
        ("Difficulty", difficulties or "not rated (no elevation)"),
        ("Points of interest", ", ".join(f"{k} {n}" for k, n in pois.most_common()) or "none"),
    ]
    return "\n".join(f"{label + ':':<21}{value}" for label, value in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="himtrails-pipeline", description=__doc__)
    parser.add_argument("area", choices=[STATE, *osm.AREAS])
    parser.add_argument("--refresh", action="store_true", help="download again, ignoring the cache")
    parser.add_argument(
        "--no-elevation", action="store_true", help="skip elevation, e.g. when offline"
    )
    parser.add_argument("--dry-run", action="store_true", help="don't write to the database")
    parser.add_argument(
        "--raw-dir", type=Path, default=Path("data/raw"), help="download cache (default: data/raw)"
    )
    args = parser.parse_args(argv)

    try:
        data = get_data(args.area, args.raw_dir, args.refresh)
        segments = split_ways(data.ways, data.nodes)
        profiles = {}
        if not args.no_elevation:
            profiles = elevation.trail_profiles(data.ways, data.nodes, Dem(args.raw_dir / "dem"))
        print(summarise(data, segments, profiles))
        if args.dry_run:
            print("Dry run: database not changed")
            return 0
        with db.connect() as conn:
            db.load(conn, args.area, data, segments, profiles)
        print("Loaded into PostGIS")
    except (
        osm.OverpassError,
        requests.RequestException,
        psycopg.Error,
        OSError,
        ValueError,
    ) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
