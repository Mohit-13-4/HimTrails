from sqlalchemy import text

from himtrails_api.db import engine


def test_connections_turn_off_jit(schema):
    # Compiling a search took 300 ms, much longer than running it.
    with engine().connect() as conn:
        assert conn.execute(text("SHOW jit")).scalar_one() == "off"
