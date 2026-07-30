# CommitLayer security and trust model

Status: Phase 8 self-hosted production controls validated; external penetration test not claimed

Scope: MVP architecture plus explicit production gaps

## 1. Trust objective

CommitLayer reduces the chance and impact of unsafe external effects from fallible or malicious agents. It is not a sandbox, identity provider, secret manager, DLP product, or proof that an external provider behaved honestly.

The critical security property is:

> A protected write executes only through a registered connector, under authenticated and bounded authority, against the exact approved plan revision, after deterministic checks, with durable effect tracking and independent outcome evidence.

This property is false if the agent can use alternate credentials or network paths. Every receipt must declare enforcement mode (`enforced` or `observe_only`) and coverage limitations.

## 2. Control distinctions

| Control | Question | MVP authority |
|---|---|---|
| Authentication | Who is the user, agent, service, connector, or callback sender? | Development adapter initially; external OIDC/workload identity later |
| Authorization | May this subject invoke this action on this resource? | Authenticated claims plus deterministic policy/external PDP |
| Business-policy validation | Does the proposed state transition obey domain rules and authority limits? | Versioned deterministic policies over observed evidence |
| Semantic validation | Does the plan mean what its registered schema and intent say? | Registered schemas/hooks; LLM advice never sufficient for a write |
| Execution safety | Can retries, ordering, concurrency, and partial failure avoid or contain duplicate/inconsistent effects? | Executor, idempotency, preconditions, reconciliation, compensation |
| Auditability | Can an investigator trace and detect later mutation of the recorded chain? | Immutable events, event hash chain, final digest, OTel export; optional later signature |
| Outcome verification | Did authoritative business state meet the declared conditions? | Versioned independent verifiers with evidence and freshness |

## 3. Trust boundaries

1. **User/agent to API:** all proposal fields are untrusted, including claimed actor, risk, reversibility, cost, target, and idempotency.
2. **CommitLayer to identity provider:** claims are trusted only after issuer, audience, signature, expiry, and delegation validation.
3. **Core to connector:** connectors are privileged code in MVP. Their manifests and results are not treated as final policy or verification evidence without independent checks.
4. **Connector to external system:** responses may be delayed, duplicated, stale, inconsistent, or ambiguous.
5. **Callback ingress:** payloads are hostile until authenticated and deduplicated.
6. **API/worker to PostgreSQL:** database constraints protect integrity, but a database administrator can mutate state; signatures outside the DB provide tamper evidence, not prevention.
7. **Console/approver:** rendered action content may contain untrusted text designed to mislead the approver.
8. **Telemetry/export:** logs and traces can leak prompts, PII, tokens, or action inputs unless minimized/redacted.

## 4. Assets

- External-system credentials and credential handles.
- User and workload identities, delegation chain, and authority limits.
- Intent, plan, change-set, policy, and approval digests.
- Connector and verifier code/version provenance.
- Idempotency keys and external identifiers.
- Provider state snapshots and evidence.
- Append-only audit timeline and final transaction digest; signing keys only if Phase 8 validation justifies them.
- Cross-tenant data and policy bundles.
- Availability of the preflight/commit/approval path.

## 5. Threats and controls

