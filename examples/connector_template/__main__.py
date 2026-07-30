"""One small action plus verifier using only public connector contracts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from commitlayer.connectors import (
    ActionManifest,
    ConnectorManifest,
    ConnectorRegistry,
    ProviderEffect,
    ReconciliationResult,
    VerificationRequest,
    VerificationResult,
    VerifierManifest,
    assert_action_idempotency,
    assert_manifest_contract,
    assert_verifier,
)
from commitlayer.core import Action

_TICKETS: dict[str, dict[str, object]] = {}
_KEYS: dict[str, str] = {}

MANIFEST = ConnectorManifest(
    name="example_ticketing",
    version="0.1.0",
    actions=(
        ActionManifest(
            semantic_type="ticket.create",
            schema_version="1.0",
            access_mode="write",
            reversibility="compensable",
            effect_flags=("externally_visible",),
            idempotency_support="provider_enforced",
            input_schema={
                "type": "object",
                "additionalProperties": False,
                "required": ["title"],
                "properties": {"title": {"type": "string", "minLength": 1}},
            },
            required_evidence=("ticket_record",),
        ),
    ),
    verifiers=(
        VerifierManifest(
            name="ticket.exists",
            version="0.1.0",
            expectation_schema={
                "type": "object",
                "additionalProperties": False,
                "required": ["ticket_id"],
                "properties": {"ticket_id": {"type": "string"}},
            },
            evidence_fields=("source", "ticket"),
        ),
    ),
)
REGISTRY = ConnectorRegistry(MANIFEST)


@REGISTRY.action("ticket.create")
class TicketCreateHandler:
    def preconditions_hold(self, action: Action) -> bool:
        return bool(action.input.get("title"))

    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect:
        ticket_id = _KEYS.get(idempotency_key)
        if ticket_id is None:
            ticket_id = f"T-{len(_TICKETS) + 1}"
            _KEYS[idempotency_key] = ticket_id
            _TICKETS[ticket_id] = {"ticket_id": ticket_id, "title": action.input["title"]}
        return ProviderEffect(ticket_id, "ticket_created", "1", dict(_TICKETS[ticket_id]))

    def reconcile(self, action: Action, *, idempotency_key: str) -> ReconciliationResult:
        del action
        ticket_id = _KEYS.get(idempotency_key)
        if ticket_id is None:
            return ReconciliationResult("absent", effect_type="ticket_created")
        return ReconciliationResult(
            "confirmed",
            external_id=ticket_id,
            effect_type="ticket_created",
            observed_version="1",
            data=dict(_TICKETS[ticket_id]),
        )


class TicketExistsVerifier:
    def verify(self, request: VerificationRequest) -> VerificationResult:
        ticket_id = str(request.expectation["ticket_id"])
        ticket = _TICKETS.get(ticket_id)
        return VerificationResult(
            "passed" if ticket is not None else "failed",
            {"source": "ticket_store", "ticket": ticket},
            datetime.now(UTC),
        )


REGISTRY.register_verifier("ticket.exists", "0.1.0", TicketExistsVerifier())


def main() -> None:
    action = Action(
        action_id="create-ticket",
        schema_version="1.0",
        semantic_type="ticket.create",
        connector_name="example_ticketing",
        connector_version="0.1.0",
        actor_ref="trusted-agent-context",
        target={"kind": "queue", "external_id": "support"},
        input={"title": "Investigate leak"},
        declared_effects=({"type": "create", "resource_kind": "ticket"},),
        effect_flags=("externally_visible",),
        reversibility="compensable",
        idempotency={"scope": "workspace+title", "key": "ticket:leak"},
        required_evidence=("ticket_record",),
        expected_outcome={"verifier": "ticket.exists", "version": "0.1.0"},
    )
    assert_manifest_contract(REGISTRY)
    assert_action_idempotency(REGISTRY, action, idempotency_key="example:ticket:leak")
    ticket_id = _KEYS["example:ticket:leak"]
    assert_verifier(
        REGISTRY.outcome_verifier("ticket.exists", "0.1.0"),
        VerificationRequest(
            workspace_id="example",
            transaction_id="example-ticket",
            verifier_name="ticket.exists",
            verifier_version="0.1.0",
            expectation={"ticket_id": ticket_id},
            deadline_at=datetime.now(UTC) + timedelta(seconds=30),
            idempotency_key="verify:example-ticket",
            expected_version=1,
        ),
        expected_status="passed",
    )
    print(
        json.dumps(
            {
                "connector": MANIFEST.name,
                "manifest_digest": MANIFEST.canonical_digest,
                "registered_actions": sorted(REGISTRY.action_types),
                "ticket": _TICKETS[ticket_id],
                "verified": True,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
