# 0.9 release-candidate checklist

- [ ] CI passes on CPython 3.12 and 3.13: frozen lock, Ruff, formatting, mypy, tests, architecture, security, repository hygiene, package build, and wheel inspection.
- [ ] PostgreSQL CI applies Alembic migrations and passes integration, migration, reliability/security, forced-RLS, and `alembic check` validation.
- [ ] Docker Compose files render, the test and runtime targets build, and essential reliability, Property Operations, and IT Operations smoke tests pass.
- [ ] Generic API construction is database-independent; the production Property composition root constructs PostgreSQL explicitly; generic API/public modules have no vertical imports.
- [ ] Isolated wheel imports `CommitLayerClient` and `ConnectorManifest` through `commitlayer.*`; wheel contents exclude apps, demos, tests, build output, artifacts, and local configuration.
- [ ] Legacy `packages.*` public import compatibility and the documented 0.9 migration path are covered by contract tests.
- [ ] Production rejects development-header authentication and fails closed when OIDC issuer, audience, or JWKS settings are incomplete.
- [ ] Callback HMAC secrets are scoped by workspace, connector, and purpose; cross-workspace, stale, malformed, and duplicate-event cases pass.
- [ ] Forced-RLS tests prove missing-context denial and runtime `rolsuper=false`, `rolbypassrls=false`.
- [ ] Quota, secret-canary, audit-export, migration, clean-install, backup/restore, and upgrade rehearsals pass.
- [ ] Property and IT demonstrations plus connector conformance pass.
- [ ] Wheel/sdist build twice with identical wheel SHA-256; CycloneDX SBOM and GitHub OIDC-backed provenance/SBOM attestations are attached.
- [ ] CodeQL, dependency, secret, filesystem, and container scans have no unaccepted high/critical result.
- [ ] Apache-2.0, contribution, security, compatibility, supported-Python, package-content, and receipt-limit documentation ship.
- [ ] Maintainer, security reviewer, and product owner record approval before publication.

This checklist is evidence, not self-approval. No workflow publishes a package or container automatically; the existing release workflow creates reviewable release artifacts only.