"""Property Operations plans for the approved Phase 4 walking skeleton."""

from __future__ import annotations

import json

from .plans import build_notification_plan_json, build_phase2_safe_plan_json


def build_phase4_plan_json(
    *,
    notification_fault: str | None = None,
    cancellation_fault: str | None = None,
    omit_irreversible_gate: bool = False,
) -> str:
    raw = json.loads(build_phase2_safe_plan_json(estimated_cost=0))
    update = raw["actions"][0]
    update["connector"]["version"] = "0.4.0"
    update["reversibility"] = "none_needed"
    update["effect_flags"] = ["externally_visible"]

    reservation = raw["actions"][1]
    reservation["action_id"] = "act_reserve"
    reservation["semantic_type"] = "property.vendor.reserve"
    reservation["connector"]["version"] = "0.4.0"
    reservation["input"] = {
        "incident_key": "leak:P-104:4B",
        "vendor_id": "V-PLUMB-1",
        "cancellation_fault": cancellation_fault,
    }
    reservation["declared_effects"] = [{"type": "reserve", "resource_kind": "vendor_capacity"}]
    reservation["effect_flags"] = ["externally_visible", "resource_reserving"]
    reservation["reversibility"] = "compensable"
    reservation["required_evidence"] = ["reservation_record"]
    reservation["idempotency"] = {
        "scope": "workspace+incident+vendor",
        "key": "reserve:leak:P-104:4B:V-PLUMB-1",
    }
    reservation["expected_outcome"] = {
        "name": "vendor_capacity_reserved",
        "incident_key": "leak:P-104:4B",
    }

    notification = json.loads(build_notification_plan_json())["actions"][0]
    notification["connector"]["version"] = "0.4.0"
    notification["depends_on"] = [] if omit_irreversible_gate else ["act_reserve"]
    if notification_fault is not None:
        notification["input"]["fault"] = notification_fault
    raw["actions"] = [update, reservation, notification]
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


__all__ = ["build_phase4_plan_json"]
