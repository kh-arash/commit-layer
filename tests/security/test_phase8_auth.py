from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from apps.api import create_app
from packages.auth_oidc import AuthMode, OidcConfig, OidcValidationError, OidcValidator
from packages.persistence_postgres import DurableExecutionRepository

_ISSUER = "https://identity.example.test/"
_AUDIENCE = "commitlayer"


def _keys() -> tuple[Any, Any]:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


def _token(private_key: Any, **overrides: Any) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": _ISSUER,
        "aud": _AUDIENCE,
        "sub": "manager-14",
        "workspace_id": "workspace-from-token",
        "roles": ["viewer"],
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "phase8"})


def _validator(public_key: Any) -> OidcValidator:
    return OidcValidator(
        OidcConfig(_ISSUER, _AUDIENCE, "https://identity.example.test/jwks"),
        signing_key_resolver=lambda _token: public_key,
    )


def test_oidc_claims_replace_spoofed_identity_headers_and_drive_whoami() -> None:
    private, public = _keys()
    client = TestClient(create_app(auth_mode=AuthMode.OIDC, oidc_validator=_validator(public)))
    response = client.get(
        "/v1/whoami",
        headers={
            "Authorization": f"Bearer {_token(private)}",
            "X-Workspace-ID": "spoofed",
            "X-Actor-ID": "spoofed",
            "X-Actor-Role": "admin",
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "subject": "manager-14",
        "workspace_id": "workspace-from-token",
        "roles": ["viewer"],
        "issuer": _ISSUER,
    }


def test_oidc_rejects_wrong_issuer_audience_and_expiry() -> None:
    private, public = _keys()
    validator = _validator(public)
    now = datetime.now(UTC)
    invalid_tokens = (
        _token(private, iss="https://attacker.invalid/"),
        _token(private, aud="another-service"),
        _token(private, exp=now - timedelta(minutes=1)),
    )
    for token in invalid_tokens:
        try:
            validator.validate(token)
        except OidcValidationError:
            pass
        else:
            raise AssertionError("invalid OIDC token was accepted")


class _AuditRepository:
    def audit_export(self, workspace_id: str) -> dict[str, str]:
        return {"workspace_id": workspace_id}


def test_audit_export_uses_token_workspace_not_spoofed_header() -> None:
    private, public = _keys()
    repository = cast(DurableExecutionRepository, cast(Any, _AuditRepository()))
    client = TestClient(
        create_app(
            repository,
            auth_mode=AuthMode.OIDC,
            oidc_validator=_validator(public),
        )
    )
    response = client.get(
        "/v1/audit-export",
        headers={
            "Authorization": f"Bearer {_token(private, roles=['auditor'])}",
            "X-Workspace-ID": "spoofed-workspace",
        },
    )
    assert response.status_code == 200
    assert response.json() == {"workspace_id": "workspace-from-token"}


def test_request_size_limit_rejects_oversized_body() -> None:
    private, public = _keys()
    client = TestClient(create_app(auth_mode=AuthMode.OIDC, oidc_validator=_validator(public)))
    response = client.post(
        "/v1/transactions",
        headers={"Authorization": f"Bearer {_token(private, roles=['operator'])}"},
        content=b"x" * 1_048_577,
    )
    assert response.status_code == 413


def test_rbac_denies_audit_export_to_viewer_before_repository_access() -> None:
    private, public = _keys()
    client = TestClient(create_app(auth_mode=AuthMode.OIDC, oidc_validator=_validator(public)))
    response = client.get(
        "/v1/audit-export",
        headers={"Authorization": f"Bearer {_token(private)}"},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "auditor role is required"}
