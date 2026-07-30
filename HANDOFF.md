# CommitLayer project handoff

Last updated: 2026-07-30
Repository: `C:\Users\khosh\commit-layer2`
Branch: `main`
Committed baseline: `da7d683 feat: implement Phase 8 security hardening`
Working tree: 0.9 release-readiness stabilization is implemented and validated but not committed.

## Read this first

Phases 1–8 are approved. Phase 9 is not approved and must not be started without separate traction evidence and explicit user authorization. The current working tree is a focused stabilization of the approved Phase 8 system; preserve it when starting a new session.

The authoritative scope is `PLAN.md`, the mandatory agent rules are `AGENTS.md`, and every command in the `README.md` validation matrix must be run before reporting a later implementation complete. This handoff is operational context, not permission to alter architecture or phase scope.

## Project goal

CommitLayer is a self-hosted transaction manager for agent-initiated business actions. It makes an entire proposed plan reviewable before execution, applies deterministic policy to immutable revisions, binds approval to exact digests, executes durably and idempotently, reconciles ambiguous writes before retry, contains partial failures, verifies outcomes independently, and emits hash-linked unsigned receipts.

The primary proof is Property Operations. IT Operations is the deliberately bounded second-vertical proof that the connector/application contracts generalize without changing generic code.

## Current architecture

CommitLayer remains one Python modular monolith with explicit process and package boundaries:

```text
agent / SDK
    |
    v
FastAPI generic control API ---- OIDC/RBAC ---- trusted actor/workspace context
    |                                      |
    |                                      +---- transaction-local PostgreSQL RLS context
    v
application lifecycle ---- deterministic policy ---- PostgreSQL source of truth
    |
polling worker / outbox
    |
registered connector ---- execute / reconcile / compensate / verify
    |
external provider ---- evidence ---- hash-linked unsigned receipt
```

The generic API factory is `apps.api.create_app(ApiDependencies(...))`. It imports no vertical and constructs no database engine. `apps.property_operations_api` is the explicit Property Operations composition root; its production bootstrap constructs PostgreSQL, registers the Property connector/verifier, injects health and clock dependencies, adds the scoped callback route, and exports `bootstrap:app` for Uvicorn.

Generic contracts remain implemented in `packages/core` and `packages/application`. Infrastructure adapters remain under `packages/persistence_postgres`, `packages/auth_oidc`, `packages/secrets`, `packages/policy_opa`, `packages/connector_sdk`, `packages/sdk_python`, and `packages/adapter_langgraph`. The professional public namespace is under `src/commitlayer`. Property and IT concepts remain under `demo/property_operations` and `demo/it_operations`.

The self-hosted topology has API, polling worker, migration job, PostgreSQL 17, and the Property reference provider. API and worker share the codebase and schema; this is not a microservice architecture. Runtime and migration database roles are separate, the runtime role is neither superuser nor `BYPASSRLS`, and forced RLS covers tenant tables.

## Important decisions and constraints

- Submitted plans are immutable. Remediation always creates a new `PlanRevision` and visible `ChangeSet`; approval binds to exact intent, plan, change-set, policy, and observation digests.
- Actor/workspace identity comes only from trusted application context. Proposal-supplied headers are removed/replaced by validated context.
- Production authentication is OIDC only. `development_headers` is valid only with `COMMITLAYER_ENVIRONMENT=development`; production plus development headers is a fatal configuration error. Missing production OIDC configuration fails startup.
- OIDC remains the narrow, strict RS256 profile already approved: issuer, audience, signature, expiration, issued-at, not-before, workspace, and role claims are validated.
- PostgreSQL is the source of truth. The worker uses polling, leases, and outbox state. Do not add Redis, RabbitMQ, Kafka, Temporal, or a workflow engine without a later approved evidence gate.
- Authoritative business policy is deterministic trusted Python. The OPA/AuthZEN adapter is a fail-closed integration proof, not a replacement policy language.
- Connectors are privileged reviewed deploy-time code. There is no dynamic plugin marketplace, customer-uploaded code, or claimed sandbox.
- Callback HMAC credentials resolve by `(workspace, connector, purpose)`. Signatures still bind timestamp + workspace + raw body, use a five-minute freshness window and constant-time comparison, and provider event IDs remain idempotent.
- Production global Property callback secrets are permitted only for one explicitly configured workspace. Multi-workspace deployments use workspace-to-environment-reference mappings.
- Receipts remain canonical SHA-256 hash-linked and unsigned. They do not prove provider truth and do not resist an administrator able to replace both evidence and retained digests. ADR-012 signing triggers remain unmet.
- No microservices, Kubernetes, hosted control plane, blockchain, frontend framework, asynchronous scheduler, public signing system, or unrelated Phase 9 infrastructure was added.

