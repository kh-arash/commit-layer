# Competitive and ecosystem analysis

Status: Phase 0 documentation inspection complete; hands-on validation pending

Research accessed: 2026-07-27

Method: official documentation, official product pages, specifications, and project repositories were prioritized. Vendor capability statements below are verified only as **published claims or documented interfaces**, not independently tested behavior.

## 1. Market conclusion

CommitLayer does not occupy an empty category. The ecosystem already covers:

- user, workload, and delegated agent identity;
- per-tool authorization and token custody;
- LLM and tool-call guardrails;
- MCP/API gateways with access control and audit;
- human approval interrupts;
- durable workflow execution;
- policy-as-code;
- agent traces and evaluations;
- runtime enforcement and cryptographically protected audit records.

More importantly, [Zroky](https://www.zroky.com/) currently describes a control path that includes policy gates, approval, system-of-record verification, and signed receipts. [Daylite](https://daylite.ai/) claims tool-boundary enforcement and signed, hash-chained evidence. These facts invalidate any positioning that says CommitLayer is the first generic policy/approval/audit or verify-and-receipt layer.

The remaining differentiated hypothesis is narrower: **a developer-owned protocol and runtime for whole-plan semantic diffs, cross-action business invariants, partial-failure containment, connector-defined reconciliation/compensation, and independently verified multi-action outcomes.** Single-action policy evaluation and policy-language design are not the wedge.

## 2. Operational wedge-validation matrix

Status vocabulary is deliberately strict: `Verified hands-on`, `Verified from official documentation`, `Vendor claim only`, `Unknown`, or `Not supported`. No product was installed or trialed during this planning pass, so no cell is marked `Verified hands-on`. A capability marked `Unknown` may exist; the reviewed source did not establish it. “Official documentation” describes a documented interface, not an independent quality or security test.

| Capability | Zroky | Invariant Guardrails | Daylite | LangGraph + OPA + Temporal reference stack |
|---|---|---|---|---|
| Whole-plan submission | Unknown | Unknown | Unknown | Unknown |
| Immutable plan revision | Unknown | Unknown | Unknown | Unknown |
| Cross-action invariant evaluation | Unknown | Verified from official documentation for contextual/sequence rules; business-state scope ambiguous | Unknown | Verified from official documentation for OPA evaluation of supplied structured input; application must construct the plan input |
| Sequence-risk detection | Unknown | Verified from official documentation | Unknown | Verified from official documentation as application-authored workflow/policy logic |
| Semantic change-set preview | Unknown | Unknown | Unknown | Unknown |
| Approval bound to exact digest | Unknown | Unknown | Unknown | Unknown |
| External-effect idempotency | Unknown | Unknown | Unknown | Verified from official documentation only as an application responsibility; LangGraph warns side effects before interrupts must be idempotent |
| Timeout-after-success reconciliation | Unknown | Unknown | Unknown | Unknown; implementable in application activities but not established as a supplied semantic contract |
| Compensation orchestration | Unknown | Unknown | Unknown | Verified from official documentation only as application-authored workflow behavior; no generic agent-action semantics established |
| Irreversible-action handling | Unknown | Unknown | Unknown | Unknown |
| Connector-authored outcome verification | Vendor claim only for source-of-record verification; connector authoring model unknown | Unknown | Unknown | Unknown |
| Business-outcome verification | Vendor claim only | Unknown | Unknown | Unknown |
| Tamper-evident receipt | Vendor claim only | Unknown | Vendor claim only | Unknown as an integrated product receipt |
| Cryptographically signed receipt | Vendor claim only | Unknown | Vendor claim only | Unknown as an integrated product receipt |
| Self-hosted support | Unknown | Verified from official documentation/repository for open components | Vendor claim only | Verified from official documentation |
| Open-source availability | Unknown | Verified from official documentation/repository | Unknown | Verified from official documentation/repositories |
| Framework neutrality | Vendor claim only | Vendor claim only for gateway integration across MCP/LLM systems | Vendor claim only | Components are framework-usable, but the integrated control contract is application-owned |
| Connector SDK | Unknown | Unknown | Unknown | Unknown as a unified semantic connector SDK |

This matrix does **not** support a claim that no competitor offers CommitLayer’s wedge. It supports only the Phase 0 hypothesis that the exact integrated chain is not yet established in the reviewed public evidence and must be tested hands-on.

### Source and verification log

The procedure for each row was to trace the published control path from proposal through policy/approval, execution, reconciliation or verification, and evidence; search specifically for whole-plan revisions, change-set preview, digest-bound approval, timeout-after-success handling, compensation, and independent multi-action outcome verification; and record only what the source established. “Observed evidence” below means evidence observed in the published source, not observed runtime behavior.

| Product/stack | Source | Access date | Edition/version reviewed | Installation/trial | Procedure and observed published evidence | Ambiguity |
|---|---|---|---|---|---|---|
| Zroky | [Official product page](https://www.zroky.com/) | 2026-07-27 | Public web edition; version not stated | No; executable access was not available without signup/vendor engagement | Traced the documented protected-action path. The page shows a versioned single-action contract, policy ALLOW/HOLD/DENY, human approval, controlled execution, system-of-record matching, and an Ed25519 receipt. | Closest direct overlap. Public material did not establish whole-plan submission/revision, semantic change sets, cross-action invariants, timeout reconciliation, compensation, or a testable connector/verifier contract. Claims remain vendor claims. |
| Invariant Guardrails | [Official Guardrails page](https://invariantlabs.ai/guardrails), [official repository](https://github.com/invariantlabs-ai/invariant), and [PyPI package](https://pypi.org/project/invariant-ai/) | 2026-07-27 | `invariant-ai` 0.3.5; public docs/repository | No local install; public code and examples were inspectable | Inspected rules over ordered agent traces, tool-call parameters, direct succession, data flow, counts/loops, and local policy analysis. These establish expressive contextual and sequence guardrails. | The inspected model analyzes agent traces/tool calls; it did not establish ownership of durable external effects, source-of-record reconciliation, compensation, or evidence-backed business outcome closure. |
| Daylite | [Official product page](https://daylite.ai/) and [architecture/integration docs](https://daylite.ai/docs) | 2026-07-27 | Public web/Docker edition; image is documented only as `latest` | No; image access/version pin and credentials were not available in this pass | Traced MCP proxy gating and SDK audit patterns. Published docs show per-tool allow/deny/human review, SHA-256 chaining, HMAC-SHA-256 records, and `/v1/audit/verify`; the SDK example emits audit events asynchronously. | The source does not establish whole-plan semantics or independent business-state verification. Product-page enforcement language and asynchronous SDK audit mode are distinct integration paths; no runtime behavior was independently tested. |
| LangGraph | [Official interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [persistence](https://docs.langchain.com/oss/python/langgraph/persistence), and [official releases](https://github.com/langchain-ai/langgraph/releases) | 2026-07-27 | Python `langgraph` 1.2.9 | No local install; docs and release artifacts were inspectable | Inspected pause/resume, checkpoint history, replay, and side-effect guidance. The docs establish durable HITL primitives and explicitly require idempotent side effects because nodes/tasks may re-execute. | The application still defines semantic plans, approval binding, idempotency/reconciliation, compensation, and outcome verification. No integrated CommitLayer-equivalent contract was established. |
| OPA | [Official documentation](https://www.openpolicyagent.org/docs) and [official releases](https://github.com/open-policy-agent/opa/releases) | 2026-07-27 | OPA v1.18.2 | No local install; interactive documentation and release artifacts were inspectable | Inspected evaluation of arbitrary structured JSON input and structured policy output. OPA can express plan-wide invariants when the application supplies the complete normalized plan/state. | OPA deliberately separates decision from enforcement; it does not own effect execution, reconciliation, compensation, or verification. |
| Temporal | [Official documentation](https://docs.temporal.io/) and [official Python SDK repository](https://github.com/temporalio/sdk-python) | 2026-07-27 | Python SDK 1.27.2; platform docs current on access date | No local server/SDK install | Inspected durable workflow/activity responsibilities and Python SDK release metadata as the workflow component in the reference stack. It supplies durable orchestration primitives. | Business semantics, connector contracts, approval artifacts, reconciliation rules, and outcome evidence remain application-owned; combining Temporal with OPA does not itself establish the integrated wedge. |

Phase 0 remains open until real installations/trials are run wherever accessible. The documentation pass narrows the test scripts but is not hands-on evidence and cannot establish a competitive gap by itself.

## 3. Category comparison

| Category / representative products | What documented products solve | What they do not establish from reviewed sources | CommitLayer overlap | Integration or competition |
|---|---|---|---|---|
| Agent authorization: Auth0 for AI Agents, Arcade, Permit.io/AuthZEN ecosystem | User authentication, OAuth/token custody, on-behalf-of access, fine-grained authorization, consent/approval | Whole-plan projections, Saga semantics, business-outcome verification across actions | Actor/authority, approval, per-action allow/deny | Integrate for identity and PDP decisions; compete only if CommitLayer overreaches into IAM |
| Workload/agent identity: Aembit, SPIFFE/SPIRE, Keycard | Workload attestation, short-lived credentials, blended user+agent identity, delegated access | Business invariants and semantic effects | Actor/agent provenance and credential scoping | Integrate; do not build an identity provider |
| AI guardrails: NVIDIA NeMo Guardrails, Invariant Guardrails, Portkey | Input/output/retrieval/execution rails, contextual tool-call and data-flow rules, content and prompt protection | Reliable multi-action commit, external-effect ledger, compensation and outcome proof | Pre-execution validation and sequence detection | Invariant is a strong adjacent competitor; CommitLayer can consume its decision or run beside it |
| Agent observability: LangSmith, Langfuse | Traces, runs, tool-call inspection, evaluations, costs, latency, agent graphs | Enforcement authority, idempotent side-effect execution, business-state correctness | Timeline and evidence display | Export OTel/traces; do not recreate LLM observability |
| Durable workflows: Temporal, LangGraph persistence | Crash recovery, retries, persisted workflow state, long-running/HITL workflows | Domain-specific action semantics and policy correctness; Temporal does not make external effects transactional | Durable lifecycle, retries, approval waits | Postpone Temporal; offer an execution adapter when scale/latency demands it |
| MCP/API gateways: Kong AI Gateway, Cloudflare MCP portals, Lasso MCP Gateway, Portkey | Routing, centralized access, auth, tool-level controls, DLP/guardrails, visibility | Rich semantic diffs and provider-independent business outcome contracts | Interception and tool policy | Potential distribution/integration; direct competition if CommitLayer becomes merely a proxy |
| Policy engines: OPA/Rego, Cedar, CEL | Deterministic evaluation of structured input; OPA is general policy-as-code, Cedar focuses on authorization, CEL embeds typed expressions | Execution, effects, compensation, verification, approvals UX | Deterministic policy decision point | Embed trusted Python policy API first; design an OPA adapter; avoid inventing a DSL |
| Action approval: Auth0 Async Authorization, LangGraph interrupts/HITL, HumanLayer patterns | Pause, review, approve/reject, and resume selected tool calls | Approval bound to full projected state and policy/version hashes unless application builds it | Approval workflow | Reuse identity and framework pause mechanisms; CommitLayer owns approval artifact binding |
| Tool integration/execution: Composio, Arcade | Large tool catalogs, authentication, scoped sessions, execution routing | Reviewed docs do not establish whole-plan transactional safety or independent cross-tool business verification | Connector and execution surface | Integrate as a lower-level connector/provider; do not compete on catalog size |
| Runtime governance/security proxies: Invariant, Daylite, Polaxis, Tandem and similar entrants | Pre-execution interception, rules, approvals, audit; some claim signed evidence | Depth varies; reviewed public materials do not consistently document Saga compensation and immutable whole-plan projections | Significant | Direct competitive category; differentiated benchmark is essential |
| Closest “verified action control” product: Zroky | Published claims include protected action contracts, policy, approval, source-of-record verification, and signed receipts | Public page reviewed does not demonstrate CommitLayer’s proposed multi-action semantic diff, cross-action invariants, compensation graph, or open connector specification | Very high | Direct competitor; must test claims/product and avoid feature-list positioning |
| Transactional/reversible agent execution | Framework/application-specific Saga, idempotency, and compensating workflows; no reviewed mature horizontal standard was found | Universal rollback is not technically available | Core hypothesis | Opportunity is a standard connector contract and benchmark, not a promise of rollback |

“Not established” means the reviewed primary source did not document that capability; it is not a claim that the product lacks it.

## 4. Representative evidence by category

### Authorization, identity, and approval

- [Auth0 for AI Agents overview](https://auth0.com/ai/docs/intro/overview) documents user authentication, first- and third-party API access, Token Vault, asynchronous authorization, and fine-grained RAG authorization.
- [Arcade authorized tool calling](https://docs.arcade.dev/en/guides/tool-calling/custom-apps/auth-tool-calling) documents per-user tool authorization, token handling, and execution routing.
- [Aembit’s AI-agent use case](https://docs.aembit.io/get-started/use-cases/ai-agents/) describes workload attestation, SPIFFE compatibility, policies, short-lived tokens, and blended user/agent identity.
- [SPIFFE Workload API](https://github.com/spiffe/spiffe/blob/main/standards/SPIFFE_Workload_API.md) provides a general workload-identity API, reinforcing that CommitLayer should integrate rather than invent workload identity.
- [OpenID AuthZEN Authorization API 1.0](https://openid.github.io/authzen/) standardizes the interaction between a policy enforcement point and policy decision point.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) document durable pause/resume and explicitly warn that side effects before an interrupt must be idempotent.

### Guardrails and runtime security

- [NVIDIA NeMo Guardrails rail types](https://docs.nvidia.com/nemo/guardrails/latest/about/rail-types.html) include execution rails for validating tool calls and arguments in addition to input, retrieval, dialog, and output rails.
- [Invariant Guardrails](https://invariantlabs.ai/guardrails) documents contextual, deterministic tool-call, sequence, loop, and data-flow rules enforced through an LLM/MCP gateway.
- [Portkey MCP guardrails](https://portkey.ai/docs/product/mcp-gateway/guardrails) says pre-execution checks, approval workflows, and budget controls are forthcoming as of its cited page; its existing [LLM guardrails](https://portkey.ai/docs/product/guardrails) validate LLM inputs and outputs.
- [Lasso MCP Gateway repository](https://github.com/lasso-security/mcp-gateway) documents pluggable secret/PII/prompt-injection/content guardrails.

### Observability

- [Langfuse observability](https://langfuse.com/docs/observability/overview) records prompts, model outputs, tools, retrieval, cost, and latency; its [agent graphs](https://langfuse.com/docs/observability/features/agent-graphs) visualize repeated and expanded agent execution.
- [LangSmith observability concepts](https://docs.langchain.com/langsmith/observability-concepts) describe traces and runs with framework integrations and feedback.
- [OpenTelemetry](https://opentelemetry.io/docs/) is the vendor-neutral instrumentation standard CommitLayer should emit rather than becoming an APM backend.

### Durable execution

- [Temporal documentation](https://docs.temporal.io/) describes durable execution that resumes after process or infrastructure failures.
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) supports checkpoints, human-in-the-loop, replay/time travel, and fault recovery. This is the agent graph’s durability, not proof that an external SaaS action did or did not happen.

### MCP and AI gateways

- [Kong AI Gateway](https://developer.konghq.com/index/ai-gateway/) covers AI traffic governance, observability, prompt/data controls, and MCP integration.
- [Cloudflare MCP server portals](https://developers.cloudflare.com/cloudflare-one/access-controls/ai-controls/mcp-portals/) aggregate upstream MCP servers behind Access and optional DLP inspection.
- [Composio](https://docs.composio.dev/reference) provides tool discovery, execution, authentication, context management, and a broad connector catalog.

### Policy engines

- [OPA](https://www.openpolicyagent.org/docs) is a general-purpose policy engine over structured data and separates decision from enforcement.
- [Cedar authorization](https://docs.cedarpolicy.com/auth/authorization.html) is centered on principal/action/resource/context with default deny and forbid-overrides-permit semantics.
- [CEL](https://cel.dev/reference/api-reference) is a portable expression language with official stacks, but its Python implementation is less mature than the Go/Java ecosystems shown in the reference.

### Closest direct competition

- [Zroky](https://www.zroky.com/) claims interception, policy and approval, source-of-record verification, and a signed receipt for protected actions.
- [Daylite](https://daylite.ai/) claims a self-hosted tool-boundary policy runtime and cryptographically signed, hash-chained audit records.
- [Invariant Guardrails](https://invariantlabs.ai/guardrails) already supports contextual rules across trajectories, not only isolated tool calls.

Other recently surfaced vendors such as Polaxis, Tandem, GuardEntry, Kynor, and ProofLedger use similar “runtime control/governance/proof” language. Their public claims require deeper product validation before feature-level comparison, but their number is itself evidence of category crowding.

## 5. Exact gap hypothesis

Existing layers answer different questions:

- IAM: “May this actor access this resource?”
- Guardrails/security proxy: “Is this prompt, data flow, or tool call allowed/suspicious?”
- Workflow runtime: “Will this code resume and retry reliably?”
- Observability: “What did the model and tools do?”
- Approval: “Did a person consent at this checkpoint?”
- Connector platform: “Can the agent authenticate to and invoke this tool?”

CommitLayer should answer:

> “Does this exact, immutable multi-action proposal remain within the confirmed intent and authority; what business state should it produce; how will partial effects be contained; and did the source of record actually reach that state?”

That is a product hypothesis, not a verified market fact.

## 6. Defensibility

### Easy to copy

- A state machine, approval screen, action risk labels, OPA integration, audit timeline, hash chain, Python decorator, or MCP proxy in isolation.
- Marketing language around “safe agents” or “transactional AI.”

### Potentially defensible

- An adopted open semantic action/change-set/verifier specification.
- Connector conformance tests and a high-quality failure-injection benchmark.
- Accumulated provider-specific knowledge about idempotency, reconciliation, preconditions, compensation, and evidence.
- Production data about failure modes and policy efficacy, subject to privacy constraints.
- Deep workflow integrations and credible receipts accepted by enterprise audit processes.
- Community trust earned through transparent limitations and reproducible safety claims.

The moat is ecosystem and operational evidence, not proprietary orchestration code.

## 7. Open-source adoption strategy

1. Publish a five-minute unsafe direct run and a protected run using identical agent output.
2. Make the specification, engine, verifier, and receipt validator inspectable under Apache-2.0.
3. Provide a connector conformance kit that injects timeout-after-success, duplicate callbacks, stale versions, and compensation failure.
4. Support observe-only mode so teams can assess policies before enforcing them.
5. Integrate with OPA/AuthZEN, OIDC providers, LangGraph, OpenTelemetry, and connector platforms.
6. Track adoption by successful local demos, new connector PRs, time-to-first-protected-action, repeat weekly active projects, and design partners—not GitHub stars alone.

## 8. Product validation questions

- Do prospective users submit whole plans, or do their agents emit one tool call at a time? If the latter, can a plan boundary be introduced without harming agent quality?
- Which external systems expose enough state for independent verification?
- Will teams move credentials behind CommitLayer, or only run advisory checks?
- Is the pain concentrated in duplicate/retry failures, authority mistakes, incorrect recipients, partial completion, or audit evidence?
- Does a “semantic diff” shorten human review time compared with raw tool approvals?
- Will connector owners maintain compensators and verifiers as APIs evolve?
- Does the buyer value a self-hosted execution plane, or prefer their existing workflow engine plus a library?

## 9. Research limitations

- No products were installed or benchmarked.
- Search visibility and public documentation may omit private-beta or enterprise capabilities.
- Vendor claims such as “signed,” “verified,” “tamper-evident,” or performance figures were not independently audited.
- Trademark, company registry, domain, GitHub organization, PyPI, and npm availability for “CommitLayer” need a formal launch-time clearance. A basic web/package search found no clearly conflicting agent product, but that is not legal clearance.
