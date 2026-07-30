# ADR-008: REST/OpenAPI before gRPC

Status: Accepted

The public service will prefer REST/OpenAPI for broad interoperability. Phase 1 needs no HTTP API; its internal command/query flow and CLI are sufficient.

The 0.9 composition refactor preserves the existing `/v1` paths and operation IDs. Production ASGI applications are exported by explicit vertical bootstraps; this is a deployment change, not a REST contract change.