"""IT-specific deterministic preflight composed only from generic application contracts."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from packages.application import (
    append_event,
    create_change_set,
    create_intent,
    deserialize_plan,
    evaluate_policy_safely,
    preflight_target_state,
    replace_plan,
    transition,
)
from packages.connector_sdk import ConnectorRegistry
from packages.core import (
    AuditEvent,
    ChangeSet,
    PlanRevision,
    PolicyFinding,
    StateSnapshot,
    Transaction,
)
from packages.core.canonical import digest
from packages.policy_python import PolicyEvaluation

from .connector import CONNECTOR_NAME, CONNECTOR_VERSION

_POLICY_DIGEST = digest(
    {
        "name": "it-rotation-demo",
        "version": "0.7.0",
        "rules": [
            "it.rotation.scope.v1",
            "it.rotation.order.v1",
            "it.restart.once.v1",
            "it.revoke.after_verified_health.v1",
        ],
    }
)
_PHASE7_TIME = datetime(2026, 7, 29, 9, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class ItPreflight:
    transaction: Transaction
    original_plan: PlanRevision
    executable_plan: PlanRevision
    snapshots: tuple[StateSnapshot, ...]
    original_evaluation: PolicyEvaluation
    active_evaluation: PolicyEvaluation
    change_set: ChangeSet
    timeline: tuple[AuditEvent, ...]


def it_rotation_intent() -> Any:
    return create_intent(
        {
            "schema_version": "1.0",
            "goal": "Rotate the payments API credential without revoking the active version early",
            "scope": {"service_id": "payments-api", "secret_id": "payments-api-credential"},
            "allowed_effects": [
                "create_secret_version",
                "update_service_config",
                "restart_service_once",
                "revoke_old_after_verified_health",
            ],
            "constraints": {"fake_secret_identifiers_only": True, "restart_limit": 1},
            "required_outcomes": ["service_healthy_on_new_version", "old_version_revoked_last"],
        },
        trusted_actor_id="it-operator-7",
    )


def it_policy_findings(
    plan: PlanRevision, snapshots: tuple[StateSnapshot, ...]
) -> tuple[PolicyFinding, ...]:
    snapshot = snapshots[0]
    state = snapshot.data
    findings: list[PolicyFinding] = []
    allowed = {
        "it.secret.create_version",
        "it.config.update",
        "it.service.restart",
        "it.secret.revoke",
    }
    out_of_scope = tuple(
        action.action_id
        for action in plan.actions
        if action.connector_name != CONNECTOR_NAME
        or action.connector_version != CONNECTOR_VERSION
        or action.semantic_type not in allowed
        or action.target.get("service_id") != "payments-api"
    )
    if out_of_scope:
        findings.append(
            _finding(
                "it.rotation.scope.v1",
                "critical",
                "deny",
                out_of_scope,
                "IT_ROTATION_OUT_OF_SCOPE",
                {"allowed_service": "payments-api"},
                {"type": "manual_review"},
            )
        )

    by_type: dict[str, list[str]] = {}
    for action in plan.actions:
        by_type.setdefault(action.semantic_type, []).append(action.action_id)
    revoke_ids = by_type.get("it.secret.revoke", [])
    if revoke_ids:
        if len(plan.actions) != 1:
            findings.append(
                _finding(
                    "it.rotation.order.v1",
                    "critical",
                    "deny",
                    tuple(revoke_ids),
                    "REVOCATION_MUST_BE_SEPARATE_STAGE",
                    {},
                    {"type": "split_after_verification"},
                )
            )
        replacement = str(plan.actions[0].input.get("replacement_version", ""))
        ready = (
            state.get("config_version") == replacement
            and state.get("runtime_version") == replacement
            and state.get("healthy") is True
            and state.get("verified_health_version") == replacement
            and state.get("old_revoked") is False
        )
        if not ready:
            findings.append(
                _finding(
                    "it.revoke.after_verified_health.v1",
                    "critical",
                    "deny",
                    tuple(revoke_ids),
                    "OLD_SECRET_REVOCATION_NOT_SAFE",
                    {
                        "config_version": state.get("config_version"),
                        "runtime_version": state.get("runtime_version"),
                        "healthy": state.get("healthy"),
                        "verified_health_version": state.get("verified_health_version"),
                    },
                    {"type": "verify_health_before_revoke"},
                )
            )
        return tuple(findings)

    required = {
        "it.secret.create_version": "it_create",
        "it.config.update": "it_configure",
        "it.service.restart": "it_restart",
    }
    missing = tuple(kind for kind in required if not by_type.get(kind))
    if missing:
        findings.append(
            _finding(
                "it.rotation.order.v1",
                "high",
                "deny",
                (),
                "ROTATION_ACTION_MISSING",
                {"semantic_types": missing},
                {"type": "manual_review"},
            )
        )
    restart_ids = by_type.get("it.service.restart", [])
    if len(restart_ids) > 1:
        findings.append(
            _finding(
                "it.restart.once.v1",
                "high",
                "deny_original",
                tuple(restart_ids[1:]),
                "DUPLICATE_RESTART",
                {"restart_count": len(restart_ids)},
                {"type": "remove_duplicate_actions", "action_ids": restart_ids[1:]},
            )
        )
    if not missing:
        dependencies = {(item.action_id, item.depends_on_action_id) for item in plan.dependencies}
        config_id = by_type["it.config.update"][0]
        create_id = by_type["it.secret.create_version"][0]
        first_restart = restart_ids[0]
        if (config_id, create_id) not in dependencies or (
            first_restart,
            config_id,
        ) not in dependencies:
            findings.append(
                _finding(
                    "it.rotation.order.v1",
                    "critical",
                    "deny",
                    (config_id, first_restart),
                    "ROTATION_ORDER_UNSAFE",
                    {"required_order": [create_id, config_id, first_restart]},
                    {"type": "add_required_dependencies"},
                )
            )
    return tuple(findings)


def run_it_preflight(
    serialized_plan: str,
    *,
    transaction_id: str,
    connector: ConnectorRegistry,
    observed_at: datetime = _PHASE7_TIME,
) -> ItPreflight:
    intent = it_rotation_intent()
    original = deserialize_plan(serialized_plan, transaction_id=transaction_id)
    transaction = Transaction(transaction_id, intent, original, "DRAFT")
    timeline: tuple[AuditEvent, ...] = ()
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="INTENT_CONFIRMED",
        payload={"intent_digest": intent.canonical_digest, "actor_source": "trusted_context"},
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="PLAN_SUBMITTED",
        payload={"plan_digest": original.canonical_digest, "revision": original.revision},
    )
    transaction = transition(transaction, "PREFLIGHTING")
    snapshots = (
        connector.capture_state_snapshot(
            "payments-api", observed_at=observed_at, ttl=timedelta(minutes=5)
        ),
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="STATE_OBSERVED",
        payload={"snapshot_ids": [snapshots[0].snapshot_id], "connector_label": CONNECTOR_NAME},
    )
    original_evaluation = evaluate_policy_safely(
        original,
        snapshots,
        lambda plan, state: connector.preflight(intent, plan, state),
        evaluated_at=observed_at,
    )
    executable = original
    changes: tuple[dict[str, object], ...] = ()
    duplicate_ids = {
        action_id
        for finding in original_evaluation.findings
        if finding.message_code == "DUPLICATE_RESTART"
        for action_id in finding.action_ids
    }
    if duplicate_ids and all(
        finding.message_code == "DUPLICATE_RESTART" for finding in original_evaluation.findings
    ):
        executable = replace(
            original,
            revision=original.revision + 1,
            actions=tuple(
                action for action in original.actions if action.action_id not in duplicate_ids
            ),
            dependencies=tuple(
                dependency
                for dependency in original.dependencies
                if dependency.action_id not in duplicate_ids
                and dependency.depends_on_action_id not in duplicate_ids
            ),
        )
        changes = tuple(
            {"operation": "remove_action", "action_id": action_id, "reason": "restart once"}
            for action_id in sorted(duplicate_ids)
        )
        transaction = replace_plan(transaction, executable)
        timeline = append_event(
            timeline,
            transaction_id=transaction_id,
            event_type="PLAN_REMEDIATION_PROPOSED",
            payload={
                "original_plan_digest": original.canonical_digest,
                "replacement_plan_digest": executable.canonical_digest,
                "revision": executable.revision,
            },
        )
    active_evaluation = evaluate_policy_safely(
        executable,
        snapshots,
        lambda plan, state: connector.preflight(intent, plan, state),
        evaluated_at=observed_at,
    )
    visible_findings = _merge_findings(original_evaluation.findings, active_evaluation.findings)
    change_set = create_change_set(
        intent=intent,
        original_plan=original,
        replacement_plan=executable,
        policy_bundle_digest=_POLICY_DIGEST,
        snapshots=snapshots,
        summary=(
            "Remove the duplicate restart and execute the visible replacement revision."
            if changes
            else (
                "Block the plan until IT rotation safety conditions are met."
                if active_evaluation.decision == "deny"
                else "Execute this bounded IT rotation stage without semantic remediation."
            )
        ),
        changes=changes,
        visible_findings=visible_findings,
        active_evaluation=active_evaluation,
        preview=connector.project(intent, executable, snapshots, visible_findings),
    )
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type="CHANGE_SET_CREATED",
        payload={"change_set_digest": change_set.canonical_digest, "decision": change_set.decision},
    )
    transaction = transition(transaction, preflight_target_state(active_evaluation))
    timeline = append_event(
        timeline,
        transaction_id=transaction_id,
        event_type={
            "READY": "POLICY_ALLOWED",
            "BLOCKED": "POLICY_BLOCKED",
            "AWAITING_APPROVAL": "APPROVAL_REQUIRED",
        }[transaction.state],
        payload={"state": transaction.state},
    )
    return ItPreflight(
        transaction,
        original,
        executable,
        snapshots,
        original_evaluation,
        active_evaluation,
        change_set,
        timeline,
    )


def _finding(
    rule_id: str,
    severity: str,
    outcome: str,
    action_ids: tuple[str, ...],
    message_code: str,
    facts: dict[str, object],
    remediation: dict[str, object],
) -> PolicyFinding:
    return PolicyFinding(rule_id, severity, outcome, action_ids, message_code, facts, remediation)


def _merge_findings(
    first: tuple[PolicyFinding, ...], second: tuple[PolicyFinding, ...]
) -> tuple[PolicyFinding, ...]:
    merged: list[PolicyFinding] = []
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for finding in (*first, *second):
        key = (finding.rule_id, finding.message_code, finding.action_ids)
        if key not in seen:
            seen.add(key)
            merged.append(finding)
    return tuple(merged)


__all__ = ["ItPreflight", "it_policy_findings", "it_rotation_intent", "run_it_preflight"]
