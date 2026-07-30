# ADR-010: Versioned connector and verifier contracts

Status: Accepted

Phase 1 uses the narrowest internal Property Operations adapter. Stable public manifests, hooks, conformance fixtures, and verifier contracts are extracted only in Phase 5 after vertical use.

Public imports use `commitlayer.connectors` from 0.9 onward. Temporary `packages.connector_sdk` re-exports preserve the pre-1.0 migration window. Registries are injected by explicit composition roots; dynamic discovery is not part of the contract.