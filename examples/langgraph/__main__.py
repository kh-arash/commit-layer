"""Runnable LangGraph interrupt/resume example with exact CommitLayer digests."""

from __future__ import annotations

import asyncio
import json
from typing import Any, TypedDict, cast

import httpx
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from packages.adapter_langgraph import (
    LangGraphProtectedSubplan,
    ProtectedSubplanCheckpoint,
    ProtectedSubplanSpec,
    ResumeDecision,
)
from packages.sdk_python import CommitLayerClient


class GraphState(TypedDict, total=False):
    checkpoint: dict[str, object]
    decision: dict[str, object]
    result: dict[str, object]


async def run() -> dict[str, object]:
    server: dict[str, object] = {
        "transaction_id": "langgraph-example",
        "workspace_id": "example",
        "state": "AWAITING_APPROVAL",
        "version": 1,
        "plan_digest": "sha256:exact-plan",
        "change_set_digest": "sha256:exact-change-set",
    }
    calls = {"create": 0, "commit": 0}

    def api(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/transactions":
            calls["create"] += 1
            return httpx.Response(201, json=server)
        if request.method == "POST" and request.url.path.endswith("/commit"):
            calls["commit"] += 1
            server.update(state="EXECUTING", version=3)
            return httpx.Response(202, json=server)
        return httpx.Response(200, json=server)

    spec = ProtectedSubplanSpec(
        transaction_id="langgraph-example",
        client_request_id="langgraph-run-1",
        plan={"revision": 1, "actions": [{"action_id": "protected-action"}]},
        commit_idempotency_key="commit:langgraph-run-1",
    )
    async with CommitLayerClient(
        "http://commitlayer.example",
        workspace_id="example",
        actor_id="trusted-agent",
        transport=httpx.MockTransport(api),
    ) as client:
        adapter = LangGraphProtectedSubplan(client)

        async def submit_node(_state: GraphState) -> GraphState:
            checkpoint = await adapter.submit(spec)
            return {"checkpoint": checkpoint.to_state()}

        def approval_node(state: GraphState) -> GraphState:
            checkpoint = ProtectedSubplanCheckpoint.from_state(state["checkpoint"])
            decision = adapter.interrupt_for_approval(checkpoint)
            if decision is None:
                return {}
            return {
                "decision": {
                    "decision": decision.decision,
                    "plan_digest": decision.plan_digest,
                    "change_set_digest": decision.change_set_digest,
                }
            }

        async def commit_node(state: GraphState) -> GraphState:
            checkpoint = ProtectedSubplanCheckpoint.from_state(state["checkpoint"])
            decision = ResumeDecision.from_value(state.get("decision"))
            transaction = await adapter.resume_and_commit(spec, checkpoint, decision)
            return {
                "result": {
                    "transaction_id": transaction.view.transaction_id,
                    "state": transaction.view.state,
                    "plan_digest": transaction.view.plan_digest,
                }
            }

        builder = StateGraph(GraphState)
        builder.add_node("submit", cast(Any, submit_node))
        builder.add_node("approval", cast(Any, approval_node))
        builder.add_node("commit", cast(Any, commit_node))
        builder.add_edge(START, "submit")
        builder.add_edge("submit", "approval")
        builder.add_edge("approval", "commit")
        builder.add_edge("commit", END)
        graph = builder.compile(checkpointer=InMemorySaver())
        config: RunnableConfig = {"configurable": {"thread_id": "langgraph-example-thread"}}
        initial: GraphState = {}
        interrupted = cast(dict[str, Any], await graph.ainvoke(initial, config=config))
        interrupt_value = interrupted["__interrupt__"][0].value

        # In production an authenticated approver records this transition through
        # CommitLayer; the graph resume value is not itself authorization.
        server.update(state="READY", version=2)
        resume_command: Command[Any] = Command(
            resume={
                "decision": "approved",
                "plan_digest": interrupt_value["plan_digest"],
                "change_set_digest": interrupt_value["change_set_digest"],
            }
        )
        resumed = cast(dict[str, Any], await graph.ainvoke(resume_command, config=config))
        result = cast(dict[str, object], resumed["result"])
        return {**result, "provider_calls": calls}


def main() -> None:
    print(json.dumps(asyncio.run(run()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
