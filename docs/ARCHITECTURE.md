# CommitLayer architecture

Status: Phases 1–8 approved; 0.9 stabilization implemented; Phase 9 remains unapproved.

## 1. Architectural drivers

1. One experienced engineer must be able to build and reason about the MVP.
2. Every effect must trace back to confirmed intent, authority, plan revision, policy, execution attempt, and verification.
3. Unknown or irreversible writes fail closed.
4. External systems are not assumed to support transactions, dry runs, idempotency, or rollback.
5. Property Operations must depend on generic contracts; the generic core must never import demo modules.
6. The engine must survive process crashes and retry ambiguity without immediately introducing a workflow platform or broker.
7. Framework neutrality belongs at the API/SDK boundary; connectors remain explicitly registered.

## 2. System context

```mermaid
flowchart LR
    U[User / Approver]
    A[Agent application]
    IDP[Identity provider]
    CL[CommitLayer]
    PDP[Optional external PDP]
    EXT[External systems]
    OBS[OTel backend / SIEM]

    U -->|goal / approval| A
    A -->|intent + proposed action graph| CL
    U -->|review exact change set| CL
    CL <-->|authenticate / delegated identity| IDP
    CL <-->|optional policy decisions| PDP
    CL -->|least-privilege connector calls| EXT
    EXT -->|reads, responses, callbacks| CL
    CL -->|traces, metrics, audit export| OBS
    CL -->|result + receipt| A
```

Enforcement is real only when agent credentials and network paths cannot bypass CommitLayer for protected writes. Observe-only mode must be labeled advisory.

## 3. Target MVP container architecture and walking-skeleton subset

```mermaid
flowchart TB
    subgraph Agent["Agent process"]
      LG[LangGraph adapter]
      SDK[Python SDK]
    end

    subgraph CL["CommitLayer modular monolith"]
      API[FastAPI REST API]
      APP[Application services]
      CORE[Core domain]
      POL[Trusted policy runtime]
      EXEC[DB-backed executor]
      REG[Connector registry]
      VER[Verification service]
      REC[Receipt digest / optional later signer]
      UI[React/Vite console]
    end

    PG[(PostgreSQL)]
    DEMO[Property demo system of record]
    OTEL[OpenTelemetry collector]

    LG --> SDK --> API
    UI --> API
    API --> APP --> CORE
    APP --> POL
    APP --> EXEC
    EXEC --> REG --> DEMO
    EXEC --> VER --> DEMO
    APP --> REC
    APP --> PG
    EXEC --> PG
    API --> OTEL
    EXEC --> OTEL
```

Target architecture by Phase 6, assembled incrementally:

- `api`: provisional REST/read view in Phase 2, durable REST resources in Phase 3, stable SDK-facing contract in Phase 5.
- `worker`: added in Phase 3 from the same Python package, leasing due work from PostgreSQL; acceptance tests run it separately to prove crash recovery.
- `postgres`: source of truth.
- `property-demo`: a deliberately simple external system/API so network ambiguity and callbacks are genuine.
- optional OTel collector and trace UI grow with measured flows; LangGraph/public SDK and the completed demo arrive in Phases 5–6.

This is one deployable codebase with two process roles, not microservices.

Phase 1 implements a thinner subset in one development process: minimal core/application code, an in-memory Property Operations adapter/state store, one direct unsafe path, one protected path, and a basic read-only timeline. PostgreSQL, the worker, durable retries, formal public SDKs, signing, and the full console are not prerequisites for the walking skeleton. The vertical remains under `demo/property-operations` and depends inward only through provisional narrow ports.

## 4. Core concepts

### 4.1 Intent contract

Phase 1 uses an immutable, compact Intent Contract v1. It includes only `schema_version`, `goal`, trusted `actor_id`, bounded `scope`, `allowed_effects`, enforceable `constraints`, and `required_outcomes`.

```json
{
  "schema_version": "1.0",
  "goal": "Resolve the reported leak",
  "actor_id": "manager-14",
  "scope": {"property_id": "P-104", "unit_id": "4B"},
  "allowed_effects": ["update_existing_work_order", "dispatch_vendor", "notify_current_tenant"],
  "constraints": {"max_cost": 350},
  "required_outcomes": ["exactly_one_active_work_order", "qualified_vendor_assigned"]
}
```

| Field | May be LLM-drafted? | Trusted source / confirmation rule |
|---|---:|---|
| `goal` | Yes | Preserve original request; user may correct it |
| `actor_id` | No | Authenticated identity/delegation context only |
| `scope` | Proposal only | Trusted lookup and/or explicit confirmation; model may not widen it |
| `allowed_effects` | Proposal only | Deterministic organizational policy and/or explicit confirmation |
| `constraints` | No for authority values | Identity/authority service, deterministic policy, or authenticated human |
| `required_outcomes` | Proposal only | Registered template, deterministic policy, or confirmed human choice |

