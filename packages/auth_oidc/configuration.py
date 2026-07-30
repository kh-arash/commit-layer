"""Fail-closed runtime authentication configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum

from .models import AuthMode, OidcConfig
from .validator import OidcValidator


class RuntimeEnvironment(StrEnum):
    DEVELOPMENT = "development"
    PRODUCTION = "production"


@dataclass(frozen=True, slots=True)
class AuthConfiguration:
    environment: RuntimeEnvironment
    mode: AuthMode
    validator: OidcValidator | None = None

    def __post_init__(self) -> None:
        if (
            self.mode is AuthMode.DEVELOPMENT_HEADERS
            and self.environment is not RuntimeEnvironment.DEVELOPMENT
        ):
            raise ValueError("development header authentication is allowed only in development")
        if self.mode is AuthMode.OIDC and self.validator is None:
            raise ValueError("OIDC mode requires complete issuer, audience, and JWKS configuration")
        if self.mode is AuthMode.DEVELOPMENT_HEADERS and self.validator is not None:
            raise ValueError(
                "development header authentication must not configure an OIDC validator"
            )

    @classmethod
    def development(cls) -> AuthConfiguration:
        return cls(RuntimeEnvironment.DEVELOPMENT, AuthMode.DEVELOPMENT_HEADERS)


def auth_configuration_from_environment() -> AuthConfiguration:
    try:
        environment = RuntimeEnvironment(
            os.environ.get("COMMITLAYER_ENVIRONMENT", RuntimeEnvironment.DEVELOPMENT)
        )
    except ValueError as error:
        raise ValueError("COMMITLAYER_ENVIRONMENT must be development or production") from error
    try:
        mode = AuthMode(os.environ.get("COMMITLAYER_AUTH_MODE", AuthMode.DEVELOPMENT_HEADERS))
    except ValueError as error:
        raise ValueError("COMMITLAYER_AUTH_MODE must be development_headers or oidc") from error
    validator = None
    if mode is AuthMode.OIDC:
        try:
            config = OidcConfig(
                issuer=os.environ["COMMITLAYER_OIDC_ISSUER"],
                audience=os.environ["COMMITLAYER_OIDC_AUDIENCE"],
                jwks_url=os.environ["COMMITLAYER_OIDC_JWKS_URL"],
            )
        except KeyError as error:
            raise ValueError(f"missing OIDC configuration: {error.args[0]}") from error
        validator = OidcValidator(config)
    return AuthConfiguration(environment, mode, validator)


__all__ = [
    "AuthConfiguration",
    "RuntimeEnvironment",
    "auth_configuration_from_environment",
]
