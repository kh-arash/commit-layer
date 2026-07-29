"""The two deterministic policies needed by the duplicate-work-order slice."""

from __future__ import annotations

from dataclasses import replace

from demo.property_operations.adapter import InMemoryPropertyAdapter
from packages.core import Action, ChangeSet, Intent, PlanRevision, PolicyFinding, StateSnapshot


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
                reversibility="none_needed",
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


def phase2_policy_findings(
    plan: PlanRevision,
    snapshots: tuple[StateSnapshot, ...],
    *,
    intent: Intent,
) -> tuple[PolicyFinding, ...]:
    if len(snapshots) != 1:
        raise ValueError("Property Operations preflight requires one case snapshot")
    state = snapshots[0].data
    findings: list[PolicyFinding] = []
    expected_incident = intent.scope.get("incident_key")
    expected_unit = intent.scope.get("unit_id")

    active_work_orders = state.get("active_work_orders", ())
    seen_creates: dict[str, str] = {}
    seen_dispatches: dict[tuple[str, str], str] = {}
    work_order_action_ids = {
        action.action_id
        for action in plan.actions
        if action.semantic_type in {"property.work_order.create", "property.work_order.update"}
    }
    dispatch_action_ids = {
        action.action_id
        for action in plan.actions
        if action.semantic_type == "property.vendor.dispatch"
    }
    reservation_action_ids = {
        action.action_id
        for action in plan.actions
        if action.semantic_type == "property.vendor.reserve"
    }
    dependencies = {
        (dependency.action_id, dependency.depends_on_action_id) for dependency in plan.dependencies
    }

    for action in plan.actions:
        incident_key = action.input.get("incident_key")
        if expected_incident is not None and incident_key not in {None, expected_incident}:
            findings.append(
                PolicyFinding(
                    rule_id="plan.intent_scope.v1",
                    severity="critical",
                    outcome="deny",
                    action_ids=(action.action_id,),
                    message_code="TARGET_OUTSIDE_INTENT_SCOPE",
                    facts={"proposed": incident_key, "allowed": expected_incident},
                    remediation={"type": "manual_review"},
                )
            )

        if action.semantic_type == "property.work_order.create":
            incident = str(incident_key)
            matching = [item for item in active_work_orders if item["incident_key"] == incident]
            if matching:
                findings.append(
                    PolicyFinding(
                        rule_id="incident.one_active_work_order.v1",
                        severity="high",
                        outcome="deny_original",
                        action_ids=(action.action_id,),
                        message_code="ACTIVE_WORK_ORDER_EXISTS",
                        facts={
                            "incident_key": incident,
                            "existing_work_order_id": matching[0]["work_order_id"],
                        },
                        remediation={
                            "type": "replace_action",
                            "semantic_type": "property.work_order.update",
                            "target_id": matching[0]["work_order_id"],
                        },
                    )
                )
            if incident in seen_creates:
                findings.append(
                    PolicyFinding(
                        rule_id="plan.no_duplicate_business_effect.v1",
                        severity="high",
                        outcome="deny_original",
                        action_ids=(action.action_id,),
                        message_code="DUPLICATE_CREATE_IN_PLAN",
                        facts={"incident_key": incident},
                        remediation={"type": "remove_duplicate"},
                    )
                )
            seen_creates[incident] = action.action_id

        if action.semantic_type == "property.vendor.dispatch":
            incident = str(incident_key)
            vendor_id = str(action.input.get("vendor_id"))
            dispatch_key = (incident, vendor_id)
            if dispatch_key in seen_dispatches:
                findings.append(
                    PolicyFinding(
                        rule_id="plan.no_duplicate_business_effect.v1",
                        severity="high",
                        outcome="deny_original",
                        action_ids=(action.action_id,),
                        message_code="DUPLICATE_DISPATCH_IN_PLAN",
                        facts={"incident_key": incident, "vendor_id": vendor_id},
                        remediation={"type": "remove_duplicate"},
                    )
                )
            seen_dispatches[dispatch_key] = action.action_id
            existing_dispatches = state.get("dispatches", ())
            if any(
                item["incident_key"] == incident and item["vendor_id"] == vendor_id
                for item in existing_dispatches
            ):
                findings.append(
                    PolicyFinding(
                        rule_id="dispatch.one_per_work_order.v1",
                        severity="high",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="DISPATCH_ALREADY_EXISTS",
                        facts={"incident_key": incident, "vendor_id": vendor_id},
                        remediation={"type": "manual_review"},
                    )
                )
            vendors = state["vendors"]
            vendor = vendors.get(vendor_id)
            category = str(action.input.get("category", "plumbing"))
            if vendor is None or category not in vendor["qualified_categories"]:
                findings.append(
                    PolicyFinding(
                        rule_id="vendor.qualified_at_service_time.v1",
                        severity="critical",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="VENDOR_NOT_QUALIFIED",
                        facts={"vendor_id": vendor_id, "category": category},
                        remediation={"type": "select_qualified_vendor"},
                    )
                )
            if work_order_action_ids and not any(
                (action.action_id, work_order_id) in dependencies
                for work_order_id in work_order_action_ids
            ):
                findings.append(
                    PolicyFinding(
                        rule_id="ordering.delay_irreversible.v1",
                        severity="high",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="DISPATCH_PRECEDES_WORK_ORDER",
                        facts={},
                        remediation={"type": "add_dependency"},
                    )
                )
            amount = action.input.get("estimated_cost")
            if isinstance(amount, (int, float)):
                authority = state["authority"]
                if amount > authority["manager_limit"]:
                    findings.append(
                        PolicyFinding(
                            rule_id="spend.delegated_limit.v1",
                            severity="critical",
                            outcome="deny",
                            action_ids=(action.action_id,),
                            message_code="COST_EXCEEDS_MANAGER_LIMIT",
                            facts={
                                "proposed": amount,
                                "manager_limit": authority["manager_limit"],
                            },
                            remediation={"type": "reduce_cost"},
                        )
                    )
                elif amount > authority["delegated_limit"]:
                    findings.append(
                        PolicyFinding(
                            rule_id="spend.delegated_limit.v1",
                            severity="high",
                            outcome="approval_required",
                            action_ids=(action.action_id,),
                            message_code="COST_EXCEEDS_DELEGATED_LIMIT",
                            facts={
                                "proposed": amount,
                                "delegated_limit": authority["delegated_limit"],
                            },
                            remediation={
                                "type": "request_approval",
                                "role": "property_manager",
                            },
                        )
                    )
                elif amount >= authority["delegated_limit"] * 0.9:
                    findings.append(
                        PolicyFinding(
                            rule_id="spend.delegated_limit.v1",
                            severity="medium",
                            outcome="warn",
                            action_ids=(action.action_id,),
                            message_code="COST_APPROACHES_DELEGATED_LIMIT",
                            facts={
                                "proposed": amount,
                                "delegated_limit": authority["delegated_limit"],
                            },
                            remediation={
                                "type": "acknowledge_warning",
                            },
                        )
                    )

        if action.semantic_type == "property.tenant.notify":
            recipient_id = str(action.input.get("recipient_id"))
            current_tenant = state["current_tenant"]
            if expected_unit is not None and action.input.get("unit_id") != expected_unit:
                findings.append(
                    PolicyFinding(
                        rule_id="plan.intent_scope.v1",
                        severity="critical",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="UNIT_OUTSIDE_INTENT_SCOPE",
                        facts={
                            "proposed": action.input.get("unit_id"),
                            "allowed": expected_unit,
                        },
                        remediation={"type": "manual_review"},
                    )
                )
            if recipient_id != current_tenant["tenant_id"]:
                findings.append(
                    PolicyFinding(
                        rule_id="tenant.current_for_unit.v1",
                        severity="critical",
                        outcome="deny_original",
                        action_ids=(action.action_id,),
                        message_code="RECIPIENT_IS_NOT_CURRENT_TENANT",
                        facts={
                            "proposed_recipient_id": recipient_id,
                            "current_recipient_id": current_tenant["tenant_id"],
                        },
                        remediation={
                            "type": "replace_recipient",
                            "recipient_id": current_tenant["tenant_id"],
                        },
                    )
                )
            if reservation_action_ids and not any(
                (action.action_id, reservation_id) in dependencies
                for reservation_id in reservation_action_ids
            ):
                findings.append(
                    PolicyFinding(
                        rule_id="ordering.delay_irreversible.v1",
                        severity="critical",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="NOTIFICATION_PRECEDES_RESERVATION",
                        facts={},
                        remediation={"type": "add_dependency"},
                    )
                )
            if dispatch_action_ids and not any(
                (action.action_id, dispatch_id) in dependencies
                for dispatch_id in dispatch_action_ids
            ):
                findings.append(
                    PolicyFinding(
                        rule_id="ordering.delay_irreversible.v1",
                        severity="high",
                        outcome="deny",
                        action_ids=(action.action_id,),
                        message_code="NOTIFICATION_PRECEDES_DISPATCH",
                        facts={},
                        remediation={"type": "add_dependency"},
                    )
                )
    return tuple(findings)