A high-impact agent cannot be the sole author and sole interpreter of the contract authorizing its own actions. General uncertainty structures, arbitrary forbidden-outcome languages, complex delegation graphs, sophisticated temporal constraints, generalized evidence schemas, and deeply nested authorization representations are optional future extensions. Extensions use additive versioned fields or a new major schema; unknown required fields fail validation rather than being ignored.

### 4.2 Semantic action

Keep a concrete envelope plus type-specific JSON Schema; do not force all semantics into generic key/value fields.

```json
{
  "action_id": "act_01",
  "schema_version": "1.0",
  "semantic_type": "property_demo.work_order.create",
  "connector": {"name": "property_demo", "version": "0.1.0"},
  "actor_ref": "actor_01",
  "target": {"kind": "unit", "external_id": "unit_4b"},
  "input": {"incident_key": "leak:unit_4b:2026-07-26", "category": "plumbing"},
  "depends_on": [],
  "preconditions": [{"type": "resource_version", "resource": "unit_4b", "equals": 7}],
  "declared_effects": [{"type": "create", "resource_kind": "work_order"}],
  "risk": "medium",
  "effect_flags": ["externally_visible"],
  "reversibility": "compensable",
  "idempotency": {"scope": "workspace+semantic_type+incident_key", "key": "sha256:..."},
  "required_evidence": ["work_order_snapshot"],
  "expected_outcome": {"verifier": "property_demo.exactly_one_active_work_order", "version": "1"}
}
```

`risk` is derived by policy from action, target, amount, authority, connector capability, and uncertainty. An agent’s supplied risk is only a hint.

### 4.3 Effect classification

Use orthogonal dimensions:

- `access_mode`: `read` or `write`.
- `reversibility`: `none_needed`, `reversible`, `compensable`, `irreversible`, `unknown`.
- flags: `externally_visible`, `financially_binding`, `destructive`, `security_sensitive`, `privacy_sensitive`, `resource_reserving`.
- `idempotency_support`: `provider_enforced`, `reconcile_before_retry`, `local_only`, `none`, `unknown`.
- `preview_support`: `provider_dry_run`, `read_projected`, `schema_only`, `none`.

“Idempotent” is not an effect class; it is a behavioral capability within a defined scope and time window. “Reversible” restores the same resource through a provider-supported inverse. “Compensable” performs a new business action that mitigates but may not erase the original effect.

Connector manifests declare these properties. Structure can be validated, but semantic truth cannot be proven merely from a declaration. Phase 1 uses a narrow internal Property Operations adapter; Phase 5 extracts and formalizes manifests, hooks, versions, and conformance fixtures from exercised code. Policy treats unknown/unverified capabilities conservatively, and provider behavior is reconciled from external state rather than trusted from declarations alone.

### 4.4 Change set

A change set is an immutable projection tied to:

- intent revision hash;
- action-plan revision hash;
- connector/schema versions;
- policy bundle version;
- observed-state snapshot IDs/versions/freshness;
- ordered semantic changes;
- external communications;
- financial/reservation/security effects;
- irreversible/compensable steps;
- assumptions and unavailable projections;
- policy findings and required approvals;
- planned verifiers and compensation paths.

Approval binds to the change-set digest, not a mutable transaction ID. Any relevant change creates a new plan/projection revision and invalidates prior approval; this binding does not require a public-key receipt signature.

### 4.5 Policy result

```json
{
  "decision": "approval_required",
  "risk": "high",
  "policy_bundle": "property-demo@1.2.0",
  "findings": [{
    "rule_id": "spend.authority.v1",
    "severity": "high",
    "outcome": "approval_required",
    "action_ids": ["act_04"],
    "message_code": "COST_EXCEEDS_DELEGATED_LIMIT",
    "facts": {"proposed": 525, "authorized": 350},
    "remediation": {"type": "request_approval", "role": "property_manager"}
  }]
}
```

Decision precedence: `deny` > `approval_required` > `warn` > `allow`. A policy error on a protected write is deny/manual review, not skip-and-allow.

### 4.6 Public connector contracts

Phase 5 extracted only behavior exercised through Property Operations. Observation, deterministic preflight, and projection are connector-level hooks. Each registered protected action supplies:

```python
class ActionHandler(Protocol):
    def preconditions_hold(self, action: Action) -> bool: ...
    def execute(self, action: Action, *, idempotency_key: str) -> ProviderEffect: ...
    def reconcile(
        self, action: Action, *, idempotency_key: str
    ) -> ReconciliationResult: ...
```

Compensators and verifiers are separate versioned registrations, so mitigation has its own policy/current-state checks and verification does not trust the write response:

```python
class CompensationHandler(Protocol):
    def policy(self, lease: LeasedCompensation) -> CompensationPolicyResult: ...
    def preconditions_hold(self, lease: LeasedCompensation) -> bool: ...
    def compensate(self, lease: LeasedCompensation) -> CompensationProviderResult: ...
    def verify(self, lease: LeasedCompensation) -> tuple[bool, dict[str, object]]: ...

class OutcomeVerifier(Protocol):
    def verify(self, request: VerificationRequest) -> VerificationResult: ...
```

