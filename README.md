# CommitLayer

CommitLayer is a Property Operations walking skeleton for reviewable plans, durable idempotent execution, contained partial failure, source-of-record outcome verification, and tamper-evident unsigned receipts.

Phases 1–2 provide deterministic preflight, visible remediation, and exact-digest approval. Phase 3 adds PostgreSQL execution, stable idempotency, reconciliation, and unknown-effect containment. Phase 4 adds dependency-gated irreversible work, explicit reservation cancellation with current-state checks, synchronous connector-authored verification, residual-effect reporting, hash-linked audit events, and a final SHA-256 receipt digest.

The Phase 4 receipt is unsigned. It does not resist an administrator who can replace both database evidence and the stored digest, and it does not prove that a provider reported truthful state. Signing, offline verification, public SDKs, brokers, workflow engines, frontend frameworks, and hosted infrastructure remain deferred.

## Prerequisites

- Python 3.12+
- `uv`
- Docker Engine with Compose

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

Start the API, worker, PostgreSQL, and Property Operations provider:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --build --wait api worker
```

The API is exposed at `http://127.0.0.1:8008`; the demo provider is exposed at `http://127.0.0.1:8011`.

## Validate

Run all commands from the repository root:

```powershell
uv lock --check
uv run ruff check .
uv run ruff format --check .
uv run mypy packages apps demo scripts tests
uv run pytest
uv run python scripts/check_architecture.py
uv run python -m apps.demo_cli
uv run python -m apps.read_only_transaction_view
docker compose -f deploy/compose/compose.yaml config
docker compose -f deploy/compose/compose.yaml down --volumes
docker compose -f deploy/compose/compose.yaml build
docker compose -f deploy/compose/compose.yaml run --rm reliability
docker compose -f deploy/compose/compose.yaml run --rm phase3-demo
docker compose -f deploy/compose/compose.yaml run --rm phase4-demo
docker compose -f deploy/compose/compose.yaml up -d --wait postgres property-demo
uv run alembic upgrade head
uv run alembic check
```

For host-side database/network tests, set `COMMITLAYER_TEST_DATABASE_URL` and `PROPERTY_PROVIDER_URL`; otherwise those tests skip. The default host database URL is `postgresql+psycopg://commitlayer:commitlayer@127.0.0.1:54329/commitlayer`.

Phase 3 recovery procedures are in `docs/PHASE3_OPERATIONS.md`. Phase 4 compensation, verification, residual-effect, and receipt limitations are in `docs/PHASE4_OUTCOMES.md`.