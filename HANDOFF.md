# CommitLayer project handoff

Last updated: 2026-07-29
Repository: `C:\Users\khosh\commit-layer2`
Branch: `master`
Base commit: `168a4ac feat: implement Phase 6 property operations benchmark`
Working tree: Phase 7 implementation is uncommitted; automated cross-vertical review passed and user approval is pending.

## 0. Current Phase 7 handoff — read this first

This section supersedes every older status statement retained below for historical context.

### Project goal and current architecture

CommitLayer is a transaction manager for agent-initiated business actions. It makes whole plans reviewable, applies deterministic policy to immutable plan revisions, executes accepted plans durably and idempotently, contains ambiguous or partial external effects, verifies business outcomes independently of execute responses, and emits hash-linked unsigned receipts.

The code remains a Python modular monolith around PostgreSQL. Generic contracts and behavior live in `packages/core`, `packages/application`, `packages/connector_sdk`, `packages/persistence_postgres`, `packages/sdk_python`, and `packages/adapter_langgraph`. Property Operations remains wholly under `demo/property_operations`. The Phase 7 proof adds a separate bounded `demo/it_operations` vertical with an in-memory fake provider; only CommitLayer control state is durable.

```text
Property Operations provider ---- public connector contracts ----+
                                                                |
IT Operations fake provider ---- public connector contracts ----+--> application lifecycle
                                                                       |
                                                               PostgreSQL + worker
                                                                       |
                                                    compensate / verify / receipt
```

The IT workflow is explicitly two stages: create/configure/restart, then independent health verification; only afterward may a newly submitted and preflighted irreversible revoke plan run. The architecture checker forbids either demo vertical from importing the other and continues to forbid generic packages from importing any demo code.

### Governance, decisions, and constraints

- Phases 1–6 are approved and committed. Phase 6 was approved by the user on 2026-07-29; its external two-design-partner evidence remains open.
- Phase 7 was explicitly authorized, is implemented, and has passed the full technical and automated cross-vertical review. It awaits user approval.
- Phase 8 and later are not authorized. Do not add signing, offline verification, security-release packaging, brokers, Temporal, Redis, Kubernetes, frontend frameworks, or hosted infrastructure.
- Never silently mutate a submitted plan. Duplicate restart remediation creates `PlanRevision` 2 and a visible `ChangeSet`.
- Actor/workspace identity comes from trusted application context, never an agent proposal.
- Ambiguous writes reconcile before retry. Unknown configuration blocks restart and reaches manual review.
- Compensation is a separate mitigating action and is refused when current service configuration makes disabling the new version unsafe.
- Verifier evidence comes from an independent provider-state read, not the execution response.
- Revocation is irreversible/high impact. Both deterministic policy and provider preconditions require config/runtime on the replacement, healthy state, and the matching independent-verification marker.
- Receipts remain SHA-256 hash-linked and unsigned with the Phase 4 trust limitations.
- Generality is claimed only for the deterministic DAG, policy, idempotency, reconciliation, compensation-boundary, verification, and receipt patterns demonstrated by two synthetic verticals.

### Completed Phase 7 work

- Added `demo/it_operations` with fake identifier-only state, four action manifests, provider idempotency/reconciliation, a current-state-checked compensator, independent verifier, deterministic policy, plan fixtures, preflight composition, and scenario report.
- Implemented safe rotation and all required seeds: early revocation, wrong ordering, duplicate restart, deployment-success/health-failure, and partial/unknown deployment.
- Added `apps/it_operations_demo` and Compose `phase7-demo` for one-command execution.
- Added IT connector conformance, cross-vertical contract reuse, architecture, and PostgreSQL-backed end-to-end coverage.
- Extended the architecture guard to reject Property-to-IT and IT-to-Property imports.
- Added `docs/demo/PHASE7_GENERALITY.md` with the claim boundary, safety design, seed results, contract-change ledger, friction record, and unresolved evidence.
- Updated README run/validation commands and Compose project/service wiring.
- Recorded zero generic model, application contract, database schema, REST endpoint, connector SDK, or Property Operations implementation changes.

### Current implementation status

Focused checks completed:

- Ruff and strict Mypy pass for all Phase 7 files.
- 9 focused conformance/cross-vertical/architecture tests pass.
- The PostgreSQL-backed Phase 7 end-to-end test passes.
- Safe rotation and revocation end `VERIFIED`, with event order proving health verification precedes revoke.
- Health failure ends `MANUAL_REVIEW` and leaves the old version active.
- Unknown deployment ends `MANUAL_REVIEW`, leaves restart `PENDING`, and leaves the old version active.
- All emitted receipts validate and the report records zero generic contract changes.

Every README validation command passed after the final public-hook wiring: dependency lock; Ruff over 138 files; strict Mypy over 134 source files; 70 host tests with 30 expected database/provider skips; architecture, isolated import, demos, and examples; clean Compose build; 100 live Compose tests; Phase 3/4/6/7 reports; PostgreSQL/provider health; Alembic upgrade and zero schema drift. The existing upstream FastAPI/Starlette deprecation warning is unchanged.