The manifest is authoritative and the registry decorator is optional registration sugar. Credentials are supplied when trusted application code constructs a connector; raw secrets never enter manifests, action input, evidence, or receipts. The complete public surface is `observe`, `preflight`, `project`, `execute`, `reconcile`, `compensate`, and `verify`. There is no speculative public prepare, scheduler, secret-fetch, or broker hook.
## 5. Domain model

The diagram is the target model, not a Phase 1 class/table checklist. Phase 1 implements only `Intent`, `Transaction`, `PlanRevision`, `Action`, `ActionDependency`, `PolicyFinding`, `ChangeSet`, and `AuditEvent`. `Approval` and state snapshots arrive in Phase 2; `ExecutionAttempt` and `ExternalEffect` in Phase 3; `Compensation`, `Verification`, and `Receipt` in Phase 4. Evidence and connector-registration persistence are added only when a demonstrated workflow needs them.

```mermaid
erDiagram
    WORKSPACE ||--o{ ACTOR : contains
    WORKSPACE ||--o{ AGENT : contains
    WORKSPACE ||--o{ INTENT : owns
    INTENT ||--o{ INTENT_REVISION : versions
    INTENT_REVISION ||--o{ TRANSACTION : authorizes
    TRANSACTION ||--o{ PLAN_REVISION : versions
    PLAN_REVISION ||--o{ ACTION : contains
    ACTION ||--o{ ACTION_DEPENDENCY : depends
    PLAN_REVISION ||--o{ CHANGE_SET : projects
    CHANGE_SET ||--o{ POLICY_DECISION : evaluated_by
    CHANGE_SET ||--o{ APPROVAL : binds
    ACTION ||--o{ EXECUTION_ATTEMPT : attempts
    ACTION ||--o{ EXTERNAL_EFFECT : produces
    EXTERNAL_EFFECT ||--o{ COMPENSATION : mitigated_by
    TRANSACTION ||--o{ VERIFICATION : verifies
    TRANSACTION ||--o{ AUDIT_EVENT : records
    TRANSACTION ||--o| RECEIPT : concludes
    CONNECTOR ||--o{ ACTION : handles
    EVIDENCE }o--o{ POLICY_DECISION : supports
    EVIDENCE }o--o{ VERIFICATION : supports
```

`Transaction` is the protected unit of work, not an ACID database transaction. `ExternalEffect` is the durable ledger of known or uncertain provider-side changes. `Evidence` stores metadata, digest, media type, provenance, and encrypted/blob reference rather than unbounded content in the core tables.

## 6. Lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PREFLIGHTING
    PREFLIGHTING --> BLOCKED: deny / invalid / unknown write
    PREFLIGHTING --> AWAITING_APPROVAL: exact change set requires approval
    PREFLIGHTING --> READY: allowed
    AWAITING_APPROVAL --> READY: valid approval
    AWAITING_APPROVAL --> BLOCKED: rejected / expired
    READY --> EXECUTING
    EXECUTING --> VERIFYING: planned actions completed
    EXECUTING --> COMPENSATING: failure after known effects
    EXECUTING --> MANUAL_REVIEW: ambiguous unsafe effect
    COMPENSATING --> COMPENSATED
    COMPENSATING --> MANUAL_REVIEW: compensation failed/unsafe
    VERIFYING --> VERIFIED
    VERIFYING --> VERIFICATION_FAILED
    VERIFICATION_FAILED --> MANUAL_REVIEW: deadline or invariant failure
    BLOCKED --> [*]
    VERIFIED --> [*]
    COMPENSATED --> [*]
    MANUAL_REVIEW --> [*]
```

Avoid separate `PLANNED`, `VALIDATING`, `PREPARED`, `COMMITTING`, and `PARTIALLY_FAILED` public states in the MVP. Those details are audit events/action states. Terminal transaction states are `BLOCKED`, `VERIFIED`, `COMPENSATED`, and `MANUAL_REVIEW`; `VERIFICATION_FAILED` may remain nonterminal until its deadline.

### Execution rules

1. Topologically sort actions and delay irreversible/high-impact effects until prerequisites and reversible work succeed.
2. Re-evaluate required preconditions immediately before each write.
3. Acquire an action lease and create the attempt durably before calling a provider.
4. Pass a stable idempotency key to providers that support it.
5. On timeout/transport ambiguity, reconcile before retry. If external truth is unknowable, stop in manual review.
6. Persist response/effect metadata and enqueue the next due step in one PostgreSQL transaction.
7. Compensation walks known effects in reverse dependency order, but each compensator is independently policy-checked and verified.
8. Verification reads authoritative state separately from execute responses and may poll until a declared deadline.

## 7. Synchronous and asynchronous flows

### Preflight and approval

```mermaid
sequenceDiagram
    participant Agent
    participant API
    participant Connector
    participant Policy
    participant Approver

    Agent->>API: Submit intent revision + action graph
    API->>Connector: Observe state / project supported effects
    Connector-->>API: Versioned evidence + projection limits
    API->>Policy: Intent + authority + graph + state + projection
    Policy-->>API: Findings and decision
    API-->>Agent: Semantic change set
    API->>Approver: Exact digest and reasons
    Approver->>API: Approve digest (or reject)
    API-->>Agent: READY or BLOCKED
