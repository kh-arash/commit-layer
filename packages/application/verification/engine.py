"""Synchronous independent outcome verification for Phase 4."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from packages.core.canonical import digest

VerificationStatus = Literal["passed", "failed", "disagreement", "stale", "read_error"]


@dataclass(frozen=True, slots=True)
class VerificationRequest:
    workspace_id: str
    transaction_id: str
    verifier_name: str
    verifier_version: str
    expectation: dict[str, object]
    deadline_at: datetime
    idempotency_key: str
    expected_version: int

    @property
    def expectation_digest(self) -> str:
        return digest(self.expectation)


@dataclass(frozen=True, slots=True)
class VerificationResult:
    status: VerificationStatus
    evidence: dict[str, object]
    checked_at: datetime


class OutcomeVerifier(Protocol):
    def verify(self, request: VerificationRequest) -> VerificationResult: ...


class VerificationStore(Protocol):
    def record_verification(
        self,
        request: VerificationRequest,
        result: VerificationResult,
        *,
        now: datetime,
    ) -> str: ...


def run_synchronous_verification(
    store: VerificationStore,
    verifier: OutcomeVerifier,
    request: VerificationRequest,
    *,
    now: datetime,
) -> VerificationResult:
    if now.tzinfo is None or request.deadline_at.tzinfo is None:
        raise ValueError("verification timestamps must be timezone-aware")
    if now > request.deadline_at:
        result = VerificationResult(
            status="stale",
            evidence={"reason": "verification deadline elapsed"},
            checked_at=now,
        )
    else:
        try:
            result = verifier.verify(request)
        except Exception as error:
            result = VerificationResult(
                status="read_error",
                evidence={"error_type": type(error).__name__},
                checked_at=now,
            )
    if result.checked_at.tzinfo is None:
        raise ValueError("verifier check time must be timezone-aware")
    store.record_verification(request, result, now=now)
    return result


__all__ = [
    "OutcomeVerifier",
    "VerificationRequest",
    "VerificationResult",
    "VerificationStatus",
    "VerificationStore",
    "run_synchronous_verification",
]
