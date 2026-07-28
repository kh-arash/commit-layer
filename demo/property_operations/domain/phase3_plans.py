"""Property Operations plans used by the durable Phase 3 failure scenarios."""

from __future__ import annotations

import json

from .plans import build_notification_plan_json, build_phase2_safe_plan_json


def build_phase3_plan_json(
    *, fault: str | None = None, include_unsafe_dependent: bool = False
) -> str:
    raw = json.loads(build_phase2_safe_plan_json(estimated_cost=300))
    raw["actions"][0]["connector"]["version"] = "0.3.0"
    raw["actions"][1]["connector"]["version"] = "0.3.0"
    if fault is not None:
        raw["actions"][1]["input"]["fault"] = fault
    if include_unsafe_dependent:
        notification = json.loads(build_notification_plan_json())["actions"][0]
        notification["connector"]["version"] = "0.3.0"
        notification["depends_on"] = ["act_dispatch"]
        raw["actions"].append(notification)
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


__all__ = ["build_phase3_plan_json"]
