"""Deterministic Phase 7 IT Operations plan fixtures."""

from __future__ import annotations

import json
from typing import Any

from .connector import CONNECTOR_NAME, CONNECTOR_VERSION


def _action(
    action_id: str,
    semantic_type: str,
    input_data: dict[str, object],
    *,
    depends_on: list[str],
    reversibility: str,
    effect_flags: list[str],
    evidence: list[str],
    risk: str = "medium",
    logical_key: str,
) -> dict[str, Any]:
    return {
        "action_id": action_id,
        "schema_version": "1.0",
        "semantic_type": semantic_type,
        "connector": {"name": CONNECTOR_NAME, "version": CONNECTOR_VERSION},
        "actor_ref": "trusted:it-operator-7",
        "target": {"service_id": "payments-api"},
        "input": input_data,
        "depends_on": depends_on,
        "preconditions": [],
        "declared_effects": [{"type": semantic_type}],
        "risk": risk,
        "effect_flags": effect_flags,
        "reversibility": reversibility,
        "idempotency": {"scope": "workspace+service", "key": logical_key},
        "required_evidence": evidence,
        "expected_outcome": {"name": semantic_type},
    }


def build_rotation_plan_json(
    *,
    duplicate_restart: bool = False,
    wrong_ordering: bool = False,
    config_fault: str | None = None,
) -> str:
    create = _action(
        "it_create",
        "it.secret.create_version",
        {"secret_id": "payments-api-credential", "new_version": "secret-v2"},
        depends_on=[],
        reversibility="compensable",
        effect_flags=["security_sensitive"],
        evidence=["secret_version_metadata"],
        logical_key="create:payments-api-credential:secret-v2",
    )
    config = _action(
        "it_configure",
        "it.config.update",
        {"service_id": "payments-api", "secret_version": "secret-v2", "fault": config_fault},
        depends_on=[] if wrong_ordering else ["it_create"],
        reversibility="compensable",
        effect_flags=["service_affecting"],
        evidence=["deployment_record"],
        logical_key="configure:payments-api:secret-v2",
    )
    restart = _action(
        "it_restart",
        "it.service.restart",
        {"service_id": "payments-api"},
        depends_on=[] if wrong_ordering else ["it_configure"],
        reversibility="none_needed",
        effect_flags=["service_affecting"],
        evidence=["restart_record"],
        logical_key="restart:payments-api:secret-v2",
    )
    actions = [create, config, restart]
    if duplicate_restart:
        duplicate = dict(restart)
        duplicate["action_id"] = "it_restart_duplicate"
        duplicate["depends_on"] = ["it_configure"]
        actions.append(duplicate)
    return json.dumps({"revision": 1, "actions": actions}, sort_keys=True, separators=(",", ":"))


def build_revoke_plan_json(*, early: bool = False) -> str:
    revoke = _action(
        "it_revoke_old",
        "it.secret.revoke",
        {
            "secret_id": "payments-api-credential",
            "old_version": "secret-v1",
            "replacement_version": "secret-v2",
        },
        depends_on=[],
        reversibility="irreversible",
        effect_flags=["security_sensitive", "irreversible"],
        evidence=["revocation_record"],
        risk="high",
        logical_key=(
            "revoke:early:secret-v1" if early else "revoke:payments-api-credential:secret-v1"
        ),
    )
    return json.dumps({"revision": 1, "actions": [revoke]}, sort_keys=True, separators=(",", ":"))


__all__ = ["build_revoke_plan_json", "build_rotation_plan_json"]
