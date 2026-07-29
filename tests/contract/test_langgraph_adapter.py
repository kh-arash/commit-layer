from __future__ import annotations

import asyncio

import httpx
import pytest

from packages.adapter_langgraph import (
    LangGraphProtectedSubplan,
    ProtectedSubplanError,
    ProtectedSubplanSpec,
)
from packages.sdk_python import CommitLayerClient


def test_langgraph_restart_resume_is_digest_bound_and_commit_idempotent() -> None:
    server = {
        "transaction_id": "txn-graph",
        "workspace_id": "workspace-graph",
        "state": "AWAITING_APPROVAL",
        "version": 1,
        "plan_digest": "sha256:plan",
        "change_set_digest": "sha256:change",
    }
    calls = {"create": 0, "commit": 0}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/transactions":
            calls["create"] += 1
            return httpx.Response(201, json=server)
        if request.method == "POST" and request.url.path.endswith("/commit"):
            calls["commit"] += 1
            server.update(state="EXECUTING", version=3)
            return httpx.Response(202, json=server)
        return httpx.Response(200, json=server)

    async def exercise() -> None:
        async with CommitLayerClient(
            "http://commitlayer.test",
            workspace_id="workspace-graph",
            actor_id="manager-14",
            transport=httpx.MockTransport(respond),
        ) as client:
            adapter = LangGraphProtectedSubplan(client)
            spec = ProtectedSubplanSpec(
                transaction_id="txn-graph",
                client_request_id="request-graph",
                plan={"revision": 1, "actions": [{"action_id": "a"}]},
                commit_idempotency_key="commit-graph",
            )
            checkpoint = await adapter.submit(spec)
            replayed = await adapter.submit(spec, checkpoint=checkpoint)
            assert replayed.plan_digest == checkpoint.plan_digest
            decision = adapter.interrupt_for_approval(
                checkpoint,
                interrupt_fn=lambda payload: {
                    "decision": "approved",
                    "plan_digest": payload["plan_digest"],
                    "change_set_digest": payload["change_set_digest"],
                },
            )
            assert decision is not None
            with pytest.raises(ProtectedSubplanError, match="approval is not recorded"):
                await adapter.resume_and_commit(spec, checkpoint, decision)
            server.update(state="READY", version=2)
            first = await adapter.resume_and_commit(spec, checkpoint, decision)
            second = await adapter.resume_and_commit(spec, checkpoint, decision)
            assert first.view.state == "EXECUTING"
            assert second.view.state == "EXECUTING"
            assert calls == {"create": 1, "commit": 1}
            changed = ProtectedSubplanSpec(
                transaction_id=spec.transaction_id,
                client_request_id=spec.client_request_id,
                plan={"revision": 2, "actions": [{"action_id": "changed"}]},
                commit_idempotency_key=spec.commit_idempotency_key,
            )
            with pytest.raises(ProtectedSubplanError, match="changed after checkpoint"):
                await adapter.submit(changed, checkpoint=checkpoint)

    asyncio.run(exercise())


def test_langgraph_resume_rejects_digest_substitution() -> None:
    server = {
        "transaction_id": "txn-graph",
        "workspace_id": "workspace-graph",
        "state": "AWAITING_APPROVAL",
        "version": 1,
        "plan_digest": "sha256:plan",
        "change_set_digest": "sha256:change",
    }

    def respond(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json=server)

    async def exercise() -> None:
        async with CommitLayerClient(
            "http://commitlayer.test",
            workspace_id="workspace-graph",
            actor_id="manager-14",
            transport=httpx.MockTransport(respond),
        ) as client:
            adapter = LangGraphProtectedSubplan(client)
            spec = ProtectedSubplanSpec("txn-graph", "request-graph", {"revision": 1}, "commit")
            checkpoint = await adapter.submit(spec)
            with pytest.raises(ProtectedSubplanError, match="resume plan digest"):
                adapter.interrupt_for_approval(
                    checkpoint,
                    interrupt_fn=lambda _payload: {
                        "decision": "approved",
                        "plan_digest": "sha256:substituted",
                        "change_set_digest": checkpoint.change_set_digest,
                    },
                )

    asyncio.run(exercise())
