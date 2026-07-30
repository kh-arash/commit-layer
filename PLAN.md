# CommitLayer implementation plan

Status: **Phases 1–8 approved; 0.9 release-readiness stabilization implemented; Phase 9 not authorized**

Product decision: **CONDITIONAL GO**

Authority: this file is the dependency-ordered roadmap and backlog. Each phase stops for explicit approval.

## Operating protocol

- Execute Phase 0 only after the revised plan is approved; do not begin Phase 1 until Phase 0 produces an approved GO/CONDITIONAL GO.
- Before implementation, expand only the approved phase into reviewable tasks and reread this plan.
- After a phase, record exact validation results, metric results, and deviations; update its status; stop.
- Every phase leaves a runnable or independently reviewable result.
- Do not pull later infrastructure forward unless a documented phase acceptance risk requires it and the user approves the change.
- Generality is an architectural constraint until Phase 7 demonstrates cross-vertical reuse.

## Preserved architecture decisions

- Modular monolith; explicit SDK plus API service; no transparent proxy/MCP gateway in the MVP.
- PostgreSQL is the durable source of truth beginning in Phase 3.
- PostgreSQL state transitions, outbox, and worker precede Temporal; no RabbitMQ without independent-consumer/fan-out evidence.
- Deterministic policy is authoritative; LLM output is advisory and cannot authorize, verify, compensate, or sign.
- Connector authors define explicit semantics; declarations are structurally validated but not assumed semantically proven.
- Approvals bind to an exact immutable plan/change-set digest.
- Idempotency plus reconciliation handles timeout after possible external success.
- No universal rollback; irreversible effects and unknown outcomes are explicit.
- Property Operations and IT Operations remain outside generic core.
- Append-only audit and OpenTelemetry integration; CommitLayer is not an observability platform.
- Connector-specific outcome verification; no magical generalized verifier.

## Cross-phase invariants and metrics

Always assert:

- no irreversible action runs before required gates pass;
- an approval applies only to the exact digest;
- one logical action produces at most one confirmed external effect;
- unknown effects block unsafe dependent actions;
- VERIFIED requires explicit registered-verifier success;
- generic core never imports a vertical package.

Measure as capabilities appear:

- safe-plan pass and false-block rates;
- unnecessary approval, warning, and manual-review rates;
- median/p95 preflight latency and commit overhead;
- action/verifier implementation time and policy authoring size/concepts;
- unknown-effect, reconciliation-success, compensation-success, and verification-failure rates.

Early hypotheses, not promises: all unsafe seeds are detected/contained; at least 95% of safe seeds pass; low-risk/read-only work does not require approval; after Phase 5 a simple action plus verifier takes under one hour for an SDK-aware developer.

## Proposed validation commands

Established only when the relevant phase installs tooling:

```text
uv run ruff check .
uv run ruff format --check .
uv run mypy packages apps demo
uv run pytest
uv run python scripts/check_architecture.py
docker compose -f deploy/compose/compose.yaml config
```

Frontend commands are added only when a frontend exists. Kubernetes, Temporal, RabbitMQ, and Redis commands are absent from MVP validation.

---

## Phase 0 — Product and competitive validation

Status: [~] in progress — external interviews and hands-on product evidence remain open

### Goal

Validate that the whole-plan transaction wedge is not adequately served and decide GO, CONDITIONAL GO, or NO-GO.

### Rationale

Several products claim policy, approvals, source-of-record verification, and signed evidence. Feature-list differentiation is unsafe without hands-on validation.

### Scope

- Interview at least five relevant teams, including two with action-taking agents in or near production.
- Install/trial or deeply inspect Zroky, Invariant, Daylite, framework-native HITL, and an OPA/workflow combination where access permits.
- Update the operational matrix with product version, test procedure, observed evidence, source, ambiguity, and access date.
- Validate the smallest action, verifier, and policy authoring models on paper or throwaway non-production probes.
- Refine wedge, safe claims, buyer, ROI metric, and explicit kill criteria.

### Non-goals

- Repository scaffold, production code, dependencies, connectors, hosted infrastructure, or Phase 1 execution.

### Expected files/modules

- Updates to existing planning documents only; accepted ADR files and `AGENTS.md` wait for Phase 1 approval.

### Database changes

- None.

### API changes

- None.

### UI changes

- None.

### Security considerations

- Validate that protected credentials/network paths can be withheld from the agent; otherwise label the product advisory.
- Resolve trusted versus customer-supplied connectors and the early receipt trust boundary.

### Tests and measurements

- Operational competitor matrix; interview synthesis; paper tests for plan mutation and timeout ambiguity.
- Record time/concepts required to express one action, policy, and verifier with the proposed minimal contracts.

### Validation commands

- Markdown/reference/link review; `git diff --check` only after a repository exists.

### Acceptance criteria

- Two design partners rank cross-action correctness/outcome verification as material and inadequately handled.
- Hands-on evidence identifies a demonstrable gap or the decision is NO-GO/reposition.
- Compact action/verifier contracts express the first vertical without property fields in generic types.
- Safe public claims and kill criteria are explicit.

### Definition of done

- Product owner explicitly approves GO/CONDITIONAL GO/NO-GO and the first implementation phase.

### Risks

- Confirmation bias, inaccessible private editions, aspirational interviewees, and vendor claims mistaken for observed behavior.

### Rollback/recovery

- Stop, narrow to an open connector/verification library, or reposition; no implementation sunk cost.

### Dependencies

- Revised planning package approval.

### Progress record (2026-07-27)

Phase 0 was executed only as research, contract paper probes, and planning-document updates. No repository scaffold, dependency, application code, connector, database, UI, or infrastructure was introduced.

| Backlog item | Result | Status |
|---|---|---|
| VAL-01 | Official product pages, documentation, repositories, and release pages were re-inspected; the operational matrix now records version/edition, procedure, observed published evidence, ambiguity, and access date. No authenticated vendor trial or local installation was performed. | Partial — hands-on evidence remains open |
| VAL-02 | Existing wedge, safe claims, buyer, ROI metrics, and kill criteria were rechecked. No external team interviews were available in this repository or execution environment. | Blocked on 5 interviews, including 2 qualifying action-taking-agent teams |
| VAL-03 | The existing minimal action, verifier, and policy shapes were exercised on paper against the first Property Operations workflow and the two required ambiguity cases below. | Paper probe passed provisionally; backlog completion still depends on VAL-02 |

#### Contract probe

The following existing concepts were sufficient; no new generic abstraction was required:

- `Action`: identity/version, semantic type, connector reference, actor reference, generic target, type-specific input, dependencies, preconditions, declared effects, risk/effect metadata, idempotency declaration, required evidence, and expected verifier reference.
- `OutcomeVerifier`: versioned registration plus an expectation; it independently reads the source of record and returns an evidence-backed result.
- Policy: versioned intent, authority, complete action graph, observations, and projections in; deterministic decision, risk, and findings out.

Property-specific values remain inside the registered action input/target schema, adapter, policies, and verifier implementation. No `property_id`, `unit_id`, work-order field, vendor field, or tenant field is required by a generic type. The paper mapping used `work_order.create`, `vendor.dispatch`, and `tenant.notify`; the generic concepts needed were action, dependency, precondition, effect, idempotency, evidence, expectation, and policy finding. The formal paper pass was timed from 11:07 to 11:10 Europe/Istanbul (3 minutes), including the ambiguity checks and documentation of results.

#### Ambiguity probes

- **Plan mutation after approval:** changing the vendor, target, action input, cost, dependency, connector/schema version, policy bundle, or observed-state basis produces a new plan/change-set digest. The earlier approval no longer authorizes execution. Result: expressible with immutable revisions and digest-bound approval; no new model required.
- **Timeout after external success:** a timed-out write response is not treated as failure or retried blindly. The connector reconciles using the stable idempotency identity and independent source-of-record state. A matched effect proceeds, confirmed absence permits a policy-governed retry, and an unknowable result stops for manual review. Result: expressible by the existing action idempotency metadata, connector reconciliation boundary, and separate verifier; actual provider behavior still requires a hands-on probe in a later Phase 0 session.

#### Acceptance status

| Criterion | Status | Evidence / remaining work |
|---|---|---|
| Two design partners rank cross-action correctness/outcome verification as material and inadequately handled | Not met | 0 of 5 required interviews and 0 of 2 qualifying design-partner confirmations are recorded |
| Hands-on evidence finds a demonstrable gap, or decision is NO-GO/reposition | Not met | Documentation inspection is not hands-on evidence; private/vendor trial access and an executable reference-stack comparison remain open |
| Compact action/verifier contracts express the first vertical without property fields in generic types | Met on paper | Contract and ambiguity probes above; implementation is intentionally deferred |
| Safe public claims and kill criteria are explicit | Met | `docs/PRODUCT_ASSESSMENT.md` sections 1, 2, and 4 and `docs/COMPETITIVE_ANALYSIS.md` sections 1-2 explicitly limit the claim and define stop/reposition signals |
| Product owner approves the decision and first implementation phase | Not met | Existing CONDITIONAL GO remains a recommendation; Phase 1 is not approved by this progress record |

