"""Property Operations implementation of the public connector action contracts."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import httpx

from demo.property_operations.security import CONNECTOR_HEADER, connector_credential
from packages.connector_sdk import (
    AmbiguousProviderOutcome,
    ProviderEffect,
    ReconciliationResult,
)
from packages.core import Action, StateSnapshot


class PropertyNetworkAdapter:
    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 0.05,
        credential: str | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._credential = credential or connector_credential()

    def preconditions_hold(self, action: Action) -> bool:
        supported_types = {
            "property.work_order.update",
            "property.vendor.dispatch",
            "property.vendor.reserve",
            "property.tenant.notify",
        }
        if action.semantic_type not in supported_types:
            raise ValueError(f"unsupported durable property action: {action.semantic_type}")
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
        if action.semantic_type in {
            "property.vendor.dispatch",
            "property.vendor.reserve",
        }:
            return action.input.get("vendor_id") == "V-PLUMB-1" and any(
                item["incident_key"] == action.input.get("incident_key")
                and item["status"] == "active"
                for item in state["work_orders"]
            )
        if action.semantic_type == "property.tenant.notify":
            return bool(action.input.get("recipient_id") == state["current_tenant_id"])
        raise AssertionError("supported action type was not handled")

    def capture_state_snapshot(
        self,
        incident_key: str,
        *,
        observed_at: datetime,
        ttl: timedelta = timedelta(minutes=5),
    ) -> StateSnapshot:
        if observed_at.tzinfo is None:
            raise ValueError("snapshot observation time must be timezone-aware")
        if ttl <= timedelta(0):
            raise ValueError("snapshot TTL must be positive")
        state = self._get("/state")
        active_work_orders = [
            dict(item)
            for item in state["work_orders"]
            if item["incident_key"] == incident_key and item["status"] == "active"
        ]
        dispatches = [
            dict(item) for item in state["dispatches"] if item["incident_key"] == incident_key
        ]
        resource_version = str(state["resource_version"])
        return StateSnapshot(
            snapshot_id=f"property-case:{resource_version}:{observed_at.isoformat()}",
            connector_name="property_demo",
            resource_ref={"kind": "incident", "external_id": incident_key},
            resource_version=resource_version,
            observed_at=observed_at,
            expires_at=observed_at + ttl,
            data={
                "active_work_orders": active_work_orders,
                "dispatches": dispatches,
                "current_tenant": dict(state["current_tenant"]),
                "vendors": {str(key): dict(value) for key, value in dict(state["vendors"]).items()},
                "authority": dict(state["authority"]),
            },
            unprojectable_fields=("dispatch.provider_eta",),
        )

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        headers = {
            "Idempotency-Key": idempotency_key,
            CONNECTOR_HEADER: self._credential,
        }
        payload: dict[str, object]
        if action.semantic_type == "property.work_order.update":
            target_id = str(action.target["external_id"])
            payload = {
                "category": str(action.input["category"]),
                "incident_key": str(action.input["incident_key"]),
            }
            path, method = f"/work-orders/{target_id}", "PUT"
        elif action.semantic_type == "property.vendor.dispatch":
            payload = {
                "incident_key": str(action.input["incident_key"]),
                "vendor_id": str(action.input["vendor_id"]),
                "estimated_cost": int(action.input["estimated_cost"]),
                "fault": action.input.get("fault"),
            }
            path, method = "/dispatches", "POST"
        elif action.semantic_type == "property.vendor.reserve":
            payload = {
                "incident_key": str(action.input["incident_key"]),
                "vendor_id": str(action.input["vendor_id"]),
                "fault": action.input.get("fault"),
                "cancellation_fault": action.input.get("cancellation_fault"),
            }
            path, method = "/reservations", "POST"
        elif action.semantic_type == "property.tenant.notify":
            payload = {
                "incident_key": str(action.input["incident_key"]),
                "unit_id": str(action.input["unit_id"]),
                "recipient_id": str(action.input["recipient_id"]),
                "channel": str(action.input["channel"]),
                "fault": action.input.get("fault"),
            }
            path, method = "/notifications", "POST"
        else:
            raise ValueError(f"unsupported property action: {action.semantic_type}")
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.request(
                    method, f"{self._base_url}{path}", headers=headers, json=payload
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