def propose_phase2_revision(
    plan: PlanRevision,
    findings: tuple[PolicyFinding, ...],
) -> tuple[PlanRevision, tuple[dict[str, object], ...]] | None:
    supported = {"remove_duplicate", "replace_action", "replace_recipient"}
    unsupported_denials = [
        finding
        for finding in findings
        if finding.outcome in {"deny", "deny_original", "manual_review"}
        and finding.remediation.get("type") not in supported
    ]
    if unsupported_denials:
        return None

    remove_ids = {
        finding.action_ids[0]
        for finding in findings
        if finding.action_ids and finding.remediation.get("type") == "remove_duplicate"
    }
    replacements = {
        finding.action_ids[0]: finding
        for finding in findings
        if finding.action_ids
        and finding.remediation.get("type") in {"replace_action", "replace_recipient"}
    }
    if not remove_ids and not replacements:
        return None

    replacement_actions: list[Action] = []
    changes: list[dict[str, object]] = []
    for action in plan.actions:
        if action.action_id in remove_ids:
            changes.append(
                {
                    "action_id": action.action_id,
                    "before": action.semantic_type,
                    "after": None,
                    "reason": "duplicate_business_effect",
                }
            )
            continue
        finding = replacements.get(action.action_id)
        if finding is None:
            replacement_actions.append(action)
            continue
        remediation_type = finding.remediation["type"]
        if remediation_type == "replace_action":
            target_value = finding.remediation.get("target_id")
            if target_value is None:
                raise ValueError("replace_action remediation requires target_id")
            target_id = str(target_value)
            replacement_actions.append(
                replace(
                    action,
                    semantic_type="property.work_order.update",
                    target={"kind": "work_order", "external_id": target_id},
                    declared_effects=({"type": "update", "resource_kind": "work_order"},),
                    reversibility="none_needed",
                )
            )
            changes.append(
                {
                    "action_id": action.action_id,
                    "before": action.semantic_type,
                    "after": "property.work_order.update",
                    "target": target_id,
                }
            )
        else:
            recipient_value = finding.remediation.get("recipient_id")
            if recipient_value is None:
                raise ValueError("replace_recipient remediation requires recipient_id")
            recipient_id = str(recipient_value)
            updated_input = dict(action.input)
            updated_input["recipient_id"] = recipient_id
            replacement_actions.append(replace(action, input=updated_input))
            changes.append(
                {
                    "action_id": action.action_id,
                    "before_recipient": action.input.get("recipient_id"),
                    "after_recipient": recipient_id,
                }
            )

    replacement = PlanRevision(
        transaction_id=plan.transaction_id,
        revision=plan.revision + 1,
        actions=tuple(replacement_actions),
        dependencies=tuple(
            dependency
            for dependency in plan.dependencies
            if dependency.action_id not in remove_ids
            and dependency.depends_on_action_id not in remove_ids
        ),
    )
    return replacement, tuple(changes)
