# Phase 3 operations and recovery

Phase 3 uses PostgreSQL as the durable source of truth. The API records immutable preflight artifacts and commit intent; polling workers lease due outbox rows with database locks. Each provider call has a durable execution attempt and a server-derived logical idempotency key. A callback is evidence only and cannot authorize a different transaction, action, workspace, or key.

## Normal operation

Start the stack:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --build --wait api worker
```

Inspect service state with `docker compose -f deploy/compose/compose.yaml ps`. Inspect a deterministic transaction/effect timeline with:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase3-demo
```

The report includes commit overhead, unknown-effect rate, reconciliation successes, attempts, effects, transaction states, and whether an unsafe dependent was attempted.

## Worker interruption

1. Stop the worker to prevent new leases: `docker compose -f deploy/compose/compose.yaml stop worker`.
2. Do not delete attempts, effects, outbox rows, or leases. An expired in-flight attempt is durable ambiguity evidence.
3. Inspect the transaction timeline, attempts, effect certainty, action state, and provider source of record.
4. Restart the worker with `docker compose -f deploy/compose/compose.yaml start worker`.
5. The worker first reconciles expired/in-flight ambiguity using the same logical idempotency key. Lease-owner fencing rejects a late completion from the expired worker. It retries only after the provider establishes `absent`, and stops in manual review after the three-attempt bound.

## Unknown external outcome

`unknown` is a safe terminal containment state for this phase. The transaction enters `MANUAL_REVIEW`, and unsafe dependent actions remain pending with no attempt. Do not clear the state or replay the provider write directly in PostgreSQL. Preserve the evidence and investigate the provider using its source-of-record identifier and logical key. An audited operator recovery command is intentionally deferred; Phase 3 does not pretend that an unknowable outcome is absent.

## Callback incidents

Callbacks older than five minutes or with an invalid HMAC are rejected. The inbox deduplicates provider event IDs inside connector/workspace scope. A callback must match a durable transaction action and its server-derived idempotency key. Duplicate delivery is harmless and recorded at most once.

## Database migration and recovery

Apply and validate the current schema:

```powershell
uv run alembic upgrade head
uv run alembic check
```

Before a production migration, stop new leasing and take a database backup. The baseline downgrade exists for disposable development/testing; production downgrade is not claimed safe. If migration fails, leave workers stopped, restore the backup or correct forward, and retain the audit/effect ledger.

## Local destructive reset

The following deletes only the Compose project containers and named development volume, including all local CommitLayer database data:

```powershell
docker compose -f deploy/compose/compose.yaml down --volumes
```

Use it only for the clean-environment reliability reproduction documented in `README.md`, never as incident recovery.

## Phase boundary

Phase 3 does not compensate actions, independently verify business outcomes, generate a receipt digest, sign evidence, or provide a general operator resolution workflow. Transactions with all actions confirmed stop at `VERIFYING` for Phase 4.