```

### Commit, ambiguous response, and verification

```mermaid
sequenceDiagram
    participant API
    participant DB
    participant Worker
    participant External
    participant Verifier

    API->>DB: Commit request (idempotent)
    Worker->>DB: Lease due action + create attempt
    Worker->>External: Execute with stable key
    External--xWorker: Timeout after possible success
    Worker->>External: Reconcile by key/business identity
    External-->>Worker: One matching effect found
    Worker->>DB: Record effect; schedule next action
    Worker->>Verifier: Query independent source of record
    Verifier-->>Worker: Evidence-backed result
    Worker->>DB: VERIFIED + terminal receipt event
```

Async callbacks use a connector-specific authenticator, provider event ID deduplication, timestamp/nonce freshness, and inbox record. A callback is evidence that triggers reconciliation, not unquestioned proof of success.

## 8. API surface

MVP resource flow:

```text
POST   /v1/intents
POST   /v1/intents/{intent_id}/revisions
POST   /v1/transactions
POST   /v1/transactions/{id}/preflight
GET    /v1/transactions/{id}/change-set
POST   /v1/transactions/{id}/approvals
POST   /v1/transactions/{id}/commit
POST   /v1/transactions/{id}/compensations
POST   /v1/transactions/{id}/verifications
GET    /v1/transactions/{id}
GET    /v1/transactions/{id}/timeline
GET    /v1/transactions/{id}/receipt
POST   /v1/connectors/{connector}/callbacks/{channel}
```

All mutating endpoints require `Idempotency-Key`, workspace context, authenticated subject, and optimistic `If-Match` or expected revision where applicable. `commit` never accepts a replacement plan; it commits the approved plan digest.

Example Phase 1/2 intent creation uses the compact schema:

```json
{
  "goal": "Resolve the reported leak",
  "actor_id": "manager-14",
  "scope": {"property_id": "P-104", "unit_id": "4B"},
  "allowed_effects": ["update_existing_work_order", "dispatch_vendor"],
  "constraints": {"max_cost": 350},
  "required_outcomes": ["exactly_one_active_work_order"]
}
```

Example transaction submission:

```json
{
  "intent_revision_id": "ir_01",
  "client_request_id": "agent-run-884",
  "actions": [
    {
      "action_id": "act_01",
      "semantic_type": "property_demo.work_order.create",
      "schema_version": "1.0",
      "target": {"kind": "unit", "external_id": "unit_4b"},
      "input": {"incident_key": "leak:unit_4b:2026-07-26", "category": "plumbing"},
      "depends_on": []
    }
  ]
}
```

Example preflight response:

```json
{
  "transaction_id": "txn_01",
  "state": "AWAITING_APPROVAL",
  "plan_digest": "sha256:...",
  "change_set_digest": "sha256:...",
  "summary": "Update the existing leak work order, reserve one qualified vendor, notify the current tenant.",
  "changes": [],
  "findings": [],
  "required_approvals": [],
  "unprojectable_effects": [],
  "links": {"timeline": "/v1/transactions/txn_01/timeline"}
}
```

Python SDK target:

```python
transaction = await client.transactions.create(
    intent=intent,
    actions=actions,
    client_request_id=run_id,
)

