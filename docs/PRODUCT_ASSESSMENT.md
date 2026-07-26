# CommitLayer product assessment

Status: initial planning gate

Research cutoff: 2026-07-26

Decision: **CONDITIONAL GO**

## 1. Executive assessment

### Concise definition

CommitLayer is a framework-neutral **transaction manager for agent-initiated business actions**. It is used when an agent is about to commit effects involving money, customers, systems of record, external communications, destructive changes, or irreversible operational state. An agent submits a versioned intent and a multi-action proposal; CommitLayer turns the proposal into a semantic change set, evaluates deterministic cross-action invariants, obtains approval when needed, executes through idempotent connector contracts, verifies resulting business state, and emits an evidence-backed receipt.

The word “transaction” is a useful analogy, not a guarantee. CommitLayer cannot provide ACID semantics, universal dry runs, or universal rollback across arbitrary SaaS APIs.

### Strongest value proposition and first wedge

The strongest proposition is not “block bad tool calls.” That market is already crowded. The first differentiated wedge is the complete chain:

1. multi-action plan submission;
2. cross-action duplicate, conflict, and invariant detection;
3. semantic change-set generation;
4. risk-based approval bound to the exact plan;
5. reliable execution with idempotency;
6. connector-authored outcome verification;
7. an evidence-backed transaction receipt.

The value proposition is:

> Turn a fallible agent’s multi-step proposal into a reviewable, policy-checked, failure-aware change set whose business outcome is independently verified.

The product should be measured by prevented or contained business failures: duplicate effects, wrong-recipient communications, authority violations, inconsistent partial completion, and false declarations of success.

### Critical evaluation

The original vision contains a real problem but an overly broad first product:

1. **Intent cannot be “understood” with enforcement-grade certainty by an LLM.** Natural-language interpretation may draft a contract, highlight ambiguity, and suggest constraints. Identity, delegated authority, resource scope, financial ceilings, approval requirements, and final allow/deny decisions must come from authenticated context, user confirmation, connector state, or deterministic policy.
2. **A transparent gateway cannot infer rich business semantics from arbitrary HTTP or MCP calls.** The MVP needs registered semantic actions and connectors. Framework neutrality is achievable at the submission API, not by magically interpreting every third-party operation.
3. **Distributed SaaS work is not a database transaction.** CommitLayer can order effects, delay irreversible work, deduplicate, retry, and compensate where a connector supplies a safe compensator. “Rollback” must never be used as a universal claim.
4. **Preflight is a projection, not a simulation.** It can read current state, evaluate versions and invariants, use provider dry runs, and build a semantic diff. External state can change after preflight, so execution-time preconditions and post-execution verification remain mandatory.
5. **Effect metadata is evidence, not truth.** Connector authors declare capabilities; CommitLayer validates schema, requires conformance tests, observes idempotency behavior, records provider limitations, and treats unverified/high-impact declarations conservatively.
6. **The competitive window is narrower than the brief assumes.** Current products already advertise runtime interception, approvals, signed audit records, and—in at least one case—source-of-record verification. The defensible wedge must be change-set-level orchestration and outcome correctness, not generic “AI agent control.”
7. **A platform-first launch risks indifference.** Developers will not adopt a large semantic schema before seeing a concrete failure prevented. The open-source launch must lead with a reproducible faulty-agent benchmark and a small connector contract.

### Recommended positioning and category

Lead with **transaction manager for agent-initiated business actions**. Use it concretely for actions involving money, customers, systems of record, external communications, destructive changes, or irreversible operational state. “Semantic transaction layer” can remain a technical descriptor with an explicit distributed-systems disclaimer. Avoid “AI operating system,” “agent firewall,” “AI/MCP gateway,” “observability platform,” “authorization provider,” “policy engine,” “general workflow runtime,” and “universal rollback platform.”

Recommended one-line positioning:

> CommitLayer makes multi-step agent actions reviewable before execution, reliable while committing, and verifiable afterward.

### Reasons to build

- The proposed-action/external-effect boundary is a genuine control point that observability and model guardrails do not own.
- Cross-action business invariants and projected semantic diffs remain poorly standardized.
- Retry ambiguity (“timeout after external success”), compensation, and business-outcome verification are familiar distributed-systems problems with unusually high relevance to agents.
- A local, open, framework-neutral reference implementation can become a contract and test-harness standard even if the hosted control plane is not the eventual business.

### Reasons not to build

