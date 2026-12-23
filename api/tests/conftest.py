import json
import uuid
from pathlib import Path

import numpy as np
import psycopg
import pytest
from fastapi.testclient import TestClient
from himtrails_pipeline import db as pipeline_db
from himtrails_pipeline import descriptions, osm
from himtrails_pipeline.elevation import trail_profiles
from himtrails_pipeline.graph import split_ways
from himtrails_pipeline.osm import Route
from sqlalchemy import create_engine

from himtrails_api.db import CONNECT_OPTIONS, database_url, get_connection
from himtrails_api.main import app

SAMPLE = Path(__file__).parents[2] / "data" / "sample" / "jakhu.json"

ROUTE_WAYS = (484816192, 87009827)  # two unnamed footways
NO_ELEVATION = 87009821  # a flight of steps loaded without elevation

# Made-up places, added to the sample's peaks, viewpoints and water taps
PLACES = [
    osm.Poi("node", 1, "pass", (77.19, 31.105), {"mountain_pass": "yes", "name": "Jakhu Jot"}),
    # The same pass, also mapped as a viewpoint
    osm.Poi(
        "node", 2, "viewpoint", (77.1901, 31.1051), {"tourism": "viewpoint", "name": "Jakhu Jot"}
    ),
    # Two campsites with the same name, far apart
    osm.Poi(
        "node", 3, "camp_site", (77.3, 31.3), {"tourism": "camp_site", "name": "Shepherd camp"}
    ),
    osm.Poi(
        "node", 4, "camp_site", (77.4, 31.4), {"tourism": "camp_site", "name": "Shepherd Camp"}
    ),
    osm.Poi("node", 5, "water", (77.185, 31.1), {"natural": "spring"}),  # without a name
]

# A made-up description of the made-up pass
JAKHU_JOT = descriptions.Summary(
    title="Jakhu Jot",
    url="https://en.wikipedia.org/wiki/Jakhu_Jot",
    text="Jakhu Jot is a pass on Jakhu Hill.",
    wikidata="Q1",
    retrieved_at="2026-12-23T10:00:00+00:00",
)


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
            pois = data.pois + PLACES
            data = osm.OsmData(data.timestamp, data.nodes, data.ways, pois, [route])
            pipeline_db.load(conn, "jakhu", data, split_ways(data.ways, data.nodes), profiles)
            jakhu_jot = descriptions.Place("node", 1, "pass", ("Jakhu Jot",), (77.19, 31.105))
            descriptions.save(
                conn, [(descriptions.Match(jakhu_jot, "Jakhu Jot", "name"), JAKHU_JOT)]
            )
            yield name
        finally:
            conn.execute(f"DROP SCHEMA {name} CASCADE")


@pytest.fixture(scope="session")
def client(schema):
    engine = create_engine(
        database_url(),
        connect_args={"options": f"{CONNECT_OPTIONS} -c search_path={schema},public"},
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
