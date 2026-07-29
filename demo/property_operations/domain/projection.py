"""Property-specific semantic projection for the Phase 2 preview."""

from __future__ import annotations

from typing import Any

from packages.core import PlanRevision, StateSnapshot


def project_property_plan(
    plan: PlanRevision, snapshots: tuple[StateSnapshot, ...]
) -> dict[str, Any]:
    if len(snapshots) != 1:
        raise ValueError("property preview requires exactly one state snapshot")
    authority = snapshots[0].data["authority"]
    delegated_limit = authority["delegated_limit"]
    currency = authority["currency"]

    records: list[dict[str, Any]] = []
    communications: list[dict[str, Any]] = []
    financial_effects: list[dict[str, Any]] = []
    irreversible_effects: list[dict[str, Any]] = []
    risks: list[dict[str, Any]] = []
    for action in plan.actions:
        if action.semantic_type in {
            "property.work_order.create",
            "property.work_order.update",
        }:
            records.append(
                {
                    "action_id": action.action_id,
                    "semantic_type": action.semantic_type,
                    "target": dict(action.target),
                    "incident_key": action.input.get("incident_key"),
                }
            )
        if action.semantic_type == "property.vendor.reserve":
            records.append(
                {
                    "action_id": action.action_id,
                    "semantic_type": action.semantic_type,
                    "target": dict(action.target),
                    "incident_key": action.input.get("incident_key"),
                }
            )
        if action.semantic_type == "property.vendor.dispatch":
            amount = action.input.get("estimated_cost")
            irreversible_effects.append(
                {
                    "action_id": action.action_id,
                    "effect": "physical_vendor_dispatch",
                    "reversibility": action.reversibility,
                }
            )
            if isinstance(amount, (int, float)):
                financial_effects.append(
                    {
                        "action_id": action.action_id,
                        "amount": amount,
                        "currency": currency,
                    }
                )
                if amount > delegated_limit:
                    risks.append(
                        {
                            "action_id": action.action_id,
                            "risk": "delegated_spending_limit_exceeded",
                            "amount": amount,
                            "delegated_limit": delegated_limit,
                        }
                    )
        if action.semantic_type == "property.tenant.notify":
            communications.append(
                {
                    "action_id": action.action_id,
                    "recipient_id": action.input.get("recipient_id"),
                    "unit_id": action.input.get("unit_id"),
                    "channel": action.input.get("channel", "email"),
                }
            )
            irreversible_effects.append(
                {
                    "action_id": action.action_id,
                    "effect": "tenant_notification",
                    "reversibility": "irreversible",
                }
            )
    unprojectable = sorted(
        {field for snapshot in snapshots for field in snapshot.unprojectable_fields}
    )
    return {
        "records": records,
        "communications": communications,
        "financial_effects": financial_effects,
        "irreversible_effects": irreversible_effects,
        "risks": risks,
        "assumptions": [
            "Observed occupancy and qualification remain current until commit recheck.",
            "Provider write responses are not independent outcome verification.",
        ],
        "unprojectable_fields": unprojectable,
        "state_snapshots": [
            {
                "snapshot_id": snapshot.snapshot_id,
                "resource_version": snapshot.resource_version,
                "observed_at": snapshot.observed_at.isoformat(),
                "expires_at": snapshot.expires_at.isoformat(),
            }
            for snapshot in snapshots
        ],
    }


__all__ = ["project_property_plan"]
