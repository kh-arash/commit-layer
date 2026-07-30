"""Generic CommitLayer control API factory with injected infrastructure boundaries."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from apps.api.dependencies import ApiDependencies
from apps.api.routes import (
    approval_router,
    compensation_router,
    receipt_router,
    system_router,
    transaction_router,
    verification_router,
)
from packages.auth_oidc import AuthConfiguration, IdentityMiddleware


def create_app(
    dependencies: ApiDependencies,
    *,
    auth: AuthConfiguration | None = None,
) -> FastAPI:
    configuration = auth or AuthConfiguration.development()
    application = FastAPI(title="CommitLayer API", version="0.9.0")
    application.add_middleware(
        IdentityMiddleware,
        mode=configuration.mode,
        validator=configuration.validator,
    )

    @application.exception_handler(dependencies.conflict_exception)
    async def persistence_conflict(
        _request: Request,
        error: Exception,
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    application.include_router(system_router(dependencies))
    application.include_router(receipt_router(dependencies))
    application.include_router(transaction_router(dependencies))
    application.include_router(approval_router(dependencies))
    application.include_router(compensation_router(dependencies))
    application.include_router(verification_router(dependencies))
    return application


__all__ = ["create_app"]
