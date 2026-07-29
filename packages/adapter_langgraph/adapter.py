"""Digest-bound LangGraph submission and resume adapter."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from importlib import import_module
from typing import Any, Literal, cast

from packages.sdk_python import CommitLayerClient, TransactionHandle, TransactionView


class ProtectedSubplanError(RuntimeError):
    """Checkpoint, approval, or server state cannot safely be resumed."""


@dataclass(frozen=True, slots=True)
class ProtectedSubplanSpec:
    transaction_id: str
    client_request_id: str
    plan: Mapping[str, Any]
    commit_idempotency_key: str

    @property
    def digest(self) -> str:
        return _digest(
            {
                "transaction_id": self.transaction_id,
                "client_request_id": self.client_request_id,
                "plan": self.plan,
            }
        )


@dataclass(frozen=True, slots=True)
class ProtectedSubplanCheckpoint:
    transaction_id: str
    client_request_id: str
    submission_digest: str
    plan_digest: str
    change_set_digest: str
    version: int
    state: str

    def to_state(self) -> dict[str, object]:
        return {
            "transaction_id": self.transaction_id,
            "client_request_id": self.client_request_id,
            "submission_digest": self.submission_digest,
            "plan_digest": self.plan_digest,
            "change_set_digest": self.change_set_digest,
            "version": self.version,
            "state": self.state,
        }

    @classmethod
    def from_state(cls, raw: Mapping[str, object]) -> ProtectedSubplanCheckpoint:
        return cls(
            transaction_id=str(raw["transaction_id"]),
            client_request_id=str(raw["client_request_id"]),
            submission_digest=str(raw["submission_digest"]),
            plan_digest=str(raw["plan_digest"]),
            change_set_digest=str(raw["change_set_digest"]),
            version=int(cast(int, raw["version"])),
            state=str(raw["state"]),
        )


@dataclass(frozen=True, slots=True)
class ResumeDecision:
    decision: Literal["approved", "rejected"]
    plan_digest: str
    change_set_digest: str

    @classmethod
    def from_value(cls, raw: object) -> ResumeDecision:
        if not isinstance(raw, Mapping):
            raise ProtectedSubplanError("resume value must be an object")
        decision = raw.get("decision")
        if decision not in {"approved", "rejected"}:
            raise ProtectedSubplanError("resume decision must be approved or rejected")
        return cls(
            cast(Literal["approved", "rejected"], decision),
            str(raw.get("plan_digest", "")),
            str(raw.get("change_set_digest", "")),
        )


class LangGraphProtectedSubplan:
    """Split-node adapter so LangGraph checkpoints submission before interrupting."""

    def __init__(self, client: CommitLayerClient) -> None:
        self._client = client

    async def submit(
        self,
        spec: ProtectedSubplanSpec,
        *,
        checkpoint: ProtectedSubplanCheckpoint | None = None,
    ) -> ProtectedSubplanCheckpoint:
        if checkpoint is not None:
            self._validate_spec(spec, checkpoint)
            current = await self._client.transactions.get(spec.transaction_id)
            self._validate_remote(checkpoint, current.view)
            return _checkpoint(spec, current.view)
        created = await self._client.transactions.create(
            transaction_id=spec.transaction_id,
            client_request_id=spec.client_request_id,
            plan=spec.plan,
        )
        return _checkpoint(spec, created.view)

    def interrupt_for_approval(
        self,
        checkpoint: ProtectedSubplanCheckpoint,
        *,
        interrupt_fn: Callable[[dict[str, object]], object] | None = None,
    ) -> ResumeDecision | None:
        if checkpoint.state != "AWAITING_APPROVAL":
            return None
        payload: dict[str, object] = {
            "kind": "commitlayer.approval.v1",
            "transaction_id": checkpoint.transaction_id,
            "plan_digest": checkpoint.plan_digest,
            "change_set_digest": checkpoint.change_set_digest,
            "instruction": (
                "Record approval through an authenticated CommitLayer approver, then resume "
                "with these exact digests."
            ),
        }
        if interrupt_fn is None:
            interrupt = cast(
                Callable[[dict[str, object]], object],
                import_module("langgraph.types").interrupt,
            )
            raw = interrupt(payload)
        else:
            raw = interrupt_fn(payload)
        decision = ResumeDecision.from_value(raw)
        self._validate_decision(checkpoint, decision)
        return decision

    async def resume_and_commit(
        self,
        spec: ProtectedSubplanSpec,
        checkpoint: ProtectedSubplanCheckpoint,
        decision: ResumeDecision | None,
    ) -> TransactionHandle:
        self._validate_spec(spec, checkpoint)
        current = await self._client.transactions.get(checkpoint.transaction_id)
        self._validate_remote(checkpoint, current.view)
        if decision is not None:
            self._validate_decision(checkpoint, decision)
            if decision.decision == "rejected":
                return current
        if current.view.state == "AWAITING_APPROVAL":
            raise ProtectedSubplanError(
                "authenticated CommitLayer approval is not recorded; graph resume is not authority"
            )
        if current.view.state == "READY":
            return await current.commit(idempotency_key=spec.commit_idempotency_key)
        if current.view.state in {
            "EXECUTING",
            "VERIFYING",
            "VERIFIED",
            "COMPENSATING",
            "COMPENSATED",
            "MANUAL_REVIEW",
            "BLOCKED",
        }:
            return current
        raise ProtectedSubplanError(f"transaction cannot be resumed from {current.view.state}")

    @staticmethod
    def _validate_spec(
        spec: ProtectedSubplanSpec,
        checkpoint: ProtectedSubplanCheckpoint,
    ) -> None:
        if spec.transaction_id != checkpoint.transaction_id:
            raise ProtectedSubplanError("checkpoint transaction does not match subplan")
        if spec.client_request_id != checkpoint.client_request_id:
            raise ProtectedSubplanError("checkpoint request identity does not match subplan")
        if spec.digest != checkpoint.submission_digest:
            raise ProtectedSubplanError("protected subplan changed after checkpoint")

    @staticmethod
    def _validate_remote(
        checkpoint: ProtectedSubplanCheckpoint,
        current: TransactionView,
    ) -> None:
        if current.plan_digest != checkpoint.plan_digest:
            raise ProtectedSubplanError("server plan digest changed after interrupt")
        if current.change_set_digest != checkpoint.change_set_digest:
            raise ProtectedSubplanError("server change-set digest changed after interrupt")

    @staticmethod
    def _validate_decision(
        checkpoint: ProtectedSubplanCheckpoint,
        decision: ResumeDecision,
    ) -> None:
        if decision.plan_digest != checkpoint.plan_digest:
            raise ProtectedSubplanError("resume plan digest does not match checkpoint")
        if decision.change_set_digest != checkpoint.change_set_digest:
            raise ProtectedSubplanError("resume change-set digest does not match checkpoint")


def _checkpoint(
    spec: ProtectedSubplanSpec,
    view: TransactionView,
) -> ProtectedSubplanCheckpoint:
    return ProtectedSubplanCheckpoint(
        transaction_id=view.transaction_id,
        client_request_id=spec.client_request_id,
        submission_digest=spec.digest,
        plan_digest=view.plan_digest,
        change_set_digest=view.change_set_digest,
        version=view.version,
        state=view.state,
    )


def _digest(value: Mapping[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(raw.encode()).hexdigest()


__all__ = [
    "LangGraphProtectedSubplan",
    "ProtectedSubplanCheckpoint",
    "ProtectedSubplanError",
    "ProtectedSubplanSpec",
    "ResumeDecision",
]
