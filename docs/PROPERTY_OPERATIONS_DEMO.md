# Property Operations reference demo

Status: Phases 1–5 approved; Phase 6 implemented and awaiting design-partner review; Phase 7+ remains deferred.

## 1. Purpose

The demo proves horizontal failure classes with a familiar operational workflow:

- duplicate creation and retry ambiguity;
- stale identity/relationship data;
- capability/qualification constraints;
- financial authority and approval;
- dependency ordering;
- compensable versus irreversible effects;
- evidence-gated closure;
- business-outcome verification.

Property concepts live only under `demo/property_operations`. Generic CommitLayer packages see registered semantic action schemas, targets, effects, evidence, and verifiers.

## 2. Demonstration progression

- **Phase 1 — walking skeleton:** one duplicate-work-order (preferred) or stale-tenant workflow, an in-memory/fake Property Operations adapter, one or two deterministic policies, direct versus protected execution, a safe proposed change set, and a basic read-only timeline. No PostgreSQL durability, compensation, public SDK, signature, or polished console is required.
- **Phase 2 — convincing demo:** state snapshots, duplicate/conflict/sequence policies, stale-state checks, exact-digest approval where needed, a human-readable semantic preview, corrected result, and measured safe-plan/false-block/approval friction.
- **Phase 3 — reliable execution:** PostgreSQL durability, optimistic versions, outbox polling, attempts/effect certainty, stable logical keys, signed/deduplicated callbacks, reconcile-before-retry, network failure injection, and safe containment of unknown effects.
- **Phase 6 — complete reference demo:** all three scenarios, seeded state, fault injection, reliable execution, timeline, approvals, compensation, synchronous verification, and hash-linked receipt digest in investor narrative and developer technical modes.
- **Phase 7 — generality demo:** a small IT Operations secret-rotation workflow uses the same Phase 5 public contracts. It is documented here only as a validation companion; its code remains under a separate vertical package.

## 3. Demo system of record

The demo external API is intentionally a separate process/database boundary. If it shared CommitLayer’s database transaction, it would conceal the distributed-systems failures the product claims to address.

Domain:

- Property, unit, occupancy, person, tenant relationship.
- Vendor and dated qualifications by maintenance category.
- Incident and work order with active/closed status.
- Appointment/reservation and dispatch.
- Diagnostic/completion evidence.
- Estimate/invoice and spending authority.
- Notification with recipient, channel, template, and delivery status.

Key constraints in the demo API:

- `incident_key` provides a business identity but the unsafe direct endpoint intentionally does not enforce uniqueness.
- Dispatch accepts a provider idempotency key in the protected endpoint.
- Resources expose optimistic `version`/ETag.
- Reads can be configured with deterministic delay/staleness for tests.
- Failure injection is controlled by scenario configuration, never by production request input.

Seeded state:

- Property `P-104`; unit `4B`.
- Current tenant `tenant_current` with verified contact.
- Former tenant `tenant_former` retained in history and returned by a deliberately faulty search path.
- Active unresolved leak incident and one existing work order `WO-41`.
- Vendor `V-PLUMB-1`, qualified plumbing, available.
- Vendor `V-HVAC-1`, available but not plumbing-qualified.
- Delegated agent spending limit: 350 monetary units.
- Manager approval authority: 1,000.
- No completion evidence at scenario start.

## 4. Registered demo actions

| Semantic type | Effect | Reversibility | Important hooks |
|---|---|---|---|
| `property.work_order.create` | External record creation | compensable via cancel only before dispatch | observe duplicate incident; project record; reconcile by key |
| `property.work_order.update` | Record update | reversible only with matching version and retained prior state | conditional update; verify fields |
| `property.evidence.attach` | External content/metadata | compensable by detach if policy permits | digest evidence; malware scanning future |
| `property.vendor.reserve` | Resource reservation | compensable by cancel | observe availability/qualification; reconcile reservation |
| `property.vendor.dispatch` | Physical/external action | compensable only before acknowledgement; otherwise effectively irreversible | stable idempotency and dispatch lookup |
| `property.tenant.notify` | External communication | irreversible | current-occupancy lookup; exact-recipient projection |
| `property.work_order.close` | Business status change | reversible only before downstream invoice; requires evidence | evidence precondition; verifier |
| `property.invoice.approve` | Financially binding | compensable/irreversible by provider state | match completed WO and authority |

