"""Load the trail graph into PostGIS."""

import os
from collections.abc import Iterable
from importlib.resources import files

import psycopg
import shapely
from psycopg.types.json import Jsonb
from shapely.geometry import LineString, MultiLineString, Point

from himtrails_pipeline.elevation import Profile, difficulty
from himtrails_pipeline.graph import Segment, length_m, node_degrees
from himtrails_pipeline.osm import OsmData, Route, Way


def connect(**options) -> psycopg.Connection:
    """Connect using DATABASE_URL, or the POSTGRES_* variables docker-compose.yml also uses."""
    options.setdefault("connect_timeout", 5)
    if url := os.environ.get("DATABASE_URL"):
        return psycopg.connect(url, **options)
    return psycopg.connect(
        host="127.0.0.1",
        port=os.environ.get("POSTGRES_PORT", "5433"),
        user=os.environ.get("POSTGRES_USER", "himtrails"),
        password=os.environ.get("POSTGRES_PASSWORD", "himtrails"),
        dbname=os.environ.get("POSTGRES_DB", "himtrails"),
        **options,
    )


def read_sql(name: str) -> str:
    """A SQL file shipped with the package, such as schema.sql."""
    return files("himtrails_pipeline").joinpath(name).read_text("utf-8")


def _ewkb(geometry) -> str:
    return shapely.to_wkb(shapely.set_srid(geometry, 4326), hex=True, include_srid=True)


def _way_row(way: Way, data: OsmData, profile: Profile | None) -> tuple:
    line = LineString([data.nodes[n] for n in way.node_ids])
    tags = way.tags
    if profile is None:
        elevation = (None,) * 7
    else:
        points = [
            [round(d), round(h)] for d, h in zip(profile.distances, profile.heights, strict=True)
        ]
        elevation = (
            profile.gain_m,
            profile.loss_m,
            float(profile.heights.min()),
            float(profile.heights.max()),
            profile.max_grade_pct,
            difficulty(profile, tags.get("sac_scale")),
            Jsonb(points),
        )
    return (
        (way.id, tags["highway"], tags.get("name"), tags.get("surface"), tags.get("sac_scale"))
        + (tags.get("access"), Jsonb(tags), length_m(line.coords))
        + elevation
        + (*line.bounds, _ewkb(line))
    )


def _route_row(route: Route) -> tuple:
    shape = MultiLineString(list(route.lines.values()))
    length = sum(length_m(line) for line in route.lines.values())
    return (route.id, route.tags["name"], length, route.complete, *shape.bounds) + (
        Jsonb(route.tags),
        _ewkb(shape),
    )


def _copy(cursor: psycopg.Cursor, target: str, rows: Iterable[tuple]) -> None:
    # `target` is always a constant from this module, never user input.
    with cursor.copy(f"COPY {target} FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def load(
    conn: psycopg.Connection,
    area: str,
    data: OsmData,
    segments: list[Segment],
    profiles: dict[int, Profile] | None = None,
) -> None:
    """Replace the stored trail graph with this one.

    Everything happens in one transaction: if any step fails, the previous data stays in place.
    """
    if not segments:
        raise ValueError(f"No trail segments for {area!r}; keeping the existing data")

    profiles = profiles or {}
    degrees = node_degrees(segments)
    used_ways = {s.way_id for s in segments}

    with conn.transaction(), conn.cursor() as cur:
        cur.execute(read_sql("schema.sql"))
        cur.execute(read_sql("descriptions.sql"))  # kept from earlier loads, if there was one
        _copy(
            cur,
            "ways (id, highway, name, surface, sac_scale, access, tags, length_m, gain_m, loss_m,"
            " min_ele_m, max_ele_m, max_grade_pct, difficulty, profile,"
            " min_lon, min_lat, max_lon, max_lat, geom)",
            (_way_row(w, data, profiles.get(w.id)) for w in data.ways if w.id in used_ways),
        )
        _copy(
            cur,
            "nodes (id, degree, geom)",
            ((node, degree, _ewkb(Point(data.nodes[node]))) for node, degree in degrees.items()),
        )
        _copy(
            cur,
            "segments (way_id, seq, from_node, to_node, length_m,"
            " min_lon, min_lat, max_lon, max_lat, geom)",
            (
                (s.way_id, s.seq, s.from_node, s.to_node, s.length_m, *s.bbox)
                + (_ewkb(LineString(s.coordinates)),)
                for s in segments
            ),
        )
        _copy(
            cur,
            "pois (osm_type, osm_id, kind, name, tags, geom)",
            (
                (p.osm_type, p.osm_id, p.kind, p.tags.get("name"), Jsonb(p.tags))
                + (_ewkb(Point(p.coordinate)),)
                for p in data.pois
            ),
        )
        _copy(
            cur,
            "routes (id, name, length_m, complete, min_lon, min_lat, max_lon, max_lat, tags, geom)",
            (_route_row(r) for r in data.routes),
        )
        _copy(
            cur,
            "route_ways (route_id, way_id)",
            ((r.id, way_id) for r in data.routes for way_id in r.lines if way_id in used_ways),
        )
        cur.execute(
            "INSERT INTO imports (area, osm_time, segments) VALUES (%s, %s, %s)",
            (area, data.timestamp, len(segments)),
        )
