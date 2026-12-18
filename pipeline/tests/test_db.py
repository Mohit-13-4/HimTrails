import dataclasses

import psycopg
import pytest

from himtrails_pipeline.db import load
from himtrails_pipeline.graph import split_ways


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


def test_spatial_indexes_exist(conn, sample, segments):
    load(conn, "jakhu", sample, segments)
    rows = conn.execute("""
        SELECT tablename FROM pg_indexes
        WHERE schemaname = current_schema() AND indexdef LIKE '%USING gist%'
    """).fetchall()
    assert {table for (table,) in rows} == {"nodes", "segments", "pois"}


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