**Phase decision:** incomplete. Retain the prior **CONDITIONAL GO** recommendation only as a hypothesis. Do not start Phase 1 until the interview, hands-on evidence, and explicit product-owner gates are satisfied.

---

## Phase 1 — Property Operations walking skeleton

Status: [x] approved on 2026-07-28

### Goal

Deliver the smallest end-to-end direct-versus-protected demonstration using a real vertical from the first implementation phase.

### Rationale

Build a thin vertical first, then extract reusable contracts from demonstrated needs. Avoid several phases of speculative generic infrastructure.

### Scope

- Initialize minimal Python workspace, architecture checker, accepted ADRs, and `AGENTS.md`.
- Implement only `Intent`, `Transaction`, `PlanRevision`, `Action`, `ActionDependency`, `PolicyFinding`, `ChangeSet`, and `AuditEvent`.
- Use the compact Intent Contract: goal, trusted actor, scope, allowed effects, constraints, required outcomes.
- Add a deterministic Property Operations seed and in-memory/fake adapter outside generic core.
- Implement duplicate-work-order walking skeleton: identical faulty plan for direct and protected paths, one or two trusted Python policies, safe proposed update, direct execution, and basic audit timeline/read-only view.
- Canonicalize and digest intent/plan/change set only as needed for stable comparison; no receipt signing.

### Non-goals

- PostgreSQL, worker/outbox, durable retries, compensation, verification framework, public SDK, LangGraph adapter, polished UI, receipt signature.

### Expected files/modules

```text
pyproject.toml
AGENTS.md
docs/adr/
packages/core/
packages/application/
demo/property-operations/{domain,adapter,scenario}/
apps/demo_cli/ or minimal read-only web view
tests/unit/
tests/e2e/walking_skeleton/
scripts/check_architecture.py
```

### Database changes

- None; deterministic in-memory stores only.

### API changes

- Minimal internal command/query interface; an HTTP API is optional and must not expand scope.

### UI changes

- CLI or simple read-only transaction view showing intent, proposed plan, finding, safe change set, audit events, and final state.

### Security considerations

- Trusted actor/authority is not supplied solely by the agent.
- Server/adapter derives effect meaning; agent cannot relabel a write as read-only.
- Protected path is the only write path in the protected comparison; direct path is explicitly unsafe/demo-only.

### Tests and measurements

- Safe no-duplicate plans pass; duplicate plans fail or produce a non-silent remediation revision.
- Direct duplicate creates wrong state despite apparent success; protected path leaves exactly one active work order.
- Compact intent field-source tests and prohibited transition/DAG tests.
- Architecture test rejects generic-to-property imports.
- Report safe pass, false block, warning, and unnecessary approval rates for the small seed corpus.

### Validation commands

- Common Python commands established by this phase plus one documented walking-skeleton command.

### Acceptance criteria

- Same serialized faulty plan drives direct and protected paths.
- Direct run reports success but produces a duplicate operational effect.
- Protected run detects conflict, blocks or proposes a safe new revision, displays the safe change set, and produces correct state.
- At least 95% of seeded safe plans pass as a hypothesis; any miss is analyzed rather than hidden.
- No property import appears in generic core.

### Definition of done

- A reviewer can run and understand the comparison from a clean checkout; all checks pass; Phase 1 stops for approval.

### Risks

- Demo-specific shortcuts leak into core; walking skeleton masquerades as durable execution; remediation silently mutates a plan.

### Rollback/recovery

- Provisional interfaces are pre-public and may be refactored; keep scenario fixtures as behavioral evidence.

### Dependencies

- Phase 0 approved GO/CONDITIONAL GO.

### Progress record (2026-07-27)

The user’s explicit Phase 1 implementation instruction was treated as product-owner authorization of the existing CONDITIONAL GO. The unresolved Phase 0 interview and hands-on evidence risks remain recorded; they were not rewritten as completed.

**Product-owner risk acceptance (2026-07-27):** the explicit direction to implement Phase 1 deliberately accepted proceeding without the still-missing Phase 0 interviews and hands-on vendor evidence. This decision of record does not convert those missing results into satisfied evidence, and they remain open before Phase 2.

| Backlog item | Result | Status |
|---|---|---|
| WS-01 | Added the Python 3.12 `uv` workspace, architecture guard, accepted ADR records, `AGENTS.md`, and documented commands. | Complete |
| WS-02 | Implemented exactly `Intent`, `Transaction`, `PlanRevision`, `Action`, `ActionDependency`, `PolicyFinding`, `ChangeSet`, and `AuditEvent`, with trusted actor sourcing, stable comparison digests, immutable revisions, DAG checks, and guarded transitions. | Complete |
| WS-03 | Added the deterministic in-memory Property Operations seed with active work order `WO-41` and a narrow adapter outside generic packages. | Complete |
| WS-04 | The same serialized two-action faulty plan reports direct success with two active work orders; protected preflight emits `incident.one_active_work_order.v1`, proposes revision 2 and a visible change set, then leaves one active work order and one qualified dispatch. | Complete |
| WS-05 | A 20-plan safe corpus passed 20/20: 100% pass, 0% false block, 0% warning, and 0% unnecessary approval. | Complete |

#### Acceptance status

| Criterion | Result |
|---|---|
| Same serialized faulty plan drives both paths | Met; the end-to-end test and CLI report `same_serialized_faulty_plan: true` |
| Direct path reports success but creates a duplicate effect | Met; `reported_success: true` with active work orders `WO-41` and `WO-42` |
| Protected path detects, visibly revises, and leaves correct state | Met; original and replacement digests differ, the change set replaces create with update of `WO-41`, and final active-work-order count is 1 |
| At least 95% of seeded safe plans pass | Met; 20/20 (100%), with no misses to hide or analyze |
| Generic core contains no property import | Met; AST architecture check and unit test pass |
| Clean-checkout commands and comparison are understandable | Met by the documented Python 3.12 `uv` commands and read-only JSON CLI; final reviewer approval remains pending |

#### Review corrections (2026-07-28)

- Non-remediable or multi-finding policy denials now transition from `PREFLIGHTING` to `BLOCKED`, append `POLICY_BLOCKED`, and execute no protected action. Empty findings transition to `READY`; only the single exercised state-backed conflict receives the Phase 1 safe revision.
- Nested mappings and lists in entity JSON fields are recursively frozen, so immutable plans and artifacts cannot be changed through a nested reference.
- Plan, action-envelope, and connector-envelope deserialization rejects unknown fields instead of silently dropping them. Type-specific action `input` remains domain-owned.
- The redundant re-deserialization self-check was removed, and CLI output now labels the direct path `unsafe_demo_only: true`.
- Multi-conflict automatic remediation remains deferred; Phase 1 safely blocks it instead of partially rewriting a plan.

#### Validation results

- `uv lock --check`: passed; 14 packages resolved.
- `uv run ruff check .`: passed.
- `uv run ruff format --check .`: passed; 27 files formatted.
- `uv run mypy packages apps demo scripts tests`: passed; 25 source files.
- `uv run pytest`: passed; 17 tests.
- `uv run python scripts/check_architecture.py`: passed.
- `uv run python -m apps.demo_cli`: passed; direct active count 2, protected active count 1, safe pass rate 1.0.
- `git diff --check` and final Markdown/scope review are run after this status update.

#### Boundaries and deviations

- The expected `demo/property-operations` module is spelled `demo/property_operations` so it is an importable Python package; the architectural location and dependency direction are unchanged.
- The optional HTTP API was omitted in favor of the permitted read-only CLI.
- The final expected-outcome check is a narrow adapter-specific assertion, explicitly labeled as such; no generic verification framework or persisted `Verification` entity was introduced.
- No PostgreSQL, worker/outbox, durable retry/reconciliation, compensation, approval entity, public SDK, LangGraph adapter, frontend, receipt chain/signature, Docker, broker, Temporal, Redis, Kubernetes, or hosted infrastructure was added.

**Phase decision:** approved by explicit user direction on 2026-07-28. The same direction authorized Phase 2 and accepted proceeding while the recorded Phase 0 external-evidence gaps remain open.

---

## Phase 2 — Preflight, cross-action policies, and semantic change set

Status: [x] approved on 2026-07-28

### Goal

Turn the walking skeleton into a convincing preview-and-decision demo with measured safety and friction.

### Rationale

The core market proof should exist before durability, compensation, public SDK extraction, or a polished console.

### Scope

