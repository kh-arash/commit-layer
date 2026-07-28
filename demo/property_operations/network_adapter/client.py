"""Narrow Phase 3 network adapter; public connector extraction remains deferred."""

from __future__ import annotations

from typing import Any

import httpx

from packages.application.execution import (
    AmbiguousProviderOutcome,
    ProviderEffect,
    ReconciliationResult,
)
from packages.core import Action


class PropertyNetworkAdapter:
    def __init__(self, base_url: str, *, timeout_seconds: float = 0.05) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def preconditions_hold(self, action: Action) -> bool:
        try:
            state = self._get("/state")
        except httpx.HTTPError:
            return False
        if action.semantic_type == "property.work_order.update":
            target_id = action.target.get("external_id")
            return any(
                item["work_order_id"] == target_id and item["status"] == "active"
                for item in state["work_orders"]
            )
        if action.semantic_type == "property.vendor.dispatch":
            return action.input.get("vendor_id") == "V-PLUMB-1" and any(
                item["incident_key"] == action.input.get("incident_key")
                and item["status"] == "active"
                for item in state["work_orders"]
            )
        return False

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        headers = {"Idempotency-Key": idempotency_key}
        payload: dict[str, object]
        if action.semantic_type == "property.work_order.update":
            target_id = str(action.target["external_id"])
            payload = {
                "category": str(action.input["category"]),
                "incident_key": str(action.input["incident_key"]),
            }
            path = f"/work-orders/{target_id}"
            method = "PUT"
        elif action.semantic_type == "property.vendor.dispatch":
            payload = {
                "incident_key": str(action.input["incident_key"]),
                "vendor_id": str(action.input["vendor_id"]),
                "estimated_cost": int(action.input["estimated_cost"]),
                "fault": action.input.get("fault"),
            }
            path = "/dispatches"
            method = "POST"
        else:
            raise ValueError(f"unsupported Phase 3 property action: {action.semantic_type}")
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.request(
                    method,
                    f"{self._base_url}{path}",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as error:
            raise AmbiguousProviderOutcome("provider response timed out") from error
        except httpx.TransportError as error:
            raise AmbiguousProviderOutcome("provider transport outcome is ambiguous") from error
        except httpx.HTTPStatusError as error:
            if error.response.status_code >= 500:
                raise AmbiguousProviderOutcome("provider 5xx outcome is ambiguous") from error
            raise
        return _provider_effect(response.json())

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult:
        del action
        try:
            with httpx.Client(timeout=max(self._timeout, 0.2)) as client:
                response = client.get(
                    f"{self._base_url}/effects/lookup",
                    params={"idempotency_key": idempotency_key},
                )
        except httpx.HTTPError:
            return ReconciliationResult("unknown")
        if response.status_code == 404:
            return ReconciliationResult("absent", effect_type="provider_write")
        if response.status_code != 200:
            return ReconciliationResult("unknown")
        raw = response.json()
        return ReconciliationResult(
            "confirmed",
            external_id=str(raw["external_id"]),
            effect_type=str(raw["effect_type"]),
            observed_version=str(raw["observed_version"]),
            data=dict(raw["data"]),
        )

    def _get(self, path: str) -> dict[str, Any]:
        with httpx.Client(timeout=max(self._timeout, 0.2)) as client:
            response = client.get(f"{self._base_url}{path}")
            response.raise_for_status()
            return dict(response.json())


def _provider_effect(raw: dict[str, Any]) -> ProviderEffect:
    return ProviderEffect(
        external_id=str(raw["external_id"]),
        effect_type=str(raw["effect_type"]),
        observed_version=str(raw["observed_version"]),
        data=dict(raw["data"]),
    )


__all__ = ["PropertyNetworkAdapter"]
