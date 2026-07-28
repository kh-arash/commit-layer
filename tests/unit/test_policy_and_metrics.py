import json
from copy import deepcopy

from demo.property_operations.adapter import InMemoryPropertyAdapter
from demo.property_operations.domain.plans import build_faulty_plan_json, build_safe_plan_json
from demo.property_operations.domain.policy import (
    duplicate_work_order_findings,
    propose_safe_revision,
)
from demo.property_operations.scenario import safe_corpus_report
from demo.property_operations.scenario.walking_skeleton import resolve_policy_findings
from packages.application import create_intent, deserialize_plan, transition
from packages.core import PlanRevision, Transaction


def test_duplicate_create_is_detected_and_remediated_by_new_revision() -> None:
    plan = deserialize_plan(build_faulty_plan_json(), transaction_id="txn")
    findings = duplicate_work_order_findings(plan, InMemoryPropertyAdapter())
    replacement, change_set = propose_safe_revision(plan, findings)

    assert [finding.rule_id for finding in findings] == ["incident.one_active_work_order.v1"]
    assert replacement.revision == 2
    assert replacement.canonical_digest != plan.canonical_digest
    assert replacement.actions[0].semantic_type == "property.work_order.update"
    assert change_set.original_plan_digest == plan.canonical_digest
    assert change_set.replacement_plan_digest == replacement.canonical_digest


def test_safe_update_plan_passes_policy() -> None:
    plan = deserialize_plan(build_safe_plan_json(), transaction_id="safe")
    assert duplicate_work_order_findings(plan, InMemoryPropertyAdapter()) == ()


def test_safe_corpus_meets_95_percent_hypothesis() -> None:
    report = safe_corpus_report()
    assert report["total"] == 20
    assert report["pass_rate"] >= 0.95
    assert report["false_blocks"] == []
    assert report["warning_rate"] == 0
    assert report["unnecessary_approval_rate"] == 0


def test_empty_findings_proceed_to_ready_without_remediation() -> None:
    plan = deserialize_plan(build_safe_plan_json(), transaction_id="safe")
    transaction = transition(_transaction(plan), "PREFLIGHTING")

    result, executable_plan, change_set, timeline = resolve_policy_findings(transaction, (), ())

    assert result.state == "READY"
    assert executable_plan == plan
    assert change_set is None
    assert timeline[-1].event_type == "POLICY_ALLOWED"


def test_non_remediable_denial_blocks_and_audits_instead_of_crashing() -> None:
    raw = json.loads(build_faulty_plan_json())
    first_create = raw["actions"][0]
    first_create["input"]["incident_key"] = "leak:P-104:5C"
    first_create["target"]["external_id"] = "P-104/5C"
    second_create = deepcopy(first_create)
    second_create["action_id"] = "act_work_order_duplicate"
    raw["actions"] = [first_create, second_create]
    plan = deserialize_plan(json.dumps(raw), transaction_id="blocked")
    findings = duplicate_work_order_findings(plan, InMemoryPropertyAdapter())
    assert [finding.rule_id for finding in findings] == ["plan.no_duplicate_business_effect.v1"]
    transaction = transition(_transaction(plan), "PREFLIGHTING")

    result, executable_plan, change_set, timeline = resolve_policy_findings(
        transaction, (), findings
    )

    assert result.state == "BLOCKED"
    assert executable_plan == plan
    assert change_set is None
    assert timeline[-1].event_type == "POLICY_BLOCKED"
    assert timeline[-1].payload["rule_ids"] == ("plan.no_duplicate_business_effect.v1",)


def _transaction(plan: PlanRevision) -> Transaction:
    intent = create_intent(
        {
            "goal": "Resolve leak",
            "scope": {"property_id": "P-104"},
            "allowed_effects": ["create_or_update_one_work_order"],
            "constraints": {"max_cost": 350},
            "required_outcomes": ["exactly_one_active_work_order"],
        },
        trusted_actor_id="manager-14",
    )
    return Transaction(
        transaction_id=plan.transaction_id,
        intent=intent,
        current_plan=plan,
        state="DRAFT",
    )
