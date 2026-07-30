"""Trusted identity context shared by authentication and infrastructure adapters."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_workspace_context: ContextVar[str | None] = ContextVar(
    "commitlayer_workspace_id",
    default=None,
)


def current_workspace() -> str | None:
    return _workspace_context.get()


@contextmanager
def trusted_workspace(workspace_id: str) -> Iterator[None]:
    if not workspace_id:
        raise ValueError("trusted workspace context is required")
    token = _workspace_context.set(workspace_id)
    try:
        yield
    finally:
        _workspace_context.reset(token)


__all__ = ["current_workspace", "trusted_workspace"]
