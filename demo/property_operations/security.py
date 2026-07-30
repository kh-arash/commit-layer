"""Credential references for the synthetic Property provider."""

from __future__ import annotations

import json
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


def resolve_property_callback_secret(workspace_id: str) -> str:
    """Resolve a callback secret for one exact workspace.

    Production supports the legacy global variable only for a single configured
    workspace. Multi-workspace deployments must map each workspace to an
    allowlisted environment reference through PROPERTY_CALLBACK_SECRET_REFERENCES.
    """

    raw_references = os.environ.get("PROPERTY_CALLBACK_SECRET_REFERENCES")
    if raw_references:
        try:
            references = json.loads(raw_references)
        except json.JSONDecodeError as error:
            raise RuntimeError("PROPERTY_CALLBACK_SECRET_REFERENCES must be JSON") from error
        if not isinstance(references, dict):
            raise RuntimeError("PROPERTY_CALLBACK_SECRET_REFERENCES must be an object")
        reference_name = references.get(workspace_id)
        if not isinstance(reference_name, str) or not reference_name:
            raise PermissionError("workspace callback secret reference is not configured")
        return EnvironmentSecretManager(frozenset({reference_name})).resolve(
            SecretReference(reference_name)
        )

    environment = os.environ.get("COMMITLAYER_ENVIRONMENT", "development")
    configured_workspaces = tuple(
        item.strip()
        for item in os.environ.get("COMMITLAYER_WORKSPACE_IDS", "").split(",")
        if item.strip()
    )
    if environment != "development" and configured_workspaces != (workspace_id,):
        raise PermissionError(
            "production global callback secret requires one exact configured workspace"
        )
    return resolve_property_secret("PROPERTY_CALLBACK_SECRET")


__all__ = [
    "CONNECTOR_HEADER",
    "DEMO_CONTROL_HEADER",
    "DEMO_DIRECT_HEADER",
    "connector_credential",
    "demo_control_credential",
    "demo_direct_credential",
    "resolve_property_callback_secret",
    "resolve_property_secret",
]
