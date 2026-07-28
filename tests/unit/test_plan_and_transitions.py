import json
from collections.abc import Mapping
from dataclasses import replace

import pytest

from demo.property_operations.domain.plans import build_faulty_plan_json
from packages.application import create_intent, deserialize_plan, transition, validate_plan
from packages.core import ActionDependency, PlanRevision, Transaction


def _transaction() -> Transaction:
    intent = create_intent(
        {
            "goal": "Resolve leak",
            "scope": {"unit_id": "4B"},
            "allowed_effects": ["create_or_update_one_work_order"],
            "constraints": {"max_cost": 350},
            "required_outcomes": ["exactly_one_active_work_order"],
        },
        trusted_actor_id="manager-14",
    )
    plan = deserialize_plan(build_faulty_plan_json(), transaction_id="txn")
    return Transaction("txn", intent, plan, "DRAFT")


def test_prohibited_transition_fails() -> None:
    with pytest.raises(ValueError, match="prohibited transition"):
        transition(_transaction(), "EXECUTING")


def test_dependency_cycle_fails() -> None:
    transaction = _transaction()
    cyclic = PlanRevision(
        transaction_id="txn",
        revision=1,
        actions=transaction.current_plan.actions,
        dependencies=(
            ActionDependency("act_work_order", "act_dispatch"),
            ActionDependency("act_dispatch", "act_work_order"),
        ),
    )
    with pytest.raises(ValueError, match="DAG"):
        validate_plan(cyclic)


def test_plan_digest_changes_with_revision_content() -> None:
    plan = _transaction().current_plan
    changed_action = replace(
        plan.actions[0], input={"incident_key": "other", "category": "plumbing"}
    )
    changed = replace(plan, revision=2, actions=(changed_action, *plan.actions[1:]))
    assert changed.canonical_digest != plan.canonical_digest


def test_action_envelope_rejects_unknown_fields() -> None:
    raw = json.loads(build_faulty_plan_json())
    raw["actions"][0]["agent_supplied_approval"] = True
    with pytest.raises(ValueError, match="unknown action fields"):
        deserialize_plan(json.dumps(raw), transaction_id="txn")


def test_action_nested_json_is_immutable() -> None:
    raw = json.loads(build_faulty_plan_json())
    raw["actions"][0]["input"]["metadata"] = {"tags": ["urgent"]}
    plan = deserialize_plan(json.dumps(raw), transaction_id="txn")
    metadata = plan.actions[0].input["metadata"]
    assert isinstance(metadata, Mapping)
    tags = metadata["tags"]
    assert isinstance(tags, tuple)
    with pytest.raises(TypeError):
        metadata["tags"] = ("routine",)  # type: ignore[index]
    with pytest.raises(TypeError):
        tags[0] = "routine"  # type: ignore[index]
