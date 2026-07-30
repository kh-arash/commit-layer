from __future__ import annotations

import asyncio
import json

import httpx

from apps.property_operations_api import create_property_operations_app
from commitlayer import CommitLayerClient
from demo.property_operations.domain.plans import build_phase2_safe_plan_json
from demo.property_operations.seed import reset_provider
from packages.persistence_postgres import DurableExecutionRepository


def test_python_sdk_drives_exact_digest_approval_and_commit(
    phase3_repository: DurableExecutionRepository,
    property_provider_url: str,
) -> None:
    reset_provider(property_provider_url)
    app = create_property_operations_app(phase3_repository, provider_url=property_provider_url)

    async def exercise() -> None:
        async with (
            CommitLayerClient(
                "http://commitlayer.test",
                workspace_id="sdk-integration",
                actor_id="manager-14",
                transport=httpx.ASGITransport(app=app),
            ) as proposer,
            CommitLayerClient(
                "http://commitlayer.test",
                workspace_id="sdk-integration",
                actor_id="manager-22",
                actor_role="property_manager",
                transport=httpx.ASGITransport(app=app),
            ) as approver,
        ):
            created = await proposer.transactions.create(
                transaction_id="sdk-integration-transaction",
                client_request_id="sdk-integration-request",
                plan=json.loads(build_phase2_safe_plan_json(estimated_cost=525)),
            )
            assert created.view.state == "AWAITING_APPROVAL"
            change_set = await created.change_set()
            assert change_set["replacement_plan_digest"] == created.view.plan_digest

            approval_handle = await approver.transactions.get(created.view.transaction_id)
            approved = await approval_handle.approve(
                nonce="sdk-integration-approval",
                reason="approve exact SDK test plan",
            )
            assert approved.view.state == "READY"

            ready = await proposer.transactions.get(created.view.transaction_id)
            committed = await ready.commit(idempotency_key="sdk-integration-commit")
            assert committed.view.state == "EXECUTING"
            assert committed.view.plan_digest == created.view.plan_digest

    asyncio.run(exercise())
