from __future__ import annotations

import pytest

from packages.persistence_postgres.residuals import is_residual_effect


@pytest.mark.parametrize(
    ("certainty", "reversibility", "compensation_state", "expected"),
    (
        ("unknown", "compensable", None, True),
        ("probable", "none_needed", None, True),
        ("confirmed", "irreversible", None, True),
        ("confirmed", "compensable", None, True),
        ("confirmed", "compensable", "MANUAL_REVIEW", True),
        ("confirmed", "compensable", "COMPENSATED", False),
        ("confirmed", "none_needed", None, False),
        ("absent", "irreversible", None, False),
    ),
)
def test_residual_effect_formula(
    certainty: str,
    reversibility: str,
    compensation_state: str | None,
    expected: bool,
) -> None:
    assert (
        is_residual_effect(
            certainty=certainty,
            reversibility=reversibility,
            compensation_state=compensation_state,
            transaction_state="MANUAL_REVIEW",
            residual_eligible_states={"MANUAL_REVIEW"},
        )
        is expected
    )


def test_caller_controls_which_transaction_states_are_residual_eligible() -> None:
    assert is_residual_effect(
        certainty="confirmed",
        reversibility="irreversible",
        compensation_state=None,
        transaction_state="VERIFICATION_FAILED",
        residual_eligible_states={"MANUAL_REVIEW", "VERIFICATION_FAILED"},
    )
    assert not is_residual_effect(
        certainty="confirmed",
        reversibility="irreversible",
        compensation_state=None,
        transaction_state="VERIFICATION_FAILED",
        residual_eligible_states={"MANUAL_REVIEW"},
    )
