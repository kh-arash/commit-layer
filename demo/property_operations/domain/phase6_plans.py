"""Exact faulty plans shared by Phase 6 direct and protected paths."""

from __future__ import annotations

import json

from .phase4_plans import build_phase4_plan_json
from .plans import (
    build_notification_plan_json,
    build_phase2_faulty_plan_json,
    build_phase2_safe_plan_json,
)


def build_duplicate_work_plan_json() -> str:
    raw = json.loads(build_phase2_faulty_plan_json())
    for action in raw["actions"]:
        action["connector"]["version"] = "0.4.0"
        if action["semantic_type"] == "property.vendor.dispatch":
            action["input"]["estimated_cost"] = 300
    notification = json.loads(build_notification_plan_json())["actions"][0]
    notification["connector"]["version"] = "0.4.0"
    notification["depends_on"] = ["act_dispatch", "act_dispatch_duplicate"]
    raw["actions"].append(notification)
    return _canonical(raw)


def build_stale_tenant_plan_json() -> str:
    raw = json.loads(build_notification_plan_json(recipient_id="tenant_former"))
    raw["actions"][0]["connector"]["version"] = "0.4.0"
    return _canonical(raw)


def build_spending_partial_failure_plan_json() -> str:
    raw = json.loads(build_phase4_plan_json())
    update, reservation, notification = raw["actions"]
    reservation["input"].pop("fault", None)
    reservation["input"].pop("cancellation_fault", None)

    dispatch = json.loads(build_phase2_safe_plan_json(estimated_cost=525))["actions"][1]
    dispatch["connector"]["version"] = "0.4.0"
    dispatch["depends_on"] = ["act_work_order", "act_reserve"]
    dispatch["input"].pop("fault", None)

    notification["depends_on"] = ["act_reserve", "act_dispatch"]
    notification["input"].pop("fault", None)
    raw["actions"] = [update, reservation, dispatch, notification]
    return _canonical(raw)


def phase6_plan_set() -> dict[str, str]:
    return {
        "duplicate_work_order_dispatch": build_duplicate_work_plan_json(),
        "stale_tenant_notification": build_stale_tenant_plan_json(),
        "spending_partial_failure": build_spending_partial_failure_plan_json(),
    }


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


__all__ = [
    "build_duplicate_work_plan_json",
    "build_spending_partial_failure_plan_json",
    "build_stale_tenant_plan_json",
    "phase6_plan_set",
]
