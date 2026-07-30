"""Stable HTTP header bindings and optimistic-version parsing."""

from __future__ import annotations

from typing import Annotated

from fastapi import Header, HTTPException

WorkspaceHeader = Annotated[str, Header(alias="X-Workspace-ID")]
ActorHeader = Annotated[str, Header(alias="X-Actor-ID")]
ActorRoleHeader = Annotated[str, Header(alias="X-Actor-Role")]
IdempotencyHeader = Annotated[str, Header(alias="Idempotency-Key")]
IfMatchHeader = Annotated[str, Header(alias="If-Match")]


def expected_version(if_match: str) -> int:
    try:
        return int(if_match.strip('"'))
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="If-Match must be an integer version",
        ) from error


__all__ = [
    "ActorHeader",
    "ActorRoleHeader",
    "IdempotencyHeader",
    "IfMatchHeader",
    "WorkspaceHeader",
    "expected_version",
]