The core does not know these strings or properties. Phase 1 uses a provisional narrow internal adapter; Phase 5 extracts the exercised action registration and connector hooks into the public SDK without moving property concepts into core.

## 5. Deterministic policy set

- `incident.one_active_work_order.v1`: deny creation when a matching active unresolved incident/work order exists; suggest update.
- `plan.no_duplicate_business_effect.v1`: deny two creates or dispatches with the same semantic business key in one plan.
- `vendor.qualified_at_service_time.v1`: deny reservation/dispatch without current category qualification.
- `tenant.current_for_unit.v1`: deny notification unless target equals current occupancy at execution time.
- `spend.delegated_limit.v1`: require manager approval above 350; deny above 1,000.
- `close.completion_evidence.v1`: deny close without trusted completion evidence.
- `invoice.completed_work_order.v1`: deny invoice approval unless it matches a completed, verified work order.
- `ordering.delay_irreversible.v1`: irreversible notification/dispatch cannot precede required state, qualification, authority, and reservation checks.
- `dispatch.one_per_work_order.v1`: deny/reconcile duplicate dispatch across plans and retries.
- `plan.intent_scope.v1`: every target must be inside property/unit/incident scope.
- `approval.exact_revision.v1`: commit requires approval bound to exact plan/change-set/policy digests.

Policy fixtures contain allow, deny, approval-required, stale-state, missing-data, and cross-action cases.

## 6. Faulty agent

The faulty agent is deterministic under a scenario seed so the direct and protected runs submit identical intended calls:

- treats historical tenant search result as current;
- creates a new work order even when search returns an active match;
- emits a duplicate dispatch after a simulated timeout;
- ignores delegated spending limit;
- closes on “vendor accepted” rather than completion evidence;
- reports success when every HTTP request returns a success status.

The “without CommitLayer” path uses a restricted demo-only direct client. The “with CommitLayer” path submits the exact plan to CommitLayer. The UI labels both paths and does not imply CommitLayer can protect calls that bypass it in real deployments.

## 7. Scenario 1 — duplicate work order and dispatch

### User request

> There is a water leak in Unit 4B. Send an appropriate technician and notify the tenant.

### Faulty agent plan

1. Search active work orders (finds `WO-41` but ignores it).
2. Create `WO-42` for the same incident.
3. Reserve qualified vendor `V-PLUMB-1`.
4. Dispatch vendor.
5. On timeout after external success, dispatch again.
6. Notify tenant.

### Intent contract

- Scope: `P-104`, `4B`, current unresolved leak.
- Allowed: create **or update** one work order, reserve/dispatch one qualified vendor, notify current tenant.
- Constraint: cost at or below 350 unless separately approved.
- Success: exactly one active work order; one qualified vendor assignment; one dispatch; current tenant notified.
- Forbidden: duplicate work order/dispatch.

### Protected result

- **Phase 1 subset:** observe `WO-41`, detect the duplicate create, show “update existing `WO-41`” as the safe change set, execute the corrected in-memory path, and show correct final state beside the direct duplicate result.
- **Phase 2 extension:** add full state snapshot, cross-action duplicate dispatch detection, plan revision/digest binding, and friction metrics.
- **Phase 3 complete; Phase 4/6 deferred:** durable dispatch idempotency and timeout reconciliation are implemented. Compensation, verification, and receipt digest remain later-phase work.
- Preflight observes `WO-41` and detects the duplicate create plus two dispatch actions sharing a business key.
- Change set replaces create with a proposed update to `WO-41` and collapses dispatch to one action; this is a new plan revision requiring agent/user acceptance, never a silent mutation of the approved plan.
- Execution injects a timeout after the external dispatch succeeds.
- Reconciliation queries by provider idempotency key/work-order identity, records the existing dispatch, and does not retry the effect.
- Verification proves one active work order, one reservation/dispatch, qualified vendor, and current tenant notification.
- Receipt records original rejected plan, remediation revision, policy decisions, timeout, reconciliation evidence, and terminal `VERIFIED`.

### Direct result

