from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from packages.application.identity_context import trusted_workspace

from .models import AuthenticatedPrincipal, AuthMode
from .validator import OidcValidationError, OidcValidator

_ROLE_IMPLICATIONS = {
    "admin": frozenset({"viewer", "operator", "approver", "auditor"}),
    "operator": frozenset({"viewer"}),
    "approver": frozenset({"viewer"}),
    "auditor": frozenset({"viewer"}),
    "property_manager": frozenset({"viewer", "approver"}),
}


class IdentityMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: object,
        *,
        mode: AuthMode,
        validator: OidcValidator | None = None,
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self.mode = mode
        self.validator = validator
        if mode is AuthMode.OIDC and validator is None:
            raise ValueError("OIDC mode requires a validator")

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        content_length = request.headers.get("Content-Length")
        if content_length is not None:
            try:
                if int(content_length) > 1_048_576:
                    return JSONResponse({"detail": "request body is too large"}, status_code=413)
            except ValueError:
                return JSONResponse({"detail": "invalid Content-Length"}, status_code=400)
        if request.url.path == "/health":
            return await call_next(request)
        if request.url.path.startswith("/v1/connectors/"):
            return await call_next(request)
        try:
            principal = self._principal(request)
            required = _required_role(request.method, request.url.path)
            if required is not None and required not in _expanded_roles(principal.roles):
                return JSONResponse({"detail": f"{required} role is required"}, status_code=403)
            request.state.principal = principal
            _replace_identity_headers(request, principal)
            with trusted_workspace(principal.workspace_id):
                return await call_next(request)
        except OidcValidationError as error:
            return JSONResponse({"detail": str(error)}, status_code=401)

    def _principal(self, request: Request) -> AuthenticatedPrincipal:
        if self.mode is AuthMode.OIDC:
            authorization = request.headers.get("Authorization", "")
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise OidcValidationError("a bearer token is required")
            assert self.validator is not None
            return self.validator.validate(token)
        workspace = request.headers.get("X-Workspace-ID", "")
        actor = request.headers.get("X-Actor-ID", "")
        if not workspace or not actor:
            raise OidcValidationError("development workspace and actor headers are required")
        role = request.headers.get("X-Actor-Role")
        roles = frozenset({role}) if role else frozenset({"operator"})
        return AuthenticatedPrincipal(actor, workspace, roles, "trusted-development-header")


def _expanded_roles(roles: frozenset[str]) -> frozenset[str]:
    expanded = set(roles)
    for role in roles:
        expanded.update(_ROLE_IMPLICATIONS.get(role, ()))
    return frozenset(expanded)


def _required_role(method: str, path: str) -> str | None:
    if path == "/v1/whoami":
        return "viewer"
    if path == "/v1/audit-export":
        return "auditor"
    if method == "GET":
        return "viewer"
    if path.endswith("/approvals"):
        return "approver"
    return "operator"


def _replace_identity_headers(
    request: Request,
    principal: AuthenticatedPrincipal,
) -> None:
    blocked = {b"x-workspace-id", b"x-actor-id", b"x-actor-role"}
    headers = [(key, value) for key, value in request.scope["headers"] if key not in blocked]
    primary_role = sorted(principal.roles)[0]
    headers.extend(
        [
            (b"x-workspace-id", principal.workspace_id.encode()),
            (b"x-actor-id", principal.subject.encode()),
            (b"x-actor-role", primary_role.encode()),
        ]
    )
    request.scope["headers"] = headers
