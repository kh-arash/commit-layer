from collections.abc import Mapping
from dataclasses import FrozenInstanceError

import pytest

from packages.application import create_intent


def proposal() -> dict[str, object]:
    return {
        "goal": "Resolve leak",
        "scope": {"property_id": "P-104", "unit_id": "4B"},
        "allowed_effects": ["create_or_update_one_work_order"],
        "constraints": {"max_cost": 350},
        "required_outcomes": ["exactly_one_active_work_order"],
    }


def test_actor_comes_only_from_trusted_context() -> None:
    intent = create_intent(proposal(), trusted_actor_id="trusted-manager")
    assert intent.actor_id == "trusted-manager"

    untrusted = proposal()
    untrusted["actor_id"] = "agent-invented"
    with pytest.raises(ValueError, match="trusted application context"):
        create_intent(untrusted, trusted_actor_id="trusted-manager")


def test_unknown_intent_fields_fail_closed() -> None:
    untrusted = proposal()
    untrusted["delegation_graph"] = {"invented": True}
    with pytest.raises(ValueError, match="unknown intent fields"):
        create_intent(untrusted, trusted_actor_id="trusted-manager")


def test_intent_is_immutable() -> None:
    intent = create_intent(proposal(), trusted_actor_id="trusted-manager")
    with pytest.raises(FrozenInstanceError):
        intent.goal = "mutated"  # type: ignore[misc]
    with pytest.raises(TypeError):
        intent.scope["unit_id"] = "other"  # type: ignore[index]


def test_intent_nested_json_is_immutable() -> None:
    nested = proposal()
    nested["scope"] = {"property": {"unit_ids": ["4B"]}}
    intent = create_intent(nested, trusted_actor_id="trusted-manager")

    property_scope = intent.scope["property"]
    assert isinstance(property_scope, Mapping)
    unit_ids = property_scope["unit_ids"]
    assert isinstance(unit_ids, tuple)
    with pytest.raises(TypeError):
        property_scope["unit_ids"] = ("5C",)  # type: ignore[index]
    with pytest.raises(TypeError):
        unit_ids[0] = "5C"  # type: ignore[index]
