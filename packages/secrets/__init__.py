"""Secret references and scoped callback authentication boundaries."""

from .base import EnvironmentSecretManager, SecretManager, SecretReference
from .callbacks import (
    CallbackAuthenticationError,
    CallbackSecretResolver,
    CallbackSecretScope,
    HmacCallbackAuthenticator,
    ScopedCallbackSecretResolver,
)

__all__ = [
    "CallbackAuthenticationError",
    "CallbackSecretResolver",
    "CallbackSecretScope",
    "EnvironmentSecretManager",
    "HmacCallbackAuthenticator",
    "ScopedCallbackSecretResolver",
    "SecretManager",
    "SecretReference",
]
