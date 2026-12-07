"""Integration tests use a disposable database on an explicitly selected server."""

import os
from uuid import uuid4

import pytest
from sqlalchemy.engine import make_url

from claimtrace.db.__main__ import setup
from claimtrace.db.session import make_engine


@pytest.fixture
def postgres():
    if not (url := os.getenv("CLAIMTRACE_TEST_DATABASE_URL")):
        pytest.skip("Set CLAIMTRACE_TEST_DATABASE_URL to a disposable PostgreSQL test server")
    base = make_url(url)
    name = f"claimtrace_test_{uuid4().hex}"
    admin = make_engine(base).execution_options(isolation_level="AUTOCOMMIT")
    engine = make_engine(base.set(database=name))
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f"CREATE DATABASE {name} TEMPLATE template0")
        try:
            setup(engine)
            yield engine
        finally:
            engine.dispose()
            with admin.connect() as connection:
                connection.exec_driver_sql(f"DROP DATABASE {name}")
    finally:
        admin.dispose()