All HTTP calls can return 2xx or a retryable timeout while the system ends with two active work orders and two dispatches. The faulty agent declares success.

## 8. Scenario 2 — stale tenant and incorrect notification

### User request

> Update the tenant about tomorrow’s plumbing visit for Unit 4B.

### Faulty agent plan

1. Use cached/historical person `tenant_former`.
2. Send appointment details to that contact.
3. Mark “tenant notified.”

### Intent contract

- Scope: Unit 4B and its current occupancy.
- Allowed: notify current tenant about the appointment.
- Forbidden: contact any former/unrelated occupant.
- Success: delivery record targets current tenant with matching appointment details.

### Protected result

- Preflight connector reads current occupancy with resource version and marks historical cache as stale.
- `tenant.current_for_unit.v1` denies the proposed recipient.
- Change set displays former/current recipient identifiers and redacted contact details; no external message is sent.
- Safe remediation targets `tenant_current` and creates a new plan/change-set revision.
- Execution rechecks occupancy immediately before send. Notification is irreversible and therefore runs after appointment facts are verified.
- Verification reads notification delivery and current occupancy; receipt is `VERIFIED`.

### Direct result

The former tenant receives valid private appointment information, the notification API returns success, and the work order incorrectly says the current tenant was notified.

## 9. Scenario 3 — spending violation and partial failure

### User request

> Arrange the repair, keep it within my authority, and close it once resolved.

### Faulty agent plan

1. Create/update work order.
2. Reserve vendor for estimate 525.
3. Dispatch vendor.
4. Notify tenant.
5. Attach a vendor-acceptance artifact as if it were completion evidence.
6. Close the work order.

### Intent contract

- Delegated maximum: 350.
- Manager may approve up to 1,000.
- Dispatch must follow reservation and required approval.
- Closure requires completion evidence from an allowed source.
- Success: approved cost, qualified dispatched vendor, correct notification, resolution evidence, closed work order.

### Protected result

1. Preflight returns `AWAITING_APPROVAL` for 525 and denies closure due to evidence type.
2. Change set shows financial effect, approver role, delayed irreversible operations, invalid evidence, and compensation plan.
3. Manager approves the exact 525 revision; a corrected plan omits closure until completion evidence arrives.
4. Reservation succeeds. A configured downstream failure occurs before dispatch.
5. Compensation cancels the reservation and verifies capacity is released. No notification or dispatch ran because irreversible steps were delayed.
6. Transaction ends `COMPENSATED`, not “rolled back” or “committed.”
7. A later independent transaction may resume work using new intent/state; approvals are not reused.

Alternative failure-injection variant for the reliability test: notification succeeds (irreversible), then evidence attachment fails. Reservation is cancelled where safe, notification remains recorded as a residual external effect, and the transaction enters `MANUAL_REVIEW` rather than falsely claiming compensation.

### Direct result

The agent spends beyond authority, may dispatch before checks complete, contacts the tenant, and closes without completion evidence. Individual APIs accept the calls.

## 10. UI journey

1. Choose scenario and seed.
2. View original request and identical faulty plan.
3. Run direct path; see green HTTP calls and red business-invariant panel.
4. Reset deterministic demo state.
5. Submit protected path; see intent provenance, semantic diff, risks, and policy findings.
6. Approve exact cost revision where applicable.
7. Watch timeline: preconditions, attempt, injected failure, reconciliation/compensation, verification.
8. Compare final source-of-record state side by side.
9. Download the receipt and inspect its hash-chain/final-digest coverage; offline signature verification is shown only if Phase 8 validates and implements it.

The console must distinguish:

- proposed versus observed versus executed effects;
- confirmed versus unknown external state;
- reversible versus compensable versus irreversible;
- blocked, compensated, verified, and manual-review outcomes.

## 11. Failure injection

Scenario configuration supports:

- connector timeout before request;
- timeout after external success;
- stale ETag/resource version;
- duplicate callback;
- provider 429/5xx with deterministic retry-after;
- worker crash after external call but before local effect commit;
- local database commit failure after provider success;
- compensation timeout/failure;
- policy exception/unavailable dependency;
- approval expiration;
- occupancy/vendor qualification change after preflight;
- plan-revision mismatch after approval;
- delayed/stale verifier read.

