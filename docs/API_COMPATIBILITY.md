# CommitLayer pre-1.0 compatibility policy

Status: Phase 5 public-contract baseline

## Versioning

CommitLayer follows Semantic Versioning with a deliberately pre-1.0 public surface. The project version is `0.5.0` and the REST resource namespace remains `/v1`.

- Patch releases in `0.5.x` preserve documented SDK methods, REST paths, operation IDs, required request fields, response field meanings, and connector manifest semantics. Additive optional fields are allowed.
- A later `0.y.0` release may make a necessary breaking correction, but it must document the migration, retain an explicit deprecation window where technically safe, and update contract fixtures.
- Removal or semantic reuse of a `/v1` field, state, or operation requires a new API version. Unknown protected request fields continue to fail closed.
- Connector, action-schema, compensation, verifier, policy-bundle, and SDK versions are independent and explicitly pinned.

## REST contract

The authoritative Phase 5 operation IDs are tested in `tests/contract/test_public_contracts.py`. Mutating resources require trusted workspace/actor context and `Idempotency-Key`; approval, commit, compensation, and verification also use optimistic version binding.

A commit request contains only the expected plan digest. It cannot replace or edit the submitted plan. Verification and receipt endpoints trigger or read server-authored artifacts; the SDK has no method for supplying effect certainty, verification success, or a receipt digest.

## Connector compatibility

`ConnectorManifest`, `ActionManifest`, `CompensationManifest`, and `VerifierManifest` are immutable and digestible. An action registration must exactly match its connector version, action schema version, reversibility, effect flags, evidence requirements, and strict input schema before execution.

A manifest declaration is a claim, not proof. Conformance tests and independent provider observation remain required. Changing a connector/action/verifier version or schema invalidates any projection or approval that pinned the earlier digest.

`packages/application` is itself a consumer of `packages/connector_sdk`; connector-contract compatibility therefore protects both external connector authors and CommitLayer's internal orchestration engines.

## Deprecation process

1. Mark the old Python symbol or manifest version deprecated in release notes and documentation.
2. Keep behavior fixtures for both versions during the announced window where safety permits.
3. Provide an explicit replacement and migration example.
4. Never silently reinterpret a persisted plan, approval, effect, verification, or receipt.
## Phase 8 authentication and export additions

Version 0.8 adds `GET /v1/whoami` (`getAuthenticatedIdentity`) and
`GET /v1/audit-export` (`exportWorkspaceAudit`) without changing existing operation IDs.
Production accepts OIDC bearer tokens only; `sub`, `workspace_id`, and `roles` become trusted
server context after signature/issuer/audience/time validation. Development identity headers
remain a local-only compatibility mode. The Python client accepts either `access_token` or the
legacy development workspace/actor pair, never both. Audit export is workspace scoped and
labels receipts as unsigned.