# CommitLayer agent instructions

- Read `PLAN.md` and implement only the explicitly approved phase.
- Keep generic code under `packages/core` and `packages/application`.
- Keep all Property Operations concepts under `demo/property_operations`.
- Generic packages must never import `demo` or any vertical package.
- Phases 1-2 are deterministic and in memory. Phase 3 adds only PostgreSQL, a polling outbox worker, bounded retries, callbacks, and reconciliation. Do not add compensation, generalized verification, public SDKs, signing, brokers, or hosted infrastructure before their approved phases.
- Do not silently mutate a submitted plan. Remediation always creates a new `PlanRevision` and a visible `ChangeSet`.
- Actor identity is supplied by trusted application context, never copied from an agent proposal.
- Run every validation command documented in `README.md` before reporting completion.