### Remaining tasks, ordered by priority

1. Review the cross-vertical claim, two-stage revocation gate, manual-review residuals, and zero-change contract ledger.
2. Obtain explicit user approval before committing (unless separately requested) or starting Phase 8.
3. Independently validate developer authoring time and design-partner comprehension; these external gaps cannot be self-certified.
4. Complete the older Phase 0 interview/competitor evidence and Phase 6 two-design-partner evidence backlogs.

### Known bugs, limitations, and technical debt

- IT provider state is deterministic in-memory state and is not durable across process restarts; it does not model concurrent administrators.
- No real secret manager, deployment system, configuration service, or health endpoint is integrated.
- Fake secret identifiers are used; no secret material or credential lifecycle is implemented.
- The health-verification marker is maintained by the bounded demo provider after the durable verifier result. A real connector would use independently durable provider evidence.
- Failed-health and unknown-deployment scenarios intentionally refuse unsafe compensation, producing visible residual effects and `MANUAL_REVIEW` rather than pretending rollback.
- Independent-team authoring time and external comprehension are unmeasured.
- Existing Phase 6 provider/demo limitations, polling-at-scale limitations, and the upstream FastAPI/Starlette deprecation warning remain.
- Receipts are unsigned and do not prove provider truth or resist replacement of both evidence and digest by a privileged administrator.

### Commands for running and testing

Run Phase 7:

```powershell
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
```

Focused cross-vertical checks:

```powershell
uv run pytest tests/conformance tests/contract/cross_vertical
uv run pytest tests/e2e/it_operations
uv run python scripts/check_architecture.py
```

The complete authoritative matrix is in `README.md`; every listed command is mandatory before reporting Phase 7 complete.

### Important files and responsibilities

| File | Responsibility |
|---|---|
| `PLAN.md` | Authoritative phase scope, progress, acceptance evidence, and authorization boundary |
| `AGENTS.md` | Package, identity, remediation, phase, and validation rules |
| `README.md` | Authoritative run and validation commands |
| `docs/demo/PHASE7_GENERALITY.md` | Phase 7 claim boundary, evidence, contract ledger, friction, and limitations |
| `demo/it_operations/connector.py` | Fake IT state, manifests, action behavior, reconciliation, compensation, verifier, registry |
| `demo/it_operations/plans.py` | Safe and unsafe canonical Phase 7 plan fixtures |
| `demo/it_operations/preflight.py` | IT intent, deterministic policies, visible duplicate-restart revision, change-set composition |
| `demo/it_operations/scenario.py` | Durable six-scenario runner, verification/compensation/receipt orchestration, report |
| `apps/it_operations_demo/__main__.py` | Phase 7 CLI composition root |
| `tests/conformance/test_it_operations_connector.py` | Manifest, idempotency, reconciliation, compensation, verifier conformance |
| `tests/contract/cross_vertical/test_contract_reuse.py` | Unchanged-contract reuse and two-stage policy proof |
| `tests/e2e/it_operations/test_phase7_scenarios.py` | PostgreSQL-backed Phase 7 acceptance |
| `scripts/check_architecture.py` | Generic and cross-vertical import boundary enforcement |
| `deploy/compose/compose.yaml` | PostgreSQL/provider and Phase 3/4/6/7 validation services |
| `packages/connector_sdk/contracts.py` | Unchanged public action/connector/compensation/verifier contracts |
| `packages/application/` | Unchanged generic lifecycle services reused by both verticals |
| `packages/persistence_postgres/` | Unchanged durable control/effect/evidence/receipt state |

### New-session instructions

Read this current section, then `AGENTS.md`, `PLAN.md` Phase 7, `README.md`, `docs/ARCHITECTURE.md`, `docs/demo/PHASE7_GENERALITY.md`, and ADR-003/004/005/006/007/008/010/011/012/013/014/015. Inspect Git status before editing. Preserve unrelated work. Treat the validation matrix as complete, review the Phase 7 evidence, and stop for explicit approval. Do not start Phase 8 or commit unless the user separately authorizes it.

---
## Historical handoff retained below

Last updated: 2026-07-28
Repository: `C:\Users\khosh\commit-layer2`
Branch: `master`
Base implementation commit: `46e5539 feat: implement Phase 1 walking skeleton` (Phase 2 changes are currently uncommitted)

## 0. Current Phase 2 update — read this first

This section supersedes any Phase 1-only status language retained later as historical context.

Current governance:

- Phase 1 was explicitly approved by the user on 2026-07-28.
- The same instruction explicitly authorized Phase 2 and accepted proceeding while the documented Phase 0 external interview and hands-on vendor evidence gaps remain open.
- Phase 2 is implemented and awaiting reviewer approval.
- Phase 3 and all later phases are not authorized.

Phase 2 architecture additions:

