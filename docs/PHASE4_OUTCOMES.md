# Phase 4 outcomes, compensation, and receipt integrity

Phase 4 keeps PostgreSQL as the source of truth and extends the Phase 3 attempt/effect ledger. It does not claim universal rollback. The Property Operations slice has one concrete compensable effect—an active vendor reservation—and one irreversible effect—a tenant notification.

## Irreversible gate

The tenant notification must depend on the vendor reservation. Deterministic preflight rejects a plan that omits this edge, and the durable worker releases a dependent only after every prerequisite effect is confirmed. An unknown, absent-at-retry-limit, or failed prerequisite leaves the notification unattempted.

## Compensation behavior

A compensation request is durable and idempotent. Candidates run in reverse dependency order. Reservation cancellation has its own policy decision, stable key, lease, provider call, current-state precondition, and independent post-call observation.

- An active reservation can be canceled and separately observed as canceled.
- A consumed reservation fails its precondition and enters durable `MANUAL_REVIEW`.
- A provider cancellation failure enters durable `MANUAL_REVIEW`.
- A transaction becomes `COMPENSATED` only when no residual effect remains.
- Events and reports use “business mitigation” and residual-effect language. They never claim the original business history was rolled back.

Do not edit attempts, effects, compensation rows, or prior audit events during recovery. Investigate the provider source of record and append a new audited recovery action in a future approved workflow.

## Synchronous verification

`VERIFIED` requires an explicit `passed` result from the versioned Property Operations verifier. The verifier reads provider state independently of execute responses. Failed expectations, source disagreement, stale observation, elapsed deadline, and read error all fail closed and persist evidence; none can produce `VERIFIED`.

The current verifier is synchronous because the approved walking skeleton has no concrete asynchronous provider need. A scheduler or queue is deferred.

## Receipt integrity and trust boundary

A terminal receipt covers pinned intent, plan, change set, policy bundle, connector versions, approvals, external effects, compensations, verifier evidence digests, residual effects, and the terminal audit-chain head. Each event stores:

```text
previous_hash
SHA-256(previous_hash || canonical_event)
```

The receipt stores a final SHA-256 digest over its canonical JSON. Local validation rejects event mutation, reordering, truncation, chain-head replacement, or receipt mutation when the expected stored values remain intact.

The receipt has no signature and makes no offline-verification claim. A privileged administrator who can replace both database evidence and the stored digest can manufacture a new internally consistent history. The chain also cannot prove that a connector or provider reported truthful facts. Ed25519, keys, external timestamping, notarization, WORM export, and an offline verifier remain deferred until a validated external-trust requirement exists.

## Demonstration

Run:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase4-demo
```

The report exercises:

- successful execution plus explicit verification ending `VERIFIED`;
- notification failure after reservation but before the irreversible effect, followed by verified cancellation ending `COMPENSATED`;
- a wrong-recipient notification detected after the irreversible effect, followed by reservation cancellation and a visible notification residual ending `MANUAL_REVIEW`.

It also reports compensation success and verification failure rates and locally validates every generated receipt.