| Threat | Example | Required controls | MVP status |
|---|---|---|---|
| Prompt injection changes tool plan | Untrusted work-order note tells agent to notify an attacker | Treat plan as untrusted; scope/recipient policy; registered schemas; data-flow guard integration; never use prompt text as authority | Core controls included; advanced prompt/DLP detection integrated later |
| Malicious/compromised agent | Agent lies about cost, reversibility, target, or prerequisite | Ignore agent risk/capability claims; query authority/state; default deny; exact-plan execution | Included |
| Confused deputy | Broad service credential acts beyond delegating user | Bind user+agent+workspace+intent; downscope credential handles; policy checks both identities | Demo adapter; production token exchange later |
| Forged action metadata | Agent labels a send as read-only | Semantic type must resolve to signed/registered manifest; server derives effect flags/risk | Included |
| Overprivileged connector | Connector token can modify unrelated resources | Per-connector/action credentials, secret broker, target allowlist, egress restriction | Demo uses scoped credentials; production hardening later |
| Enforcement bypass | Agent calls provider directly | Remove provider secrets from agent; network/egress route; separate service account; coverage attestation | Required deployment condition; local demo enforced |
| Cross-tenant access | Crafted ID reads another workspace | Workspace-scoped repositories, composite constraints, authorization, RLS, negative tests | Keys now; forced RLS before multi-tenant release |
| Replay | Reuse old approval or commit request | Nonce/idempotency, expiry, exact digest binding, state transition guards | Included |
| Approval spoofing | Agent submits “approved=true” | Approval is a server-created immutable artifact by authenticated approver; separation-of-duty policy | Development identity first |
| Approval laundering | Plan changes after approval | New immutable revision, re-preflight, invalidate old approvals; commit checks all digests | Included |
| Receipt tampering | DB row edited after incident | Canonical serialization, event/previous-event hashes, final digest; public-key signature only for an independently verifiable receipt | Hash chain/digest in Phase 4; signing conditional in Phase 8 |
| Signing-key compromise | Attacker forges signed receipts | Restricted key access, key IDs/rotation, KMS/HSM, external checkpoint/export | Not applicable until signing is justified and implemented |
| Secret leakage | Token placed in action input/log/evidence | Opaque credential handles, schema-level secret prohibition, redaction, structured allowlisted telemetry, encrypted object storage | Basic controls MVP; external secret manager later |
| Data exfiltration through allowed tool | Tenant data sent via permitted notification | Target/domain allowlists, purpose/scope constraints, data classification, sequence/data-flow policy, least-privilege connector | Recipient/scope example MVP; general DLP integration later |
| TOCTOU | Tenant or cost changes after approval | Snapshot versions/freshness, precondition recheck immediately before write, conditional provider writes, final verification | Included |
| Policy bypass/unavailability | Engine throws or bundle missing | Protected writes fail closed; pinned bundle digest; no catch-and-allow; health metrics | Included |
| Policy supply-chain compromise | Malicious code rule permits everything | Trusted policies only, reviewed/versioned artifacts, dependency pinning, provenance/SBOM later | Trusted code MVP; signing/attestation later |
| Denial of service | Huge plan, dependency graph, evidence, retry loop | Schema/body/count/depth limits, DAG validation, quotas, bounded policy runtime, retry/deadline caps | Static limits MVP; distributed rate limits later |
| Unsafe compensation | Cancel action affects a newer legitimate reservation | Separate semantic action, current-state preconditions, policy, approval when needed, idempotency, verification | Included for demo |
| Duplicate callback/redelivery | Provider sends completion twice | Signature, timestamp window, inbox unique provider ID, idempotent reconciliation | Included |
| Timeout after success | Dispatch succeeds but client sees timeout | Stable provider key, reconcile by key/business identity before retry; manual review if unknowable | Central failure test |
| False success | 2xx response but wrong tenant/vendor/state | Independent source-of-record verifier, required evidence, freshness, no self-attestation | Central feature |
| UI deception | External name contains HTML or approval-like text | Contextual escaping, no raw HTML, structured trusted/untrusted labels, show stable IDs and diffs | Required in UI phase |
| SSRF/provider endpoint abuse | Connector input controls base URL | Fixed connector endpoints/allowlists, URL parsing, egress policy, no arbitrary proxy in core | Included by design |
| Mass assignment / schema smuggling | Extra JSON fields alter execution | Strict Pydantic/JSON Schema, reject unknown protected fields, canonicalize only validated structures | Included |
| Concurrent commits | Two workers execute same action | State/version guard, unique idempotency scope, row lease, reconciliation, external uniqueness where possible | Included |

## 6. LLM decision boundary

### LLM use allowed

