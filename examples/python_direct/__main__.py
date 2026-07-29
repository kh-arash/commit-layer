"""Self-contained asynchronous Python SDK lifecycle example."""

from __future__ import annotations

import asyncio
import json

import httpx

from packages.sdk_python import CommitLayerClient


async def run() -> dict[str, object]:
    view: dict[str, object] = {
        "transaction_id": "sdk-example",
        "workspace_id": "example",
        "state": "READY",
        "version": 1,
        "plan_digest": "sha256:example-plan",
        "change_set_digest": "sha256:example-change-set",
    }

    def api(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/commit"):
            view.update(state="EXECUTING", version=2)
            return httpx.Response(202, json=view)
        return httpx.Response(201, json=view)

    async with CommitLayerClient(
        "http://commitlayer.example",
        workspace_id="example",
        actor_id="trusted-agent",
        transport=httpx.MockTransport(api),
    ) as client:
        transaction = await client.transactions.create(
            transaction_id="sdk-example",
            client_request_id="agent-run-1",
            plan={"revision": 1, "actions": []},
        )
        committed = await transaction.commit(idempotency_key="commit:agent-run-1")
        return {
            "transaction_id": committed.view.transaction_id,
            "state": committed.view.state,
            "plan_digest": committed.view.plan_digest,
        }


def main() -> None:
    print(json.dumps(asyncio.run(run()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