- Direct competitors now make materially similar claims; generic governance positioning will be undifferentiated.
- Connector semantics and verifier quality, not the central state machine, are the expensive part. Coverage can become an integration treadmill.
- Most early agent teams may prefer framework-native approvals and application-specific code until action volume or risk justifies another layer.
- “Intent” abstractions can become ceremony that agents and developers bypass.
- A property-maintenance demo alone does not prove enterprise willingness to pay.

### Go/no-go recommendation

**CONDITIONAL GO** for a validation prototype, not yet for a broad platform build.

Proceed only through a benchmarkable vertical slice, then require evidence of all three:

1. CommitLayer prevents or contains at least four seeded failures without blocking the safe path.
2. Two or more external design partners agree that cross-action correctness and verifiable outcomes are not adequately solved by their current auth, gateway, guardrail, workflow, or observability stack.
3. A developer can register one new action and its verifier without editing core packages and can complete the quick start in under 15 minutes after prerequisites are installed.

If the response is “we only need tool-call allow/deny or approvals,” stop or reposition as a library extension to an existing policy/gateway project.

## 2. Refined product boundary

### What CommitLayer owns

- A versioned, confirmed intent/authority contract.
- Registered semantic action schemas and connector capabilities.
- Multi-action dependency graphs and immutable plan revisions.
- Current-state snapshots, projected effects, semantic change sets, and uncertainty.
- Deterministic policy evaluation over intent, state, action graph, actor, and authority.
- Approval binding to the exact intent, plan, projection, policy, and expiration.
- Ordered, idempotent execution with recorded external effects.
- Explicit compensation orchestration where connectors support it.
- Independent synchronous or asynchronous outcome verification.
- Append-only audit events and a cryptographically signed terminal receipt.

### What CommitLayer does not own

- Agent planning, reasoning, memory, or framework lifecycle.
- Human/workload authentication providers, OAuth consent, token vaults, or secret managers.
- General API/MCP traffic management, DLP, prompt moderation, or malware scanning.
- A universal integration catalogue.
- A replacement for Temporal or all workflow engines.
- A general observability backend or SIEM.
- Universal rollback, isolation, serializability, or simulation of third-party systems.
- Correctness of an external provider that exposes neither trustworthy reads nor callbacks.

### Narrowest viable product shape

The target MVP product is a **hybrid SDK plus control service**, not a transparent reverse proxy. Phase 1 uses provisional internal calls so the Phase 5 public SDK can be extracted from proven usage:

- A Python SDK/REST client submits intent and a complete proposed action graph.
- A modular-monolith FastAPI service owns durable state, preflight, policy, approvals, execution, verification, and receipts.
- Connector code runs in the trusted CommitLayer process initially and implements registered hooks.
- A LangGraph adapter pauses the graph while CommitLayer owns the protected execution.

An API gateway or MCP proxy can later translate calls into the same contracts, but it cannot be the canonical semantic model.

### Primary user, buyer, and use case

- **Primary user:** senior AI application developer or platform engineer shipping an action-taking agent.
- **Champion:** security/reliability engineer responsible for agent controls and incident evidence.
- **Economic buyer:** engineering/platform or security leader accountable for high-impact automation.
- **Initial use case:** a bounded, multi-step operational workflow containing external writes, a financial threshold, human approval, and verifiable records.
- **First measurable ROI:** seeded and real-world harmful side effects prevented per 1,000 proposed transactions; duplicate-effect rate; false-success rate; manual exception time; and mean time to explain an agent incident.

### Open-source/commercial boundary

Open source should include the semantic contracts, engine, Python SDK, connector SDK, trusted-code policy API, local UI, both validation demos, hash-chain/final-digest validator, test harness, and OpenTelemetry instrumentation. A public-key offline receipt verifier is included only if Phase 8 validates and adds signing. This makes the safety claims inspectable and creates a standardization path.

Potential hosted/enterprise value: managed upgrades, high availability, enterprise identity integrations, delegated administration, policy distribution and governance, key management/HSM support, retention/export, advanced isolation, quotas, fleet analytics, support, and managed connectors. Do not artificially cripple the open-source execution path.

## 3. Recommended MVP scope

### Vertical-first implementation principle

Property Operations is present from the first implementation phase. The implementation must build a thin real vertical and then extract reusable public contracts from demonstrated needs in Phase 5. Generality is an architectural constraint—enforced by dependency direction and a later second vertical—not a marketing claim already earned.

### The smallest executable walking skeleton

By the end of Phase 1:

1. A compact intent and multi-action plan represent one leak workflow.
2. An in-memory Property Operations connector exposes an existing active work order.
3. A faulty direct run attempts a duplicate work order or dispatch and reports success.
4. The protected run applies one or two deterministic policies, blocks or proposes a safe replacement, records a basic timeline, and leaves correct business state.
5. A simple read-only view or CLI shows original intent, proposed plan, finding, safe change set, and result.

