# CommitLayer Python quick start

## Install the public packages

CommitLayer is still pre-1.0. From this repository, validate an isolated installation with:

```powershell
uv run --isolated --with . python -c "from packages.sdk_python import CommitLayerClient; from packages.connector_sdk import ConnectorManifest; print('public packages import')"
```

Install the optional LangGraph integration with the `langgraph` extra.

## Submit and commit

```python
from packages.sdk_python import CommitLayerClient

async with CommitLayerClient(
    "http://127.0.0.1:8008",
    workspace_id="workspace-1",
    actor_id="trusted-agent-subject",
) as client:
    transaction = await client.transactions.create(
        transaction_id="txn-1",
        client_request_id="agent-run-1",
        plan=complete_action_graph,
    )
    change_set = await transaction.change_set()
    if transaction.view.state == "READY":
        transaction = await transaction.commit(idempotency_key="commit:agent-run-1")
```

Use a separately authenticated `CommitLayerClient` with an approver role to record approval. An agent or LangGraph resume payload cannot forge that artifact.

## LangGraph

Use separate graph nodes for submission, interrupt, and commit. This ensures the checkpoint contains `ProtectedSubplanCheckpoint` before the approval node pauses. Resume with the same thread ID and exact plan/change-set digests. The adapter re-reads CommitLayer state and requires the authenticated approval to already exist before committing.

```powershell
uv run --extra langgraph python -m examples.langgraph
```

The example uses an in-memory checkpointer only to remain self-contained. Production restart guarantees require a durable LangGraph checkpointer. CommitLayer—not LangGraph—owns protected provider execution, effect reconciliation, compensation, verification, and receipts.

## More examples

```powershell
uv run python -m examples.python_direct
uv run python -m examples.connector_template
```

See `docs/API_COMPATIBILITY.md` and `docs/CONNECTOR_GUIDE.md` before publishing a connector or depending on the pre-1.0 surface.