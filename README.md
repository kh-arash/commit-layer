# CommitLayer

This repository contains the approved Phase 1 walking skeleton and the implemented Phase 2 Property Operations preview-and-decision demo.

Phase 1 compares the same deterministic faulty plan through an explicitly unsafe direct path and a protected in-memory path. Phase 2 adds versioned/fresh state snapshots, deterministic cross-action and state-backed policies, immutable semantic projection, exact-digest authenticated approval, a human-readable preview, and measured safety/friction.

It is not a durable transaction engine. PostgreSQL, workers, retries, provider callbacks, compensation, a public SDK, HTTP API, formal verifier framework, signatures, and a frontend framework are deliberately absent.

## Run

Python 3.12+ and `uv` are required.

Run the Phase 1 JSON comparison:

```powershell
uv run python -m apps.demo_cli
```

Run the Phase 2 human-readable direct/protected preview and metric report:

```powershell
uv run python -m apps.read_only_transaction_view
```

## Validate

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy packages apps demo scripts tests
uv run pytest
uv run python scripts/check_architecture.py
```