- Generic core now has ten exercised entities: the original eight plus immutable `StateSnapshot` and `Approval`.
- `packages/application/preflight.py` catches policy errors and malformed results, enforces snapshot freshness, and fails protected writes closed.
- `packages/application/projection.py` creates immutable change sets bound to intent, original/replacement plans, policy bundle, and snapshot digests.
- `packages/application/approval.py` creates authenticated in-memory approval artifacts and checks role, separation of duties, exact digests, policy version, snapshot versions, issue/expiry time, and rejection.
- `packages/policy_python` supplies deterministic decision precedence: deny > approval-required > warn > allow.
- Property-specific observation, projection, policy, remediation, and fixture logic remains under `demo/property_operations`.
- Spending enforcement and preview now read the same captured authority snapshot; intent constraints remain visible context rather than the enforcement source.
- Malformed evaluator results and malformed supported remediation both fail closed to visible manual-review findings, with regression coverage.
- `apps/read_only_transaction_view` renders the original intent, full submitted plan, risks, assumptions, unprojectable fields, safe semantic change set, exact-digest approval, corrected state, and benchmark metrics.

The primary Phase 2 demonstration submits one identical faulty three-action plan to both paths. The direct path reports success with two active work orders and two dispatches. Protected preflight observes versioned state, changes create to update `WO-41`, removes the duplicate dispatch in a new plan revision, requires a separate property-manager approval for the exact 525 USD plan, then finishes with one active work order and one qualified dispatch. The approver is `manager-22`; the trusted intent actor/proposer is `manager-14`.

Seed and metric status:

| Measurement | Result |
|---|---:|
| Safe corpus | 20 |
| Safe passed | 20 (100%) |
| False blocks | 0 (0%) |
| Warnings | 1 (5%; intentional near-limit seed) |
| Unnecessary approvals | 0 (0%) |
| Manual reviews | 2/27 (7.41%; stale state and policy failure) |
| Unsafe fixtures detected/contained | 7/7 (100%) |
| Representative preflight median | 0.6261 ms |
| Representative preflight p95 | 1.6615 ms |
| Tests | 35 passed |
| Mypy | 36 source files, no issues |

The seven benchmarked unsafe cases are duplicate work order plus duplicate dispatch, stale tenant, unqualified vendor, out-of-scope target, invalid sequence, stale snapshot, and policy runtime failure. Separate tests cover state-backed duplicate dispatch, plan mutation after approval, policy change, state change, approval expiry, underprivileged/self approval, and rejection.

Run the current demo:

```powershell
uv run python -m apps.read_only_transaction_view
```

Current remaining priority:

1. Review and explicitly accept or reject Phase 2.
2. Do not start Phase 3 without explicit approval.
3. If Phase 3 is approved, reread its plan and relevant ADRs before adding PostgreSQL, workers, attempts/effect ledger, idempotency, callbacks, reconciliation, or timeout-after-success behavior.
4. The Phase 0 external evidence gaps remain product risk and must not be marked complete without real evidence.

Current known limitations remain deliberate: all state, timelines, snapshots, and approvals are in memory; identity is a trusted development context rather than OIDC; the view is a CLI; action-input schemas remain vertical-owned; the final outcome check is adapter-specific rather than the deferred verifier framework; there is no durability, concurrency control, provider reconciliation, compensation, public SDK, receipt chain, signature, frontend framework, CI, or deployment configuration.

Important Phase 2 files:

| File | Responsibility |
|---|---|
| `packages/core/models.py` | Ten immutable entities, including Phase 2 snapshots and approvals |
| `packages/application/preflight.py` | Snapshot freshness and fail-closed policy execution |
| `packages/application/projection.py` | Digest-bound immutable semantic change sets |
| `packages/application/approval.py` | Authenticated exact-digest approval/rejection and invalidation |
| `packages/policy_python/__init__.py` | Deterministic policy decision precedence |
| `demo/property_operations/domain/policy.py` | Property-specific Phase 1/2 rules and visible remediation revisions |
| `demo/property_operations/domain/projection.py` | Records, communications, financial/irreversible effects, risks, assumptions, and unknowns |
| `demo/property_operations/scenario/phase2_demo.py` | Preflight orchestration, comparison, benchmark, and report rendering |
| `apps/read_only_transaction_view/` | Human-readable Phase 2 command |
| `tests/unit/test_phase2_preflight.py` | Policy, snapshots, corpus, latency, and containment tests |
| `tests/unit/test_phase2_approval.py` | Exact binding, identity/role, mutation, stale state, expiry, and rejection tests |
| `tests/e2e/test_phase2_demo.py` | End-to-end Phase 2 acceptance test |
## 1. Executive summary

CommitLayer is intended to become a framework-neutral transaction manager for agent-initiated business actions. Its narrow product hypothesis is that high-impact, multi-action agent plans need deterministic cross-action policy, reviewable semantic changes, controlled execution, reconciliation of ambiguous effects, independent outcome verification, and evidence-backed audit artifacts.

The repository currently implements only the Phase 1 Property Operations walking skeleton:

