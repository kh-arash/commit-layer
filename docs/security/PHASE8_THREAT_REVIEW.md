# Phase 8 focused threat review

Status: maintainer review complete; independent external penetration testing is not claimed.

## Validated controls

- OIDC accepts RS256 only and validates signature, issuer, audience, expiry, issued-at, and
  optional not-before before claims become trusted context.
- RBAC protects viewer, operator, approver, and auditor surfaces. Proposal identity headers are
  removed and replaced with validated claims in OIDC mode.
- PostgreSQL enables and forces RLS on every workspace-bearing table. Missing context evaluates
  to no rows. The runtime login is neither owner, superuser, nor `BYPASSRLS`.
- Callback HMAC input binds timestamp, workspace, and raw body; inbox keys remain workspace
  scoped.
- Per-workspace action/open-transaction quotas and static request limits bound the first DoS
  surface. Retries and leases remain bounded.
- Production credentials have no fallback. Only allowlisted secret references can resolve.
- Dependency, filesystem/container, CodeQL, secret, SBOM, provenance, and reproducibility gates
  are release workflow requirements.

## Connector isolation decision

Bundled connectors remain trusted, reviewed, in-process deploy-time code. This is sufficient
for the two included demos but is not a sandbox. Untrusted/customer-uploaded connectors are
rejected in 0.8; no dynamic module path, arbitrary provider base URL, or uploaded code endpoint
exists. Deployers should use fixed provider endpoints, least-privilege credentials, and egress
allowlists. A process/container sandbox requires a separately designed RPC and credential
broker and is intentionally deferred rather than simulated.

## Accepted residual risks

| Severity | Risk | Decision |
|---|---|---|
| Medium | A compromised trusted connector/API can create false evidence at execution time. | Accepted for self-hosted 0.8; restrict code/deployment authority and use source-of-record verification. |
| Medium | A DB administrator can rewrite history and the unsigned digest together. | Accepted because no external signing trigger exists; see receipt decision. |
| Medium | Compose is single-host and has no automatic HA/failover. | Accepted; backup/restore rehearsal is mandatory and no HA claim is made. |
| Low | Development-header mode can be unsafe if exposed. | Accepted only for local use; production Compose forces OIDC. |

No known high or critical finding is open. CI treats new high/critical dependency, filesystem,
container, secret, or CodeQL findings as release blockers unless this table records an owner,
expiry, compensating control, and explicit maintainer/security acceptance.
