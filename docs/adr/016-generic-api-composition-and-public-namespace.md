# ADR-016: Generic API composition and public Python namespace

Status: Accepted

## Context

The original FastAPI entry point constructed PostgreSQL and Property Operations
components during module import. The library wheel also exposed repository-layout
imports such as `packages.sdk_python`, and included application and demo code.
Those choices made the generic control plane harder to embed, test, and package
without changing the proven transaction semantics.

## Decision

- `apps.api.create_app` is a generic factory. It receives the repository,
  connector and verifier registries, callback-independent application services,
  clock, and health check explicitly.
- Each vertical has an explicit composition root. The Property Operations ASGI
  entry point is `apps.property_operations_api.bootstrap:app`.
- Generic API and public-library modules cannot import a vertical.
- The public distribution uses the `commitlayer` namespace. The old `packages.*`
  imports remain as temporary pre-1.0 compatibility re-exports.
- The library wheel contains `commitlayer` plus those compatibility modules. Apps,
  demos, tests, documentation, and generated artifacts remain repository or
  container content.
- Construction remains explicit Python composition; no dependency-injection
  framework or dynamic plugin discovery is introduced.

## Consequences

Importing the generic factory does not construct a database engine or require the
Property Operations implementation. Production bootstraps still construct
PostgreSQL repositories explicitly, and REST paths and operation IDs remain
unchanged. Service entry points move from the generic module to a vertical
bootstrap, and public consumers should migrate to `commitlayer.*` before the
temporary compatibility surface is removed in a future documented `0.y.0`.
