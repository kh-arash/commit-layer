# Development and review

Use Python 3.12 or 3.13, `uv`, PostgreSQL 17, and Docker Compose. Run the common validation
commands under `README.md` **Development**, then every applicable release, security, database,
and container check in `docs/RELEASE_CHECKLIST.md`.

Pull requests should be small, typed, formatted, and accompanied by tests. Contract changes
need compatibility notes. Migration changes need upgrade and restore evidence. Security
boundary changes require negative tests and an update to the threat review. The maintainer
must reject code that accepts proposal-supplied identity, catches policy errors and allows a
write, retries ambiguous effects blindly, bypasses exact approval binding, or weakens tenant
isolation.

External connector code is privileged deploy-time code. The project does not accept a feature
that executes arbitrary uploaded connector or policy code in the API/worker process.