- Add current-state snapshots with version/freshness metadata.
- Generate immutable semantic change sets tied to intent and plan digests.
- Add duplicate/conflict, stale-resource, target, cross-action, and sequence policies.
- Add allow/deny/warn/approval-required results and minimal authenticated approval bound to the exact digest.
- Add human-readable preview for records, communications, financial/irreversible effects, assumptions, and unprojectable fields.
- Expand the early scenario to duplicate dispatch or stale tenant if needed to demonstrate cross-action/state-backed rules.
- Instrument preflight and decision-friction metrics.

### Non-goals

- Durable PostgreSQL worker, crash recovery, provider callbacks, compensation, formal verifier SDK, public framework adapters, signed receipts.

### Expected files/modules

```text
packages/application/{preflight,projection,approval}/
packages/policy-python/
demo/property-operations/{policies,snapshots}/
apps/read_only_transaction_view/
tests/{policy,preflight,e2e}/
```

### Database changes

- None required; persistence shapes are exercised in memory before Phase 3 migration design. Optional development storage cannot become the authoritative durable claim.

### API changes

- Provisional create-intent, submit-plan, preflight, get-change-set, approve/reject, and timeline interfaces.

### UI changes

- Minimal read-only transaction preview and approval control; no visual policy builder or broad management console.

### Security considerations

- Approval binds intent, plan, change-set, policy version, approver, and expiry.
- Any material plan/state/policy change invalidates approval.
- Policy errors on protected writes fail closed.

### Tests and measurements

- Safe/unsafe policy fixtures; false-block and approval-fatigue corpus.
- Plan mutation after approval, stale state between preflight/commit, stale tenant, duplicate work order/dispatch, and spending threshold.
- Measure safe pass, false-block, warning, unnecessary-approval, manual-review, and median/p95 preflight latency.

### Validation commands

- Common Python commands plus one command that produces direct/protected change-set comparison and metric report.

### Acceptance criteria

- A developer/investor can see original intent, full proposed plan, risks, safe change set, exact-digest approval, and corrected outcome.
- All seeded unsafe Phase 1/2 cases are detected or contained.
- At least 95% safe-seed pass hypothesis is met or a policy correction plan is accepted.
- Read-only/low-risk seeds receive no unnecessary approval.
- Preflight overhead is measured and does not dominate local scenario execution without an explicit explanation.

### Definition of done

- Convincing early demo and friction report are reviewed; provisional contracts remain explicitly non-public; stop for approval.

### Risks

- A system that blocks everything appears safe; projection overstates what can be simulated; approval UI hides exact details.

### Rollback/recovery

- Disable or revise offending policy versions; create new immutable plan/change-set revisions rather than editing approvals.

### Dependencies

- Phase 1 walking skeleton and behavioral fixtures.

### Progress record (2026-07-28)

The user explicitly approved Phase 1 and authorized Phase 2. That direction is the decision of record for proceeding while the Phase 0 interview and hands-on vendor evidence gaps remain open; those gaps were not rewritten as completed.

| Backlog item | Result | Status |
|---|---|---|
| PF-01 | Added immutable in-memory `StateSnapshot` records with connector/resource identity, version, observation/expiry timestamps, recursive immutability, stable digest, and honest unprojectable fields. Semantic projections bind intent, replacement plan, policy bundle, and snapshot digests. | Complete |
| PF-02 | Added trusted Property Operations rules for state-backed and within-plan duplicate dispatch, stale snapshots, current tenant, vendor qualification, intent scope, action sequence, spending denial/approval/warning, plus central policy-error fail-closed behavior. | Complete |
| PF-03 | Added immutable `Approval`, authenticated development identity context, role and separation-of-duty checks, exact intent/plan/change-set/policy/snapshot binding, expiry, rejection, and invalidation on plan, state, or policy change. | Complete |
| PF-04 | Added a human-readable read-only transaction view, a diverse 20-seed safe corpus, seven unsafe fixtures, decision-friction metrics, and median/p95 local preflight latency. | Complete |

#### Acceptance status

| Criterion | Result |
|---|---|
| Intent, full plan, risks, safe change set, approval, and corrected outcome are visible | Met by `apps.read_only_transaction_view`; the same submitted plan produces two work orders/two dispatches directly and one work order/one dispatch after protected remediation and approval |
| Every seeded Phase 1/2 unsafe case is detected or contained | Met; 7/7 cover duplicate work order/dispatch, stale tenant, unqualified vendor, out-of-scope target, bad sequence, stale snapshot, and policy runtime failure; state-backed duplicate dispatch has an additional regression test |
| Safe-seed pass rate is at least 95% | Met; 20/20 (100%) pass, with 0 false blocks |
| Read-only/low-risk work has no unnecessary approval | Met; 0/20 unnecessary approvals and an explicit low-risk read-only test |
| Preflight overhead is measured and explained | Met; a representative 27-sample local run measured 0.6261 ms median and 1.6615 ms p95. This in-memory number includes observation, policy, remediation, projection, and digest construction. It may dominate trivial in-memory writes because provider/network latency is intentionally absent |

#### Metric results

- Safe pass: 20/20 (100%).
- False blocks: 0/20 (0%).
- Warnings: 1/20 (5%), for the intentional near-delegated-limit seed.
- Unnecessary approvals: 0/20 (0%).
- Manual review: 2/27 (7.41%), both deliberate containment cases (stale state and policy failure).
- Unsafe detected or contained: 7/7 (100%).

#### Review corrections (2026-07-28)

- Spending policy and semantic preview now derive delegated limits and currency from the same captured authority snapshot; a non-default-limit regression test proves the connection. Intent constraints remain visible contract context and are explicitly non-authoritative for enforcement.
- Malformed supported remediation is converted to a visible fail-closed manual-review finding instead of escaping preflight, and both malformed evaluator return shapes are covered by regression tests.
- Corrected the Phase 1-2 range wording in `AGENTS.md`; no Phase 3 infrastructure or behavior was introduced.

#### Validation results

- `uv lock --check`: passed; 14 packages resolved.
- `uv run ruff check .`: passed.
- `uv run ruff format --check .`: passed.
- `uv run mypy packages apps demo scripts tests`: passed; 36 source files.
- `uv run pytest`: passed; 35 tests.
- `uv run python scripts/check_architecture.py`: passed.
- `uv run python -m apps.demo_cli`: retained Phase 1 behavior.
- `uv run python -m apps.read_only_transaction_view`: passed; emits the direct/protected preview and metric report.

#### Boundaries and deviations

- The expected importable directories use underscores: `packages/policy_python` and `demo/property_operations`.
- The provisional interfaces remain internal Python functions; no HTTP surface or public SDK was introduced.
- The approval control uses trusted development identity arguments and an in-memory artifact; OIDC and persistence remain deferred.
- The view is a human-readable CLI rather than React/Vite. A frontend toolchain would not improve the Phase 2 acceptance evidence enough to justify pulling it forward.
- The final outcome check remains an adapter-specific assertion and is labeled accordingly; no formal verifier contract was introduced.
- No PostgreSQL, worker/outbox, retries, callbacks, reconciliation, compensation, public connector SDK, LangGraph adapter, receipt chain/signature, Docker, broker, Temporal, Redis, Kubernetes, or hosted infrastructure was added.

**Phase decision:** approved by explicit user direction to start Phase 3 on 2026-07-28.

---

## Phase 3 — Reliable and idempotent execution

Status: [x] approved

### Goal

Persist and execute approved plans safely across retries, concurrency, callbacks, and ambiguous provider outcomes.

### Rationale

Reliable external effects—not policy syntax—are central to the differentiated wedge.

### Scope

- Add FastAPI modular-monolith API, PostgreSQL, SQLAlchemy/Alembic, durable state transitions, audit rows, and optimistic versions.
- Add PostgreSQL outbox/inbox and polling worker with leases, timeouts, retry classification, and stuck-work detection.
- Persist attempts and external effects with certainty `confirmed`, `probable`, `absent`, or `unknown`.
- Add stable logical idempotency keys, duplicate callback handling, and reconcile-before-retry.
- Implement timeout-after-external-success and worker-crash failure injection through the Property Operations adapter.
- Recheck state/preconditions at commit and delay unsafe dependent actions when effects are unknown.

### Non-goals

- RabbitMQ, Redis, Temporal, compensation, generalized verification, public connector SDK, public-key receipt signing.

### Expected files/modules

```text
apps/{api,worker}/
packages/persistence-postgres/
packages/application/execution/
deploy/compose/compose.yaml
demo/property-operations/network_adapter/
tests/{migration,integration,reliability}/
```

### Database changes

- Baseline workspace/actor/intent/transaction/plan/action/dependency/audit tables.
- Execution attempts, external effects, outbox, callback inbox, lease/due fields, uniqueness and lookup indexes.
- Only tables used through Phase 3; no compensation/verification/signing tables yet.

