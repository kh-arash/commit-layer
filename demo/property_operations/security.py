"""Credential references for the synthetic Property provider."""

from __future__ import annotations

import os

from packages.secrets import EnvironmentSecretManager, SecretReference

CONNECTOR_HEADER = "X-Connector-Credential"
DEMO_CONTROL_HEADER = "X-Demo-Control"
DEMO_DIRECT_HEADER = "X-Demo-Direct-Credential"
_ALLOWED = frozenset(
    {
        "PROPERTY_CONNECTOR_CREDENTIAL",
        "PROPERTY_DEMO_CONTROL_CREDENTIAL",
        "PROPERTY_DEMO_DIRECT_CREDENTIAL",
        "PROPERTY_CALLBACK_SECRET",
    }
)
_MANAGER = EnvironmentSecretManager(_ALLOWED)
_DEVELOPMENT_DEFAULTS = {
    "PROPERTY_CONNECTOR_CREDENTIAL": "phase6-connector-development-secret",
    "PROPERTY_DEMO_CONTROL_CREDENTIAL": "phase6-control-development-secret",
    "PROPERTY_DEMO_DIRECT_CREDENTIAL": "phase6-direct-development-secret",
    "PROPERTY_CALLBACK_SECRET": "phase3-development-secret",
}


def resolve_property_secret(name: str) -> str:
    try:
        return _MANAGER.resolve(SecretReference(name))
    except RuntimeError:
        if os.environ.get("COMMITLAYER_ENVIRONMENT", "development") != "development":
            raise
        return _DEVELOPMENT_DEFAULTS[name]


def connector_credential() -> str:
    return resolve_property_secret("PROPERTY_CONNECTOR_CREDENTIAL")


def demo_control_credential() -> str:
    return resolve_property_secret("PROPERTY_DEMO_CONTROL_CREDENTIAL")


def demo_direct_credential() -> str:
    return resolve_property_secret("PROPERTY_DEMO_DIRECT_CREDENTIAL")


__all__ = [
    "CONNECTOR_HEADER",
    "DEMO_CONTROL_HEADER",
    "DEMO_DIRECT_HEADER",
    "connector_credential",
    "demo_control_credential",
    "demo_direct_credential",
    "resolve_property_secret",
]
