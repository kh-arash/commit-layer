"""Canonical hash-chain and unsigned receipt integrity primitives for Phase 4."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from typing import Any

from packages.core.canonical import canonical_json, digest


def event_material(event: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "transaction_id": event["transaction_id"],
        "sequence": event["sequence"],
        "event_type": event["event_type"],
        "payload": event["payload"],
        "occurred_at": event["occurred_at"],
        "actor_id": event.get("actor_id"),
    }


def hash_event(previous_hash: str | None, event: Mapping[str, Any]) -> str:
    encoded = (previous_hash or "").encode("ascii") + canonical_json(event_material(event)).encode(
        "utf-8"
    )
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def validate_hash_chain(
    events: Sequence[Mapping[str, Any]],
    *,
    expected_head: str | None = None,
    expected_count: int | None = None,
) -> bool:
    if expected_count is not None and len(events) != expected_count:
        return False
    previous: str | None = None
    for expected_sequence, event in enumerate(events, start=1):
        if event.get("sequence") != expected_sequence:
            return False
        if event.get("previous_hash") != previous:
            return False
        computed = hash_event(previous, event)
        if event.get("event_hash") != computed:
            return False
        previous = computed
    return expected_head is None or previous == expected_head


def receipt_digest(canonical: Mapping[str, Any]) -> str:
    return digest(canonical)


def validate_receipt(
    canonical: Mapping[str, Any],
    stored_digest: str,
    events: Sequence[Mapping[str, Any]],
) -> bool:
    count = canonical.get("covered_event_count")
    head = canonical.get("root_event_hash")
    if not isinstance(count, int) or not isinstance(head, str):
        return False
    return receipt_digest(canonical) == stored_digest and validate_hash_chain(
        events,
        expected_head=head,
        expected_count=count,
    )


__all__ = [
    "event_material",
    "hash_event",
    "receipt_digest",
    "validate_hash_chain",
    "validate_receipt",
]