### API changes

- Durable intent/transaction/preflight/approval/commit/timeline resources and authenticated connector callbacks.
- All mutations require idempotency/workspace/expected revision context.

### UI changes

- Existing read-only view shows attempts, effect certainty, retries, and unknown/manual-review state.

### Security considerations

- Opaque credential handles, fixed endpoints, callback signature/freshness/dedup, server-derived workspace.
- A worker cannot execute a different digest; unknown writes halt unsafe dependents.

### Tests and measurements

- Timeout before and after success; reconciliation finds already-created effect.
- Same-key retry succeeds safely; different-key retry for the same logical action is rejected.
- Duplicate callback, stale ETag, two-worker commit, crash before/after provider call and local commit.
- Unknown external state and illegal dependent irreversible action.
- Measure commit overhead, unknown-effect percentage, and reconciliation success rate.

### Validation commands

- Common Python/Compose commands, Alembic upgrade/check, separate API/worker failure-injection suite.

### Acceptance criteria

- One logical action produces at most one confirmed external effect under retry/concurrency tests.
- Timeout-after-success reconciles without blind retry.
- Unknown outcome enters safe manual review and blocks unsafe dependents.
- Restarted worker resumes from durable state; duplicate callbacks are harmless.

### Definition of done

- Clean Compose environment reproduces reliability scenarios and metrics; operational recovery is documented; stop for approval.

### Risks

- Homegrown worker grows into a workflow engine; provider offers no reconciliation key/read; polling load becomes excessive.

### Rollback/recovery

- Stop leasing new work, drain/expire leases, retain durable unknown effects for audited manual recovery; outbox boundary permits later broker/Temporal adoption.

### Dependencies

- Phase 2 immutable decisions and provisional adapter behavior.

#### Implementation progress (2026-07-28)

- EX-01 complete: SQLAlchemy/Alembic persists only the Phase 3 workspace-scoped artifacts, audit, attempt/effect ledger, outbox, and callback inbox.
- EX-02 complete: the PostgreSQL polling worker leases with `FOR UPDATE SKIP LOCKED`, records attempts before calls, classifies bounded retries, and reconciles expired in-flight work.
- EX-03 complete: server-derived logical keys remain stable; confirmed effects are uniqueness-constrained; different commit keys are rejected; callback events are deduplicated.
- EX-04 complete: the network adapter injects timeout before/after success, crash before/after provider call, crash after local commit, unknown lookup, and a precondition race.

#### Acceptance results

- At-most-one confirmed effect: met under concurrent workers, stable-key retries, timeouts, and crash recovery.
- Timeout after success: met; reconciliation observes the dispatch and no blind retry occurs.
- Unknown containment: met; the transaction enters `MANUAL_REVIEW`, and the unsafe dependent remains pending without an attempt.
- Durable restart and duplicate callback: met; the restarted worker reconciles durable ambiguity, and duplicate authenticated callbacks are harmless.
- Commit-time provider preconditions are rechecked; a missing source work order enters manual review without a provider effect.
- A crash after the local commit does not repeat the confirmed action.
- Reconciled-absent retries stop after three attempts, and lease-owner fencing rejects a stale worker completion.

#### Metric results

- Representative Phase 3 commit overhead: 38.913193 ms in the final clean Compose scenario.
- Effects: 6 total; 5 confirmed and 1 unknown.
- Unknown-effect rate: 1/6 (16.67%), from the deliberate unknowable-provider fixture.
- Reconciliation successes: 2; timeout reconciliation success rate: 100% for the exercised ambiguity paths.
- Attempts: 6; the unsafe notification dependent had zero attempts.

#### Validation results

- `uv lock --check`: passed.
- Ruff lint/format: passed; 68 files formatted.
- Strict Mypy: passed; 65 source files.
- Host suite against PostgreSQL and the network provider: 48 tests passed. Clean Compose migration/API/reliability suite: 12 tests passed. One upstream Starlette test-client deprecation warning remains in the test harness.
- Clean Compose build, API/worker health, Alembic upgrade/model check, and the architecture guard passed.

#### Boundaries and deviations

- The provisional API combines durable transaction submission and deterministic preflight for this narrow vertical; no generalized public intent/preflight SDK was introduced.
- Confirmed transactions stop at `VERIFYING`; generalized verification belongs to Phase 4.
- Authenticated callbacks are deduplicated evidence and cannot replace server-derived action identity or authorization.
- Development headers and a Compose secret model trusted application context; production identity/secret management remains later hardening work.
- No broker, Temporal, compensation, generalized verifier, receipt/signing, public SDK, frontend framework, Kubernetes, or hosted infrastructure was introduced.

**Phase decision:** Phase 3 was explicitly approved on 2026-07-28; Phase 4 implementation is recorded below.

---

## Phase 4 — Compensation, irreversible effects, verification, and receipt digest

Status: [x] approved

### Goal

Contain partial failure, gate irreversible work, verify business outcomes synchronously, and create a hash-linked evidence receipt.

### Rationale

This completes the initial differentiated transaction chain without overstating rollback or overengineering independent signatures.

### Scope

- Add compensation contracts/actions and at least one Property Operations reservation cancellation.
- Execute compensation in dependency-aware reverse order with current-state preconditions and separate policy decisions.
- Gate irreversible notification/dispatch until prerequisites are known and approved.
- Add connector-authored synchronous verifier contracts and explicit verifier success/failure/disagreement.
- Add canonical event serialization, event hash, previous-event hash, and final transaction digest.
- Show residual irreversible/unknown effects and audited manual recovery.

### Non-goals

- Universal rollback, asynchronous verifier scheduler unless a concrete demo requires it, Ed25519, offline public verifier, external timestamping/notarization, blockchain.

### Expected files/modules

```text
packages/application/{compensation,verification,receipt}/
demo/property-operations/{compensators,verifiers}/
tests/{compensation,verification,receipt}/
```

### Database changes

- Compensation, verification, and receipt-digest records; audit previous/event hash fields.
- No signing-key metadata unless a validated requirement changes the ADR.

### API changes

- Compensation/verification triggers or internal commands, receipt/timeline reads, residual-effect representation.

### UI changes

- Read-only view labels reversible, compensable, irreversible, unknown, compensated, verified, and residual effects.

### Security considerations

- Compensators are not privileged undo shortcuts; they have semantics, preconditions, policy, idempotency, attempts, and verification.
- Initial digest does not resist an administrator who can replace both database evidence and digest; coverage text says so.

### Tests and measurements

- Partial failure before irreversible action, after compensable action, and after irreversible action.
- Successful/failed compensation, unsafe compensation race, unknown effect, verifier pass/fail/disagreement/stale evidence.
- Hash-chain mutation/reorder/truncation and final-digest golden tests.
- Measure compensation success and verification failure rates.

### Validation commands

- Common suites plus failure scenarios ending VERIFIED, COMPENSATED, and MANUAL_REVIEW; local digest validation rejects mutations.

### Acceptance criteria

- No irreversible action runs before all required gates.
- Compensation never produces a false “rolled back” claim and exposes residual effects.
- VERIFIED requires explicit synchronous verifier success.
- Event mutation breaks hash-chain/final-digest validation.
- No signing dependency or offline-signature claim appears in the early MVP.

### Definition of done

- Partial-failure demo and receipt coverage limitations are documented and reviewed; stop for approval.

### Risks

- Verifier trusts execute response; unsafe compensator worsens state; digest creates false assurance.

### Rollback/recovery

- Failed/unsafe compensation becomes durable MANUAL_REVIEW; new recovery actions append events rather than editing history.

### Dependencies

- Phase 3 attempt/effect ledger and reliable worker.

#### Implementation progress (2026-07-28)

- CV-01 complete: durable compensation requests select confirmed compensable effects, run in reverse dependency order, and give reservation cancellation its own policy, current-state precondition, stable key, lease, provider call, and post-call verification.
- CV-02 complete: the versioned Property Operations verifier reads source-of-record state independently of execute responses and persists pass, failure, disagreement, stale evidence, and read errors synchronously.
- CV-03 complete: every durable audit event is canonically hash-linked; terminal unsigned receipts cover pinned artifacts, effects, compensation, verifier evidence digests, residual effects, the chain head, and a final SHA-256 digest.
- The Property Operations plan now places a compensable vendor reservation before the irreversible tenant notification; deterministic preflight rejects a missing gate.

#### Acceptance results

- Irreversible gate: met; a notification without the reservation dependency is blocked before persistence/execution, and failed or unknown prerequisites do not release dependents.
- Honest compensation: met; successful cancellation ends `COMPENSATED` only with zero residuals, while consumed-reservation races, provider cancellation failures, and irreversible notification effects remain visible in durable `MANUAL_REVIEW`. No event or receipt claims universal rollback.
- Explicit verification: met; only a synchronous `passed` result produces `VERIFIED`. Failure, disagreement, stale evidence/deadline, and read error persist evidence and fail closed.
- Receipt integrity: met; local validation rejects event mutation, reordering, truncation, chain-head mismatch, and receipt-body mutation.
- Early trust boundary: met; there is no signing dependency or signature database column, the receipt reports `signature: null`, and documentation explicitly denies offline-signature and privileged-administrator resistance.

