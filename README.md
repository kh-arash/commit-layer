# CommitLayer

CommitLayer is a Property Operations walking skeleton for reviewable plans and durable, idempotent execution. Phases 1-2 demonstrate deterministic preflight and exact-digest approval. Phase 3 persists approved transactions in PostgreSQL, leases work through a transactional outbox, records attempts/effect certainty, reconciles ambiguous outcomes before retrying, deduplicates callbacks, and contains unknown effects in manual review.

Phase 3 deliberately stops at `VERIFYING`: connector-authored verification, compensation, receipt digests, signing, public SDKs, brokers, and hosted infrastructure belong to later unapproved phases.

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

Phase 3 durable reliability report in Compose:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase3-demo
```

Start the Phase 3 API, worker, PostgreSQL, and Property Operations provider:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --build --wait api worker
```

The API is exposed at `http://127.0.0.1:8008`; the demo provider is exposed at `http://127.0.0.1:8011`.

## Validate

Run all commands from the repository root. The Compose reliability service supplies the required PostgreSQL and provider settings for Phase 3 tests.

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
docker compose -f deploy/compose/compose.yaml up -d --wait postgres property-demo
uv run alembic upgrade head
uv run alembic check
```

For host-side Phase 3 tests, set `COMMITLAYER_TEST_DATABASE_URL` and `PROPERTY_PROVIDER_URL`; otherwise database/network tests skip. The default host database URL is `postgresql+psycopg://commitlayer:commitlayer@127.0.0.1:54329/commitlayer`.

Operational recovery procedures are in `docs/PHASE3_OPERATIONS.md`.