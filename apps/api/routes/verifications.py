from __future__ import annotations

from datetime import timedelta
from typing import Any, cast

from fastapi import APIRouter, HTTPException

from apps.api.dependencies import ApiDependencies
from apps.api.headers import (
    ActorHeader,
    IdempotencyHeader,
    IfMatchHeader,
    WorkspaceHeader,
    expected_version,
)
from apps.api.models import VerificationTriggerRequest
from packages.application.verification import (
    VerificationRequest,
    run_synchronous_verification,
)


def verification_router(dependencies: ApiDependencies) -> APIRouter:
    router = APIRouter()
    repository = dependencies.repository

    @router.post(
        "/v1/transactions/{transaction_id}/verifications",
        operation_id="verifyTransaction",
    )
    def verify_transaction(
        transaction_id: str,
        request: VerificationTriggerRequest,
        workspace_id: WorkspaceHeader,
        _actor_id: ActorHeader,
        idempotency_key: IdempotencyHeader,
        if_match: IfMatchHeader,
    ) -> dict[str, Any]:
        if dependencies.verifier_registry is None or dependencies.verification is None:
            raise HTTPException(status_code=503, detail="no verifier registry is configured")
        now = dependencies.clock()
        definition = dependencies.verification
        verification_request = VerificationRequest(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            verifier_name=definition.name,
            verifier_version=definition.version,
            expectation=dict(definition.expectation(request.mode)),
            deadline_at=now + timedelta(seconds=30),
            idempotency_key=idempotency_key,
            expected_version=expected_version(if_match),
        )
        result = run_synchronous_verification(
            repository,
            dependencies.verifier_registry.outcome_verifier(
                definition.name,
                definition.version,
            ),
            verification_request,
            now=now,
        )
        view = repository.transaction_view(workspace_id, transaction_id)
        if result.status == "passed":
            repository.issue_receipt(
                workspace_id=workspace_id,
                transaction_id=transaction_id,
                expected_version=int(view["version"]),
                now=dependencies.clock(),
            )
        return cast(dict[str, Any], repository.transaction_view(workspace_id, transaction_id))

    return router


__all__ = ["verification_router"]
