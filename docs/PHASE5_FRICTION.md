# Phase 5 extension-friction record

Status: measured against the public `0.5.0` contract baseline

## Exercise

An SDK-aware implementation pass added one self-contained `ticket.create` action and one
independent `ticket.exists` verifier in `examples/connector_template`.

- Elapsed time: 64 seconds from the first template file creation at 12:03:37 to the first
  interpreter execution at 12:04:41 on 2026-07-29.
- Size: 154 physical lines, 137 non-blank lines.
- Public concepts used: connector, action, and verifier manifests; registry/decorator; immutable
  action input; provider effect and reconciliation result; verification request/result; and
  reusable conformance assertions.
- Core or application edits required: none.

This is an instrumented repository exercise by an SDK-aware Codex implementation session, not an
independent human usability study. It supports the under-one-hour hypothesis for a small
in-memory provider, but it does not measure provider authentication, pagination, rate limits,
webhooks, or production deployment.

## Friction observed

- Safety metadata is intentionally the largest part of the example: strict input schema,
  idempotency support, reversibility, effect flags, and evidence must be explicit.
- Constructing the generic immutable `Action` fixture is verbose. A future additive fixture
  builder may be justified, but Phase 5 does not add one because it is not required for runtime
  connector registration.
- Registration itself is small, and the decorator does not conceal execution or reconciliation
  behavior.
- The conformance helpers made idempotency and verifier checks concise, but passing them remains
  fixture evidence rather than proof of provider truthfulness.

## Hypothesis result

The simple-action/verifier exercise met the under-one-hour target. Keep the target as a provisional
hypothesis until an independent human connector author repeats the exercise against a real API.
