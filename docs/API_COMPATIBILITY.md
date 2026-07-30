# CommitLayer pre-1.0 compatibility policy

Status: 0.9 stabilization baseline

## Versioning

CommitLayer follows Semantic Versioning with a deliberately pre-1.0 public surface. The project version is `0.9.0`, supports CPython `>=3.12,<3.14`, and retains the REST resource namespace `/v1`.

- Patch releases in `0.9.x` preserve documented SDK methods, REST paths, operation IDs, required request fields, response field meanings, and connector manifest semantics. Additive optional fields are allowed.
- A later `0.y.0` release may make a necessary breaking correction, but it must document the migration, retain an explicit deprecation window where technically safe, and update contract fixtures.
- Removal or semantic reuse of a `/v1` field, state, or operation requires a new API version. Unknown protected request fields continue to fail closed.
- Connector, action-schema, compensation, verifier, policy-bundle, and SDK versions are independent and explicitly pinned.

## Python namespace migration

The preferred public imports are:

```python
from commitlayer import CommitLayerClient
from commitlayer.connectors import ConnectorManifest, ConnectorRegistry
from commitlayer.core import Intent, Transaction
```

The earlier repository-layout imports remain temporary compatibility re-exports in 0.9:

```python
from packages.sdk_python import CommitLayerClient
from packages.connector_sdk import ConnectorManifest
```

New code must not use `packages.*`. Those aliases may be removed only in a future documented `0.y.0` release after a deprecation window. Contract tests assert that the old and new SDK/connector symbols are identical.

The 0.9 library wheel deliberately contains `commitlayer` and the temporary compatibility packages only. It excludes `apps`, demos, tests, documentation, generated artifacts, and local configuration. Repository services run through explicit module paths; distribution-level console scripts were removed. The Property Operations ASGI entry point is `apps.property_operations_api.bootstrap:app` when running from the repository or container.

## REST contract

The authoritative operation IDs are tested in `tests/contract/test_public_contracts.py`. The 0.9 API refactor changes construction, not resource behavior: existing `/v1` paths and operation IDs remain stable. Mutating resources require trusted workspace/actor context and `Idempotency-Key`; approval, commit, compensation, and verification also use optimistic version binding.

A commit request contains only the expected plan digest. It cannot replace or edit the submitted plan. Verification and receipt endpoints trigger or read server-authored artifacts; the SDK has no method for supplying effect certainty, verification success, or a receipt digest.

`GET /v1/whoami` (`getAuthenticatedIdentity`) and `GET /v1/audit-export` (`exportWorkspaceAudit`) remain additive Phase 8 endpoints. Production accepts OIDC bearer tokens only; `sub`, `workspace_id`, and `roles` become trusted server context after signature, issuer, audience, and time validation. Development identity headers are accepted only when `COMMITLAYER_ENVIRONMENT=development` and the development auth mode is selected.

## Connector compatibility

`ConnectorManifest`, `ActionManifest`, `CompensationManifest`, and `VerifierManifest` are immutable and digestible. An action registration must exactly match its connector version, action schema version, reversibility, effect flags, evidence requirements, and strict input schema before execution.

A manifest declaration is a claim, not proof. Conformance tests and independent provider observation remain required. Changing a connector/action/verifier version or schema invalidates any projection or approval that pinned the earlier digest.

`packages/application` remains an internal consumer of the connector contract during the compatibility window; public connector authors should import only `commitlayer.*`.

## Deprecation process

1. Mark the old Python symbol, module path, entry point, or manifest version deprecated in release notes and documentation.
2. Keep behavior fixtures for both versions during the announced window where safety permits.
3. Provide an explicit replacement and migration example.
4. Never silently reinterpret a persisted plan, approval, effect, verification, or receipt.