change_set = await transaction.preflight()
result = await transaction.commit(expected_change_set=change_set.digest)
```

LangGraph integration submits the entire protected subplan, invokes `interrupt()` when CommitLayer returns `AWAITING_APPROVAL`, and resumes with the same transaction/change-set digest. CommitLayer—not the graph—executes registered protected actions.

## 9. PostgreSQL design

All mutable aggregate tables include `workspace_id`, `created_at`, `updated_at`, and `version bigint`. Immutable tables omit `updated_at`.

The schema is introduced incrementally rather than as one speculative baseline:

- **Phase 1:** no PostgreSQL requirement; in-memory state makes the walking skeleton runnable.
- **Phase 2:** persistence remains optional for the demo; snapshot/change-set/approval shapes are exercised before the durable schema is frozen.
- **Phase 3 baseline:** workspace/actor/intent/transaction/plan/action/dependency/audit, attempts, external effects, outbox, and callback inbox.
- **Phase 4 additions:** compensations, verifications, receipt digest, and audit hash-chain fields.
- **Phase 8 additions:** forced RLS, hardened roles, signing-key metadata only if receipt signing is justified.

Target tables by the phase that first needs them:

- `workspaces(id, slug, status)`
- `actors(id, workspace_id, subject_type, issuer, subject, attributes_jsonb)`
- `agents(id, workspace_id, name, identity_ref, framework, version, model_metadata_jsonb)`
- `intents(id, workspace_id, created_by_actor_id, current_revision)`
- `intent_revisions(id, intent_id, revision, contract_jsonb, canonical_digest, created_at)` unique `(intent_id, revision)` and digest immutable
- `transactions(id, workspace_id, intent_revision_id, agent_id, client_request_id, state, current_plan_revision, version, lease fields)` unique `(workspace_id, client_request_id)`
- `plan_revisions(id, transaction_id, revision, plan_jsonb, canonical_digest, created_at)` immutable
- `actions(id, plan_revision_id, client_action_id, semantic_type, schema_version, connector_name, connector_version, target_jsonb, input_jsonb, risk, reversibility, effect_flags, idempotency_key)` unique `(plan_revision_id, client_action_id)`
- `action_dependencies(action_id, depends_on_action_id)` with cycle validation in application and PK on both IDs
- `state_snapshots(id, workspace_id, connector, resource_ref, resource_version, observed_at, expires_at, evidence_id)`
- `change_sets(id, transaction_id, plan_revision_id, intent_revision_id, policy_bundle_digest, projection_jsonb, canonical_digest, created_at)` immutable
- `policy_bundles(id, workspace_id nullable, name, version, digest, status, created_at)` unique `(workspace_id, name, version)`
- `policy_decisions(id, change_set_id, rule_id, rule_version, outcome, severity, facts_jsonb, evidence_refs_jsonb, created_at)` immutable
- `approvals(id, transaction_id, change_set_id, approver_actor_id, decision, reason, change_set_digest, policy_bundle_digest, expires_at, created_at)` immutable; only valid for exact digests
- `execution_attempts(id, action_id, attempt_no, state, idempotency_key, lease_owner, started_at, ended_at, request_digest, response_metadata_jsonb, error_class)` unique `(action_id, attempt_no)`
- `external_effects(id, action_id, attempt_id, connector, external_id, effect_type, certainty, idempotency_key, observed_version, effect_jsonb, first_seen_at)` unique where provider identity permits; index `(workspace_id, connector, idempotency_key)`
- `compensations(id, external_effect_id, compensating_action_id, state, reason, created_at)`
- `verifications(id, transaction_id, verifier_name, verifier_version, expectation_digest, status, evidence_jsonb, checked_at, deadline_at)`
- `evidence(id, workspace_id, kind, source, media_type, content_digest, object_ref, observed_at, metadata_jsonb)`
- `audit_events(id bigserial, workspace_id, transaction_id, sequence, event_type, payload_jsonb, occurred_at, actor_id, previous_hash, event_hash)` unique `(transaction_id, sequence)`
- `receipts(id, transaction_id unique, canonical_jsonb, root_event_hash, digest, issued_at)`; optional `signature_algorithm`, `signing_key_id`, and `signature` are Phase 8 extensions if justified
- `outbox(id bigserial, workspace_id, aggregate_type, aggregate_id, event_type, payload_jsonb, available_at, published_at, attempts)`
- `callback_inbox(id bigserial, workspace_id, connector, provider_event_id, signature_status, received_at, payload_digest, processed_at)` unique `(workspace_id, connector, provider_event_id)`

JSONB holds versioned contract payloads and provider evidence while lifecycle, lookup, isolation, uniqueness, and concurrency fields remain relational. Action inputs are validated against the pinned JSON Schema before persistence.

Indexes include transaction state/due time, action transaction/order, attempts by state/lease expiry, effects by external ID/idempotency key, verification deadline/status, audit transaction/sequence, outbox due rows, and every tenant-scoped lookup beginning with `workspace_id`.

RLS is not the sole MVP boundary because development has one workspace, but schemas and repositories require workspace scoping from the start. Before multi-tenant use, enable and force RLS for the application role, use a non-owner/non-`BYPASSRLS` runtime role, set workspace context transaction-locally, and add cross-workspace negative tests. PostgreSQL documents default deny when RLS is enabled without an applicable policy, while table owners and `BYPASSRLS` roles need special care ([PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)).

## 10. Receipt integrity by maturity

Phase 4 MVP design:

1. Canonicalize immutable event payloads and receipt JSON with a documented JSON canonicalization scheme.
2. Hash-link each audit event with `SHA-256(previous_hash || canonical_event)`.
3. Include the terminal chain head, intent/plan/change-set/policy/connector/verifier digests, approvals, effects, and verification summary in the receipt.
4. Store a final transaction digest covering the terminal chain head and pinned artifacts.

This provides tamper evidence inside the CommitLayer trust boundary when the expected digest is retained. It does not protect against a privileged actor who can alter both database evidence and the expected digest, and it does not prove that the service or connector recorded a truthful event.

Ed25519 signing, an offline public verifier, external timestamping, notarization, KMS/HSM-backed keys, WORM export, and transparency checkpoints are deferred to Phase 8 or later. Add signing only when receipts cross the CommitLayer trust boundary, independent verification is a validated customer requirement, compliance stakeholders require signatures, or privileged-database-administrator tampering is explicitly in scope. Blockchain remains unnecessary.

## 11. Dependency decisions

| Dependency | MVP? | Why | Simpler option / migration |
|---|---:|---|---|
| Python 3.12+, FastAPI, Pydantic v2 | Yes | Typed REST/contracts and team fit | Standard library/other framework offers no material MVP simplification |
| PostgreSQL | Yes | Source of truth, locks, constraints, JSONB, durable queue | SQLite is easier but hides concurrency/locking behavior central to the demo |
| SQLAlchemy 2 + Alembic | Yes | Explicit unit of work and migrations | SQL-first is possible; migration path would be disruptive |
| React + Vite | Yes, late | Small timeline SPA with no SSR requirement | Server-rendered templates can precede it; Next.js only if hosted auth/SSR needs emerge |
| OpenTelemetry | Yes, minimal | Vendor-neutral traces/metrics/log correlation | Structured logs first; add collector/exporter in the demo phase |
| Redis | No | No cache/session/coordination need that Postgres cannot meet | Add for rate limits/cache only after measurement |
| RabbitMQ | No | No independent consumer fan-out/throughput requirement in MVP | Transactional outbox allows later publisher/consumer introduction |
| Temporal | No | Excellent durability but operational/conceptual cost and overlap with proving the core model | DB-backed executor first; preserve activity boundaries and migrate when long waits/scale/operator tooling justify it |
| OPA | No, adapter later | Strong long-term policy-as-code and external PDP story | Trusted versioned Python functions first; stable policy input/result enables migration |
| `cryptography` or equivalent Ed25519 library | No initially | Needed only for independently verifiable signed receipts | Add in Phase 8 if a validation trigger in the receipt ADR is met |
| Docker Compose | Yes | Reproducible local multi-process failure demo | Direct process commands remain documented |
| Kubernetes | No | No MVP need | Add manifests/Helm after hosted HA requirements |

## 12. ADR proposals

### ADR-001 — SDK plus control service, not transparent gateway

- **Context:** Rich business semantics cannot be inferred reliably from arbitrary calls.
- **Options:** reverse proxy; embedded library only; MCP proxy; SDK/REST control service hybrid.
- **Decision:** hybrid submission API with registered connectors.
- **Rationale:** framework-neutral durable authority without pretending transparent semantic discovery.
- **Consequences:** agent integration and credential routing are required; proxy adapters can come later.
- **Revisit when:** a common protocol carries sufficient action/effect/verifier metadata.

### ADR-002 — Trusted Python policy API first, OPA adapter long term

- **Context:** The first vertical needs deterministic business and cross-action rules, but a new policy platform would delay validation.
- **Options:** Python, OPA/Rego, CEL, Cedar, custom DSL.
- **Decision:** trusted, versioned, side-effect-free Python policy functions for MVP; define an engine-neutral input/result contract and add OPA first.
- **Rationale:** fastest path for one Python engineer and complex cross-action/state rules. Cedar is excellent for principal/action/resource authorization but is not a natural sole engine for business workflow invariants. CEL is compact but Python tooling maturity and governance are weaker for this team. A custom DSL creates unnecessary language/tooling burden.
- **Consequences:** policies are trusted deploy-time code, not customer uploads; isolation and nontermination controls are limited.
- **Revisit when:** non-developers author policy, policies must update independently, multi-language parity matters, or external PDP integration is demanded.

### ADR-003 — PostgreSQL executor before Temporal

- **Context:** Durability is necessary, but not before the vertical proves the transaction boundary; one engineer must operate the first durable runtime.
- **Options:** synchronous process, DB-backed leases/jobs, Temporal.
- **Decision:** start Phase 1 in memory; introduce persisted action state, `FOR UPDATE SKIP LOCKED` leases, due times, and outbox in PostgreSQL in Phase 3, before considering Temporal.
- **Rationale:** demonstrates crash/retry semantics without an additional control plane.
- **Consequences:** team owns a small scheduler/recovery loop and must test it rigorously.
- **Revisit when:** many month-long workflows, high concurrency, complex timers/signals, multi-region needs, or operator recovery effort exceeds Temporal cost.

### ADR-004 — No broker initially

- **Context:** The initial workload has one durable worker path and no demonstrated independent-consumer fan-out.
- **Options:** none, RabbitMQ, Redis streams, managed queue.
- **Decision:** PostgreSQL outbox/inbox and polling worker.
- **Rationale:** atomic state+work persistence and low MVP volume.
- **Consequences:** polling latency and database load are acceptable locally.
- **Revisit when:** independent consumers, burst buffering, throughput, or delivery isolation are measured needs.

### ADR-005 — Append-only audit events, not full event sourcing

- **Context:** Traceability is required, but rebuilding every aggregate from events would add early complexity.
- **Options:** event-sourced aggregates; CRUD/state tables plus immutable events.
- **Decision:** relational current state plus append-only hash-linked audit timeline.
- **Rationale:** simpler queries/migrations while preserving traceability.
- **Consequences:** deterministic replay reconstructs decisions from pinned artifacts, not every aggregate solely from events.
- **Revisit when:** temporal reconstruction/forking becomes a primary product capability.

### ADR-006 — Modular monolith

- **Context:** One engineer needs strong boundaries and simple operation while the product model is still changing.
- **Options:** microservices; modular monolith.
- **Decision:** one repository/package graph and database, separate API/worker process roles.
- **Rationale:** transactional consistency, one-engineer operability, and refactorable boundaries.
- **Consequences:** connector isolation is trust-based in MVP; the Property Operations package participates from Phase 1 but stays outside generic packages.
- **Revisit when:** independent scaling, trust isolation, language/runtime differences, or ownership boundaries require service extraction.

### ADR-007 — Shared schema with workspace key and later RLS

- **Context:** Multi-tenancy must shape identifiers early without forcing database-per-tenant operations before a hosted product exists.
- **Options:** database-per-tenant; schema-per-tenant; shared schema.
- **Decision:** shared schema, mandatory `workspace_id`, repository guards immediately; forced RLS before real multi-tenancy.
- **Rationale:** operational simplicity and testability.
- **Consequences:** application/query bugs remain a concern until RLS; high-isolation customers may need dedicated deployments.
- **Revisit when:** regulatory isolation, tenant-specific restore, or scale demands another model.

### ADR-008 — REST/OpenAPI before gRPC

- **Context:** Agent applications, browsers, and examples need a broadly inspectable integration surface.
- **Options:** REST/OpenAPI; gRPC; both from the start.
- **Decision:** REST with OpenAPI, webhooks, and generated clients.
- **Rationale:** agent/framework/browser interoperability and inspectable examples.
- **Consequences:** internal streaming efficiency is not optimized.
- **Revisit when:** high-volume internal execution or strongly typed streaming requires gRPC.

### ADR-009 — React/Vite before Next.js

- **Context:** The early UI is a simple read-only transaction view with no SSR/SEO requirement.
- **Options:** server-rendered templates; React/Vite; Next.js.
- **Decision:** a client-side timeline console served separately or as static assets.
- **Rationale:** no SSR/SEO need and less framework surface.
- **Consequences:** API handles auth and authorization.
- **Revisit when:** hosted console needs server components, edge middleware, or a unified full-stack deployment.

### ADR-010 — Versioned connector and verifier contracts

- **Context:** Provider behavior supplies the semantics CommitLayer cannot infer, but the right public hook set is unknown before vertical use.
- **Options:** design the full SDK first; use ad hoc vertical code; provisional narrow adapter followed by extraction.
- **Decision:** use the narrowest internal Property Operations adapter first, then extract Phase 5 public manifests that pin schemas, capability claims, hooks, conformance fixtures, and verifier versions.
- **Rationale:** execution safety depends on provider behavior and must be testable/versioned, but the public abstraction should come from exercised vertical usage.
- **Consequences:** early internal ports are provisional; public connector releases can invalidate projections/approvals.
- **Revisit when:** an external standard supplies equivalent semantics.

### ADR-011 — LLMs are advisory

- **Context:** Models help interpret ambiguous language but cannot provide deterministic authority or evidence.
- **Options:** LLM-enforced policy; deterministic-only interpretation; advisory LLM plus deterministic enforcement.
- **Decision:** LLMs may draft intent fields, classify/summarize effects, explain findings, and suggest remediation. They may not authenticate, grant authority, evaluate deterministic invariants finally, mark a transaction verified, or generate an executable compensator at runtime.
- **Rationale:** nondeterministic output cannot be the enforcement authority.
- **Consequences:** unknown semantics block or require review.
- **Revisit when:** never for authorization; specific bounded classifications may be promoted only with deterministic validation and measured error bounds.

### ADR-012 — Hash-linked receipt first; public-key signing conditional

- **Context:** Early receipts need mutation evidence, while public-key lifecycle adds cost before any external verifier is validated.
- **Options:** plain audit table; HMAC; public-key signature; blockchain.
- **Decision:** Phase 4 implements canonical events, SHA-256 event/previous-event hashes, and a final transaction digest. Ed25519 signing and an offline public verifier are deferred.
- **Rationale:** the early receipt stays tamper-evident without introducing a key lifecycle before independent verification is validated.
- **Consequences:** the initial digest does not resist a privileged actor who can rewrite the database and digest; documentation must state the trust boundary.
- **Revisit when:** receipts leave the CommitLayer boundary, customers/compliance require independent verification, privileged-DB tampering enters scope, or regulated timestamping/HSM requirements emerge.

### ADR-013 — Build a vertical walking skeleton before extracting public contracts

- **Context:** Designing several generic phases before a real workflow risks abstractions that do not fit provider behavior.
- **Options:** generic-core-first; full vertical application; thin vertical walking skeleton followed by extraction.
- **Decision:** Property Operations starts in Phase 1 with minimal generic types and a narrow internal adapter; public SDK/connector contracts are extracted in Phase 5.
- **Rationale:** real duplicates, state reads, targets, and projections validate abstractions while dependency rules prevent vertical leakage.
- **Consequences:** some provisional interfaces will be refactored; early code is intentionally not a stable public SDK.
- **Revisit when:** never for the first vertical; later contracts change only through compatibility policy and cross-vertical evidence.

### ADR-014 — Minimal Intent Contract first

- **Context:** A generalized intent language would add ceremony before enforcement needs are known.
- **Options:** comprehensive intent ontology; unstructured text; compact versioned contract.
- **Decision:** start with goal, trusted actor, scope, allowed effects, constraints, and required outcomes, with field-source rules.
- **Rationale:** these fields enforce the first workflows and keep authority outside the agent.
- **Consequences:** uncertainty, delegation, temporal, forbidden-outcome, and evidence extensions are deferred and versioned.
- **Revisit when:** a demonstrated workflow cannot be safely expressed by additive optional fields.

### ADR-015 — A second vertical is the proof of architectural generality

- **Context:** Property Operations alone cannot prove framework/domain neutrality.
- **Options:** claim generality from package boundaries; add many demos; add one small unrelated vertical.
- **Decision:** after Phase 5 extraction, Phase 7 implements a bounded IT Operations secret-rotation workflow using the same contracts.
- **Rationale:** it tests ordering, irreversible gates, idempotency, and verification without becoming a second product.
- **Consequences:** failed reuse requires contract correction before open-source release.
- **Revisit when:** a design partner supplies a more diagnostic unrelated workflow with equal scope.

## 13. Proposed repository dependency rules

Target shape (not created in this planning stage):

```text
apps/
  api/
  worker/
  console/
