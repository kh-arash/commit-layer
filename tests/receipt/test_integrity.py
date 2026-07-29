from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from packages.application.receipt import (
    hash_event,
    receipt_digest,
    validate_hash_chain,
    validate_receipt,
)


def _events() -> list[dict[str, object]]:
    raw = [
        {
            "transaction_id": "tx-golden",
            "sequence": 1,
            "event_type": "PLAN_SUBMITTED",
            "payload": {"plan_digest": "sha256:plan"},
            "occurred_at": "2026-07-28T12:00:00+00:00",
            "actor_id": "manager-14",
        },
        {
            "transaction_id": "tx-golden",
            "sequence": 2,
            "event_type": "OUTCOME_VERIFIED",
            "payload": {"status": "passed"},
            "occurred_at": "2026-07-28T12:00:01+00:00",
            "actor_id": None,
        },
    ]
    previous: str | None = None
    events: list[dict[str, object]] = []
    for item in raw:
        event = {**item, "previous_hash": previous}
        event["event_hash"] = hash_event(previous, event)
        previous = str(event["event_hash"])
        events.append(event)
    return events


def test_receipt_digest_golden_and_chain_validation() -> None:
    events = _events()
    canonical = {
        "schema_version": "1.0",
        "transaction_id": "tx-golden",
        "root_event_hash": events[-1]["event_hash"],
        "covered_event_count": 2,
        "signature": None,
    }
    stored = receipt_digest(canonical)

    assert stored == "sha256:777ce3ed639b0f1527d30d2fd484425d2197b0fff5bf5a6d45c7939ba37207bb"
    assert validate_receipt(canonical, stored, events)
    mutated_receipt = {**canonical, "transaction_id": "tx-tampered"}
    assert not validate_receipt(mutated_receipt, stored, events)


def test_event_mutation_reorder_and_truncation_are_detected() -> None:
    events = _events()
    head = str(events[-1]["event_hash"])

    mutated = deepcopy(events)
    mutated[0]["payload"] = {"plan_digest": "sha256:tampered"}
    assert not validate_hash_chain(mutated, expected_head=head, expected_count=2)
    assert not validate_hash_chain(list(reversed(events)), expected_head=head, expected_count=2)
    assert not validate_hash_chain(events[:1], expected_head=head, expected_count=2)


def test_phase4_has_no_signing_dependency_or_offline_signature_claim() -> None:
    project = Path("pyproject.toml").read_text(encoding="utf-8").lower()
    models = Path("packages/persistence_postgres/models.py").read_text(encoding="utf-8")
    receipt_row = models.split("class ReceiptRow", 1)[1].split("class OutboxRow", 1)[0]

    assert "cryptography" not in project
    assert "ed25519" not in project
    assert "signature" not in receipt_row.lower()
