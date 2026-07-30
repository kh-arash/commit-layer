"""Workspace/connector/purpose-scoped callback HMAC authentication."""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from .base import SecretManager, SecretReference


@dataclass(frozen=True, slots=True)
class CallbackSecretScope:
    workspace_id: str
    connector_name: str
    purpose: str

    def __post_init__(self) -> None:
        if not self.workspace_id or not self.connector_name or not self.purpose:
            raise ValueError("callback secret scope fields are required")


class CallbackSecretResolver(Protocol):
    def resolve(self, scope: CallbackSecretScope) -> str: ...


class ScopedCallbackSecretResolver:
    def __init__(
        self,
        manager: SecretManager,
        references: Mapping[CallbackSecretScope, SecretReference],
    ) -> None:
        self._manager = manager
        self._references = dict(references)

    def resolve(self, scope: CallbackSecretScope) -> str:
        try:
            reference = self._references[scope]
        except KeyError as error:
            raise PermissionError("callback secret scope is not configured") from error
        return self._manager.resolve(reference)


class CallbackAuthenticationError(ValueError):
    """A connector callback failed closed before payload processing."""


class HmacCallbackAuthenticator:
    def __init__(
        self,
        resolver: CallbackSecretResolver,
        *,
        max_age: timedelta = timedelta(minutes=5),
    ) -> None:
        self._resolver = resolver
        self._max_age = max_age

    def authenticate(
        self,
        *,
        scope: CallbackSecretScope,
        timestamp: str,
        signature: str,
        body: bytes,
        now: datetime,
    ) -> None:
        if now.tzinfo is None:
            raise ValueError("callback authentication time must be timezone-aware")
        try:
            received_at = datetime.fromtimestamp(float(timestamp), tz=UTC)
        except (OverflowError, ValueError) as error:
            raise CallbackAuthenticationError("invalid callback timestamp") from error
        if abs((now - received_at).total_seconds()) > self._max_age.total_seconds():
            raise CallbackAuthenticationError("stale callback")
        try:
            secret = self._resolver.resolve(scope)
        except (PermissionError, RuntimeError) as error:
            raise CallbackAuthenticationError("callback secret is unavailable") from error
        expected = hmac.new(
            secret.encode(),
            timestamp.encode() + b"." + scope.workspace_id.encode() + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise CallbackAuthenticationError("invalid callback signature")


__all__ = [
    "CallbackAuthenticationError",
    "CallbackSecretResolver",
    "CallbackSecretScope",
    "HmacCallbackAuthenticator",
    "ScopedCallbackSecretResolver",
]
