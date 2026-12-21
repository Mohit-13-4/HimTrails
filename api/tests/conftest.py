import json
import uuid
from pathlib import Path

import numpy as np
import psycopg
import pytest
from fastapi.testclient import TestClient
from himtrails_pipeline import db as pipeline_db
from himtrails_pipeline import osm
from himtrails_pipeline.elevation import trail_profiles
from himtrails_pipeline.graph import split_ways
from himtrails_pipeline.osm import Route
from sqlalchemy import create_engine

from himtrails_api.db import database_url, get_connection
from himtrails_api.main import app

SAMPLE = Path(__file__).parents[2] / "data" / "sample" / "jakhu.json"

ROUTE_WAYS = (484816192, 87009827)  # two unnamed footways
NO_ELEVATION = 87009821  # a flight of steps loaded without elevation


class FakeDem:
    """Made-up terrain: rises to the north and east."""

    def download(self, tiles):
        pass

    def heights(self, lons, lats):
        return 2000 + (lats - 31.1) * 20000 + (lons - 77.18) * 5000 + np.zeros_like(lons)


@pytest.fixture(scope="session")
def schema():
    """Load the Jakhu sample into a throwaway schema, so tests never touch real data."""
    try:
        conn = pipeline_db.connect(autocommit=True)
    except psycopg.OperationalError as error:
        pytest.skip(f"PostGIS not available (run: docker compose up -d --wait): {error}")
    name = f"test_api_{uuid.uuid4().hex}"
    with conn:
        conn.execute(f"CREATE SCHEMA {name}")
        try:
            conn.execute(f"SET search_path TO {name}, public")
            data = osm.parse(json.loads(SAMPLE.read_text(encoding="utf-8")))
            profiles = trail_profiles(data.ways, data.nodes, FakeDem())
            del profiles[NO_ELEVATION]
            ways = {w.id: w for w in data.ways}
            lines = {i: tuple(data.nodes[n] for n in ways[i].node_ids) for i in ROUTE_WAYS}
            route = Route(5, {"name": "Jakhu Temple Walk"}, lines, complete=True)
            data = osm.OsmData(data.timestamp, data.nodes, data.ways, data.pois, [route])
            pipeline_db.load(conn, "jakhu", data, split_ways(data.ways, data.nodes), profiles)
            yield name
        finally:
            conn.execute(f"DROP SCHEMA {name} CASCADE")


@pytest.fixture(scope="session")
def client(schema):
    engine = create_engine(
        database_url(), connect_args={"options": f"-c search_path={schema},public"}
    )

    def connection():
        with engine.connect() as conn:
            yield conn

    app.dependency_overrides[get_connection] = connection
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture(scope="session")
def all_trails(client):
    """Every trail, fetched in pages."""
    items = []
    while page := client.get("/trails", params={"limit": 100, "offset": len(items)}).json()[
        "items"
    ]:
        items += page
    return items
