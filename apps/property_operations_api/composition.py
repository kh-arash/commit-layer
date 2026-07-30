"""Explicit Property Operations API composition roots."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import FastAPI
from sqlalchemy import Engine, text

from apps.api import (
    ApiDependencies,
    PreflightUnavailable,
    VerificationDefinition,
    create_app,
)
from apps.property_operations_api.connector_routes import property_connector_router
from demo.property_operations.connector import build_property_connector
from demo.property_operations.scenario.phase2_demo import run_property_preflight
from demo.property_operations.security import resolve_property_callback_secret
from packages.auth_oidc import AuthConfiguration, auth_configuration_from_environment
from packages.persistence_postgres import (
    DurableExecutionRepository,
    PersistenceConflict,
    build_engine,
    build_session_factory,
)
from packages.secrets import (
    CallbackSecretScope,
    HmacCallbackAuthenticator,
)


class PropertyCallbackSecretResolver:
    def resolve(self, scope: CallbackSecretScope) -> str:
        if scope.connector_name != "property_demo" or scope.purpose != "effects":
            raise PermissionError("unsupported Property Operations callback scope")
        return resolve_property_callback_secret(scope.workspace_id)


def _property_preflight(connector: Any) -> Callable[..., Any]:
    def prepare(
        plan: Mapping[str, Any],
        *,
        transaction_id: str,
        actor_id: str,
        observed_at: datetime,
    ) -> Any:
        try:
            return run_property_preflight(
                __import__("json").dumps(dict(plan)),
                transaction_id=transaction_id,
                adapter=connector,
                observed_at=observed_at,
                preflight_hook=connector.preflight,
                projection_hook=connector.project,
                trusted_actor_id=actor_id,
            )
        except httpx.HTTPError as error:
            raise PreflightUnavailable(
                "Property Operations state observation failed closed"
            ) from error

    return prepare


def _property_expectation(mode: str) -> Mapping[str, Any]:
    return {
        "incident_key": "leak:P-104:4B",
        "outcome": "one active work order, active reservation, current tenant notified",
        "mode": mode,
    }


def create_property_operations_app(
    repository: DurableExecutionRepository,
    *,
    provider_url: str | None = None,
    auth: AuthConfiguration | None = None,
    connector: Any | None = None,
    callback_authenticator: HmacCallbackAuthenticator | None = None,
    health_check: Callable[[], None] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> FastAPI:
    property_connector = connector or build_property_connector(
        provider_url or os.environ.get("PROPERTY_PROVIDER_URL", "http://127.0.0.1:8011"),
        timeout_seconds=2.0,
    )
    dependencies = ApiDependencies(
        repository=repository,
        conflict_exception=PersistenceConflict,
        preflight=_property_preflight(property_connector),
        connector_registry=property_connector,
        verifier_registry=property_connector,
        compensation_effects={"vendor_reserved": "property.reservation.cancel"},
        verification=VerificationDefinition(
            "property.outcome",
            "0.4.0",
            _property_expectation,
        ),
        health_check=health_check or (lambda: None),
        clock=clock or (lambda: datetime.now(UTC)),
    )
    application = create_app(dependencies, auth=auth)
    application.include_router(
        property_connector_router(
            dependencies,
            callback_authenticator or HmacCallbackAuthenticator(PropertyCallbackSecretResolver()),
        )
    )
    return application


def create_production_app() -> FastAPI:
    engine = build_engine()
    repository = DurableExecutionRepository(build_session_factory(engine))
    return create_property_operations_app(
        repository,
        auth=auth_configuration_from_environment(),
        health_check=_database_health_check(engine),
    )


def _database_health_check(engine: Engine) -> Callable[[], None]:
    def check() -> None:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    return check


__all__ = [
    "PropertyCallbackSecretResolver",
    "create_production_app",
    "create_property_operations_app",
]