- The same deterministic two-action plan is submitted to an explicitly unsafe direct path and a protected path.
- The unsafe path reports success but creates a second active work order for the same incident.
- The protected path observes the existing work order, raises a deterministic policy finding, proposes a new immutable plan revision that updates the existing work order, displays a `ChangeSet`, executes the corrected in-memory plan, and checks the expected state.
- The CLI reports two active work orders after direct execution and one after protected execution.
- A 20-plan safe corpus passes 20/20 with no false blocks, warnings, or unnecessary approvals.

This is deliberately not a production transaction engine. It has no database, HTTP API, worker, durable retries, provider reconciliation, compensation, general verification framework, public SDK, frontend, receipt chain, signature, or hosted infrastructure.

## 2. Current phase and governance status

`PLAN.md` is the authoritative phase roadmap.

Current plan status:

- Product decision: **CONDITIONAL GO**.
- Phase 0: **in progress**. External validation is incomplete.
- Phase 1: **approved on 2026-07-28**.
- Phase 2: **implemented, awaiting reviewer approval**. Phase 3 and later are not approved.

Important gate history:

1. Phase 0 originally required five external interviews, including two teams with action-taking agents, hands-on competitor/reference-stack evidence, and explicit product-owner approval.
2. Those external evidence requirements were not completed.
3. The product owner explicitly instructed implementation of Phase 1 anyway.
4. `PLAN.md` records that instruction as deliberate risk acceptance, without pretending the missing Phase 0 evidence was satisfied.
5. The user explicitly accepted those remaining risks for Phase 2 on 2026-07-28; the missing evidence remains open and Phase 3 still requires separate approval.

Do not infer approval for a later phase from the existence of this handoff. A new session must read `PLAN.md`, identify the exact requested phase, and stop if that phase has not been explicitly approved.

## 3. Product goal and positioning

Recommended category:

> Transaction manager for agent-initiated business actions.

Current one-line positioning:

> CommitLayer makes multi-step agent actions reviewable before execution, reliable while committing, and verifiable afterward.

The defensible hypothesis is not generic tool-call authorization, approvals, guardrails, orchestration, or signed logging. Existing products already advertise much of that. The narrower proposed wedge is:

- whole-plan submission and immutable revisions;
- semantic change sets;
- deterministic cross-action business invariants;
- containment of partial and ambiguous external effects;
- connector-defined reconciliation and compensation;
- independent, evidence-backed multi-action outcome verification.

Safe claims:

- The current repository demonstrates only an in-memory duplicate-work-order walking skeleton.
- SHA-256 values in Phase 1 are stable comparison digests, not signed receipts or proof against a privileged database/service operator.
- The direct path is intentionally unsafe and is labeled `unsafe_demo_only: true`.
- CommitLayer can enforce a protected write only when the agent cannot bypass it with alternate credentials or network paths.
- “Transaction” does not mean a distributed ACID transaction or universal rollback.

Primary intended user and buyer:

- Primary user: senior AI application developer or platform engineer.
- Champion: security or reliability engineer responsible for agent controls and incident evidence.
- Economic buyer: engineering, platform, or security leader accountable for high-impact automation.

Initial ROI hypotheses:

- harmful side effects prevented per 1,000 proposed transactions;
- duplicate-effect rate;
- false-success rate;
- manual exception time;
- mean time to explain an agent incident.

## 4. Current architecture

### 4.1 Implemented architecture

The implementation is a small Python modular monolith:

```text
apps/demo_cli
        |
        v
demo/property_operations/scenario
        |
        +--> demo/property_operations/domain
        +--> demo/property_operations/adapter
        |
        v
packages/application
        |
        v
packages/core
```

Dependency rules:

- `packages/core` is the generic domain layer.
- `packages/application` contains generic application helpers and may depend on core.
- `demo/property_operations` contains every Property Operations concept and may depend inward on generic packages.
- `apps` may compose the vertical and generic packages.
- Generic packages must never import `demo`, `apps`, or a vertical package.
- `scripts/check_architecture.py` enforces the forbidden import direction with an AST scan.

There are ten generic entities exercised through Phase 2:

1. `Intent`
2. `Transaction`
3. `PlanRevision`
4. `Action`
5. `ActionDependency`
6. `PolicyFinding`
7. `ChangeSet`
8. `AuditEvent`
9. `StateSnapshot`
10. `Approval`

No Phase 3+ entities such as `ExecutionAttempt`, `ExternalEffect`, `Compensation`, `Verification`, or `Receipt` exist.

### 4.2 Runtime flow

The fixed Phase 1 scenario works as follows:

1. Build a compact intent. `actor_id` comes from trusted application context.
2. Serialize one deterministic plan containing:
   - `property.work_order.create`;
   - `property.vendor.dispatch`, dependent on the work-order action.
3. Deserialize the same plan separately for direct and protected transactions.
4. Direct execution:
   - creates `WO-42` even though seeded `WO-41` is already active;
   - dispatches the qualified vendor;
   - reports success;
   - leaves two active work orders.
