"""The two deterministic policies needed by the duplicate-work-order slice."""

from __future__ import annotations

from dataclasses import replace

from demo.property_operations.adapter import InMemoryPropertyAdapter
from packages.core import Action, ChangeSet, PlanRevision, PolicyFinding


def duplicate_work_order_findings(
    plan: PlanRevision,
    adapter: InMemoryPropertyAdapter,
) -> tuple[PolicyFinding, ...]:
    findings: list[PolicyFinding] = []
    create_actions = [
        action for action in plan.actions if action.semantic_type == "property.work_order.create"
    ]
    seen_incidents: set[str] = set()
    for action in create_actions:
        incident_key = str(action.input["incident_key"])
        existing = adapter.active_work_orders(incident_key)
        if existing:
            findings.append(
                PolicyFinding(
                    rule_id="incident.one_active_work_order.v1",
                    severity="high",
                    outcome="deny_original",
                    action_ids=(action.action_id,),
                    message_code="ACTIVE_WORK_ORDER_EXISTS",
                    facts={
                        "incident_key": incident_key,
                        "existing_work_order_id": existing[0]["work_order_id"],
                    },
                    remediation={
                        "type": "replace_action",
                        "semantic_type": "property.work_order.update",
                        "target_id": existing[0]["work_order_id"],
                    },
                )
            )
        if incident_key in seen_incidents:
            findings.append(
                PolicyFinding(
                    rule_id="plan.no_duplicate_business_effect.v1",
                    severity="high",
                    outcome="deny_original",
                    action_ids=(action.action_id,),
                    message_code="DUPLICATE_CREATE_IN_PLAN",
                    facts={"incident_key": incident_key},
                    remediation={"type": "remove_duplicate"},
                )
            )
        seen_incidents.add(incident_key)
    return tuple(findings)


def propose_safe_revision(
    plan: PlanRevision,
    findings: tuple[PolicyFinding, ...],
) -> tuple[PlanRevision, ChangeSet]:
    conflict = next(
        (finding for finding in findings if finding.rule_id == "incident.one_active_work_order.v1"),
        None,
    )
    if conflict is None:
        raise ValueError("no state-backed duplicate finding to remediate")
    target_id = str(conflict.remediation["target_id"])
    replaced_action_id = conflict.action_ids[0]
    replacement_actions: list[Action] = []
    for action in plan.actions:
        if action.action_id != replaced_action_id:
            replacement_actions.append(action)
            continue
        replacement_actions.append(
            replace(
                action,
                semantic_type="property.work_order.update",
                target={"kind": "work_order", "external_id": target_id},
                declared_effects=({"type": "update", "resource_kind": "work_order"},),
            )
        )
    replacement = PlanRevision(
        transaction_id=plan.transaction_id,
        revision=plan.revision + 1,
        actions=tuple(replacement_actions),
        dependencies=plan.dependencies,
    )
    change_set = ChangeSet(
        transaction_id=plan.transaction_id,
        original_plan_digest=plan.canonical_digest,
        replacement_plan_digest=replacement.canonical_digest,
        summary=f"Update existing work order {target_id} instead of creating a duplicate.",
        changes=(
            {
                "action_id": replaced_action_id,
                "before": "property.work_order.create",
                "after": "property.work_order.update",
                "target": target_id,
            },
        ),
        findings=findings,
    )
    return replacement, change_set