#### Metric results

- Representative Phase 4 compensation success rate: 2/2 (100%) across the before-irreversible and after-irreversible scenarios.
- Representative verification failure rate: 1/2 (50%), from the deliberate wrong-recipient fixture.
- Terminal scenario coverage: `VERIFIED`, `COMPENSATED`, and residual `MANUAL_REVIEW`; all three generated receipts passed local validation.

#### Validation results

- `uv lock --check`, Ruff lint/format, strict Mypy, architecture guard, and Phase 1/2 demos passed.
- Strict Mypy passed across 90 source files; Ruff format checked 93 files.
- Clean Compose reliability suite: 69 tests passed with one upstream FastAPI/Starlette test-client deprecation warning.
- Clean Compose build, Phase 3 and Phase 4 reports, provider/database health, Alembic upgrade, and Alembic model-drift check passed.

#### Review corrections (2026-07-29)

- API preflight now captures the policy snapshot from the live Property Operations provider and fails closed with HTTP 503 when observation is unavailable; a non-reset two-transaction regression proves later submissions see earlier provider effects.
- A concurrent confirmed-idempotency-key collision is contained inside a database savepoint: one effect remains confirmed, the loser records probable evidence and durable `MANUAL_REVIEW`, dependents stay blocked, and the worker process continues servicing later iterations.
- The durable Property Operations adapter now raises for unsupported semantic types before any provider read, so `property.work_order.create` cannot masquerade as an ordinary business-precondition failure.
- Four review regressions cover provider-backed preflight, unavailable observation, concurrent confirmed-key collision, and unsupported action handling. No Phase 5 abstraction or infrastructure was introduced.

#### Boundaries and deviations

- Compensation and verification remain narrow internal application ports exercised by Property Operations; no public SDK was extracted.
- Verification is synchronous; no scheduler, queue, broker, Temporal, Redis, or retry/compensation workflow engine was introduced.
- Receipts are hash-linked and unsigned. No Ed25519, key management, external timestamping, notarization, or offline verifier was introduced.
- The read view remains API/CLI based; no frontend framework or hosted infrastructure was added.

**Phase decision:** approved by the user on 2026-07-29. Phase 5 was explicitly authorized.

---

## Phase 5 — Generalize public platform contracts

Status: [x] approved

### Goal

Extract stable Python, connector, action-registration, verifier, and LangGraph contracts from the exercised Property Operations implementation.

### Rationale

Public abstractions should be earned by vertical usage rather than invented in advance.

### Scope

- Inventory provisional interfaces and extract the smallest Python SDK and REST client.
- Formalize connector/action manifests and `observe`, `project/preflight`, `execute`, `reconcile`, `compensate`, and `verify` hooks only where exercised.
- Add ergonomic action registration without hiding effect/idempotency/reversibility requirements.
- Add LangGraph protected-subplan and exact-digest interrupt/resume adapter.
- Create connector/verifier/policy conformance kit and compatibility/versioning rules.
- Remove accidental Property Operations leakage and prove the demo depends only on public contracts.

### Non-goals

- TypeScript/.NET SDKs, MCP proxy, broad framework support, connector marketplace, a second full vertical.

### Expected files/modules

```text
packages/{sdk-python,connector-sdk,adapter-langgraph}/
examples/{python-direct,langgraph,connector-template}/
tests/{contract,conformance,architecture}/
```

### Database changes

- Connector/agent provenance fields only if exercised public contracts require them; no speculative connector registry persistence.

### API changes

- Stabilize existing REST resources and OpenAPI compatibility; avoid new lifecycle endpoints unless conformance exposes a gap.

### UI changes

- None beyond showing framework/connector/version provenance already captured.

### Security considerations

- Agent process lacks protected connector credentials.
- SDK cannot forge approval, outcome, effect certainty, or receipt digest.
- Manifests declare semantics but do not prove them; conformance and observed state remain required.

### Tests and measurements

- SDK/OpenAPI contract tests; LangGraph interrupt/resume, duplicate resume, and plan-change invalidation.
- Connector timeout/idempotency/reconciliation/compensation/verifier conformance.
- Architecture test confirms no property import in generic packages.
- Have an SDK-aware developer add one simple action/verifier; record elapsed time, concepts/lines, and friction. Target under one hour is a hypothesis.

### Validation commands

- Common commands plus clean-environment package install and direct/LangGraph/conformance examples.

### Acceptance criteria

- Property demo runs entirely through public contracts with no generic-core edit.
- Public hook surface contains no unused speculative hook required solely by the original architecture sketch.
- A simple action/verifier meets or yields a concrete correction to the one-hour friction hypothesis.
- LangGraph restart/resume cannot duplicate effects or change an approved plan.

### Definition of done

- Public API compatibility policy, quick start, connector guide, and conformance kit are reviewed; stop for approval.

### Risks

- Extraction merely renames demo code; decorator obscures safety metadata; public compatibility freezes a poor shape.

### Rollback/recovery

- Keep pre-1.0 contract versions and explicit deprecation; behavior fixtures protect proven semantics during refactor.

### Dependencies

- Phases 1–4 exercised vertical and reliability behavior.

#### Implementation progress (2026-07-29)

- PC-01 complete: `packages.connector_sdk` now exposes immutable, versioned connector, action, compensation, and verifier manifests plus only the seven exercised hooks: observe, preflight, project, execute, reconcile, compensate, and verify.
- PC-02 complete: `packages.sdk_python` provides an asynchronous resource client over the existing `/v1` lifecycle. Trusted workspace/actor context, optimistic versions, idempotency keys, and exact plan digests remain explicit.
- PC-03 complete: `packages.adapter_langgraph` checkpoints the submitted plan and server plan/change-set digests before interrupting. Resume re-reads CommitLayer, treats graph input as non-authoritative, and uses the same commit idempotency key.
- PC-04 complete: Property Operations registers its observer, preflight, projection, action, reconciliation, reservation compensation, and outcome verifier implementations through the public registry. Generic public packages have no vertical imports.
- PC-05 complete: stable REST operation IDs, public compatibility policy, quick start, connector guide, direct/LangGraph/template examples, and reusable conformance helpers are covered by contract, conformance, architecture, and live integration tests.

#### Acceptance results

- Public-contract demo: met; the Property API and Phase 4 report compose execution, compensation, and verification through `ConnectorRegistry`, with no generic-core edit.
- Minimal hook surface: met; there is no public prepare, scheduler, secret-fetch, broker, or marketplace hook.
- Extension friction: met provisionally; the instrumented ticket action/verifier exercise took 64 seconds and 154 physical lines. `docs/PHASE5_FRICTION.md` records concepts, limitations, and the need for an independent human real-provider follow-up.
- LangGraph safety: met; changed submissions or plan/change-set digest substitutions fail closed, graph resume cannot forge approval, and duplicate resume produced one create and one commit.
- Compatibility baseline: met; the `0.5.0` pre-1.0 policy and tested OpenAPI operation IDs define explicit compatibility and deprecation rules.

#### Validation results

- `uv lock --check`, Ruff lint, and Ruff format passed; 114 files were format checked.
- Strict Mypy passed across 111 source files.
- Host suite: 54 passed, 27 expected provider/database skips, and one upstream FastAPI/Starlette test-client deprecation warning.
- Clean Compose reliability suite: 81 tests passed with the same upstream warning.
- Architecture guard, isolated package install, Phase 1/2 demos, and direct, connector-template, and real LangGraph examples passed.
- Clean Compose build, Phase 3/4 reports, PostgreSQL/provider health, Alembic upgrade, and Alembic model-drift check passed.

#### Boundaries and deviations

- No database migration or lifecycle endpoint was needed; existing REST resources were stabilized with explicit operation IDs.
- No TypeScript/.NET SDK, MCP proxy, marketplace, second vertical, signing, offline verifier, asynchronous scheduler, broker, Temporal, Redis, frontend framework, Kubernetes, or hosted infrastructure was added.
- Durable `property.work_order.create` remains intentionally unsupported; Phase 5 did not invent provider semantics to broaden the walking skeleton.

**Phase decision:** approved by the user. Phase 6 was explicitly authorized.

---

## Phase 6 — Complete Property Operations reference demo

Status: [x] approved on 2026-07-29; external design-partner evidence remains open

### Goal

Deliver the full three-scenario reference benchmark in investor narrative and developer technical modes.

### Rationale