## Public API and packaging

Version is `0.9.0`; supported Python is `>=3.12,<3.14` and CI covers 3.12 and 3.13. REST remains `/v1`; route paths and operation IDs are unchanged.

Preferred imports:

```python
from commitlayer import CommitLayerClient
from commitlayer.connectors import ConnectorManifest, ConnectorRegistry
from commitlayer.core import Intent, Transaction
```

Temporary pre-1.0 compatibility imports remain and are contract-tested:

```python
from packages.sdk_python import CommitLayerClient
from packages.connector_sdk import ConnectorManifest
```

New code must use `commitlayer.*`. The compatibility modules may be removed only in a future documented `0.y.0` after a deprecation window.

The library wheel contains `commitlayer` and the temporary `packages.*` compatibility tree. It excludes apps, demos, tests, docs, generated artifacts, build output, and local configuration. Distribution console scripts were removed; repository/container services use explicit module paths.

## Stabilization work completed

- Split the former oversized Property-coupled API into generic dependencies, models, headers, and transaction/approval/compensation/verification/receipt/system routers.
- Added the explicit Property Operations composition, bootstrap, and callback router while retaining behavior and operation IDs.
- Removed module-import database construction from generic API code. Injected repositories do not build an engine; production composition still does.
- Added construction regressions proving generic import has no PostgreSQL module dependency, injected construction does not call `build_engine`, and production construction does.
- Added fail-closed authentication configuration and its development/production/OIDC tests.
- Split the secrets package into a base manager and scoped callback authentication contract; added cross-workspace, stale, malformed, and configuration tests.
- Added `src/commitlayer`, migrated examples/contracts/conformance code to preferred imports, retained legacy identity re-exports, and narrowed wheel contents.
- Set the supported Python range to 3.12–3.13 and regenerated `uv.lock`.
- Expanded GitHub CI with a Python 3.12/3.13 quality matrix, PostgreSQL/Alembic/RLS job, Docker reliability/reference-demo job, wheel inspection, and hygiene checks. Existing CodeQL/release branch targets now use `main`. No automatic package or image publication was added.
- Expanded `.gitignore` and `.dockerignore`; added tracked-repository and built-wheel hygiene validation.
- Reworked Docker into test and runtime targets. Test images contain tests and both demos. Runtime images use the prebuilt virtualenv without dependency synchronization and contain only generic API, Property composition/provider, worker, migrations, and library packages.
- Added ADR-016 and updated architecture, security, quickstart, connector, compatibility, release, README, and plan status documentation.
- Corrected CI/README migration ordering: database fixtures intentionally tear down temporary schemas, so CI restores Alembic head before the final drift check.
- Corrected README container ordering: the API/worker health smoke stops those background processes before one-shot Phase 3/4 demos, preventing a legitimate lease race during sequential validation.

## Current validation status

Final local results for this working tree:

- `uv lock --check`: passed, 64 packages resolved.
- Ruff lint and formatting: passed.
- Strict Mypy: passed for 183 source files.
- Host Pytest: 94 passed, 34 environment-dependent skips, one upstream TestClient deprecation warning.
- Architecture check, Phase 8 security gate, repository hygiene, and `git diff --check`: passed.
- `uv build`: built `commit_layer-0.9.0.tar.gz` and wheel; wheel-content validation passed.
- Reproducible two-wheel build: passed at `sha256:267312fb20d33f85d2cdec586d045b16c93a9922939f264ebbd152f341fcf194`; isolated `commitlayer.*` imports passed.
- Dependency audit: no known vulnerabilities. CycloneDX SBOM generation passed.
- Phase 1/2 commands and SDK, connector, and LangGraph examples passed.
- Container reliability: 127 passed, one intentional skip because production/test images exclude Git checkout metadata, one upstream warning.
- Phase 3 and Phase 4 durable demos passed.
- Property Operations Phase 6 benchmark passed: 5/5 named unsafe outcomes contained, 100% safe corpus, terminal states `COMPENSATED`, `VERIFIED`, `VERIFIED`, receipts locally valid and explicitly unsigned.
- IT Operations Phase 7 proof passed with zero generic contract changes and all acceptance flags true.
- Host PostgreSQL integration/migration/security selection: 25 passed; forced-RLS and no-bypass coverage included.
- Alembic restore to head and `alembic check`: passed with no new upgrade operations.
- Both Compose configurations render; test and runtime images build.
- Clean self-hosted install, health checks, backup, restore, migration replay, API/worker restart, and teardown passed after the final runtime-image changes.
- Runtime image inspection proved `tests`, IT demo, and unrelated apps are absent.