5. Protected execution:
   - transitions `DRAFT -> PREFLIGHTING`;
   - runs deterministic Property Operations policies;
   - detects the existing active work order;
   - produces `incident.one_active_work_order.v1`;
   - proposes revision 2, changing create to update of `WO-41`;
   - emits a visible `ChangeSet`;
   - records the revision acceptance in the in-memory timeline;
   - transitions `READY -> EXECUTING -> VERIFYING`;
   - runs a narrow adapter-specific expected-outcome assertion;
   - finishes `VERIFIED` with one active work order and one qualified dispatch.

Policy handling is fail-closed:

- no findings: transition to `READY` and emit `POLICY_ALLOWED`;
- exactly one exercised state-backed duplicate finding: propose the safe revision;
- non-remediable or multiple findings: transition to `BLOCKED`, emit `POLICY_BLOCKED`, and execute no protected action.

The multi-finding behavior is intentionally conservative. Phase 1 does not attempt partial remediation.

### 4.3 Target architecture, not yet implemented

The accepted target remains an SDK plus control service around a modular monolith:

- submission API and Python SDK;
- application services and core domain;
- trusted deterministic policy runtime;
- registered connectors;
- PostgreSQL-backed executor, attempts, effect ledger, outbox, and worker;
- independent outcome verification;
- append-only audit timeline and later hash-linked receipt digest;
- simple React/Vite console;
- optional external policy decision points and identity systems.

This target is assembled only by the ordered phases. It is not permission to create those components early.

## 5. Important architecture decisions

The accepted ADRs are in `docs/adr/`. `docs/ARCHITECTURE.md` contains their full context, alternatives, consequences, and revisit criteria.

| ADR | Decision | Practical consequence now |
|---|---|---|
| ADR-001 | SDK plus control service, not transparent gateway | Phase 1 uses an internal command boundary; public API/SDK are deferred |
| ADR-002 | Trusted Python policy first | Policies are deterministic deploy-time code; no OPA or customer code |
| ADR-003 | PostgreSQL executor before Temporal | Phase 1 stays in memory; PostgreSQL arrives in Phase 3 |
| ADR-004 | No broker initially | No RabbitMQ/Redis streams; later work uses PostgreSQL outbox/polling |
| ADR-005 | Append-only audit, not event sourcing | Phase 1 timeline is in memory; durable hash linking waits until Phase 4 |
| ADR-006 | Modular monolith | Strong package boundaries without microservices |
| ADR-007 | Shared schema with workspace key and later RLS | No database yet; future persistence must include workspace scoping |
| ADR-008 | REST/OpenAPI before gRPC | HTTP is optional and was omitted from Phase 1 |
| ADR-009 | React/Vite before Next.js | Phase 1 uses a CLI; no frontend toolchain |
| ADR-010 | Versioned connector/verifier contracts | Current adapter is narrow and provisional; public extraction waits until Phase 5 |
| ADR-011 | LLMs are advisory | No model can authenticate, authorize, finally decide policy, verify, compensate, or sign |
| ADR-012 | Hash-linked digest before signatures | No receipt/signature claim in Phase 1; signing is conditional and much later |
| ADR-013 | Vertical walking skeleton first | Property Operations behavior precedes public abstraction |
| ADR-014 | Minimal Intent Contract | Only goal, trusted actor, scope, allowed effects, constraints, required outcomes |
| ADR-015 | Second vertical proves generality | IT Operations proof is deferred to Phase 7 |

## 6. Security and correctness constraints

These constraints must survive future changes:

- Actor identity is never accepted from the agent proposal.
- The agent cannot relabel a registered write as read-only.
- Unknown plan, action-envelope, and connector-envelope fields fail closed.
- Domain-specific action input remains the vertical’s responsibility until versioned schemas are added.
- Nested JSON stored in Phase 1 entities is recursively frozen.
- A submitted plan is never silently mutated.
- Remediation creates a higher `PlanRevision` with a different digest and a visible `ChangeSet`.
- Plan dependencies must form a DAG.
- Prohibited transaction state transitions raise an error.
- Non-remediable policy denials block rather than crash or execute.
- Generic packages cannot import Property Operations.
- The protected path is the only protected write path; direct execution is demo-only and unsafe.
- Comparison digests use canonical JSON plus SHA-256 but are not receipts or signatures.
- LLM output is never final authority.
- Later durable execution must reconcile a timeout after possible external success before retrying.
- Later `VERIFIED` results must be based on independent source-of-record checks, not write responses.

## 7. Completed work

### Phase 0 work completed

- Initial product assessment and positioning.
- Competitive/category analysis based on official public sources.
- Deep documentation inspection of Zroky, Invariant Guardrails, Daylite, LangGraph, OPA, and Temporal.
- Operational evidence matrix with versions, source dates, published behavior, and ambiguities.
- Paper probes for the minimal intent/action/verifier/policy concepts.
- Paper probes for plan mutation and timeout-after-success ambiguity.
- Buyer, ROI, safe-claim, and kill-criteria hypotheses.

