"""Shared residual-effect classification for durable views and receipts."""

from __future__ import annotations

from collections.abc import Collection


def is_residual_effect(
    *,
    certainty: str,
    reversibility: str,
    compensation_state: str | None,
    transaction_state: str,
    residual_eligible_states: Collection[str],
) -> bool:
    """Classify an effect using the caller's deliberately bounded state set."""

    return certainty in {"probable", "unknown"} or (
        transaction_state in residual_eligible_states
        and certainty == "confirmed"
        and (
            reversibility in {"irreversible", "unknown"}
            or (reversibility == "compensable" and compensation_state != "COMPENSATED")
        )
    )


__all__ = ["is_residual_effect"]