The early demo proves the wedge; the full demo proves failure containment, approvals, compensation, verification, and evidence coherently.

### Scope

- Complete seeded Property Operations API/state, faulty agent, reset/replay, and fault injector.
- Scenario 1: duplicate work order plus duplicate dispatch.
- Scenario 2: stale tenant plus incorrect notification.
- Scenario 3: spending-authority violation plus partial execution failure.
- Include timeline, semantic change set, findings, exact-digest approval, retries/reconciliation, compensation/residuals, synchronous verification, and final receipt digest.
- Provide investor narrative mode and developer technical mode using the same serialized plans/results.
- Report safety, friction, latency, unknown-effect, reconciliation, compensation, and verification metrics.

### Non-goals

- Real property SaaS/payment, production tenant communication, public-key signing, broad console administration.

### Expected files/modules

```text
demo/property-operations/{api,seed,agent,scenarios,faults}/
tests/e2e/property_operations/
examples/receipts/
docs/demo/
```

### Database changes

- Separate demo-domain migrations/database; no property tables in CommitLayer persistence.

### API changes

- Demo-only property endpoints; no property endpoints in generic CommitLayer API.

### UI changes

- Clear scenario selector and read-only comparison/timeline; polish is subordinate to causal clarity.

### Security considerations

- Synthetic data; demo reset/failure controls refuse non-demo targets; agent lacks protected-write credential.
- Untrusted rendered content is escaped and exact recipients/amounts/IDs are shown.

### Tests and measurements

- All direct/protected scenario pairs, deterministic reset, safe-plan corpus, and every Phase 3/4 failure class.
- Duplicate create/dispatch, stale tenant, spending limit, plan mutation, stale commit state, illegal idempotency key, failed compensation, verifier disagreement.
- Produce versioned benchmark report for all required metrics.

### Validation commands

- Common/Compose/browser or CLI demo commands; one command runs the full benchmark and writes machine-readable results.

### Acceptance criteria

- Identical plans drive direct/protected comparisons; direct APIs can appear successful while business invariants fail.
- Protected paths detect/contain all five named unsafe outcomes without blocking the safe corpus beyond the accepted threshold.
- At least one VERIFIED, one corrected/BLOCKED, and one COMPENSATED or MANUAL_REVIEW outcome is clear.
- Receipt digest detects event mutation; no signature claim is made unless separately approved later.

### Definition of done

- Two design partners can understand the narrative and inspect the technical evidence; stop for approval and generality test.

### Risks

- Shared-state cheating, hard-coded core property rules, demo complexity hiding the wedge, metrics tuned to fixtures.

### Rollback/recovery

- If the demo is not differentiated, stop platform expansion or publish only useful SDK/conformance components.

### Dependencies

- Phase 5 public contracts and Phases 3–4 reliability/evidence.

#### Implementation progress (2026-07-29)

- PD-01 complete: three deterministic direct/protected scenario pairs reset the same seeded provider state and execute the same serialized plan for duplicate work order/dispatch, former-tenant notification, and over-authority spend with partial failure.
- PD-02 complete: demo-only reset and fault controls require a separate control credential; unsafe direct writes require a direct credential; protected connector writes require a connector credential that the faulty agent never receives.
- PD-03 complete: protected runs expose preflight findings, immutable remediation revisions and change sets, exact-digest approval where required, durable execution/reconciliation, compensation or synchronous verification, timeline events, and unsigned receipt validation.
- PD-04 complete: investor and developer CLI modes render the same versioned benchmark result, support a scenario selector, and write the machine-readable report plus one receipt per scenario under `artifacts/`.
- PD-05 complete: the report combines the established safe-plan corpus and Phase 3/4 reliability measures with scenario safety, terminal outcome, reconciliation, compensation, verification, and receipt-integrity evidence.
- PD-06 complete: post-review hardening documents the application's connector-SDK compatibility dependency, validates raw list-valued required schemas fail closed, and shares one residual-effect formula between live views and receipt summaries while preserving their intentionally different eligible-state sets.

#### Acceptance results

- Identical comparisons: met; every pair receives the same canonical serialized plan after an explicit provider reset.
- Unsafe-outcome containment: met in the deterministic benchmark; all five named outcomes are reproduced by the direct path and contained by the protected path, while the established safe corpus remains at 100%.
- Terminal coverage: met; the protected scenarios end `VERIFIED`, `VERIFIED`, and `COMPENSATED`, and visible remediation corrects both unsafe plan proposals before execution.
- Receipt integrity: met; all three unsigned receipts validate and a deliberate event mutation is rejected. No public-key signature or offline-verification claim is made.
- Design-partner comprehension: open; this external review cannot be self-certified by repository tests.

#### Validation results

- `uv lock --check`, Ruff lint, and Ruff format passed; 128 files were format checked.
- Strict Mypy passed across 124 source files. The architecture boundary check and isolated public-package import passed.
- Host suite: 64 passed, 29 expected provider/database skips, and one upstream FastAPI/Starlette test-client deprecation warning.
- Clean Compose reliability suite: 93 tests passed with the same upstream warning.
- Phase 1/2 examples, Phase 3/4 Compose reports, public SDK/connector/LangGraph examples, clean Compose build, PostgreSQL/provider health, Alembic upgrade, and Alembic model-drift check passed.
- The one-command Phase 6 Compose run wrote one versioned benchmark, one investor report, and three unsigned receipts. It measured 5/5 named outcomes contained, 20/20 safe plans passed, 0 false blocks, one exact approval, two visible revisions, four reconciliation observations, 100% compensation success, and 100% receipt/mutation checks.

#### Boundaries and deviations

- The Phase 6 scenario selector is a CLI/read-only report rather than a frontend framework; causal clarity and the one-command benchmark were sufficient for the approved acceptance criteria.
- Fault configuration is trusted demo control state, not agent-supplied plan input. The provider refuses missing or incorrect demo/control/connector credentials.
- No generic property rules, property tables in CommitLayer persistence, real SaaS/payment integration, production communication, signing, asynchronous scheduler, broker, workflow engine, frontend framework, hosted infrastructure, or Phase 7 vertical was added.

**Phase decision:** approved by explicit user direction on 2026-07-29. The external two-design-partner comprehension evidence remains open and is not rewritten as complete.

---

## Phase 7 — Second-vertical proof of generality

Status: [x] approved on 2026-07-30

### Goal

Test the public contracts with a deliberately small, unrelated IT Operations secret-rotation workflow.

### Rationale

Package boundaries alone do not earn a general-platform claim.

### Scope

- Create new secret version, update dependent configuration, restart service once, verify health, then revoke old secret.
- Seed early revocation, wrong ordering, duplicate restart, deployment-success/health-failure, and partial rotation.
- Reuse Phase 5 intent/action/change-set/policy, idempotency/reconciliation, compensation/irreversibility, verifier, and receipt contracts.
- Record every contract change required by the second vertical and back-test Property Operations.

### Non-goals

- Real production secrets, full IT operations product, connector catalog, new workflow engine.

### Expected files/modules

```text
demo/it-operations/{adapter,scenario,seed}/
tests/e2e/it_operations/
tests/contract/cross_vertical/
```

### Database changes

- No generic schema change expected; any required change triggers architecture review. Vertical state remains separate.

### API changes

- No new generic lifecycle endpoint expected; additions require evidence that both verticals need them.

### UI changes

- Reuse the read-only transaction view with IT labels supplied by connector semantics.

### Security considerations

- Fake secrets only; old secret revocation is irreversible/high impact and must follow verified health.
- Generic code must not import IT concepts.

### Tests and measurements

- Cross-vertical conformance and all five seeded IT failures.
- Safe IT plans pass; duplicate restart is idempotent; health failure prevents revocation; unknown deployment state blocks unsafe dependents.
- Re-measure action/verifier/policy authoring friction and count generic contract changes.

### Validation commands

- Common suites plus one IT scenario command and combined cross-vertical conformance run.

### Acceptance criteria

- IT workflow uses public contracts without Property Operations code and without vertical concepts entering core.
- Old secret is never revoked before configuration, restart, and verifier success.
- Any generic contract change benefits or remains compatible with both verticals and is documented.
- Generality claim remains constrained to demonstrated patterns.

### Definition of done

- Cross-vertical architecture review passes or sends contracts back for correction; stop before release hardening.

### Risks

- Second vertical is too similar or too shallow; fake provider semantics fail to challenge contracts.

### Rollback/recovery

- Do not proceed to open-source release until reuse failures are resolved; the IT vertical may be discarded after producing contract evidence.

### Dependencies

- Phase 5 extraction and Phase 6 reference benchmark.

#### Implementation progress (2026-07-29)

