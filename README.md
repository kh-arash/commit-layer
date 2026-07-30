# CommitLayer

CommitLayer is a self-hosted transaction manager for reviewable agent plans, durable idempotent execution, contained partial failure, source-of-record outcome verification, and tamper-evident unsigned receipts.

Phases 1–2 provide deterministic preflight, visible remediation, and exact-digest approval. Phase 3 adds PostgreSQL execution, stable idempotency, reconciliation, and unknown-effect containment. Phase 4 adds dependency-gated irreversible work, explicit reservation cancellation with current-state checks, synchronous connector-authored verification, residual-effect reporting, hash-linked audit events, and a final SHA-256 receipt digest. Phase 5 extracts the exercised Python SDK, connector/verifier contracts, stable REST operation IDs, conformance kit, and LangGraph protected-subplan adapter. Phase 6 assembles those capabilities into a three-scenario Property Operations benchmark with investor and developer views over the same serialized results. Phase 7 proves bounded reuse in an unrelated IT Operations secret-rotation workflow without changing generic contracts. Phase 8 hardens the release with strict OIDC/RBAC, forced PostgreSQL RLS and separate roles, quotas, secret references, audit export, self-hosted operations, an OPA/AuthZEN adapter proof, security gates, SBOM/provenance, and Apache-2.0 packaging.

The Phase 4 receipt is unsigned. It does not resist an administrator who can replace both database evidence and the stored digest, and it does not prove that a provider reported truthful state. Signing and offline receipt verification remain deferred because no customer, compliance, or privileged-database threat trigger has been validated. Brokers, workflow engines, Kubernetes, customer-uploaded connector sandboxing, frontend frameworks, and hosted infrastructure also remain deferred.

## Prerequisites

- CPython 3.12 or 3.13 (`>=3.12,<3.14`)
- `uv`
- Docker Engine with Compose

## Library and service composition

Use the stable public library namespace:

```python
from commitlayer import CommitLayerClient
from commitlayer.connectors import ConnectorManifest
```

The 0.9 wheel contains `commitlayer` plus temporary `packages.*` compatibility re-exports. Apps, demos, tests, and generated artifacts remain outside the library distribution. `apps.api.create_app` is the generic, injected control-API factory. The runnable reference ASGI service is assembled explicitly at `apps.property_operations_api.bootstrap:app`; this keeps Property Operations out of generic modules while preserving the existing `/v1` behavior.

## Run

Phase 1 deterministic comparison:

```powershell
uv run python -m apps.demo_cli
```

Phase 2 preview and decision report:

```powershell
uv run python -m apps.read_only_transaction_view
```

Phase 3 durable reliability report:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase3-demo
```

Phase 4 contained-outcome and unsigned-receipt report:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase4-demo
```

Phase 5 direct SDK, connector, and LangGraph examples:

```powershell
uv run python -m examples.python_direct
uv run python -m examples.connector_template
uv run --extra langgraph python -m examples.langgraph
```

Phase 6 complete Property Operations benchmark:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase6-demo
```
Phase 7 bounded IT Operations generality proof:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
```

Start the API, worker, PostgreSQL, and Property Operations provider:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --build --wait api worker
docker compose -f deploy/compose/compose.yaml stop api worker
```

The API is exposed at `http://127.0.0.1:8008`; the demo provider is exposed at `http://127.0.0.1:8011`.
Development identity headers require explicit `COMMITLAYER_ENVIRONMENT=development`; production and self-hosted startup reject that mode and require complete OIDC configuration. Callback credentials are resolved by workspace, connector, and purpose.
For the hardened self-hosted topology, copy `deploy/self-hosted/.env.example` to an ignored
`.env`, replace every placeholder, configure OIDC claims, and follow
`docs/operations/SELF_HOSTED.md`. Production forces OIDC and uses separate migration and
non-`BYPASSRLS` runtime database roles.

## Validate

Run all commands from the repository root:

```powershell
uv lock --check
uv run ruff check .
uv run ruff format --check .
uv run mypy src packages apps demo scripts tests examples
uv run pytest
uv run python scripts/check_architecture.py
uv run python scripts/security_gate.py
uv run python scripts/validate_repository_hygiene.py
uv export --frozen --no-dev --no-emit-project --format requirements-txt --output-file artifacts/requirements-audit.txt
uvx pip-audit -r artifacts/requirements-audit.txt
uv run python scripts/generate_sbom.py --output artifacts/commit-layer.cdx.json
uv run python scripts/verify_reproducible_build.py
uv build
uv run python scripts/validate_wheel_contents.py --wheel dist/commit_layer-0.9.0-py3-none-any.whl
uv run python -m apps.demo_cli
uv run python -m apps.read_only_transaction_view
uv run --isolated --with . python -c "from commitlayer import CommitLayerClient; from commitlayer.connectors import ConnectorManifest; print('public imports available')"
uv run python -m examples.python_direct
uv run python -m examples.connector_template
uv run --extra langgraph python -m examples.langgraph
docker compose -f deploy/compose/compose.yaml config
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml config
docker compose -f deploy/compose/compose.yaml down --volumes
docker compose -f deploy/compose/compose.yaml build
docker compose -f deploy/compose/compose.yaml run --rm reliability
docker compose -f deploy/compose/compose.yaml run --rm phase3-demo
docker compose -f deploy/compose/compose.yaml run --rm phase4-demo
docker compose -f deploy/compose/compose.yaml run --rm phase6-demo
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
docker compose -f deploy/compose/compose.yaml up -d --wait postgres property-demo
uv run alembic upgrade head
# Run database-backed tests here when validating them directly; their fixtures tear down the schema.
uv run alembic upgrade head
uv run alembic check
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml down --volumes
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml up -d --build --wait
.\deploy\self-hosted\backup.ps1 -OutputFile C:\tmp\commitlayer-phase8.dump -EnvFile deploy/self-hosted/.env.example
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml stop api worker
.\deploy\self-hosted\restore.ps1 -InputFile C:\tmp\commitlayer-phase8.dump -EnvFile deploy/self-hosted/.env.example
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml run --rm migrate
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml up -d --wait api worker
docker compose --env-file deploy/self-hosted/.env.example -f deploy/self-hosted/compose.yaml down --volumes
```

For host-side database/network tests, set `COMMITLAYER_TEST_DATABASE_URL` and `PROPERTY_PROVIDER_URL`; otherwise those tests skip. The default host database URL is `postgresql+psycopg://commitlayer:commitlayer@127.0.0.1:54329/commitlayer`.

Phase 3 recovery procedures are in `docs/PHASE3_OPERATIONS.md`. Phase 4 compensation, verification, residual-effect, and receipt limitations are in `docs/PHASE4_OUTCOMES.md`. Phase 5 usage and compatibility are documented in `docs/QUICKSTART.md`, `docs/CONNECTOR_GUIDE.md`, `docs/API_COMPATIBILITY.md`, and `docs/PHASE5_FRICTION.md`. The Phase 6 benchmark guide is `docs/demo/PHASE6_REFERENCE.md`. The Phase 7 generality proof and contract-change ledger are in `docs/demo/PHASE7_GENERALITY.md`.
Phase 8 self-hosting, upgrade, restore, release, and security evidence is documented in
`docs/operations/SELF_HOSTED.md`, `docs/security/PHASE8_THREAT_REVIEW.md`,
`docs/security/RECEIPT_SIGNING_DECISION.md`, and `docs/RELEASE_CHECKLIST.md`.