# ADR-001: SDK plus control service

Status: Accepted

CommitLayer uses a hybrid submission API with registered connectors, not a transparent reverse proxy. Rich business semantics must be supplied explicitly. Phase 1 uses only an internal command boundary; the public SDK/API is deferred.