- IT-01 complete: added a bounded `demo/it_operations` provider state, four action manifests, independent verifier, safe compensation boundary, deterministic policy, and read-only scenario runner using the Phase 5 public contracts.
- IT-02 complete: safe rotation is split into rotation/health-verification and separately preflighted revocation transactions. Policy and provider preconditions independently prevent early revocation.
- IT-03 complete: all five required unsafe seeds are covered. Duplicate restart creates a visible revision; health failure prevents revoke; unknown deployment blocks the dependent restart.
- IT-04 complete: cross-vertical conformance proves both manifests register against unchanged public contracts, and the architecture guard rejects imports between the two demo verticals.
- IT-05 complete: the report and `docs/demo/PHASE7_GENERALITY.md` record zero generic contract/schema/endpoint changes, technical authoring friction, constrained claims, and evidence limitations.

#### Acceptance results

- Public-contract reuse: met; IT Operations imports no Property Operations code and generic packages import neither vertical.
- Revocation safety: met in deterministic policy, provider preconditions, end-to-end state, and event-order assertions. The old version is never revoked before persisted health verification.
- Compatibility: met without a generic change. Property Operations remains the regression back-test in the complete suite.
- Generality claim: constrained to patterns demonstrated by two synthetic verticals; no universal platform or production-secret claim is made.
- External architecture/design-partner review: open; automated architecture and cross-vertical contract review pass, but external comprehension cannot be self-certified.

#### Validation results

- Focused Ruff and strict Mypy checks passed for the new vertical, CLI, architecture rule, and tests.
- Nine focused connector-conformance, cross-vertical, and architecture tests passed.
- The PostgreSQL-backed Phase 7 end-to-end test passed all six scenario outcomes, receipt validation, and the zero-contract-change ledger.
- Full README validation passed: dependency lock, Ruff over 138 files, strict Mypy over 134 source files, 70 host tests with 30 expected environment skips, 100 clean Compose tests, architecture/isolated-import/examples, Phase 1/2/3/4/6/7 demos, clean build, service health, Alembic upgrade, and zero schema drift. The one existing upstream FastAPI/Starlette deprecation warning remains.

#### Boundaries and deviations

- The expected `demo/it-operations` path is represented by importable Python path `demo/it_operations`.
- IT provider state is in-process deterministic memory; only CommitLayer control state is durable. No real secrets or production systems are used.
- The read-only IT view is a CLI JSON report with connector labels; no frontend framework was introduced.
- No generic entity, schema migration, endpoint, Property Operations implementation, signing, scheduler, broker, workflow engine, hosted infrastructure, or Phase 8 work was added.

**Phase decision:** implementation and automated cross-vertical review are complete. Stop for explicit user approval before Phase 8.

---

## Phase 8 — Security hardening and open-source release

Status: [x] approved on 2026-07-30; 0.9 release-readiness stabilization implemented

### Progress (2026-07-30)

- Stabilized the approved Phase 8 release without expanding Phase 9: generic injected API composition, explicit Property Operations bootstrap, `commitlayer.*` public namespace with temporary legacy re-exports, CPython 3.12–3.13 support, fail-closed runtime auth configuration, workspace/connector/purpose callback credentials, multi-stage containers, expanded CI, and repository/wheel hygiene gates.

- Implemented strict RS256 OIDC validation, trusted claim-to-context mapping, viewer/operator/approver/auditor RBAC, OIDC-capable Python SDK authentication, minimal `whoami`, and workspace-scoped audit export.
- Added transaction-local PostgreSQL workspace context, forced RLS across every tenant table, separate non-superuser/non-`BYPASSRLS` runtime and migration roles, callback workspace binding, request/action/open-transaction quotas, and negative isolation tests.
- Added allowlisted secret references and removed production credential fallbacks; added a fail-closed OPA REST proof using the AuthZEN request shape without replacing authoritative deterministic Python business policy.
- Added a clean self-hosted Compose topology, backup/restore/upgrade runbooks and scripts, Apache-2.0 packaging, contribution/security/compatibility policies, pinned security CI, CodeQL, dependency/secret/container gates, deterministic CycloneDX SBOM generation, GitHub OIDC-backed release attestations, and reproducible wheel verification.
- Recorded the ADR-012 decision to defer Ed25519 and offline receipt verification: no customer, compliance, external-verifier, or privileged-database threat trigger has been validated. Audit export and receipts remain explicitly hash-linked and unsigned.
- Connector isolation remains an honest boundary: only reviewed bundled deploy-time connectors are supported in-process. Arbitrary customer-uploaded connector/policy code and a claimed sandbox remain unsupported.
- Reviewer remediation replaced the nonexistent `FAILED` open-quota exemption with terminal `BLOCKED`; a PostgreSQL regression proves blocked transactions do not consume quota while ready transactions still do.
- Final 0.9 local validation passed: lock, Ruff, formatting, strict Mypy over 183 source files, architecture/security/hygiene gates, 94 host tests with 34 expected environment skips, 127 container-backed tests with one intentional no-Git-checkout skip, 25 host PostgreSQL integration/migration/security tests, Alembic zero drift, Phase 1/2/3/4/6/7 demos/examples, dependency audit with no known vulnerability, SBOM, isolated artifact imports, minimal runtime image inspection, and clean self-hosted backup/restore/upgrade rehearsal. The wheel rebuild is byte-identical at `sha256:267312fb20d33f85d2cdec586d045b16c93a9922939f264ebbd152f341fcf194`.
- CI-hosted CodeQL, Gitleaks, and container scan execution plus independent maintainer/security/product approval remain release-candidate gates; their workflows are implemented but this local session does not self-certify external CI or human review.

### Goal

Harden a self-hosted multi-workspace release and publish credible contracts, demos, security limits, and contribution paths.

### Rationale

Open source follows proven vertical reuse; tenant/security claims require enforcement, not schema fields alone.

### Scope

- OIDC integration, RBAC, forced PostgreSQL RLS, separate runtime/migration roles, quotas, secret-manager interface, backup/restore/upgrade runbooks.
- CI, signed release artifacts as appropriate, SBOM/provenance, packaging, Apache-2.0 license decision, contribution/security policies, compatibility docs.
- Threat-model validation and hardened connector isolation/sandboxing where trusted in-process code is insufficient.
- Decide receipt signing using validated triggers. If justified, add Ed25519/key rotation/offline verifier; otherwise document why hash-chain/digest remains the release behavior.
- Add OPA/AuthZEN adapter proof without making policy syntax the moat.

### Non-goals

- Managed control plane, SSO/SCIM catalog, Kubernetes, Temporal, RabbitMQ, TypeScript/.NET SDKs, guaranteed customer-uploaded connector sandbox.

### Expected files/modules

```text
packages/{auth-oidc,secrets,policy-opa}/
deploy/self-hosted/
docs/{security,operations,compatibility,contributing}/
CI/release configuration
optional packages/receipt-signing/
```

### Database changes

- RLS policies/roles/grants and quota/config records; signing-key history only if signing is approved.

### API changes

- OIDC subject mapping, RBAC, audit export, key discovery/verification only if signed receipts exist.

### UI changes

- Minimal authenticated workspace/role-aware views; no enterprise administration suite.

### Security considerations

- Complete `docs/SECURITY_MODEL.md` production controls and independent focused review.
- Cross-workspace isolation covers callbacks, idempotency, approvals, effects, evidence, receipts, and exports.

### Tests and measurements

- RLS/bypass, issuer/audience/expiry, quota/DoS, backup/restore, migration, dependency/container/secret scans.
- Receipt signature/wrong-key/rotation/offline tests only if signing exists.
- Clean self-host install, both vertical demos, conformance kit, and release artifact verification.

### Validation commands

- Common/release/security suites, SBOM generation, clean install, restore rehearsal, both vertical benchmarks.

### Acceptance criteria

- Runtime DB role cannot bypass RLS; missing workspace context denies.
- No critical/high security finding remains without explicit accepted risk.
- Smallest open-source release candidate includes core/API/worker, Python and connector SDKs, LangGraph adapter, conformance kit, Property demo, small IT proof, docs, and honest receipt coverage.
- Receipt signing is present only with documented customer/threat-model justification.

### Definition of done

- Maintainer/security/product release checklist passes and a release candidate is independently reproducible; stop for approval.

### Risks

- Premature support burden, false confidence from RLS/signatures, connector sandbox scope, license/branding delay.

### Rollback/recovery

- Keep release pre-1.0/private, support dedicated single-tenant deployment, or defer signing/sandbox features that lack a safe design.

### Dependencies

- Phase 7 cross-vertical gate and adoption evidence from the Phase 6 demo.

---

## Phase 9 — Hosted product readiness (traction-contingent)

Status: [ ] not approved; not guaranteed work

### Goal

Build only managed capabilities supported by real adoption, paying design partners, and explicit SLO/security requirements.

### Rationale

Hosted infrastructure must not distract from the connector/semantic wedge before demand is proven.

### Scope

