# CommitLayer

This repository currently contains only the Phase 1 Property Operations walking skeleton. It compares the same deterministic faulty plan through:

- an explicitly unsafe direct path that reports success while creating a duplicate work order; and
- a protected in-memory path that detects the conflict, proposes a new safe revision, displays its change set, and leaves one active work order.

It is not a durable transaction engine. PostgreSQL, workers, retries, compensation, a public SDK, HTTP API, formal verification framework, signatures, and a polished console are deliberately absent.

## Run

Python 3.12+ and `uv` are required.

```powershell
uv run python -m apps.demo_cli
```

## Validate

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy packages apps demo scripts tests
uv run pytest
uv run python scripts/check_architecture.py
```
