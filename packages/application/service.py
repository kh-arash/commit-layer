"""Small, framework-free application helpers used by the first vertical."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from packages.core import (
    Action,
    ActionDependency,
    AuditEvent,
    Intent,
    PlanRevision,
    Transaction,
)

_INTENT_PROPOSAL_FIELDS = {
    "schema_version",
    "goal",
    "scope",
    "allowed_effects",
    "constraints",
    "required_outcomes",
}

_PLAN_FIELDS = {"revision", "actions"}

_ACTION_FIELDS = {
    "action_id",
    "schema_version",
    "semantic_type",
    "connector",
    "actor_ref",
    "target",
    "input",
    "depends_on",
    "preconditions",
    "declared_effects",
    "risk",
    "effect_flags",
    "reversibility",
    "idempotency",
    "required_evidence",
    "expected_outcome",
}

_CONNECTOR_FIELDS = {"name", "version"}

_TRANSITIONS = {
    "DRAFT": {"PREFLIGHTING"},
    "PREFLIGHTING": {"AWAITING_APPROVAL", "BLOCKED", "READY"},
    "AWAITING_APPROVAL": {"BLOCKED", "READY"},
    "READY": {"EXECUTING"},
    "EXECUTING": {"VERIFYING", "MANUAL_REVIEW"},
    "VERIFYING": {"VERIFIED", "VERIFICATION_FAILED", "MANUAL_REVIEW"},
    "VERIFICATION_FAILED": {"COMPENSATING", "MANUAL_REVIEW"},
    "COMPENSATING": {"COMPENSATED", "MANUAL_REVIEW"},
    "BLOCKED": set(),
    "VERIFIED": set(),
    "COMPENSATED": set(),
    "MANUAL_REVIEW": {"COMPENSATING"},
}


def create_intent(proposal: Mapping[str, Any], *, trusted_actor_id: str) -> Intent:
    unknown = set(proposal) - _INTENT_PROPOSAL_FIELDS
    if "actor_id" in proposal:
        raise ValueError("actor_id must come from trusted application context")
    if unknown:
        raise ValueError(f"unknown intent fields: {sorted(unknown)}")
    if not trusted_actor_id:
        raise ValueError("trusted_actor_id is required")

    required = _INTENT_PROPOSAL_FIELDS - {"schema_version"}
    missing = required - set(proposal)
    if missing:
        raise ValueError(f"missing intent fields: {sorted(missing)}")

    return Intent(
        schema_version=str(proposal.get("schema_version", "1.0")),
        goal=str(proposal["goal"]),
        actor_id=trusted_actor_id,
        scope=_as_mapping(proposal["scope"], "scope"),
        allowed_effects=_as_string_tuple(proposal["allowed_effects"], "allowed_effects"),
        constraints=_as_mapping(proposal["constraints"], "constraints"),
        required_outcomes=_as_string_tuple(proposal["required_outcomes"], "required_outcomes"),
    )


def deserialize_plan(serialized_plan: str, *, transaction_id: str) -> PlanRevision:
    raw = json.loads(serialized_plan)
    if not isinstance(raw, dict):
        raise ValueError("plan must be a JSON object")
    unknown_plan_fields = set(raw) - _PLAN_FIELDS
    if unknown_plan_fields:
        raise ValueError(f"unknown plan fields: {sorted(unknown_plan_fields)}")
    raw_actions = raw.get("actions")
    if not isinstance(raw_actions, list) or not raw_actions:
        raise ValueError("plan actions must be a non-empty list")

    actions: list[Action] = []
    dependencies: list[ActionDependency] = []
    for raw_action in raw_actions:
        if not isinstance(raw_action, dict):
            raise ValueError("each action must be a JSON object")
        unknown_action_fields = set(raw_action) - _ACTION_FIELDS
        if unknown_action_fields:
            raise ValueError(f"unknown action fields: {sorted(unknown_action_fields)}")
        action_id = str(raw_action["action_id"])
        depends_on = _as_string_tuple(raw_action.get("depends_on", []), "depends_on")
        dependencies.extend(
            ActionDependency(action_id=action_id, depends_on_action_id=dependency)
            for dependency in depends_on
        )
        connector = _as_mapping(raw_action["connector"], "connector")
        unknown_connector_fields = set(connector) - _CONNECTOR_FIELDS
        if unknown_connector_fields:
            raise ValueError(f"unknown connector fields: {sorted(unknown_connector_fields)}")
        actions.append(
            Action(
                action_id=action_id,
                schema_version=str(raw_action["schema_version"]),
                semantic_type=str(raw_action["semantic_type"]),
                connector_name=str(connector["name"]),
                connector_version=str(connector["version"]),
                actor_ref=str(raw_action["actor_ref"]),
                target=_as_mapping(raw_action["target"], "target"),
                input=_as_mapping(raw_action["input"], "input"),
                preconditions=_as_mapping_tuple(
                    raw_action.get("preconditions", []), "preconditions"
                ),
                declared_effects=_as_mapping_tuple(
                    raw_action.get("declared_effects", []), "declared_effects"
                ),
                risk=str(raw_action.get("risk", "medium")),
                effect_flags=_as_string_tuple(raw_action.get("effect_flags", []), "effect_flags"),
                reversibility=str(raw_action.get("reversibility", "unknown")),
                idempotency=_as_mapping(raw_action.get("idempotency", {}), "idempotency"),
                required_evidence=_as_string_tuple(
                    raw_action.get("required_evidence", []), "required_evidence"
                ),
                expected_outcome=_as_mapping(
                    raw_action.get("expected_outcome", {}), "expected_outcome"
                ),
            )
        )

    plan = PlanRevision(
        transaction_id=transaction_id,
        revision=int(raw.get("revision", 1)),
        actions=tuple(actions),
        dependencies=tuple(dependencies),
    )
    validate_plan(plan)
    return plan


def validate_plan(plan: PlanRevision) -> None:
    action_ids = [action.action_id for action in plan.actions]
    if len(action_ids) != len(set(action_ids)):
        raise ValueError("action IDs must be unique within a plan revision")
    known = set(action_ids)
    graph: dict[str, set[str]] = {action_id: set() for action_id in action_ids}
    for dependency in plan.dependencies:
        if dependency.action_id not in known or dependency.depends_on_action_id not in known:
            raise ValueError("dependency references an unknown action")
        if dependency.action_id == dependency.depends_on_action_id:
            raise ValueError("an action cannot depend on itself")
        graph[dependency.action_id].add(dependency.depends_on_action_id)

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(action_id: str) -> None:
        if action_id in visiting:
            raise ValueError("plan dependencies must form a DAG")
        if action_id in visited:
            return
        visiting.add(action_id)
        for parent in graph[action_id]:
            visit(parent)
        visiting.remove(action_id)
        visited.add(action_id)

    for action_id in action_ids:
        visit(action_id)


def transition(transaction: Transaction, target_state: str) -> Transaction:
    allowed = _TRANSITIONS.get(transaction.state)
    if allowed is None or target_state not in allowed:
        raise ValueError(f"prohibited transition: {transaction.state} -> {target_state}")
    return replace(transaction, state=target_state)


def replace_plan(transaction: Transaction, replacement: PlanRevision) -> Transaction:
    if replacement.transaction_id != transaction.transaction_id:
        raise ValueError("replacement plan belongs to another transaction")
    if replacement.revision <= transaction.current_plan.revision:
        raise ValueError("replacement plan revision must increase")
    if replacement.canonical_digest == transaction.current_plan.canonical_digest:
        raise ValueError("replacement plan must differ from the submitted plan")
    validate_plan(replacement)
    return replace(transaction, current_plan=replacement)


def append_event(
    timeline: Sequence[AuditEvent],
    *,
    transaction_id: str,
    event_type: str,
    payload: Mapping[str, Any],
) -> tuple[AuditEvent, ...]:
    event = AuditEvent(
        transaction_id=transaction_id,
        sequence=len(timeline) + 1,
        event_type=event_type,
        payload=payload,
    )
    return (*timeline, event)


def _as_mapping(value: Any, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{field_name} must be an object")
    return value


def _as_mapping_tuple(value: Any, field_name: str) -> tuple[Mapping[str, Any], ...]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError(f"{field_name} must be a list of objects")
    return tuple(value)


def _as_string_tuple(value: Any, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{field_name} must be a list of strings")
    return tuple(value)