packages/
  core/
  application/
  persistence-postgres/
  policy-python/
  connector-sdk/
  sdk-python/
  adapter-langgraph/
  observability/
demo/
  property-operations/
    domain/
    connector/
    agent/
    api/
    seed/
    scenarios/
  it-operations/
    connector/
    scenario/
docs/
examples/
tests/
  contract/
  integration/
  e2e/
deploy/
  compose/
```

Rules:

- `core` imports only standard library and minimal value/schema abstractions; never FastAPI, SQLAlchemy, LangGraph, or demo code.
- `application` depends on `core` ports, never concrete persistence/connectors.
- infrastructure packages implement ports and may depend inward.
- `connector-sdk` depends on public core contracts, not application internals.
- agent adapters depend on `sdk-python`, never persistence.
- demo packages depend on connector SDK/public APIs; no package outside `demo` imports property concepts.
- Phase 1 may use a provisional internal port between the generic application slice and `demo/property-operations`; Phase 5 either promotes the exercised shape into the public connector SDK or replaces it explicitly.
- `demo/it-operations` is not created until Phase 7 and must use Phase 5 public contracts without a generic-core edit; otherwise the generality gate fails.
- automated architecture tests fail on forbidden imports.
- migrations live with the API/persistence boundary and include forward and recovery notes; production downgrades are not assumed safe.

An eventual `AGENTS.md` should encode these rules, validation commands, migration safety, secret/logging constraints, test requirements, and the prohibition on property-domain leakage. It is not created because it is outside the permitted planning files.

## Phase 8 self-hosted security boundary

OIDC middleware turns validated identity-provider claims into trusted actor/workspace/role
context and removes proposal-supplied identity headers. Application context flows into a custom
SQLAlchemy session, which installs the workspace with transaction-local `set_config`. Forced
RLS is defense in depth across every workspace table; the runtime login cannot bypass it.
Migration/admin authority remains separate.

`packages/auth_oidc`, `packages/secrets`, and `packages/policy_opa` are narrow infrastructure
adapters. Authoritative business invariants remain deterministic Python policies; the OPA proof
uses the AuthZEN request shape and fails closed. Bundled connectors remain trusted in-process
code. Untrusted connector execution, Kubernetes, brokers, hosted control planes, and receipt
signing are outside the 0.9 boundary.
## 14. Generic API composition and distribution boundary

The stabilized 0.9 modular monolith separates HTTP behavior from vertical assembly:

- `apps.api.create_app` owns generic `/v1` resources and accepts an explicit `ApiDependencies` value. It does not import a demo, construct an engine, or perform runtime connector discovery.
- `apps.property_operations_api` is the explicit Property Operations composition root. It registers the demo connector and verifier, constructs PostgreSQL for production, installs the scoped callback route, and exports the Uvicorn ASGI application.
- Health checks, clocks, repositories, verification expectations, and connector/compensation registries are injected narrow dependencies. This is ordinary Python composition, not a dependency-injection framework.
- Architecture validation rejects vertical imports from `apps/api`, `src/commitlayer`, and generic packages.

The public library lives under `src/commitlayer`. Its wheel contains that namespace plus temporary `packages.*` compatibility re-exports; application bootstraps, demos, tests, documentation, and generated output are excluded. Repository and container entry points invoke explicit application modules. CPython 3.12 and 3.13 are supported and exercised in CI.

This refactor does not change transaction semantics, REST paths, operation IDs, persistence ownership, execution/reconciliation behavior, compensation, verification, RLS, or unsigned-receipt limitations. It also does not create a plugin marketplace, service split, broker, or workflow engine. See ADR-016.