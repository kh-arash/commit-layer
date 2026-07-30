# Compatibility and support

CommitLayer 0.9 is a pre-1.0 release candidate. Python 3.12 and 3.13, PostgreSQL 17, and the
versioned REST/connector contracts documented in `docs/API_COMPATIBILITY.md` are supported.
The self-hosted topology is Docker Compose on a single host; Kubernetes and managed hosting
are not supported.

Patch releases preserve existing operation IDs and additive response compatibility. A
connector manifest version change invalidates projections and approvals as already documented.
Database upgrades are forward-only in production: back up, restore-rehearse, stop writers,
run Alembic, validate, then restart. The preceding minor release receives critical security
fixes for 90 days after a successor is published.

There are no TypeScript/.NET SDKs, SSO/SCIM catalog, asynchronous verifier scheduler,
customer-uploaded connector sandbox, or signed receipt verifier in 0.9.
