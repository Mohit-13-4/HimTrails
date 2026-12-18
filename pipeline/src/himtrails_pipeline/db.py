"""Load the trail graph into PostGIS."""

import os
from collections.abc import Iterable
from importlib.resources import files

import psycopg
import shapely
from psycopg.types.json import Jsonb
from shapely.geometry import LineString, Point

from himtrails_pipeline.graph import Segment, node_degrees
from himtrails_pipeline.osm import OsmData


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


def _ewkb(geometry) -> str:
    return shapely.to_wkb(shapely.set_srid(geometry, 4326), hex=True, include_srid=True)


def _copy(cursor: psycopg.Cursor, target: str, rows: Iterable[tuple]) -> None:
    # `target` is always a constant from this module, never user input.
    with cursor.copy(f"COPY {target} FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def load(conn: psycopg.Connection, area: str, data: OsmData, segments: list[Segment]) -> None:
    """Replace the stored trail graph with this one.

    Everything happens in one transaction: if any step fails, the previous data stays in place.
    """
    if not segments:
        raise ValueError(f"No trail segments for {area!r}; keeping the existing data")

    degrees = node_degrees(segments)
    used_ways = {s.way_id for s in segments}

    with conn.transaction(), conn.cursor() as cur:
        cur.execute(files("himtrails_pipeline").joinpath("schema.sql").read_text("utf-8"))
        cur.execute("TRUNCATE ways, nodes, segments, pois")
        _copy(
            cur,
            "ways (id, highway, name, surface, sac_scale, access, tags)",
            (
                (
                    w.id,
                    w.tags["highway"],
                    w.tags.get("name"),
                    w.tags.get("surface"),
                    w.tags.get("sac_scale"),
                    w.tags.get("access"),
                    Jsonb(w.tags),
                )
                for w in data.ways
                if w.id in used_ways
            ),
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
        cur.execute(
            "INSERT INTO imports (area, osm_time, segments) VALUES (%s, %s, %s)",
            (area, data.timestamp, len(segments)),
        )
