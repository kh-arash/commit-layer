"""Deterministic synthetic Property Operations seed/reset helpers."""

from __future__ import annotations

from typing import Any

import httpx

from demo.property_operations.security import DEMO_CONTROL_HEADER, demo_control_credential

DEMO_SEED_ID = "property-operations-v1"


def reset_provider(provider_url: str) -> dict[str, Any]:
    response = httpx.post(
        f"{provider_url.rstrip('/')}/reset",
        headers={DEMO_CONTROL_HEADER: demo_control_credential()},
        timeout=2.0,
    )
    response.raise_for_status()
    return read_provider_state(provider_url)


def read_provider_state(provider_url: str) -> dict[str, Any]:
    response = httpx.get(f"{provider_url.rstrip('/')}/state", timeout=2.0)
    response.raise_for_status()
    return dict(response.json())


def stable_seed_projection(state: dict[str, Any]) -> dict[str, object]:
    return {
        "current_tenant_id": state["current_tenant_id"],
        "authority": state["authority"],
        "vendors": state["vendors"],
        "work_orders": state["work_orders"],
        "dispatches": state["dispatches"],
        "reservations": state["reservations"],
        "notifications": state["notifications"],
        "resource_version": state["resource_version"],
        "armed_faults": state["armed_faults"],
    }


__all__ = [
    "DEMO_SEED_ID",
    "read_provider_state",
    "reset_provider",
    "stable_seed_projection",
]
