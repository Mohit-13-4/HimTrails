import dataclasses

import psycopg
import pytest

from himtrails_pipeline.db import load
from himtrails_pipeline.graph import split_ways
from himtrails_pipeline.osm import Route


@pytest.fixture
def segments(sample):
    return split_ways(sample.ways, sample.nodes)


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_load_sample(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    assert count(conn, "segments") == len(segments)
    assert count(conn, "ways") == len(sample.ways)
    assert count(conn, "pois") == len(sample.pois)
    assert conn.execute("SELECT area, segments FROM imports").fetchall() == [
        ("jakhu", len(segments))
    ]


def test_stored_geometry_agrees_with_the_graph(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    mismatches = conn.execute("""
        SELECT count(*)
        FROM segments s
        JOIN nodes a ON a.id = s.from_node
        JOIN nodes b ON b.id = s.to_node
        WHERE NOT ST_Equals(ST_StartPoint(s.geom), a.geom)
           OR NOT ST_Equals(ST_EndPoint(s.geom), b.geom)
           OR abs(ST_Length(s.geom::geography) - s.length_m) > 0.01
           OR s.min_lon <> ST_XMin(s.geom) OR s.max_lon <> ST_XMax(s.geom)
           OR s.min_lat <> ST_YMin(s.geom) OR s.max_lat <> ST_YMax(s.geom)
    """).fetchone()[0]
    assert mismatches == 0


def test_load_routes(conn, sample, segments):
    first, second = sample.ways[:2]
    lines = {way.id: tuple(sample.nodes[n] for n in way.node_ids) for way in (first, second)}
    lines[-1] = ((77.0, 31.0), (77.0, 31.01))  # a road section, which is not in the ways table
    route = Route(7, {"name": "Jakhu Walk", "network": "lwn"}, lines, complete=True)
    data = dataclasses.replace(sample, routes=[route])
    load(conn, "jakhu", data, segments)
    load(conn, "jakhu", data, segments)

    row = conn.execute("""
        SELECT id, name, complete, tags->>'network', ST_NumGeometries(geom),
               abs(ST_Length(geom::geography) - length_m) < 0.01,
               (min_lon, min_lat, max_lon, max_lat)
                   = (ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom))
        FROM routes
    """).fetchall()
    assert row == [(7, "Jakhu Walk", True, "lwn", 3, True, True)]
    linked = conn.execute("SELECT way_id FROM route_ways WHERE route_id = 7").fetchall()
    assert {way_id for (way_id,) in linked} == {first.id, second.id}


def test_spatial_indexes_exist(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    rows = conn.execute("""
        SELECT tablename FROM pg_indexes
        WHERE schemaname = current_schema() AND indexdef LIKE '%USING gist%'
    """).fetchall()
    assert {table for (table,) in rows} == {"ways", "nodes", "segments", "pois", "routes"}


def test_load_leaves_tables_in_other_schemas_alone(conn, sample, segments):
    schema = conn.execute("SELECT current_schema()").fetchone()[0]
    other = f"{schema}_other"
    conn.execute(f"CREATE SCHEMA {other}")
    try:
        conn.execute(f"CREATE TABLE {other}.ways (id int)")
        conn.execute(f"SET search_path TO {schema}, {other}, public")
        load(conn, "jakhu", sample, segments)
        assert conn.execute(f"SELECT to_regclass('{other}.ways')").fetchone()[0] is not None
    finally:
        conn.execute(f"DROP SCHEMA {other} CASCADE")


def test_reloading_replaces_data(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    load(conn, "jakhu", sample, segments)
    assert count(conn, "segments") == len(segments)
    assert count(conn, "imports") == 2


def test_failed_load_keeps_previous_data(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    broken = [*segments, dataclasses.replace(segments[0], seq=999, length_m=-1)]
    with pytest.raises(psycopg.errors.CheckViolation):
        load(conn, "jakhu", sample, broken)
    assert count(conn, "segments") == len(segments)
    assert count(conn, "imports") == 1


def test_empty_result_is_refused(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    with pytest.raises(ValueError, match="No trail segments"):
        load(conn, "jakhu", sample, [])
    assert count(conn, "segments") == len(segments)
