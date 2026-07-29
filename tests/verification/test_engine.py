from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.application.verification import (
    VerificationRequest,
    VerificationResult,
    run_synchronous_verification,
)

NOW = datetime(2026, 7, 28, 12, 0, tzinfo=UTC)


class Store:
    def __init__(self) -> None:
        self.result: VerificationResult | None = None

    def record_verification(
        self,
        request: VerificationRequest,
        result: VerificationResult,
        *,
        now: datetime,
    ) -> str:
        del request, now
        self.result = result
        return result.status


class PassingVerifier:
    def verify(self, request: VerificationRequest) -> VerificationResult:
        del request
        return VerificationResult("passed", {"source": "source-of-record"}, NOW)


class BrokenVerifier:
    def verify(self, request: VerificationRequest) -> VerificationResult:
        del request
        raise RuntimeError("read failed")


def _request(deadline: datetime) -> VerificationRequest:
    return VerificationRequest(
        workspace_id="workspace",
        transaction_id="transaction",
        verifier_name="property.outcome",
        verifier_version="0.4.0",
        expectation={"outcome": "expected"},
        deadline_at=deadline,
        idempotency_key="verify-key",
        expected_version=1,
    )


def test_explicit_synchronous_pass_is_required() -> None:
    store = Store()
    result = run_synchronous_verification(
        store, PassingVerifier(), _request(NOW + timedelta(seconds=1)), now=NOW
    )
    assert result.status == "passed"
    assert store.result == result


def test_verifier_read_error_and_elapsed_deadline_fail_closed() -> None:
    read_error = run_synchronous_verification(
        Store(), BrokenVerifier(), _request(NOW + timedelta(seconds=1)), now=NOW
    )
    stale = run_synchronous_verification(
        Store(), PassingVerifier(), _request(NOW - timedelta(seconds=1)), now=NOW
    )
    assert read_error.status == "read_error"
    assert stale.status == "stale"