- Managed multi-tenant control plane, SSO, quotas, billing, hosted approvals, production deployment/operations.
- Optional Temporal backend when long-running workflow/operator complexity meets ADR revisit conditions.
- Kubernetes only when HA/scaling/deployment evidence justifies it.
- Enterprise key management, retention/export, support tooling, and further SDKs based on paid demand.

### Non-goals

- Global deployment, all connectors/frameworks, RabbitMQ/Temporal/Kubernetes by default, or enterprise features without a committed buyer.

### Expected files/modules

- Determined by new hosted ADRs; do not pre-create.

### Database changes

- Provisioning, region, billing, and operations metadata only after requirements are approved.

### API changes

- Managed administration/billing/operations APIs only from validated workflows.

### UI changes

- Hosted approval and enterprise administration experiences defined by buyer roles.

### Security considerations

- Cloud threat model, KMS/HSM, incident response, vulnerability management, data classification, isolation testing, compliance evidence.

### Tests and measurements

- Load/soak/chaos, restore/failover, upgrade compatibility, isolation, SLO alerts, penetration review, unit economics/adoption metrics.

### Validation commands

- Defined with hosted topology, SLO, RPO, and RTO ADRs.

### Acceptance criteria

- Paying design partners, explicit service objectives, tested restore/failover, support ownership, and no weaker execution guarantees than self-hosted.

### Definition of done

- Hosted launch is separately approved by engineering, security, operations, and product.

### Risks

- Infrastructure and compliance cost exceed willingness to pay; hosted fork weakens open contracts.

### Rollback/recovery

- Pause hosted expansion and preserve a complete self-hosted product.

### Dependencies

- Phase 8 release plus traction and separate funding/approval.

---

## Milestone definitions

- **Smallest executable walking skeleton:** Phase 1 duplicate-work-order direct/protected comparison with compact intent, one plan graph, one or two deterministic policies, safe change set, direct execution, basic timeline, and correct protected state.
- **Earliest convincing demo:** Phase 2 adds snapshots, cross-action/stale-state rules, exact-digest approval, semantic preview, corrected result, and false-positive/friction metrics. It does not wait for PostgreSQL durability, the public SDK, compensation, signing, or a polished console.
- **Smallest complete transaction slice:** Phase 4 adds durable execution from Phase 3, compensation, irreversible gates, synchronous verification, hash-linked events, and final digest.
- **Smallest open-source release candidate:** Phase 8 core/API/worker, Python/connector SDKs, LangGraph adapter, conformance kit, complete Property Operations demo, small IT Operations proof, security controls, packaging, and documentation. Signing is included only if justified.

## Revised dependency graph

```mermaid
flowchart LR
    P0[0 Validate wedge] --> P1[1 Property walking skeleton]
    P1 --> P2[2 Preflight + change set]
    P2 --> P3[3 Durable execution]
    P3 --> P4[4 Compensate + verify + digest]
    P4 --> P5[5 Extract public contracts]
    P5 --> P6[6 Complete property demo]
    P6 --> P7[7 IT vertical proof]
    P7 --> P8[8 Security + OSS release]
    P8 --> P9[9 Hosted if traction]
```

## Dependency-ordered backlog

Every item is phase-scoped and requires explicit phase approval. Acceptance details are expanded only for the active phase.

| ID | Phase | Item | Depends on | Reviewable output / acceptance |
|---|---:|---|---|---|
| VAL-01 | 0 | Hands-on competitor validation | Plan approval | Operational matrix updated with version, source, trial status, procedure, evidence, ambiguity |
| VAL-02 | 0 | Design-partner interviews and kill decision | VAL-01 | Findings, refined wedge, safe claims, buyer/ROI, GO/CONDITIONAL GO/NO-GO |
| VAL-03 | 0 | Smallest contract probes | VAL-02 | Compact action/verifier/policy models express first workflow without property fields in generic types |
| WS-01 | 1 | Minimal repository and architecture guard | VAL-03 + Phase 1 approval | Tooling, ADRs, `AGENTS.md`, forbidden-import check pass |
| WS-02 | 1 | Compact intent and action graph | WS-01 | Only eight used entities; field authority and immutable revisions tested |
| WS-03 | 1 | In-memory Property Operations adapter/seed | WS-02 | Adapter outside core exposes one active-work-order workflow |
| WS-04 | 1 | Direct/protected duplicate demo | WS-03 | Same plan produces wrong direct and correct protected state with safe change set/timeline |
| WS-05 | 1 | Early safety/friction corpus | WS-04 | Unsafe detection and safe pass/false-block/warning/approval report |
| PF-01 | 2 | State snapshot and semantic projection | WS-05 | Versioned/fresh snapshot and honest unprojectable fields |
| PF-02 | 2 | Cross-action/stale/sequence policies | PF-01 | Duplicate dispatch, stale tenant, ordering fixtures pass |
| PF-03 | 2 | Exact-digest approval and preview | PF-02 | Mutation/expiry invalidates approval; minimal view shows exact semantic diff |
| PF-04 | 2 | Convincing demo benchmark | PF-03 | Safety/friction/preflight-latency report and reviewed narrative |
| EX-01 | 3 | PostgreSQL baseline and migrations | PF-04 | Only used durable tables migrate cleanly; workspace/version constraints pass |
| EX-02 | 3 | Outbox worker, attempts, effect ledger | EX-01 | Crash recovery, leases, certainty states, timeline pass |
| EX-03 | 3 | Idempotency/callback/reconciliation | EX-02 | Same-key retry safe; different-key logical retry denied; duplicate callback harmless |
| EX-04 | 3 | Timeout-after-success benchmark | EX-03 | Reconciliation finds one effect; unknown path blocks dependents; metrics emitted |
| CV-01 | 4 | Compensation and irreversible gates | EX-04 | Safe cancellation, failed compensation, residuals, and gate invariants pass |
| CV-02 | 4 | Synchronous verifier contract | CV-01 | Explicit pass/fail/disagreement; execute response alone cannot verify |
| CV-03 | 4 | Hash-linked receipt digest | CV-02 | Canonical chain/final digest detects mutation; no early signature claim |
| SDK-01 | 5 | Extract Python/API client | CV-03 | Property workflow uses stable client; compatibility tests pass |
| SDK-02 | 5 | Extract connector/action/verifier SDK | SDK-01 | Exercised hooks only; conformance kit covers reliability and verification |
| SDK-03 | 5 | LangGraph adapter | SDK-02 | Interrupt/resume binds digest and cannot duplicate effects |
| SDK-04 | 5 | Developer-friction study | SDK-03 | New simple action/verifier time and policy concepts/lines recorded |
| PROP-01 | 6 | Complete three Property scenarios | SDK-04 | All named failures direct/protected with seeded reset/fault injection |
| PROP-02 | 6 | Investor/developer modes and benchmark | PROP-01 | Same evidence supports clear narrative and technical inspection |
| GEN-01 | 7 | IT secret-rotation vertical | PROP-02 | Uses public contracts; all five IT failure seeds exercised |
| GEN-02 | 7 | Cross-vertical conformance review | GEN-01 | No vertical leakage; contract changes compatible and justified |
| OSS-01 | 8 | Tenant/auth/secret hardening | GEN-02 | Forced RLS/RBAC/OIDC/secret/backup tests pass |
| OSS-02 | 8 | Receipt-signing decision gate | GEN-02 | Customer/threat evidence decides defer or Ed25519/offline implementation |
| OSS-03 | 8 | CI, packaging, license, docs, security review | OSS-01 + OSS-02 | Reproducible release candidate and no unresolved critical/high findings |
| HOST-01 | 9 | Hosted product evidence gate | OSS-03 + traction | Paying partners, SLO/RPO/RTO, funding and explicit approval |
| HOST-02 | 9 | Managed topology implementation | HOST-01 | Hosted acceptance suite; Temporal/Kubernetes only with separate ADR evidence |

## Deliberately deferred

- Ed25519/offline receipt verification until an external-trust, compliance, or privileged-DB threat requirement is validated.
- Public SDK/connector contract stabilization until Phase 5 extraction from the real vertical.
- Asynchronous verification until a concrete provider requires it.
- MCP proxy, TypeScript/.NET SDKs, visual policy builder, customer-uploaded policy, and broad connector catalog.
- Redis, RabbitMQ, Temporal, Kubernetes, SSO/SCIM, billing, and managed HA until their phase evidence exists.

## Current repository observation

At final verification time the workspace contains a newly initialized Git repository with no commits, an untracked `.venv`, and the six planning documents. The previously observed empty `test.py` is no longer present. These Git/virtual-environment/test-file changes occurred outside this planning edit and were left untouched. There is still no application source scaffold, project dependency manifest, deployment configuration, test suite, CI, standalone ADR directory, or `AGENTS.md`. No implementation may be created until the relevant phase is explicitly approved.
