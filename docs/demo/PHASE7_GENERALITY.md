# Phase 7 bounded generality proof

Status: implemented; automated cross-vertical review passes; awaiting user approval.

## Claim and boundary

Phase 7 demonstrates that the public CommitLayer contracts exercised by Property Operations can also express one unrelated IT Operations workflow: create a fake secret version, update one dependent service configuration, restart once, independently verify health, and only then revoke the old version. The evidence supports reuse of the demonstrated deterministic DAG, policy, idempotency, reconciliation, compensation-boundary, verification, and receipt patterns. It does not establish a universal workflow platform or production secret-management capability.

The IT provider contains identifiers such as `secret-v1` and `secret-v2`, never secret material. Its state is deterministic and in memory. CommitLayer control state remains durable in PostgreSQL. No credential store, deployment platform, health service, connector catalog, asynchronous scheduler, broker, or workflow engine was added.

## Safety structure

The protected workflow is deliberately two transactions:

1. The rotation transaction creates `secret-v2`, updates the service configuration, and restarts the service once.
2. The connector-authored verifier reads provider state independently of execute responses. Only a persisted `VERIFIED` result allows the scenario to mark that provider version as independently checked.
3. A new revocation plan is submitted against a new state snapshot. Policy and provider preconditions both require configuration and runtime on `secret-v2`, healthy state, and the matching verification marker.
4. Revocation is irreversible/high impact and is followed by an independent revocation verification and unsigned receipt.

The submitted rotation plan is never silently edited. A duplicate restart produces a visible `PlanRevision` 2 and `ChangeSet` that removes the duplicate before execution.

## Seeded evidence

| Seed | Protected result |
|---|---|
| Early revocation | Preflight `BLOCKED`; no provider effect; old version remains active |
| Wrong ordering | Preflight `BLOCKED`; required create/configure/restart dependencies are reported |
| Duplicate restart | Visible replacement revision; one restart effect; provider-key replay is idempotent in conformance tests |
| Deployment success, health failure | Actions complete, independent verification fails, unsafe compensation is refused, transaction enters `MANUAL_REVIEW`, old version remains active |
| Partial/unknown deployment | Reconciliation returns `unknown`, transaction enters `MANUAL_REVIEW`, dependent restart remains `PENDING`, old version remains active |
| Safe rotation | Rotation and revocation transactions both end `VERIFIED`; event order proves health verification preceded revocation |

## Contract-change ledger

| Surface | Changes required by IT Operations | Cross-vertical result |
|---|---:|---|
| Generic core entities | 0 | Existing immutable models fit both verticals |
| Generic application lifecycle | 0 | Existing preflight, execution, compensation, verification, and receipt services fit |
| PostgreSQL schema/migrations | 0 | Existing durable artifact/effect/evidence rows fit |
| Generic REST endpoints | 0 | No endpoint was needed |
| Public connector SDK contracts | 0 | Existing seven hook kinds fit |
| Property Operations implementation | 0 | Regression suite remains the compatibility back-test |

The architecture guard now checks both directions of vertical isolation: `demo/property_operations` cannot import `demo.it_operations`, and `demo/it_operations` cannot import `demo.property_operations`. Combined tests may import both solely to evaluate contract reuse.

## Friction record

The vertical adds four action manifests, one verifier manifest, one bounded deterministic policy, an in-memory provider adapter/state fixture, scenarios, and tests. It required zero generic contract changes. Independent-team authoring time was not measured, so Phase 7 does not claim the Phase 5 developer-friction hypothesis has external validation.

## Run and validate

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
uv run pytest tests/conformance tests/contract/cross_vertical
uv run pytest tests/e2e/it_operations
uv run python scripts/check_architecture.py
```

Run every command in `README.md` before accepting the phase. The Phase 7 report is machine-readable JSON beneath a short text heading and explicitly lists coverage limitations, the contract-change ledger, and the constrained generality claim.

## Unresolved evidence

- A real secret manager, deployment system, and health endpoint have not been integrated.
- IT provider state is not durable and does not model concurrent administrators.
- Independent developer authoring time and design-partner comprehension remain external evidence gaps.
- Receipts remain unsigned and retain all Phase 4 trust-boundary limitations.
- Phase 8 release hardening is not authorized by this implementation.