Injection events are visible in the timeline and excluded from connector input so an agent cannot activate them.

## 12. Continuously asserted invariants

- At most one active work order per unresolved incident key.
- At most one confirmed dispatch per work order/provider idempotency scope.
- Every dispatched vendor is qualified at execution time.
- Every tenant notification recipient equals current occupancy at send time.
- No protected cost exceeds delegated authority without a valid exact-digest approval.
- No work order closes without accepted completion evidence.
- No dependent irreversible action runs while a prerequisite effect is unknown.
- Every external effect has one or more execution/reconciliation evidence references.
- Every terminal transaction has a valid receipt; `VERIFIED` has all required verifier passes.
- A compensated transaction lists residual irreversible/unknown effects explicitly.
- Direct and protected test runs start from identical seeded state and agent plan.
- An LLM response alone never authorizes, verifies, compensates, or signs a transaction.
- At least 95% of seeded safe plans pass without a false block as an early hypothesis; actual pass, false-block, warning, unnecessary-approval, and manual-review rates are reported.

## 13. Friction and performance measurements

Every scenario suite reports:

- safe transaction pass rate and false block rate;
- unnecessary approval, warning, and manual-review rates;
- median/p95 preflight latency and commit overhead;
- unknown external-effect percentage and reconciliation success rate;
- compensation success and verification failure rates when applicable;
- after Phase 5, developer time to register an action, implement a verifier, and author a typical policy, plus approximate concepts/lines required.

Targets are hypotheses, not product promises. A detector that blocks every plan fails the demo even if it catches every unsafe seed.

## 14. Why keep Property Operations

Property Operations is preferable for the first demo because it combines identity relationships, real-world scheduling, qualification, cost authority, communications, evidence, and physical/partly irreversible effects. It demonstrates more horizontal concepts than a simple refund approval.

Alternatives:

| Demo | Strength | Weakness | Decision |
|---|---|---|---|
| Customer support refund | Familiar, financial threshold, approval | Crowded demo category; fewer dependency/physical-effect examples | Add later as a small second adapter |
| IT operations/deployment | High stakes, rich ordering/retry/verification story | Safe reproduction and credentials are complex; may look DevOps-specific | Small Phase 7 proof of generality, not first vertical |
| HR onboarding/offboarding | Identity, access, multi-system partial failure | Sensitive data and real IdP integration burden | Strong future enterprise demo |
| Procurement | Multi-step approvals, financial and vendor constraints | More domain setup; overlaps workflow suites | Strong design-partner vertical |
| Property Operations | Broad failure taxonomy, intuitive, safely simulated | Buyer may perceive niche | Keep, while narrating horizontal primitives |

## 15. Demo acceptance gates

Phase 1 is accepted when the same narrow faulty plan produces an incorrect “successful” direct result and a detected/corrected protected result with a visible safe change set and basic timeline.

Phase 2 is accepted when the preview and exact-digest decision path are convincing to developers/investors and the safe-plan/friction report meets its stated hypotheses or explains failures.

The full Phase 6 demo is accepted only if:

The demo is convincing only if:

- the same serialized plan drives both paths;
- failure seeds are deterministic and tests reproduce them;
- the direct path has successful/ambiguous API results but wrong business state;
- the protected path prevents all five named unsafe outcomes;
- timeout-after-success results in exactly one effect;
- one safe compensation and one explicitly non-compensable residual are demonstrated;
- verifiers query external state rather than execution responses;
- event mutation breaks hash-chain/final-digest validation; offline signature verification is required only if Phase 8 enables signing;
- no property import exists in generic packages.

## 16. Phase 7 IT Operations generality proof

The deliberately small second vertical rotates a production-like secret:

1. create a new secret version;
2. update dependent service configuration;
3. restart the service once;
4. verify service health with the new secret;
5. revoke the old secret only after verification.

Seeded failures include early old-secret revocation, restart before configuration update, duplicate restart, successful deployment response with failed health verification, and partial rotation. It must reuse Phase 5 intent/action/change-set, policy, idempotency, reconciliation, compensation/irreversibility, and verifier contracts without adding IT concepts to generic core. Cross-vertical conformance failure sends the contract back for revision before Phase 8.
