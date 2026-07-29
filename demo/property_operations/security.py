"""Development-only credential separation for the synthetic Property provider."""

from __future__ import annotations

import os

CONNECTOR_HEADER = "X-Connector-Credential"
DEMO_CONTROL_HEADER = "X-Demo-Control"
DEMO_DIRECT_HEADER = "X-Demo-Direct-Credential"


def connector_credential() -> str:
    return os.environ.get(
        "PROPERTY_CONNECTOR_CREDENTIAL",
        "phase6-connector-development-secret",
    )


def demo_control_credential() -> str:
    return os.environ.get(
        "PROPERTY_DEMO_CONTROL_CREDENTIAL",
        "phase6-control-development-secret",
    )


def demo_direct_credential() -> str:
    return os.environ.get(
        "PROPERTY_DEMO_DIRECT_CREDENTIAL",
        "phase6-direct-development-secret",
    )


__all__ = [
    "CONNECTOR_HEADER",
    "DEMO_CONTROL_HEADER",
    "DEMO_DIRECT_HEADER",
    "connector_credential",
    "demo_control_credential",
    "demo_direct_credential",
]
