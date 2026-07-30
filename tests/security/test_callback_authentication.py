from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime, timedelta

import pytest

from demo.property_operations.security import resolve_property_callback_secret
from packages.secrets import (
    CallbackAuthenticationError,
    CallbackSecretScope,
    EnvironmentSecretManager,
    HmacCallbackAuthenticator,
    ScopedCallbackSecretResolver,
    SecretReference,
)

NOW = datetime(2026, 7, 30, 12, 0, tzinfo=UTC)
BODY = b'{"transaction_id":"tx-1"}'


def _signature(secret: str, timestamp: str, workspace_id: str) -> str:
    return hmac.new(
        secret.encode(),
        timestamp.encode() + b"." + workspace_id.encode() + b"." + BODY,
        hashlib.sha256,
    ).hexdigest()


def test_callback_secrets_are_scoped_by_workspace_connector_and_purpose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CALLBACK_WORKSPACE_ONE", "workspace-one-secret")
    monkeypatch.setenv("CALLBACK_WORKSPACE_TWO", "workspace-two-secret")
    first = CallbackSecretScope("workspace-one", "property_demo", "effects")
    second = CallbackSecretScope("workspace-two", "property_demo", "effects")
    manager = EnvironmentSecretManager(
        frozenset({"CALLBACK_WORKSPACE_ONE", "CALLBACK_WORKSPACE_TWO"})
    )
    authenticator = HmacCallbackAuthenticator(
        ScopedCallbackSecretResolver(
            manager,
            {
                first: SecretReference("CALLBACK_WORKSPACE_ONE"),
                second: SecretReference("CALLBACK_WORKSPACE_TWO"),
            },
        )
    )
    timestamp = str(NOW.timestamp())
    signature = _signature("workspace-one-secret", timestamp, "workspace-one")

    authenticator.authenticate(
        scope=first,
        timestamp=timestamp,
        signature=signature,
        body=BODY,
        now=NOW,
    )
    with pytest.raises(CallbackAuthenticationError, match="invalid callback signature"):
        authenticator.authenticate(
            scope=second,
            timestamp=timestamp,
            signature=signature,
            body=BODY,
            now=NOW,
        )


def test_stale_callback_is_rejected_before_secret_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CALLBACK_WORKSPACE_ONE", "workspace-one-secret")
    scope = CallbackSecretScope("workspace-one", "property_demo", "effects")
    authenticator = HmacCallbackAuthenticator(
        ScopedCallbackSecretResolver(
            EnvironmentSecretManager(frozenset({"CALLBACK_WORKSPACE_ONE"})),
            {scope: SecretReference("CALLBACK_WORKSPACE_ONE")},
        )
    )
    timestamp = str((NOW - timedelta(minutes=6)).timestamp())

    with pytest.raises(CallbackAuthenticationError, match="stale callback"):
        authenticator.authenticate(
            scope=scope,
            timestamp=timestamp,
            signature=_signature("workspace-one-secret", timestamp, "workspace-one"),
            body=BODY,
            now=NOW,
        )


def test_production_global_callback_secret_is_limited_to_one_workspace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COMMITLAYER_ENVIRONMENT", "production")
    monkeypatch.setenv("COMMITLAYER_WORKSPACE_IDS", "workspace-one")
    monkeypatch.setenv("PROPERTY_CALLBACK_SECRET", "workspace-one-secret")
    monkeypatch.delenv("PROPERTY_CALLBACK_SECRET_REFERENCES", raising=False)

    assert resolve_property_callback_secret("workspace-one") == "workspace-one-secret"
    with pytest.raises(PermissionError, match="one exact configured workspace"):
        resolve_property_callback_secret("workspace-two")


def test_production_callback_reference_map_resolves_each_workspace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COMMITLAYER_ENVIRONMENT", "production")
    monkeypatch.setenv(
        "PROPERTY_CALLBACK_SECRET_REFERENCES",
        '{"workspace-one":"CALLBACK_WORKSPACE_ONE","workspace-two":"CALLBACK_WORKSPACE_TWO"}',
    )
    monkeypatch.setenv("CALLBACK_WORKSPACE_ONE", "workspace-one-secret")
    monkeypatch.setenv("CALLBACK_WORKSPACE_TWO", "workspace-two-secret")

    assert resolve_property_callback_secret("workspace-one") == "workspace-one-secret"
    assert resolve_property_callback_secret("workspace-two") == "workspace-two-secret"
