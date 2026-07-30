"""Strict OIDC authentication and small route-level RBAC for the self-hosted API."""

from .configuration import (
    AuthConfiguration,
    RuntimeEnvironment,
    auth_configuration_from_environment,
)
from .middleware import IdentityMiddleware
from .models import AuthenticatedPrincipal, AuthMode, OidcConfig
from .validator import OidcValidationError, OidcValidator

__all__ = [
    "AuthConfiguration",
    "AuthMode",
    "AuthenticatedPrincipal",
    "IdentityMiddleware",
    "OidcConfig",
    "OidcValidationError",
    "OidcValidator",
    "RuntimeEnvironment",
    "auth_configuration_from_environment",
]
