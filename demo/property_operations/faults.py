"""Credential-gated failure injection for the synthetic demo provider."""

from __future__ import annotations

import httpx

from demo.property_operations.security import DEMO_CONTROL_HEADER, demo_control_credential


def arm_demo_fault(provider_url: str, *, operation: str, fault: str) -> dict[str, str]:
    response = httpx.post(
        f"{provider_url.rstrip('/')}/demo/faults",
        headers={DEMO_CONTROL_HEADER: demo_control_credential()},
        json={"operation": operation, "fault": fault},
        timeout=2.0,
    )
    response.raise_for_status()
    return {str(key): str(value) for key, value in response.json().items()}


__all__ = ["arm_demo_fault"]
