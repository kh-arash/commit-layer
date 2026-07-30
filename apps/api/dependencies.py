"""Injected boundaries for the generic CommitLayer control API."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol


class PreflightRunner(Protocol):
    def __call__(
        self,
        plan: Mapping[str, Any],
        *,
        transaction_id: str,
        actor_id: str,
        observed_at: datetime,
    ) -> Any: ...


@dataclass(frozen=True, slots=True)
class VerificationDefinition:
    name: str
    version: str
    expectation: Callable[[str], Mapping[str, Any]]


@dataclass(frozen=True, slots=True)
class ApiDependencies:
    repository: Any
    conflict_exception: type[Exception]
    preflight: PreflightRunner | None = None
    connector_registry: Any | None = None
    verifier_registry: Any | None = None
    compensation_effects: Mapping[str, str] | None = None
    verification: VerificationDefinition | None = None
    health_check: Callable[[], None] = lambda: None
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)


class PreflightUnavailable(RuntimeError):
    """A vertical state-observation boundary failed closed."""


__all__ = [
    "ApiDependencies",
    "PreflightRunner",
    "PreflightUnavailable",
    "VerificationDefinition",
]