Durability, compensation, public SDK extraction, public-key signing, and a polished console are explicitly not prerequisites.

### The smallest convincing slice

A convincing developer/investor demo exists by the end of Phase 2:

1. An intentionally faulty LangGraph agent submits a complete plan for a leak in Unit 4B.
2. The plan includes duplicate work-order creation, a stale tenant target, duplicate dispatch caused by retry ambiguity, an over-limit estimate, and premature closure.
3. CommitLayer normalizes registered actions, snapshots demo state, produces a semantic diff, detects cross-action and state-backed violations, and requires approval only for the corrected over-limit alternative.
4. The safe plan executes through the then-current in-process executor; durable retry ambiguity arrives in Phase 3.
5. The simple transaction view compares identical faulty direct and protected plans.
6. Safe-plan, false-block, unnecessary-approval, warning, and preflight-latency measurements accompany the injected-failure result.

### Included across the MVP phases

- One workspace and authenticated development actor; tenant keys exist in every aggregate even before production isolation.
- Compact Intent Contract v1 with goal, trusted actor identity, scope, allowed effects, constraints, and required outcomes. Optional extensions are versioned rather than implemented speculatively.
- Semantic action v1 with typed input/output schemas, target, dependency edges, preconditions, expected effects/outcome, risk, visibility/financial/security flags, reversibility kind, idempotency scope, evidence, and connector version.
- Registered trusted Python connectors for the demo.
- PostgreSQL source of truth, append-only events, transaction/action attempts, external-effect ledger, approvals, verifications, and receipts.
- Trusted Python policy functions with typed inputs, stable rule IDs, versions, fixtures, and default-deny behavior for unknown write actions.
- Single-action, state-backed, cross-action, and ordering policies.
- Semantic change set with confidence/provenance and explicit “cannot preview” fields.
- An in-memory walking skeleton first, followed by a database-backed executor with leases, retries, optimistic versions, and crash recovery in Phase 3.
- Compensation for one operation and reconciliation for timeout-after-success.
- Synchronous verification for the MVP; polling/asynchronous verification follows demonstrated need.
- A simple read-only transaction view early; richer timeline console in the completed reference demo.
- Python SDK, connector SDK, REST API, LangGraph adapter, CLI demo commands, Docker Compose, and OpenTelemetry only after the vertical has exercised their contracts.

### Excluded

- Customer-authored executable policy code, real property SaaS, real payments, MCP proxy, TypeScript/.NET SDKs, Redis, RabbitMQ, Temporal, Kubernetes, SSO, production HA, arbitrary webhook catalog, visual policy builder, ML anomaly detection, and universal rollback. Ed25519 signing/offline verification is deferred unless Phase 0 or later customer evidence validates independent receipt verification.

### Safety, friction, and adoption metrics

- 100% detection or safe containment of seeded unsafe outcomes.
- Hypothesis: at least 95% of seeded safe plans pass without a false block.
- Read-only and clearly low-risk actions require no approval unless an explicit policy says otherwise.
- Measure false block, unnecessary approval, warning, and manual-review rates by scenario and policy version.
- Measure median/p95 preflight latency and commit overhead; local deterministic checks should not dominate external execution latency.
- Measure time to register a simple action and implement a verifier; after Phase 5, the working hypothesis is under one hour for a developer who understands the SDK.
- Track typical policy size/concept count, not as a vanity metric but as authoring-friction evidence.
- Track unknown external-effect percentage, successful reconciliation rate, compensation success rate, and verification failure rate once those capabilities exist.
- Zero duplicate external effects across retry, crash, and concurrent commit tests.
- All approvals invalidate on plan, intent, projection, or policy-version change.
- Every attempted effect traces to actor, intent, action, policy decision, connector version, attempt, verification, and receipt.
- The safe scenario reaches VERIFIED and the faulty direct scenario ends with at least three business invariant violations despite successful HTTP responses.
- After Phase 5, new demo action integration requires connector registration, schema, fixtures, policy/verifier additions, and no generic-core edit.

## 4. Product and technical risks

