# ADR-005: Append-only audit, not event sourcing

Status: Accepted

Current state and an append-only audit timeline are preferred to full event sourcing. Phase 1 keeps only an in-memory timeline; hash linking is deferred to Phase 4.