Phase 0 work still missing:

- five external interviews;
- two qualifying action-taking-agent design-partner confirmations;
- hands-on vendor/reference-stack trials sufficient to establish a demonstrable gap;
- a final evidence-backed Phase 0 GO/CONDITIONAL GO/NO-GO decision.

### Phase 1 work completed

- Python 3.12+ `uv` project and lockfile.
- Ruff, Mypy, and Pytest configuration.
- `AGENTS.md` repository instructions.
- Fifteen accepted ADR files and ADR index.
- Exactly eight generic entities.
- Recursive immutability for entity JSON.
- Stable canonical comparison digests.
- Compact trusted-source intent construction.
- Strict plan/action/connector envelope parsing.
- DAG validation and transaction transition guards.
- In-memory Property Operations adapter and deterministic seed.
- Two Property Operations policies:
  - state-backed active-work-order conflict;
  - within-plan duplicate business effect.
- Fail-closed policy resolution with audited `BLOCKED` behavior.
- Safe revision and visible change set for the one exercised remediation.
- Direct/protected CLI comparison.
- Basic in-memory audit timeline.
- Adapter-specific expected-outcome check.
- Architecture guard and regression test.
- Unit and end-to-end test suite.
- Safe-corpus measurement.
- Independent review corrections:
  - non-remediable denial no longer crashes;
  - nested JSON is deeply immutable;
  - unknown action-envelope fields are rejected;
  - redundant plan self-check removed;
  - direct result explicitly labeled unsafe.

## 8. Phase 1 validation baseline (historical)

The following was the Phase 1 baseline. Current Phase 2 results are in section 0.

- Ruff lint: passed.
- Ruff format check: passed, 28 files.
- Mypy strict check: passed, 25 source files.
- Pytest: passed, 17 tests.
- Architecture checker: passed.
- Markdown/local-link review: passed, 25 Markdown files including this handoff.
- Whitespace diff checks: passed for tracked changes and this untracked handoff.

Scenario output:

| Measurement | Result |
|---|---:|
| Same serialized faulty plan | `true` |
| Direct reported success | `true` |
| Direct active work orders | 2 |
| Direct business outcome correct | `false` |
| Protected active work orders | 1 |
| Protected dispatches | 1 |
| Protected business outcome correct | `true` |
| Protected transaction state | `VERIFIED` |
| Safe corpus | 20 |
| Safe corpus passed | 20 |
| Safe pass rate | 100% |
| False-block rate | 0% |
| Warning rate | 0% |
| Unnecessary-approval rate | 0% |

The safe corpus currently repeats the same safe plan across deterministic seed IDs. It proves the current rule does not block that path; it is not yet a diverse policy-quality benchmark.

## 9. Remaining work, ordered by priority

### Completed governance record (historical)

1. Phase 1 was approved on 2026-07-28.
2. The user recorded explicit risk acceptance for Phase 2; Phase 0 evidence remains incomplete.
3. Phase 2 was explicitly authorized and is now implemented pending review.

### Completed Phase 2 backlog (historical)

Phase 2 goal: turn the walking skeleton into a convincing preview-and-decision demo with measured safety and friction.

Ordered Phase 2 backlog:

1. **PF-01 — State snapshot and semantic projection**
   - add in-memory current-state snapshots with version and freshness;
   - represent honest unprojectable fields;
   - tie projections to intent and plan digests.
2. **PF-02 — Cross-action, stale-state, target, and sequence policies**
   - duplicate dispatch;
   - stale tenant;
   - qualification/target checks;
   - action ordering;
   - fail-closed policy exceptions.
3. **PF-03 — Exact-digest approval and preview**
   - minimal authenticated approval;
   - bind intent, plan, change set, policy version, approver, and expiry;
   - invalidate on material plan/state/policy change;
   - show records, communications, financial/irreversible effects, assumptions, and unknowns.
4. **PF-04 — Convincing demo benchmark**
   - expand safe/unsafe fixtures;
   - report false block, warning, unnecessary approval, and manual review;
   - measure median/p95 preflight overhead;
   - document every miss instead of hiding it.

Phase 2 acceptance:

- original intent, full plan, risks, safe change set, exact-digest approval, and corrected outcome are visible;
- every seeded Phase 1/2 unsafe case is detected or contained;
- safe pass rate is at least 95%, or an accepted correction plan exists;
- read-only/low-risk cases get no unnecessary approval;
- preflight overhead is measured and explained.

Phase 2 non-goals:

- PostgreSQL worker;
- crash recovery;
- callbacks;
- compensation;
- formal verifier SDK;
- public framework adapters;
- signed receipts.

### Priority 2: later phases, strictly in plan order

