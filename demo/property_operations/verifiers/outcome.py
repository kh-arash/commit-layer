"""Independent source-of-record verifier for the Phase 4 property outcome."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx

from packages.connector_sdk import (
    VerificationRequest,
    VerificationResult,
    VerificationStatus,
)


class PropertyOutcomeVerifier:
    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")

    def verify(self, request: VerificationRequest) -> VerificationResult:
        mode = str(request.expectation.get("mode", "normal"))
        path = {
            "read_error": "/verification-error",
            "disagreement": "/state",
            "stale": "/state?stale=true",
        }.get(mode, "/state")
        primary = self._read(path)
        checked_at = datetime.now(UTC)
        observed_at = datetime.fromisoformat(str(primary["observed_at"]))
        if (checked_at - observed_at).total_seconds() > 60:
            return VerificationResult(
                "stale",
                {"source": primary["source"], "observed_at": primary["observed_at"]},
                checked_at,
            )
        if mode == "disagreement":
            shadow = self._read("/verification-shadow-state")
            if _business_projection(primary) != _business_projection(shadow):
                return VerificationResult(
                    "disagreement",
                    {
                        "primary_source": primary["source"],
                        "shadow_source": shadow["source"],
                        "primary": _business_projection(primary),
                        "shadow": _business_projection(shadow),
                    },
                    checked_at,
                )
        status: VerificationStatus = (
            "passed" if _expectation_holds(primary, request.expectation) else "failed"
        )
        return VerificationResult(
            status,
            {
                "source": primary["source"],
                "observed_at": primary["observed_at"],
                "execute_response_trusted": False,
                "projection": _business_projection(primary),
            },
            checked_at,
        )

    def _read(self, path: str) -> dict[str, Any]:
        response = httpx.get(f"{self._base_url}{path}", timeout=2.0)
        response.raise_for_status()
        return dict(response.json())


def _expectation_holds(state: dict[str, Any], expectation: dict[str, object]) -> bool:
    incident = expectation.get("incident_key")
    profile = str(expectation.get("profile", "reservation_notification"))
    active_work_orders = [
        item
        for item in state["work_orders"]
        if item["incident_key"] == incident and item["status"] == "active"
    ]
    active_reservations = [
        item
        for item in state["reservations"]
        if item["incident_key"] == incident and item["status"] == "active"
    ]
    notifications = [
        item
        for item in state["notifications"]
        if item["incident_key"] == incident and item["status"] == "sent"
    ]
    dispatches = [item for item in state["dispatches"] if item["incident_key"] == incident]
    current_notifications = [
        item for item in notifications if item["recipient_id"] == state["current_tenant_id"]
    ]
    if profile == "notification":
        return len(current_notifications) == 1
    if profile == "dispatch_notification":
        return (
            len(active_work_orders) == 1
            and len(dispatches) == 1
            and dispatches[0]["qualified"] is True
            and len(current_notifications) == 1
        )
    return (
        len(active_work_orders) == 1
        and len(active_reservations) == 1
        and len(current_notifications) == 1
    )


def _business_projection(state: dict[str, Any]) -> dict[str, object]:
    return {
        "work_orders": state["work_orders"],
        "dispatches": state["dispatches"],
        "reservations": state["reservations"],
        "notifications": state["notifications"],
        "current_tenant_id": state["current_tenant_id"],
    }


__all__ = ["PropertyOutcomeVerifier"]
