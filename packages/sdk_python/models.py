"""Typed, immutable views returned by the CommitLayer REST client."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, cast


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


class CommitLayerApiError(RuntimeError):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"CommitLayer API {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class TransactionView:
    raw: Mapping[str, Any]

    def __post_init__(self) -> None:
        object.__setattr__(self, "raw", cast(Mapping[str, Any], _freeze(self.raw)))

    @property
    def transaction_id(self) -> str:
        return str(self.raw["transaction_id"])

    @property
    def workspace_id(self) -> str:
        return str(self.raw["workspace_id"])

    @property
    def state(self) -> str:
        return str(self.raw["state"])

    @property
    def version(self) -> int:
        return int(self.raw["version"])

    @property
    def plan_digest(self) -> str:
        return str(self.raw["plan_digest"])

    @property
    def change_set_digest(self) -> str:
        return str(self.raw["change_set_digest"])


__all__ = ["CommitLayerApiError", "TransactionView"]