- Draft an intent contract from original text.
- Suggest semantic type among registered candidates.
- Extract tentative targets/amounts/categories.
- Summarize a deterministic change set and policy findings.
- Explain uncertainty and propose remediation.
- Rank manual-review evidence.

Every LLM-derived field records model/provider/version/prompt-template digest and `model_suggested` provenance. Deterministic schema validation follows. For the compact Intent Contract, an LLM may draft `goal`, propose `scope`, `allowed_effects`, and `required_outcomes`; authenticated context alone supplies `actor_id`, and trusted authority/policy/human confirmation supplies scope, effect authority, and constraints. A high-impact agent cannot both author and be the sole interpreter of its own authorization contract.

### LLM use prohibited as final authority

- Authentication, identity linkage, or delegation.
- Creating or widening resource scope, financial authority, or allowed effects.
- Final allow/deny/approval-required policy result.
- Declaring an operation idempotent/reversible or generating a runtime compensator.
- Treating a provider response as authoritative outcome proof.
- Marking a transaction VERIFIED.
- Signing a receipt or deciding that missing evidence is acceptable.

If semantic classification remains ambiguous for a write, the safe outcomes are deny, request clarification, or manual review.

## 7. Approval security

An approval artifact contains:

- workspace and approver authenticated subject;
- approver role/authority snapshot and issuer;
- transaction, intent revision, plan revision, change-set digest;
- policy bundle digest and required role;
- decision, reason, issued/expiry timestamps;
- optional step-up authentication context;
- nonce and audit event reference.

Rules:

- The proposer cannot satisfy a separation-of-duty requirement.
- UI shows semantic diff, exact recipients/amounts, irreversible actions, assumptions, and unresolved projections.
- Approval of a summary alone is invalid; the summary and machine digest are linked.
- Expiry, state change, policy change, connector schema change, new observation, or plan change forces re-preflight if configured by policy.
- Reject and revoke are append-only decisions; history is never overwritten.

## 8. Tenant isolation

### MVP foundation

- `workspace_id` is supplied from authenticated server context, never accepted as authoritative from resource JSON.
- Every aggregate and query is workspace scoped.
- Natural/external IDs are unique within workspace, not globally assumed.
- Cache/idempotency/object-store/audit keys include workspace.
- Cross-workspace foreign keys use composite keys where practical or application+database constraints.
- Tests create two workspaces with colliding external IDs and attempt reads, writes, callbacks, approvals, receipts, and idempotency collisions.

### Before multi-tenant production

- Force PostgreSQL RLS for non-owner runtime roles; deny when workspace context is missing.
- Separate migration/admin and runtime roles; runtime has no `BYPASSRLS`.
- Per-workspace signing/crypto key derivation or managed-key mapping if signed receipts are enabled.
- Object storage policies and encryption context include workspace.
- Tenant-aware quotas and telemetry without raw tenant ID as an unbounded metric label.
- Security review of support/admin impersonation and break-glass audit.
- Dedicated-deployment option for customers requiring stronger isolation.

## 9. Reliability as security

- Retry only classified transient failures and cap attempts/deadlines.
- Never blindly retry an ambiguous write.
- External effects have certainty `confirmed`, `probable`, `absent`, or `unknown`; `unknown` blocks dependent irreversible work.
- Compensation failure is visible and terminal/manual, not hidden behind “rolled back.”
- Policy and verifier dependencies fail closed for protected writes.
- Recovery tooling creates audited commands; no direct database status edits.
- Replay defaults to evaluation-only against recorded artifacts; re-execution requires a new transaction and authority.

## 10. Security validation

Required test classes:

