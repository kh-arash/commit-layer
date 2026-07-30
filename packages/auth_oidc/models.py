from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AuthMode(StrEnum):
    DEVELOPMENT_HEADERS = "development_headers"
    OIDC = "oidc"


@dataclass(frozen=True, slots=True)
class OidcConfig:
    issuer: str
    audience: str
    jwks_url: str
    algorithms: tuple[str, ...] = ("RS256",)
    workspace_claim: str = "workspace_id"
    roles_claim: str = "roles"
    clock_skew_seconds: int = 30

    def __post_init__(self) -> None:
        if not self.issuer or not self.audience or not self.jwks_url:
            raise ValueError("OIDC issuer, audience, and JWKS URL are required")
        if self.algorithms != ("RS256",):
            raise ValueError("the Phase 8 profile permits only RS256")


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    subject: str
    workspace_id: str
    roles: frozenset[str]
    issuer: str

    def __post_init__(self) -> None:
        if not self.subject or not self.workspace_id or not self.roles:
            raise ValueError("subject, workspace, and at least one role are required")
