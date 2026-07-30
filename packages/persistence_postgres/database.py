"""PostgreSQL engine/session configuration for the Phase 3 modular monolith."""

from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .tenant import WorkspaceSession

_DEFAULT_DATABASE_URL = "postgresql+psycopg://commitlayer:commitlayer@127.0.0.1:54329/commitlayer"


def database_url() -> str:
    return os.environ.get("COMMITLAYER_DATABASE_URL", _DEFAULT_DATABASE_URL)


def build_engine(url: str | None = None) -> Engine:
    return create_engine(url or database_url(), pool_pre_ping=True)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False, class_=WorkspaceSession)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory.begin() as session:
        yield session


__all__ = ["build_engine", "build_session_factory", "database_url", "session_scope"]
