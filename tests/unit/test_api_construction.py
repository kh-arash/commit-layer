from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from apps.property_operations_api import composition
from packages.auth_oidc import AuthConfiguration
from packages.persistence_postgres import DurableExecutionRepository

ROOT = Path(__file__).resolve().parents[2]


def test_injected_repository_does_not_construct_an_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden_engine() -> object:
        raise AssertionError("build_engine must not run for an injected repository")

    monkeypatch.setattr(composition, "build_engine", forbidden_engine)
    repository = cast(DurableExecutionRepository, cast(Any, object()))
    application = composition.create_property_operations_app(
        repository,
        connector=object(),
        auth=AuthConfiguration.development(),
    )
    assert application.title == "CommitLayer API"


def test_importing_generic_api_factory_does_not_import_postgres() -> None:
    command = (
        "import sys; import apps.api.app; assert 'packages.persistence_postgres' not in sys.modules"
    )
    result = subprocess.run(
        [sys.executable, "-c", command],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_production_bootstrap_constructs_postgres_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    engine = cast(Any, object())
    repository = cast(DurableExecutionRepository, cast(Any, object()))

    def fake_build_engine() -> object:
        calls.append("engine")
        return engine

    def fake_session_factory(value: object) -> object:
        calls.append(value)
        return "factory"

    def fake_repository(factory: object) -> DurableExecutionRepository:
        calls.append(factory)
        return repository

    monkeypatch.setattr(composition, "build_engine", fake_build_engine)
    monkeypatch.setattr(composition, "build_session_factory", fake_session_factory)
    monkeypatch.setattr(composition, "DurableExecutionRepository", fake_repository)
    monkeypatch.setattr(composition, "build_property_connector", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(
        composition,
        "auth_configuration_from_environment",
        AuthConfiguration.development,
    )

    application = composition.create_production_app()

    assert application.title == "CommitLayer API"
    assert calls == ["engine", engine, "factory"]
