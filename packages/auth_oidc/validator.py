from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import jwt

from .models import AuthenticatedPrincipal, OidcConfig


class OidcValidationError(ValueError):
    """An OIDC bearer token failed closed."""


class OidcValidator:
    def __init__(
        self,
        config: OidcConfig,
        *,
        signing_key_resolver: Callable[[str], Any] | None = None,
    ) -> None:
        self.config = config
        self._client = jwt.PyJWKClient(config.jwks_url) if signing_key_resolver is None else None
        self._resolver = signing_key_resolver

    def validate(self, token: str) -> AuthenticatedPrincipal:
        if not token:
            raise OidcValidationError("bearer token is required")
        try:
            if self._resolver is not None:
                key = self._resolver(token)
            else:
                assert self._client is not None
                key = self._client.get_signing_key_from_jwt(token).key
            claims: Mapping[str, Any] = jwt.decode(
                token,
                key,
                algorithms=list(self.config.algorithms),
                audience=self.config.audience,
                issuer=self.config.issuer,
                leeway=self.config.clock_skew_seconds,
                options={
                    "require": ["exp", "iat", "iss", "aud", "sub"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except jwt.PyJWTError as error:
            raise OidcValidationError("OIDC token validation failed") from error
        workspace = claims.get(self.config.workspace_claim)
        roles_value = claims.get(self.config.roles_claim)
        roles = (
            frozenset(item for item in roles_value if isinstance(item, str) and item)
            if isinstance(roles_value, list)
            else frozenset()
        )
        subject = claims.get("sub")
        issuer = claims.get("iss")
        if not isinstance(subject, str) or not isinstance(issuer, str):
            raise OidcValidationError("OIDC subject or issuer is invalid")
        if not isinstance(workspace, str) or not workspace or not roles:
            raise OidcValidationError("OIDC workspace and roles claims are required")
        return AuthenticatedPrincipal(subject, workspace, roles, issuer)