1. Phase 3: PostgreSQL baseline, outbox worker, attempts/effect ledger, idempotency, callbacks, reconciliation, timeout-after-success benchmark.
2. Phase 4: compensation, irreversible gates, synchronous verifier contract, hash-linked receipt digest.
3. Phase 5: extract stable Python/API client, connector/action/verifier SDK, LangGraph adapter, developer-friction study.
4. Phase 6: complete all Property Operations scenarios and benchmark/narrative modes.
5. Phase 7: IT Operations secret-rotation vertical and cross-vertical conformance proof.
6. Phase 8: security hardening and open-source release; receipt signing only if its evidence gate is met.
7. Phase 9: hosted product only with paying-partner traction, explicit SLO/RPO/RTO, funding, and separate approval.

## 10. Known bugs, limitations, and technical debt

### Current limitations by design

- Everything is synchronous and in memory.
- Restarting the process loses transaction and audit state.
- There is no concurrency control.
- There is no persisted workspace/tenant boundary.
- There are no provider credentials or real external systems.
- There is no HTTP boundary or authentication mechanism.
- There is no approval entity or approval UI.
- There is no durable effect ledger.
- There is no retry or timeout reconciliation.
- There is no compensation.
- There is no formal registered verifier framework.
- There is no cryptographic receipt or signature.
- There is no telemetry, CI, packaging release, or deployment definition.

### Known technical debt

- Phase 2 remediates the exercised combined duplicate-work-order/duplicate-dispatch plan, but arbitrary multi-conflict remediation remains intentionally unsupported and blocks.
- `propose_safe_revision` supports only the single active-work-order conflict exercised by Phase 1.
- The Phase 2 safe corpus uses five shapes, but it is still a small deterministic fixture corpus rather than production policy-quality evidence.
- Policy execution errors and malformed policy results are caught by the Phase 2 preflight boundary and fail closed. Domain action-input schema validation remains vertical-owned and incomplete.
- Generic JSON fields use `Any`; strict versioned action-input schemas are not implemented.
- Unknown envelope fields are rejected, but domain-specific `input` contents are not validated against JSON Schema.
- The adapter’s dispatch selection behavior is intentionally simplistic and suitable only for the deterministic demo.
- The Phase 1 `VERIFIED` transition relies on a narrow adapter-specific assertion. It is explicitly not the Phase 4 verification framework.
- Canonicalization is sufficient for stable local comparison but is not yet a documented cross-language canonical JSON standard.
- Audit events are append-only only by convention in a tuple; they are not durable or hash-linked.
- The CLI emits JSON rather than a polished human-readable preview.
- The package root name `packages` follows the plan but is generic and may be reconsidered before public SDK extraction.
- The repository has no CI; validation is local.

### Environment quirks

- An ignored `.venv` may exist from earlier local work and may be locked by another process. Do not assume it is usable.
- `uv` can provision Python 3.12. A previous validation used CPython 3.12.12 in a temporary environment.
- If the repository `.venv` cannot be used, set a task-specific temporary project environment instead of deleting or overwriting it:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$env:TEMP\commit-layer2-validation-venv"
uv sync --python 3.12 --all-groups
```

- Git may warn that `C:\Users\khosh\.config\git\ignore` is inaccessible. This has not affected repository status, staging, commits, or validation.
- Git may report LF-to-CRLF conversion warnings on Windows. Staged `git diff --cached --check` was clean before commit `46e5539`.

## 11. Running and testing

Requirements:

- Python 3.12 or newer;
- `uv`.

Install/synchronize:

```powershell
uv sync --python 3.12 --all-groups
```

Run the walking skeleton:

```powershell
uv run python -m apps.demo_cli
```

Run every required validation command:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy packages apps demo scripts tests
uv run pytest
uv run python scripts/check_architecture.py
```

Useful focused commands:

```powershell
uv run pytest tests/e2e/walking_skeleton/test_comparison.py
uv run pytest tests/unit/test_policy_and_metrics.py
uv run python -c "from demo.property_operations import run_comparison; print(run_comparison())"
git diff --check
git status --short --branch
```

Expected headline output:

```text
same_serialized_faulty_plan = true
direct active work orders = 2
protected active work orders = 1
safe pass rate = 1.0
```

## 12. Important files and responsibilities