| Risk | Why it matters | Early mitigation / kill signal |
|---|---|---|
| Direct feature overlap | Zroky and several governance runtimes advertise closely related control paths | Win specifically on multi-action change sets, failure injection, compensation, and deterministic outcome benchmark; stop if design partners see no distinction |
| Semantic onboarding cost | Every useful connector needs business-aware schemas and verifiers | Keep action contract concrete; ship generator/conformance harness; measure time-to-first-action |
| Enforcement bypass | Agents may retain direct credentials or alternate network paths | Deployment guide requires credential isolation and egress boundaries; receipt states coverage, never claims complete control without it |
| Stale preflight / TOCTOU | State can change after preview and approval | Versioned snapshots, execution-time preconditions, approval binding, final verification |
| Retry ambiguity | A timeout may hide external success | Stable provider idempotency keys where available; reconcile before retry; manual review when unknowable |
| Unsafe compensation | “Undo” can create a second harmful effect | Compensators are separately registered actions with policies, preconditions, attempts, and verification |
| Policy correctness | Deterministic code can still encode the wrong rule | Stable rule IDs, version pinning, decision fixtures, mutation/property tests, four-eyes release process later |
| LLM-derived authority | A model may invent scope or limits | Field provenance and trust class; generated fields never widen authority; confirmation/policy required |
| Connector compromise | Connector can forge effect metadata or bypass ledger | Trusted code only in MVP, least-privilege credentials, conformance tests; isolate/sign connector packages later |
| False verification | Provider reads may be stale or incomplete | Verifier evidence and freshness metadata; VERIFIED only when all required deterministic checks pass |
| Platform breadth | One engineer can be consumed by infrastructure | Modular monolith, DB queue, one SDK/framework/demo, explicit phase gates |
| Demo credibility | Property Operations may look niche or synthetic | Start with it in Phase 1, then prove reuse with a deliberately small IT Operations secret-rotation workflow in Phase 7 |
| Buyer urgency | Teams may accept application-specific controls | Interview teams with costly writes and compliance evidence needs; measure existing engineering/incident cost |
| Name/category confusion | “Commit” suggests Git and “transaction” suggests rollback guarantees | Use descriptive subtitle, run trademark/domain review before launch, keep rename cheap until validation |

## 5. Material questions and working assumptions

These are not blockers for the planning gate; they must be resolved before the indicated phase.

1. **Enforcement topology (before Phase 1):** Can the reference agent be denied direct credentials and forced through CommitLayer? Assumption: yes in the demo; otherwise the system is advisory.
2. **Connector trust (before external connectors):** Will connectors be first-party/trusted code or customer-uploaded? Assumption: trusted code through MVP; untrusted code requires process/container isolation and signing.
3. **Intent confirmation UX (before Phase 2):** Must every contract be shown to a user? Assumption: authenticated policy can fill non-negotiable constraints; only ambiguity and approval-required effects need interaction.
4. **Approval identity (before Phase 3):** Which IdP proves approver identity? Assumption: a development identity adapter in MVP, external OIDC later.
5. **Policy authors (before hosted product):** Developers only, or security/business users? Assumption: developers author version-controlled policy in MVP.
6. **Deployment promise (before release):** Local/self-hosted only or hosted preview? Assumption: self-hosted first.
7. **Isolation target (before Phase 8):** Shared database with row-level security or database-per-tenant? Assumption: shared schema plus `workspace_id`, defense-in-depth PostgreSQL RLS before untrusted tenants; dedicated deployments for strongest isolation.
8. **Receipt threat model (before Phase 4):** Is hash-linked evidence inside the CommitLayer trust boundary sufficient? Assumption: canonical events, previous-event hashes, and a final digest in Phase 4. Ed25519/offline verification moves to Phase 8 only if receipts cross the trust boundary, independent verification/compliance is validated, or privileged-DB tampering is in scope.
9. **Verification latency (before asynchronous verification):** How long may a transaction remain pending? Assumption: synchronous verification in the first MVP; polling/callback verification is added only for a concrete provider need.
10. **Commercial proof (before hosted roadmap):** Which buyer has a quantified incident or review burden? No assumption should substitute for interviews.

## 6. Positioning and adoption hypotheses

- Lead with a runnable “all APIs returned 2xx, the business outcome is wrong” comparison.
- Publish the action/verification contract as a small specification with JSON Schemas and conformance tests.
- Make adoption incremental: observe/preview mode, then approval mode, then enforced execution.
- Integrate with OPA/AuthZEN, identity providers, Temporal, and observability products instead of replacing them.
- Property Operations is the Phase 1 walking skeleton because current/stale tenancy, qualification, duplicates, scheduling, spending, evidence, and notifications show horizontal failure classes without real money. A small IT Operations secret-rotation workflow becomes the Phase 7 proof that extracted contracts are reusable. It is an architectural test, not a second full product.

## Sources

Market facts and product claims are documented with primary sources in [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md). Architecture recommendations in this document are inferences unless explicitly sourced there.