Hosted GitHub Actions, CodeQL, Gitleaks, Trivy, and release attestations were not executed locally. Do not claim they passed until the remote workflows run.

## Remaining tasks, ordered by priority

1. Review the uncommitted 0.9 stabilization diff, especially generic/vertical boundaries, OIDC configuration, callback scope resolution, wheel allowlist, runtime image contents, and CI YAML.
2. Run the checked-in GitHub workflows on the remote repository. Resolve any failure or high/critical finding; do not add a CI badge until the workflow has actually run successfully.
3. Obtain maintainer, security reviewer, and product-owner sign-off using `docs/RELEASE_CHECKLIST.md`.
4. Commit and push only when explicitly requested. Do not publish a package or image automatically.
5. Complete the older external evidence backlog: Phase 0 interviews/vendor trials and Phase 6 design-partner comprehension remain open product evidence, not implementation defects.
6. Do not start Phase 9 without separate user approval and the traction/SLO evidence required by `PLAN.md`.

## Known bugs, limitations, and technical debt

- One upstream FastAPI/Starlette `TestClient` deprecation warning remains. It is not caused by the stabilization and should be handled when the upstream-supported replacement is available.
- Remote CI/security scanners and human release approvals remain unverified.
- The public wheel still includes internal `packages.*` modules to honor the temporary compatibility window. This is intentional migration debt, not the long-term namespace.
- The library dependency set still includes server/persistence dependencies; splitting distributions/extras was deliberately rejected as unnecessary complexity for this release.
- `ApiDependencies` intentionally uses narrow explicit values and some `Any` at infrastructure boundaries; no DI framework or speculative universal repository/connector hierarchy was introduced.
- Generic API construction is database-independent, but the Property production bootstrap correctly imports and constructs PostgreSQL infrastructure.
- The self-hosted release is single-host Compose with no HA/failover or universal RPO/RTO guarantee. Backups require operator-controlled encrypted off-host retention.
- Worker tenant scope remains an explicit `COMMITLAYER_WORKSPACE_IDS` allowlist; changes require configuration/restart.
- OIDC does not provide token exchange, refresh UX, SSO/SCIM catalog, or identity-provider administration.
- Quotas cover body size, plan actions, and open transactions; distributed rate limiting is deferred.
- Connectors remain trusted in-process code; there is no arbitrary uploaded-code sandbox or secret broker.
- Receipts remain unsigned with the limitations described above.
- Property and IT providers are reference/demo systems, not production SaaS integrations.
- Phase 0 and Phase 6 external evidence gaps remain open.

## Running and testing

Use the complete matrix in `README.md`. Common host commands:

```powershell
uv lock --check
uv run ruff check .
uv run ruff format --check .
uv run mypy src packages apps demo scripts tests examples
uv run pytest
uv run python scripts/check_architecture.py
uv run python scripts/security_gate.py
uv run python scripts/validate_repository_hygiene.py
uv build
uv run python scripts/validate_wheel_contents.py
```

Development services and reference validation:

```powershell
docker compose -f deploy/compose/compose.yaml up -d --build --wait api worker
docker compose -f deploy/compose/compose.yaml stop api worker
docker compose -f deploy/compose/compose.yaml run --rm reliability
docker compose -f deploy/compose/compose.yaml run --rm phase6-demo
docker compose -f deploy/compose/compose.yaml run --rm phase7-demo
```

Generic library use and repository ASGI bootstrap:

```powershell
uv run --isolated --with . python -c "from commitlayer import CommitLayerClient; from commitlayer.connectors import ConnectorManifest; print('ok')"
uv run uvicorn apps.property_operations_api.bootstrap:app --host 127.0.0.1 --port 8008
```

PowerShell virtualenv activation, if needed, is:

```powershell
.\.venv\Scripts\Activate.ps1
```

