"""Request models shared by the generic control API routers."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CreateTransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: str = Field(min_length=1, max_length=128)
    client_request_id: str = Field(min_length=1, max_length=128)
    plan: dict[str, Any]


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nonce: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=1000)
    ttl_seconds: int = Field(default=600, ge=1, le=3600)


class CommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_plan_digest: str


class CompensationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=1000)


class VerificationTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str = Field(default="normal", pattern="^(normal|disagreement|stale|read_error)$")


__all__ = [
    "ApprovalRequest",
    "CommitRequest",
    "CompensationRequest",
    "CreateTransactionRequest",
    "VerificationTriggerRequest",
]
