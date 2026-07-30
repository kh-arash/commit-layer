# CommitLayer

> Transaction safety for AI agents that modify real systems.

[![CI](https://github.com/kh-arash/commit-layer/actions/workflows/ci.yml/badge.svg)](https://github.com/kh-arash/commit-layer/actions/workflows/ci.yml)
[![CodeQL](https://github.com/kh-arash/commit-layer/actions/workflows/codeql.yml/badge.svg)](https://github.com/kh-arash/commit-layer/actions/workflows/codeql.yml)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)
![Status](https://img.shields.io/badge/version-0.9.0%20pre--1.0-orange)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

CommitLayer prevents AI agents from turning individually valid tool calls into an invalid
business outcome.

It reviews a multi-action plan before execution, evaluates deterministic business invariants,
shows a semantic change set, binds approvals to the exact immutable plan, executes external
effects idempotently, contains partial failures, verifies final state against the source of
record, and produces a tamper-evident receipt.

## Why CommitLayer?

An agent receives:

> “Resolve the leak at Unit 4B, dispatch a qualified plumber, and notify the tenant.”

Every API call may be authorized and technically successful while the complete run still:

- creates a second active work order for the same incident;
- dispatches the same vendor twice after a timeout and retry;
- sends private appointment details to a former tenant;
- exceeds the agent's delegated spending authority;
- reports success while the intended business outcome is missing.

CommitLayer evaluates the action sequence as one business transaction instead of treating each
tool call independently. A CommitLayer transaction is an application-level unit of work across
external systems, not a distributed ACID transaction.

## Without and with CommitLayer

| Without CommitLayer | With CommitLayer |
|---|---|
| Individual calls appear successful or are retried after a timeout. | The complete action graph is checked before protected writes begin. |
| Duplicate work orders and dispatches remain possible. | Cross-action policy detects duplicates, and reconciliation prevents a blind retry. |
| A stale recipient can receive a validly formed notification. | Current source-of-record state produces a visible plan revision. |
| The agent can exceed its delegated limit. | Higher spend requires a separate approval bound to the exact plan and change-set digests. |
| Partial failure can leave reservations and communications behind. | Supported effects are compensated and verified; irreversible or unknown effects remain explicit. |
| HTTP success is treated as completion. | A registered verifier must confirm the intended business outcome before `VERIFIED`. |

The repository's Property Operations benchmark runs the same three faulty plans directly and
through CommitLayer. The protected runs finish as two `VERIFIED` transactions and one
`COMPENSATED` transaction.

## What CommitLayer does

- accepts an intent and a complete, immutable multi-action plan;
- observes current external state and applies trusted deterministic policies;
- reports cross-action findings and a semantic change set;
- creates a new `PlanRevision` for remediation instead of silently editing a submitted plan;
- binds approval to exact intent, plan, change-set, policy, and state-snapshot digests;
- durably executes registered connector actions through PostgreSQL-backed state and a worker;
- uses stable idempotency identities and reconciliation after ambiguous provider responses;
- contains partial failures and invokes explicit connector-specific compensation where safe;
- verifies outcomes through connector-authored source-of-record reads;
- records an append-only, hash-linked audit timeline and an unsigned receipt digest.

Actor identity comes from trusted application context, never from the agent's proposed plan.
Models may help draft or explain a plan, but they cannot authorize, approve, compensate, verify,
or sign a transaction.

## Architecture

```mermaid
flowchart LR
    A[Agent application] --> B[Python SDK or REST API]
    B --> C[Intent + multi-action plan]
    C --> D[State observation + deterministic policy]
    D --> E[Semantic change set]
    E --> F{Allowed or approved?}
    F -->|No| G[Block or create visible revision]
    F -->|Yes| H[PostgreSQL-backed idempotent execution]
    H --> I[Registered connector]
    I <--> J[External system]
    J --> K[Connector-authored verification]
    K --> L[Audit timeline + unsigned receipt]
```

CommitLayer is a modular monolith with separate API and worker process roles. The generic API
factory is `apps.api.create_app`; the runnable reference service is assembled by the Property
Operations composition root at `apps.property_operations_api.bootstrap:app`. Generic packages
never import either reference vertical.

## Quick start

### Requirements

- Git
- Docker Engine
- Docker Compose

### Run the complete Property Operations demo

```bash
git clone https://github.com/kh-arash/commit-layer.git
cd commit-layer
docker compose -f deploy/compose/compose.yaml run --rm phase6-demo
```

The first run builds the image and starts PostgreSQL plus a synthetic Property Operations
provider. It compares direct and protected execution for:

1. a duplicate work order and timeout-driven duplicate dispatch;
2. a stale former-tenant notification;
3. a USD 525 dispatch above delegated authority followed by partial failure.

Expected protected terminal states are `VERIFIED`, `VERIFIED`, and `COMPENSATED`. The command
writes the shared evidence object, reports, and unsigned receipts under `artifacts/phase6/`.

When finished, remove the demo containers and database volume:

```bash
docker compose -f deploy/compose/compose.yaml down --volumes
```

### Smaller in-memory comparison

With CPython 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/) installed:

```bash
uv sync --frozen --all-extras
uv run python -m apps.demo_cli
```

This shorter demo runs one duplicate-work-order plan directly and through deterministic
preflight without PostgreSQL.

## Reference demos

### Property Operations

The Property Operations benchmark demonstrates duplicate work-order/dispatch handling, stale
tenant correction, spending authority, timeout reconciliation, partial-failure containment,
compensation, outcome verification, and unsigned receipts. It uses synthetic state and
development-only credentials; it is a reference workflow, not a production property system.

See the [Property Operations benchmark guide](docs/demo/PHASE6_REFERENCE.md).

### IT Operations

The IT Operations secret-rotation workflow exists to test that the public contracts are not
property-specific. It exercises ordering, idempotency, reconciliation, independent health
verification, safe revocation, and failure containment without changing generic contracts. The
provider is deterministic and in memory; it is not a production secret manager or deployment
system.

```bash
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
```

See the [bounded generality proof](docs/demo/PHASE7_GENERALITY.md).

## How it differs

| Category | Main question |
|---|---|
| Authorization | May this actor call this API or tool? |
| Guardrails | Is this individual input or output acceptable? |
| Observability | What did the agent do? |
| Durable workflow runtime | Can these steps survive retries, crashes, and long waits? |
| CommitLayer | Is the whole action sequence safe, and did it produce the intended business outcome? |

CommitLayer complements these layers. It does not replace identity, provider authorization,
monitoring, or a general workflow runtime.

## What CommitLayer is not

CommitLayer is not:

- an agent framework or MCP gateway;
- an identity provider;
- a general-purpose policy engine;
- an observability platform;
- a universal rollback mechanism;
- a replacement for Temporal or another general workflow runtime;
- a sandbox for arbitrary customer-uploaded connector code.

## Python SDK

The preferred pre-1.0 public namespace is `commitlayer`. The asynchronous client submits a
complete action graph and reads server-authored transaction artifacts:

```python
from collections.abc import Mapping
from typing import Any

from commitlayer import CommitLayerClient


async def submit(plan: Mapping[str, Any]) -> None:
    # Development mode only; production clients use access_token=...
    async with CommitLayerClient(
        "http://127.0.0.1:8008",
        workspace_id="workspace-1",
        actor_id="trusted-agent-subject",
    ) as client:
        transaction = await client.transactions.create(
            transaction_id="txn-1",
            client_request_id="agent-run-1",
            plan=plan,
        )
        change_set = await transaction.change_set()
        print(change_set["decision"])

        if transaction.view.state == "READY":
            transaction = await transaction.commit(idempotency_key="commit:agent-run-1")

        print(transaction.view.state)
```

`plan` must be a complete graph using registered, versioned connector action schemas. A
transaction in `AWAITING_APPROVAL` requires a separately authenticated approver; the agent
cannot create its own approval artifact. Production uses an OIDC access token rather than
development identity headers.

Run the self-contained SDK lifecycle example:

```bash
uv run python -m examples.python_direct
```

See the [Python quick start](docs/QUICKSTART.md), [connector guide](docs/CONNECTOR_GUIDE.md),
and [pre-1.0 compatibility policy](docs/API_COMPATIBILITY.md).

## Project status

CommitLayer is version `0.9.0` and pre-1.0. It is intended for evaluation, design partnerships,
open-source experimentation, and controlled self-hosted deployments. Evaluate its policies,
connectors, failure behavior, and trust boundaries against your own requirements.

Current capabilities include:

- deterministic preflight, cross-action policy, and semantic change sets;
- immutable plan revisions and exact-digest approvals;
- PostgreSQL-backed idempotent execution, outbox work, and reconciliation;
- explicit compensation and connector-authored source-of-record verification;
- hash-linked audit events and tamper-evident unsigned receipts;
- an asynchronous Python REST SDK, versioned connector contracts, and a LangGraph adapter;
- a `/v1` REST API, OIDC/RBAC, forced PostgreSQL RLS, quotas, and audit export;
- self-hosted Compose operations and Property Operations plus IT Operations reference workflows.

Not currently provided:

- signed receipts or offline signature verification;
- a hosted multi-tenant control plane;
- universal rollback for external effects;
- arbitrary untrusted connector sandboxing;
- Kubernetes deployment or managed high availability;
- a broad production connector catalog.

The project makes no production, compliance, or security certification claim. See
[`PLAN.md`](PLAN.md) for roadmap history and evidence gates.

## Repository structure

```text
src/commitlayer/                  Preferred public Python namespace
packages/core/                    Generic immutable domain model
packages/application/             Generic preflight and transaction services
packages/connector_sdk/           Versioned connector contracts and conformance helpers
packages/persistence_postgres/    Durable repositories, worker state, RLS, and migrations
apps/api/                         Generic injected FastAPI control API
apps/property_operations_api/     Reference composition root
apps/worker/                      PostgreSQL-backed execution worker
demo/property_operations/         Property Operations reference vertical
demo/it_operations/               IT Operations generality proof
deploy/                           Development and self-hosted Compose configurations
tests/                            Unit, contract, integration, reliability, and security tests
docs/                             Architecture, operations, compatibility, and decisions
```

The `0.9` wheel contains `commitlayer` and temporary `packages.*` compatibility re-exports.
Applications, demos, tests, and generated artifacts are not part of the library distribution.

## Development

Set up the complete development environment and run the common checks:

```bash
uv sync --frozen --all-extras
uv run ruff check .
uv run ruff format --check .
uv run mypy src packages apps demo scripts tests examples
uv run pytest
```

Review expectations are in the [development guide](docs/contributing/DEVELOPMENT.md). The full
architecture, security, packaging, database, container, and release-candidate matrix is in the
[release checklist](docs/RELEASE_CHECKLIST.md). Self-hosted deployment, migration, backup, and
restore procedures are in the [operations guide](docs/operations/SELF_HOSTED.md).

## Security and receipt limitations

CommitLayer reduces risk only when agents cannot bypass it with direct protected-write
credentials or network paths. Connector code is trusted, reviewed deploy-time code, and each
connector remains responsible for accurate action semantics, stable idempotency scope,
reconciliation, compensation, and independent verification.

Receipts are hash-linked, tamper-evident, and **unsigned**. They can detect covered-event
mutation when an expected digest is retained, but:

- an administrator who can replace both stored evidence and its digest remains inside the trust
  boundary;
- a receipt does not prove that an external provider reported truthfully;
- an HTTP success response is not evidence that the intended business outcome exists;
- provider limitations can leave an effect unknown after a timeout;
- physical dispatch, notifications, financial/legal effects, and human knowledge may be
  irreversible;
- compensation is a connector-specific mitigating action, not universal rollback;
- verification is only as independent, fresh, and truthful as its connector-authored source.

Read the [security model](docs/SECURITY_MODEL.md), [threat review](docs/security/PHASE8_THREAT_REVIEW.md),
and [receipt-signing decision](docs/security/RECEIPT_SIGNING_DECISION.md) before relying on
CommitLayer for protected actions. Report vulnerabilities according to
[`SECURITY.md`](SECURITY.md).

## Documentation

- [Quick start](docs/QUICKSTART.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Connector guide](docs/CONNECTOR_GUIDE.md)
- [Security model](docs/SECURITY_MODEL.md)
- [Self-hosting](docs/operations/SELF_HOSTED.md)
- [API compatibility](docs/API_COMPATIBILITY.md)
- [Architecture decisions](docs/adr/README.md)

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and the
[development guide](docs/contributing/DEVELOPMENT.md).

## Security

See [`SECURITY.md`](SECURITY.md).

## License

CommitLayer is licensed under the Apache License 2.0. See [`LICENSE`](LICENSE).