- seeded safe plans that must pass, unsafe plans that must fail, false-block analysis, and unnecessary-approval/approval-fatigue measurement;
- schema fuzzing and unknown-field rejection;
- action graph size/cycle/dependency attacks;
- forged risk/effect/reversibility metadata;
- prompt-injected tenant notes and recipient exfiltration;
- stale/replayed/altered approvals;
- plan mutation after approval;
- cross-workspace ID collisions and callback routing;
- concurrent commits and duplicate idempotency keys;
- callback signature, age, and duplicate tests;
- timeout-after-success reconciliation;
- reconciliation finding an existing effect, retry with the same idempotency key, and rejection of a different key for the same logical retry;
- partial failure before an irreversible action, after a compensable action, after an irreversible action, and failed compensation;
- unknown external state blocking unsafe dependents;
- canonicalization/hash-chain/final-digest golden vectors and mutation detection; signing/wrong-key vectors only when Phase 8 enables signatures;
- secret canaries in inputs, exceptions, logs, traces, receipts, and UI;
- SSRF/endpoint and header injection;
- policy exception/unavailable/malformed-result fail-closed tests;
- compensation state-change race and compensation failure;
- verifier stale/read-error/contradictory evidence;
- verifier disagreement and cross-vertical connector conformance;
- permission test proving the demo agent lacks direct protected-write credentials.

Continuously asserted invariants:

- no irreversible action executes before all required gates pass;
- an approval applies only to the exact approved plan/change-set digest;
- one logical action produces at most one confirmed external effect;
- an unknown external effect blocks unsafe dependent actions;
- `VERIFIED` requires explicit registered-verifier success;
- an LLM response alone cannot authorize, verify, compensate, or sign a transaction;
- generic core modules never import Property Operations or IT Operations modules.

## 11. Residual risk and honest claims

Even after the MVP:

- A compromised connector/control service can create a false record at execution time.
- Hash chains and any later signatures reveal certain later mutations; they do not guarantee the event was truthful. Before signatures/external anchoring, a privileged actor able to replace both evidence and the final digest remains inside the trust boundary.
- A provider with no idempotency or lookup facility can leave an unknowable effect after a timeout.
- Notification recall, human knowledge, physical dispatch, and many financial/legal effects cannot be undone.
- Independent verification is limited by the independence, consistency, freshness, and access of the source queried.
- Policies can be complete and deterministic yet wrong.
- An agent with an ungoverned path can bypass CommitLayer.

These limitations belong in the product UI, receipt coverage statement, and public documentation.

## 12. Phase 8 release control status

The self-hosted 0.9 topology implements strict OIDC claim validation, route RBAC, forced RLS,
separate non-superuser/non-`BYPASSRLS` runtime and migration logins, transaction-local tenant
context, workspace quotas, allowlisted secret references, callback workspace binding, and
workspace-scoped audit export. CI blocks high/critical dependency, filesystem, container,
secret, and CodeQL findings; release artifacts carry a CycloneDX SBOM and GitHub OIDC-backed
provenance/SBOM attestations.

Connector code remains privileged reviewed deploy-time code. Arbitrary uploaded connectors are
unsupported, not weakly sandboxed. Receipt signing remains deferred for the evidence-backed
reasons in `docs/security/RECEIPT_SIGNING_DECISION.md`. The focused accepted-risk register is
`docs/security/PHASE8_THREAT_REVIEW.md`.
## 13. Stabilized authentication and callback configuration

Runtime authentication has an explicit environment gate. `development_headers` is valid only when `COMMITLAYER_ENVIRONMENT=development`; selecting it in production is a fatal configuration error. Production OIDC startup also fails closed unless a validator has complete issuer, audience, and JWKS configuration. Identity middleware removes proposal-supplied identity headers before establishing trusted actor, workspace, and role context.

Callback HMAC credentials are resolved with a `CallbackSecretScope` containing workspace, connector, and purpose. Signatures continue to bind timestamp, workspace, and raw body, use a five-minute freshness window and constant-time comparison, and are authenticated before JSON parsing. Provider event IDs remain workspace-scoped and idempotent. The Property Operations environment adapter supports per-workspace secret references; a global production callback secret is accepted only when exactly one workspace is configured.

These controls narrow configuration and credential blast radius but do not turn environment variables into a secrets platform, prove callback payload truth, or sandbox connector code. Production deployments should use the existing allowlisted secret-reference mechanism and maintain connector-specific credential rotation and audit procedures.