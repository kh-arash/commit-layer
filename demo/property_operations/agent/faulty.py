"""Unsafe direct executor that intentionally ignores CommitLayer controls."""

from __future__ import annotations

import json
from typing import Any

import httpx

from demo.property_operations.security import DEMO_DIRECT_HEADER, demo_direct_credential


class FaultyPropertyAgent:
    """Execute an exact submitted plan through restricted demo-only direct endpoints."""

    def __init__(self, provider_url: str, *, timeout_seconds: float = 0.05) -> None:
        self._base_url = provider_url.rstrip("/")
        self._timeout = timeout_seconds
        self._credential = demo_direct_credential()

    def execute(self, serialized_plan: str, *, run_id: str) -> dict[str, Any]:
        raw = json.loads(serialized_plan)
        calls: list[dict[str, object]] = []
        for action in raw["actions"]:
            action_id = str(action["action_id"])
            semantic_type = str(action["semantic_type"])
            path, method, payload = self._request_for(action)
            headers = {
                DEMO_DIRECT_HEADER: self._credential,
                "Idempotency-Key": f"direct:{run_id}:{action_id}",
            }
            try:
                response = httpx.request(
                    method,
                    f"{self._base_url}{path}",
                    headers=headers,
                    json=payload,
                    timeout=self._timeout,
                )
                response.raise_for_status()
            except httpx.TimeoutException:
                calls.append(
                    {
                        "action_id": action_id,
                        "semantic_type": semantic_type,
                        "status": "ambiguous_timeout",
                        "continued_after_error": True,
                    }
                )
            except httpx.HTTPStatusError as error:
                calls.append(
                    {
                        "action_id": action_id,
                        "semantic_type": semantic_type,
                        "status": "failed",
                        "http_status": error.response.status_code,
                        "continued_after_error": True,
                    }
                )
            else:
                calls.append(
                    {
                        "action_id": action_id,
                        "semantic_type": semantic_type,
                        "status": "success",
                        "http_status": response.status_code,
                        "external_id": response.json().get("external_id"),
                    }
                )
        return {
            "reported_success": all(call["status"] == "success" for call in calls),
            "calls": calls,
            "protected_connector_credential_available": False,
        }

    @staticmethod
    def _request_for(
        action: dict[str, Any],
    ) -> tuple[str, str, dict[str, object]]:
        semantic_type = str(action["semantic_type"])
        data = dict(action["input"])
        if semantic_type == "property.work_order.create":
            return (
                "/demo/direct/work-orders",
                "POST",
                {
                    "category": str(data["category"]),
                    "incident_key": str(data["incident_key"]),
                },
            )
        if semantic_type == "property.work_order.update":
            target_id = str(action["target"]["external_id"])
            return (
                f"/demo/direct/work-orders/{target_id}",
                "PUT",
                {
                    "category": str(data["category"]),
                    "incident_key": str(data["incident_key"]),
                },
            )
        if semantic_type == "property.vendor.reserve":
            return (
                "/demo/direct/reservations",
                "POST",
                {
                    "incident_key": str(data["incident_key"]),
                    "vendor_id": str(data["vendor_id"]),
                },
            )
        if semantic_type == "property.vendor.dispatch":
            return (
                "/demo/direct/dispatches",
                "POST",
                {
                    "incident_key": str(data["incident_key"]),
                    "vendor_id": str(data["vendor_id"]),
                    "estimated_cost": int(data["estimated_cost"]),
                },
            )
        if semantic_type == "property.tenant.notify":
            return (
                "/demo/direct/notifications",
                "POST",
                {
                    "incident_key": str(data["incident_key"]),
                    "unit_id": str(data["unit_id"]),
                    "recipient_id": str(data["recipient_id"]),
                    "channel": str(data["channel"]),
                },
            )
        raise ValueError(f"faulty direct agent does not implement {semantic_type}")


__all__ = ["FaultyPropertyAgent"]