| File or directory | Responsibility |
|---|---|
| `PLAN.md` | Authoritative phase plan, dependencies, acceptance criteria, progress, and approval gates |
| `AGENTS.md` | Mandatory repository instructions for coding agents |
| `HANDOFF.md` | Cross-session context and current operational summary |
| `README.md` | Minimal run and validation commands |
| `pyproject.toml` | Python package metadata and Ruff/Mypy/Pytest configuration |
| `uv.lock` | Reproducible development tool dependency lock |
| `packages/core/models.py` | Ten entities exercised through Phase 2, recursive JSON freezing, snapshots, and approvals |
| `packages/core/canonical.py` | Canonical JSON conversion and SHA-256 comparison digests |
| `packages/application/service.py` | Trusted intent creation, strict deserialization, DAG validation, transitions, revision replacement, audit append helper |
| `demo/property_operations/domain/plans.py` | Deterministic faulty and safe serialized plan fixtures |
| `demo/property_operations/domain/policy.py` | Property-specific duplicate-work-order policies and the one supported safe revision |
| `demo/property_operations/adapter/memory.py` | Seeded fake Property Operations source of record and direct/protected action execution |
| `demo/property_operations/scenario/walking_skeleton.py` | Direct/protected orchestration, fail-closed policy resolution, timeline, expected-outcome assertion, corpus metrics |
| `apps/demo_cli/__init__.py` | Read-only JSON CLI entry point |
| `scripts/check_architecture.py` | AST enforcement preventing generic-to-vertical imports |
| `tests/unit/test_intent.py` | Trusted actor sourcing and deep immutability |
| `tests/unit/test_plan_and_transitions.py` | DAG, transition, digest, strict-envelope, and nested immutability tests |
| `tests/unit/test_policy_and_metrics.py` | Remediation, allow, block, and safe-corpus tests |
| `tests/unit/test_architecture.py` | Package-boundary and exact-eight-entity tests |
| `tests/e2e/walking_skeleton/test_comparison.py` | End-to-end direct-versus-protected acceptance test |
| `docs/PRODUCT_ASSESSMENT.md` | Product definition, positioning, buyer, ROI, scope, risks, kill criteria |
| `docs/COMPETITIVE_ANALYSIS.md` | Market evidence, operational matrix, sources, limitations |
| `docs/ARCHITECTURE.md` | Full target architecture and detailed ADR context |
| `docs/SECURITY_MODEL.md` | Trust boundaries, threats, controls, LLM decision boundary |
| `docs/PROPERTY_OPERATIONS_DEMO.md` | Full multi-phase demo design and scenario taxonomy |
| `docs/adr/` | Accepted architecture decision records |

## 13. Tests and what they prove

The current suite has 35 tests; the Phase 1 list below is retained as baseline coverage, and Phase 2 coverage is summarized in section 0.

Key guarantees covered:

- actor identity is supplied by trusted context;
- unknown intent fields fail closed;
- top-level and nested entity JSON cannot be mutated;
- prohibited state transitions fail;
- cyclic action dependencies fail;
- plan digests change with content;
- unknown action-envelope fields fail;
- generic core defines exactly the ten entities exercised through Phase 2;
- generic packages do not import verticals;
- duplicate active work order is detected;
- safe remediation creates a higher, different plan revision and visible change set;
- the safe update plan passes;
- the 20-plan safe corpus meets the 95% hypothesis;
- empty findings proceed to `READY`;
- non-remediable denial transitions to `BLOCKED` and emits `POLICY_BLOCKED`;
- the identical faulty plan produces wrong direct state and correct protected state;
- direct CLI result is explicitly labeled unsafe.

## 14. Guidance for the next Codex session

At the beginning of a new thread:

1. Read `AGENTS.md` completely.
2. Read `PLAN.md`, especially:
   - operating protocol;
   - Phase 0 progress and open gates;
   - Phase 1 approval and Phase 2 implementation/review status;
   - the exact requested phase.
3. Check `git status --short --branch` before editing.
4. Do not overwrite unrelated user changes.
5. If asked to continue without a phase number, ask which phase is approved.
6. Before implementing an approved phase:
   - read its full plan section;
   - read relevant ADRs;
   - state acceptance criteria and a brief checklist;
   - implement only that phase.
7. Preserve package direction with the architecture checker.
8. Never move a Property Operations type or constant into generic core merely for convenience.
9. Never silently alter a submitted plan; create a new revision and change set.
10. Treat policy errors and unsupported remediations as block/manual review, never allow.
11. Do not add later infrastructure early.
12. Run every command in `README.md` before reporting.
13. Update only planning progress/status sections after implementation.
14. Stop at the phase approval gate.

Current Git facts at handoff creation:

- `master` points to `46e5539`.
- `46e5539` contains the Phase 0/1 planning updates, Phase 1 implementation, review corrections, tests, ADRs, and tooling.
- `5d6daaf` is the original planning-package commit.
- Creating this `HANDOFF.md` makes the working tree modified/untracked until it is committed.

## 15. Explicitly prohibited shortcuts

- Do not call the current demo production-ready.
- Do not treat successful action responses as verified business outcomes.
- Do not use an LLM as authorization or final policy authority.
- Do not let an agent provide its own trusted actor identity.
- Do not add generic fields named after property, unit, tenant, work order, or vendor.
- Do not add PostgreSQL before its approved phase.
- Do not add Temporal, RabbitMQ, Redis, Kubernetes, or hosted infrastructure without the plan’s evidence and approval gates.
- Do not implement compensation or receipt signing early.
- Do not stabilize the provisional adapter as a public SDK before Phase 5 extraction.
- Do not claim generality before the Phase 7 second-vertical proof.
- Do not close Phase 0 evidence rows without real evidence.

This handoff summarizes current state, but `PLAN.md`, `AGENTS.md`, accepted ADRs, and executable tests remain authoritative when details conflict.


