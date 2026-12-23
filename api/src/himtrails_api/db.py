"""Database connection and the tables written by the pipeline (see its *.sql files)."""

import os
from collections.abc import Iterator
from functools import cache

from geoalchemy2 import Geometry
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Connection,
    DateTime,
    Double,
    Engine,
    Integer,
    MetaData,
    SmallInteger,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import URL, make_url

metadata = MetaData()

ways = Table(
    "ways",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("highway", Text),
    Column("name", Text),
    Column("surface", Text),
    Column("sac_scale", Text),
    Column("access", Text),
    Column("tags", JSONB),
    Column("length_m", Double),
    Column("gain_m", Double),
    Column("loss_m", Double),
    Column("min_ele_m", Double),
    Column("max_ele_m", Double),
    Column("max_grade_pct", Double),
    Column("difficulty", SmallInteger),
    Column("profile", JSONB),
    Column("min_lon", Double),
    Column("min_lat", Double),
    Column("max_lon", Double),
    Column("max_lat", Double),
    Column("geom", Geometry("LINESTRING", 4326)),
)

routes = Table(
    "routes",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("name", Text),
    Column("length_m", Double),
    Column("complete", Boolean),
)

route_ways = Table(
    "route_ways",
    metadata,
    Column("route_id", BigInteger),
    Column("way_id", BigInteger),
)

pois = Table(
    "pois",
    metadata,
    Column("osm_type", Text, primary_key=True),
    Column("osm_id", BigInteger, primary_key=True),
    Column("kind", Text),
    Column("name", Text),
    Column("tags", JSONB),
    Column("geom", Geometry("POINT", 4326)),
)

place_descriptions = Table(
    "place_descriptions",
    metadata,
    Column("osm_type", Text, primary_key=True),
    Column("osm_id", BigInteger, primary_key=True),
    Column("wikidata", Text),
    Column("title", Text),
    Column("url", Text),
    Column("text", Text),
    Column("retrieved_at", DateTime(timezone=True)),
)

imports = Table(
    "imports",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("area", Text),
    Column("osm_time", DateTime(timezone=True)),
    Column("loaded_at", DateTime(timezone=True)),
)


def database_url() -> URL:
    """DATABASE_URL, or the POSTGRES_* variables docker-compose.yml also uses."""
    if url := os.environ.get("DATABASE_URL"):
        return make_url(url).set(drivername="postgresql+psycopg")
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get("POSTGRES_USER", "himtrails"),
        password=os.environ.get("POSTGRES_PASSWORD", "himtrails"),
        host="127.0.0.1",
        port=int(os.environ.get("POSTGRES_PORT", "5433")),
        database=os.environ.get("POSTGRES_DB", "himtrails"),
    )


# PostgreSQL compiles queries it expects to be expensive (JIT). The API's queries take milliseconds,
# and compiling one took 300 ms, so it is turned off.
CONNECT_OPTIONS = "-c jit=off"


@cache
def engine() -> Engine:
    return create_engine(
        database_url(), pool_pre_ping=True, connect_args={"options": CONNECT_OPTIONS}
    )


def get_connection() -> Iterator[Connection]:
    """FastAPI dependency: one connection per request."""
    with engine().connect() as connection:
        yield connection
