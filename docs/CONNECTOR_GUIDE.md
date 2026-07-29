# Connector and verifier guide

## Contract boundary

Connector code imports public types from `packages.connector_sdk` and domain entities from `packages.core`. It does not import persistence, API, worker, or vertical implementation modules.

The Phase 5 hook surface contains only behavior exercised through Property Operations:

- `observe`: capture a versioned, expiring source-of-record snapshot;
- `preflight`: return deterministic policy findings from intent, plan, and snapshots;
- `project`: render semantic effects and projection limitations;
- `execute`: perform one protected action using a server-derived stable key;
- `reconcile`: determine confirmed, probable, absent, or unknown state after ambiguity;
- `compensate`: perform an explicit mitigating business action;
- `verify`: independently read authoritative state and evaluate an expectation.

There is no public prepare hook, workflow scheduler hook, secret-fetch hook, broker callback, or universal rollback/verifier abstraction.

## Registration

Define an immutable `ConnectorManifest`, then register implementations with `ConnectorRegistry`. The `registry.action()` decorator is optional sugar; the manifest remains authoritative.

```python
registry = ConnectorRegistry(manifest)

@registry.action("ticket.create")
class TicketCreateHandler:
    def preconditions_hold(self, action): ...
    def execute(self, action, *, idempotency_key): ...
    def reconcile(self, action, *, idempotency_key): ...
```

Protected writes must declare usable idempotency semantics, exact reversibility/effect flags, strict type-specific input schemas with `additionalProperties: false`, and required evidence. The registry rejects metadata or inputs that disagree with the manifest.

Credentials are supplied to trusted connector construction by the application/deployment boundary. Raw secrets must not appear in action input, manifests, effects, evidence, logs, or receipts.

## Conformance

Use the helpers exported by `packages.connector_sdk` and add provider-backed fixtures for:

- manifest-to-registration equality;
- repeated stable-key execution producing the same effect;
- timeout after possible success reconciling before retry;
- compensation policy, precondition, idempotency, and post-call verification;
- verifier status, timezone-aware evidence timestamp, and non-empty evidence;
- deterministic preflight/project behavior and conservative projection limitations.

The Property reference coverage is in `tests/conformance/test_property_connector.py`. A minimal independent template is runnable with:

```powershell
uv run python -m examples.connector_template
```

Passing conformance demonstrates behavior for the tested fixtures; it does not prove provider truthfulness or universal semantic correctness.