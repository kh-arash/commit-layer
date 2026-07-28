from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, text

from packages.persistence_postgres import (
    Base,
    DurableExecutionRepository,
    build_engine,
    build_session_factory,
)


@pytest.fixture
def phase3_engine() -> Iterator[Engine]:
    url = os.environ.get("COMMITLAYER_TEST_DATABASE_URL")
    if url is None:
        pytest.skip("Phase 3 PostgreSQL tests require COMMITLAYER_TEST_DATABASE_URL")
    engine = build_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        engine.dispose()


@pytest.fixture
def phase3_repository(phase3_engine: Engine) -> DurableExecutionRepository:
    return DurableExecutionRepository(build_session_factory(phase3_engine))


@pytest.fixture
def property_provider_url() -> str:
    value = os.environ.get("PROPERTY_PROVIDER_URL")
    if value is None:
        pytest.skip("Phase 3 network tests require PROPERTY_PROVIDER_URL")
    return value
