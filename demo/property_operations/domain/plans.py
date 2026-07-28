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


def build_phase2_faulty_plan_json() -> str:
    raw = json.loads(build_faulty_plan_json())
    dispatch = raw["actions"][1]
    dispatch["input"]["estimated_cost"] = 525
    dispatch["effect_flags"].append("financially_binding")
    duplicate = json.loads(json.dumps(dispatch))
    duplicate["action_id"] = "act_dispatch_duplicate"
    raw["actions"].append(duplicate)
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


def build_phase2_safe_plan_json(*, estimated_cost: int = 300) -> str:
    raw = json.loads(build_safe_plan_json())
    raw["actions"][1]["input"]["estimated_cost"] = estimated_cost
    raw["actions"][1]["effect_flags"].append("financially_binding")
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


def build_notification_plan_json(*, recipient_id: str = "tenant_current") -> str:
    action = {
        "action_id": "act_notify",
        "schema_version": "1.0",
        "semantic_type": "property.tenant.notify",
        "connector": {"name": "property_demo", "version": "0.2.0"},
        "actor_ref": "manager-14",
        "target": {"kind": "unit", "external_id": "P-104/4B"},
        "input": {
            "incident_key": "leak:P-104:4B",
            "unit_id": "4B",
            "recipient_id": recipient_id,
            "channel": "email",
        },
        "depends_on": [],
        "preconditions": [{"type": "current_occupancy", "unit_id": "4B"}],
        "declared_effects": [{"type": "notify", "resource_kind": "tenant"}],
        "risk": "medium",
        "effect_flags": ["externally_visible", "privacy_sensitive"],
        "reversibility": "irreversible",
        "idempotency": {
            "scope": "workspace+unit+appointment",
            "key": "notify:P-104:4B:plumbing-visit",
        },
        "required_evidence": ["notification_record"],
        "expected_outcome": {"name": "current_tenant_notified", "unit_id": "4B"},
    }
    return json.dumps({"revision": 1, "actions": [action]}, sort_keys=True, separators=(",", ":"))


def build_read_only_plan_json() -> str:
    action = {
        "action_id": "act_read_unit",
        "schema_version": "1.0",
        "semantic_type": "property.unit.read",
        "connector": {"name": "property_demo", "version": "0.2.0"},
        "actor_ref": "manager-14",
        "target": {"kind": "unit", "external_id": "P-104/4B"},
        "input": {"unit_id": "4B"},
        "depends_on": [],
        "preconditions": [],
        "declared_effects": [],
        "risk": "low",
        "effect_flags": [],
        "reversibility": "none_needed",
        "idempotency": {},
        "required_evidence": [],
        "expected_outcome": {"name": "unit_observed"},
    }
    return json.dumps({"revision": 1, "actions": [action]}, sort_keys=True, separators=(",", ":"))


def build_unqualified_dispatch_plan_json() -> str:
    raw = json.loads(build_phase2_safe_plan_json())
    raw["actions"][1]["input"]["vendor_id"] = "V-HVAC-1"
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


def build_out_of_scope_plan_json() -> str:
    raw = json.loads(build_phase2_safe_plan_json())
    for action in raw["actions"]:
        if "incident_key" in action["input"]:
            action["input"]["incident_key"] = "leak:P-999:9Z"
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


def build_bad_sequence_plan_json() -> str:
    raw = json.loads(build_phase2_safe_plan_json())
    raw["actions"][1]["depends_on"] = []
    return json.dumps(raw, sort_keys=True, separators=(",", ":"))


def safe_phase2_corpus_json() -> tuple[str, ...]:
    update_only = json.loads(build_phase2_safe_plan_json())
    update_only["actions"] = [update_only["actions"][0]]
    return (
        build_phase2_safe_plan_json(estimated_cost=340),
        build_phase2_safe_plan_json(estimated_cost=0),
        build_notification_plan_json(),
        build_read_only_plan_json(),
        json.dumps(update_only, sort_keys=True, separators=(",", ":")),
    )
