# Contributing to CommitLayer

CommitLayer accepts narrowly scoped changes that preserve its security invariants and
vertical boundaries. Start with an issue describing the unsafe or incomplete behavior,
the proposed contract impact, and how it will be tested.

Before opening a pull request:

1. Read `AGENTS.md`, `docs/ARCHITECTURE.md`, and `docs/SECURITY_MODEL.md`.
2. Keep generic code out of both demo verticals and keep vertical concepts out of generic
   packages.
3. Add migrations for durable changes and document forward recovery; do not silently mutate
   submitted plan revisions.
4. Add tests for workspace isolation, idempotency, ambiguity, and fail-closed behavior when
   those boundaries are touched.
5. Run the common checks under `README.md` **Development** and every applicable check in
   `docs/RELEASE_CHECKLIST.md`.

Contributions are licensed under Apache-2.0. See
`docs/contributing/DEVELOPMENT.md` for the local workflow and review expectations.
