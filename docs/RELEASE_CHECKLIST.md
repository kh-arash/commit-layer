# 0.8 release-candidate checklist

- [ ] `README.md` validation matrix passes from a clean checkout.
- [ ] Forced-RLS tests prove missing context denial and runtime `rolsuper=false`,
  `rolbypassrls=false`.
- [ ] OIDC issuer/audience/expiry and RBAC negative tests pass.
- [ ] Quota, callback workspace binding, secret canary, audit export, migration, clean install,
  backup/restore, and upgrade rehearsal pass.
- [ ] Property and IT demonstrations plus connector conformance pass.
- [ ] Wheel/sdist build twice with identical wheel SHA-256; isolated wheel imports public SDKs.
- [ ] CycloneDX SBOM and GitHub OIDC-signed provenance/SBOM attestations are attached.
- [ ] CodeQL, dependency, secret, filesystem, and container scans have no unaccepted
  high/critical result.
- [ ] Apache-2.0, contribution, security, compatibility, and receipt-limit documentation ship.
- [ ] Maintainer, security reviewer, and product owner record approval before publication.

This checklist is evidence, not self-approval. Phase 8 stops after producing a reproducible
candidate for independent approval.
