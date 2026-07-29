"""Explicit reservation cancellation compensator for Property Operations."""

from __future__ import annotations

from typing import Any

import httpx

from demo.property_operations.security import CONNECTOR_HEADER, connector_credential
from packages.connector_sdk import (
    CompensationPolicyResult,
    CompensationProviderResult,
    LeasedCompensation,
)


class PropertyReservationCompensator:
    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._credential = connector_credential()

    def policy(self, lease: LeasedCompensation) -> CompensationPolicyResult:
        allowed = (
            lease.compensating_action_id == "property.reservation.cancel"
            and lease.effect.effect_type == "vendor_reserved"
            and lease.effect.external_id is not None
        )
        return CompensationPolicyResult(
            allowed=allowed,
            rule_id="property.reservation.cancel.v1",
            reason="confirmed vendor reservation may be canceled"
            if allowed
            else "unsupported effect",
        )

    def preconditions_hold(self, lease: LeasedCompensation) -> bool:
        reservation = self._reservation(lease)
        return reservation is not None and reservation.get("status") == "active"

    def compensate(self, lease: LeasedCompensation) -> CompensationProviderResult:
        if lease.effect.external_id is None:
            raise ValueError("reservation effect has no external id")
        response = httpx.post(
            f"{self._base_url}/reservations/{lease.effect.external_id}/cancel",
            headers={
                "Idempotency-Key": lease.idempotency_key,
                CONNECTOR_HEADER: self._credential,
            },
            timeout=2.0,
        )
        response.raise_for_status()
        raw = dict(response.json())
        return CompensationProviderResult(
            external_id=str(raw["external_id"]), data=dict(raw["data"])
        )

    def verify(self, lease: LeasedCompensation) -> tuple[bool, dict[str, object]]:
        reservation = self._reservation(lease)
        evidence: dict[str, object] = {
            "source": "property_source_of_record",
            "reservation_id": lease.effect.external_id,
            "reservation": reservation,
        }
        return reservation is not None and reservation.get("status") == "canceled", evidence

    def _reservation(self, lease: LeasedCompensation) -> dict[str, Any] | None:
        response = httpx.get(f"{self._base_url}/state", timeout=2.0)
        response.raise_for_status()
        for reservation in response.json()["reservations"]:
            if reservation["reservation_id"] == lease.effect.external_id:
                return dict(reservation)
        return None


__all__ = ["PropertyReservationCompensator"]
