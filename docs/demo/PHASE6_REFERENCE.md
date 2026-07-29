# Phase 6 Property Operations reference benchmark

Status: implemented; awaiting design-partner review

## What it demonstrates

The benchmark runs three deterministic faulty plans twice from the same seed: first through
restricted demo-only direct endpoints, then through CommitLayer.

1. Duplicate work order and duplicate dispatch after a timeout.
2. A stale former-tenant recipient receiving private appointment information.
3. A 525 USD dispatch above delegated authority followed by a partial execution failure.

The protected paths visibly revise—not silently mutate—the first two plans. The third records
a separate manager approval bound to the exact plan/change-set digests, contains the downstream
failure, cancels and verifies the reservation, and ends `COMPENSATED`.

Expected protected terminal coverage is two `VERIFIED` transactions and one `COMPENSATED`
transaction. All produce hash-linked unsigned receipts. The report actively mutates each
covered timeline in memory and records that validation fails.

## Run

Start PostgreSQL and the synthetic provider, then run:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --wait postgres property-demo
uv run alembic upgrade head
uv run python -m apps.property_operations_benchmark --mode both --output artifacts/phase6
```

Or use the single Compose benchmark command:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase6-demo
```

`benchmark.json` is the shared evidence object. Investor and developer renderings are generated
from that same object; the investor mode summarizes causal outcomes while the developer mode
includes plans, digests, findings, semantic changes, approvals, attempts, reconciliation,
compensation, verification evidence, timelines, provider state, and receipts.

## Security boundary

- The unsafe direct client receives only a demo-direct credential. Protected provider writes
  require a different connector credential.
- Fault injection uses a third demo-control credential and a fixed provider URL. Fault settings
  do not appear in submitted Phase 6 action input.
- These controls are development demonstrations, not production identity, secret storage, or
  network isolation.
- Receipts are unsigned. They do not resist a privileged administrator who can replace both
  database evidence and the stored digest, and they do not prove the provider told the truth.

## Review gate

Technical acceptance is automated. The definition-of-done statement that two design partners can
understand the narrative requires external review and must not be inferred from passing tests.
