import json
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from himtrails_pipeline import db, osm

SAMPLE = Path(__file__).parents[2] / "data" / "sample" / "jakhu.json"


@pytest.fixture(scope="session")
def sample() -> osm.OsmData:
    """Real OpenStreetMap data for Jakhu Hill, Shimla."""
    return osm.parse(json.loads(SAMPLE.read_text(encoding="utf-8")))


@pytest.fixture
def conn():
    """Connection using a throwaway schema, so tests never touch loaded trail data."""
    try:
        connection = db.connect(autocommit=True)
    except psycopg.OperationalError as error:
        pytest.skip(f"PostGIS not available (run: docker compose up -d --wait): {error}")
    schema = sql.Identifier(f"test_{uuid.uuid4().hex}")
    with connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            connection.execute(sql.SQL("SET search_path TO {}, public").format(schema))
            yield connection
        finally:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
