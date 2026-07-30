"""Strict OIDC authentication and small route-level RBAC for the self-hosted API."""

from .middleware import IdentityMiddleware
from .models import AuthenticatedPrincipal, AuthMode, OidcConfig
from .validator import OidcValidationError, OidcValidator

__all__ = [
    "AuthMode",
    "AuthenticatedPrincipal",
    "IdentityMiddleware",
    "OidcConfig",
    "OidcValidationError",
    "OidcValidator",
]
