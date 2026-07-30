"""Secret references are resolved at the infrastructure boundary and never serialized."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SecretReference:
    name: str

    def __post_init__(self) -> None:
        if not self.name or not self.name.replace("_", "").isalnum():
            raise ValueError("secret reference must be an environment-style identifier")

    def __repr__(self) -> str:
        return f"SecretReference(name={self.name!r})"


class SecretManager(Protocol):
    def resolve(self, reference: SecretReference) -> str: ...


class EnvironmentSecretManager:
    def __init__(self, allowed_names: frozenset[str]) -> None:
        self._allowed_names = allowed_names

    def resolve(self, reference: SecretReference) -> str:
        if reference.name not in self._allowed_names:
            raise PermissionError("secret reference is not allowlisted")
        value = os.environ.get(reference.name)
        if not value:
            raise RuntimeError(f"required secret is unavailable: {reference.name}")
        return value


__all__ = ["EnvironmentSecretManager", "SecretManager", "SecretReference"]