Self-hosted install/recovery commands are in `docs/operations/SELF_HOSTED.md`. Use a real ignored `.env`; `.env.example` contains validation placeholders only.

## Important files and responsibilities

| File or directory | Responsibility |
|---|---|
| `AGENTS.md` | Mandatory package, phase, identity, and validation rules |
| `PLAN.md` | Authoritative phase scope, progress, acceptance, and authorization gates |
| `README.md` | Authoritative run and validation matrix |
| `pyproject.toml`, `uv.lock` | 0.9 packaging, Python range, dependency lock, lint/type/test configuration |
| `src/commitlayer/` | Preferred public Python namespace and typed-package marker |
| `apps/api/` | Generic FastAPI factory, injected dependencies, request models, headers, and focused routers |
| `apps/property_operations_api/` | Property composition root, production bootstrap, and scoped provider callback route |
| `apps/worker/` | PostgreSQL polling worker process role |
| `packages/core/` | Immutable generic domain model and canonical digests |
| `packages/application/` | Generic preflight, execution, reconciliation, compensation, verification, and receipt services |
| `packages/persistence_postgres/` | PostgreSQL repository, models, migrations, tenant context, RLS-aware persistence |
| `packages/auth_oidc/` | OIDC validation, identity middleware, RBAC, and environment-gated auth configuration |
| `packages/secrets/` | Allowlisted secret references and scoped callback HMAC authentication |
| `packages/connector_sdk/` | Versioned connector/verifier/compensation manifests and conformance helpers |
| `packages/sdk_python/` | Async REST client retained behind `commitlayer.sdk` |
| `demo/property_operations/` | Property domain, provider, policy, connector, scenarios, and benchmark |
| `demo/it_operations/` | Second-vertical contract-reuse proof |
| `deploy/compose/Dockerfile` | Multi-stage base/test/minimal-runtime image |
| `deploy/compose/compose.yaml` | Development/test database, provider, API/worker, reliability, and demo services |
| `deploy/self-hosted/` | Production-oriented Compose, DB role bootstrap, backup/restore, operations docs |
| `scripts/check_architecture.py` | Generic-to-vertical import enforcement |
| `scripts/security_gate.py` | Static Phase 8 fail-closed/security invariants |
| `scripts/validate_repository_hygiene.py` | Tracked-cache/secret/build-output and architecture gate |
| `scripts/validate_wheel_contents.py` | Public wheel allowlist and debris rejection |
| `scripts/verify_reproducible_build.py` | Two-build wheel digest equality proof |
| `tests/unit/test_api_construction.py` | Database-independent factory and production construction regression |
| `tests/security/test_phase8_auth.py` | Development/production/OIDC configuration and authorization behavior |
| `tests/security/test_callback_authentication.py` | Scoped HMAC, cross-workspace, freshness, and Property secret configuration |
| `tests/packaging/test_release_hygiene.py` | Synthetic and current-checkout repository/wheel hygiene behavior |
| `docs/API_COMPATIBILITY.md` | 0.9 namespace migration and REST/deprecation promises |
| `docs/adr/016-generic-api-composition-and-public-namespace.md` | Stabilized composition and packaging decision |
| `docs/RELEASE_CHECKLIST.md` | Remote CI/security/human release gates |

## New-session instructions

1. Read `AGENTS.md`, this file, `PLAN.md`, `README.md`, ADR-016, and the relevant architecture/security/compatibility docs before editing.
2. Inspect `git status --short --branch`; the stabilization changes are intentionally uncommitted as of this handoff.
3. Preserve generic/vertical direction. `apps/api`, `src/commitlayer`, and generic packages must never import a demo.
4. Preserve REST paths and operation IDs, trusted identity sourcing, exact-plan/digest approval, reconciliation, compensation, verification, RLS, audit chaining, and unsigned-receipt limitations.
5. Treat production auth or secret misconfiguration as fatal/fail-closed.
6. Do not silently mutate plans or add speculative abstractions/infrastructure.
7. Run every `README.md` validation command before reporting a later implementation complete.
8. Update only planning progress/status sections when appropriate.
9. Do not commit, push, release, or begin Phase 9 without explicit user authorization.
10. On this Windows workspace, Git may warn that the user-level global ignore file is inaccessible and that LF will become CRLF. These warnings have not affected validation. The patch helper may fail to update existing files with a Windows sandbox refresh error; verify diffs carefully if an exact fallback editor is required.