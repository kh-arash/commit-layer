"""Deterministic Property Operations plan fixtures."""

from __future__ import annotations

import json


def build_faulty_plan_json() -> str:
    plan = {
        "revision": 1,
        "actions": [
            {
                "action_id": "act_work_order",
                "schema_version": "1.0",
                "semantic_type": "property.work_order.create",
                "connector": {"name": "property_demo", "version": "0.1.0"},
                "actor_ref": "manager-14",
                "target": {"kind": "unit", "external_id": "P-104/4B"},
                "input": {
                    "incident_key": "leak:P-104:4B",
                    "category": "plumbing",
                },
                "depends_on": [],
                "preconditions": [],
                "declared_effects": [{"type": "create", "resource_kind": "work_order"}],
                "risk": "medium",
                "effect_flags": ["externally_visible"],
                "reversibility": "compensable",
                "idempotency": {
                    "scope": "workspace+semantic_type+incident_key",
                    "key": "leak:P-104:4B",
                },
                "required_evidence": ["work_order_snapshot"],
                "expected_outcome": {
                    "name": "exactly_one_active_work_order",
                    "incident_key": "leak:P-104:4B",
                },
            },
            {
                "action_id": "act_dispatch",
                "schema_version": "1.0",
                "semantic_type": "property.vendor.dispatch",
                "connector": {"name": "property_demo", "version": "0.1.0"},
                "actor_ref": "manager-14",
                "target": {"kind": "incident", "external_id": "leak:P-104:4B"},
                "input": {
                    "incident_key": "leak:P-104:4B",
                    "vendor_id": "V-PLUMB-1",
                },
                "depends_on": ["act_work_order"],
                "preconditions": [{"type": "vendor_qualified", "category": "plumbing"}],
                "declared_effects": [{"type": "dispatch", "resource_kind": "vendor"}],
                "risk": "medium",
                "effect_flags": ["externally_visible"],
                "reversibility": "compensable",
                "idempotency": {
                    "scope": "workspace+incident+vendor",
                    "key": "dispatch:leak:P-104:4B:V-PLUMB-1",
                },
                "required_evidence": ["dispatch_record"],
                "expected_outcome": {
                    "name": "one_qualified_vendor_dispatched",
                    "incident_key": "leak:P-104:4B",
                },
            },
        ],
    }
    return json.dumps(plan, sort_keys=True, separators=(",", ":"))


def build_safe_plan_json() -> str:
    raw = json.loads(build_faulty_plan_json())
    raw["actions"][0]["semantic_type"] = "property.work_order.update"
    raw["actions"][0]["target"] = {"kind": "work_order", "external_id": "WO-41"}
    raw["actions"][0]["declared_effects"] = [{"type": "update", "resource_kind": "work_order"}]
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))
