# Self-hosted operations

## Install

Copy `deploy/self-hosted/.env.example` to `.env`, replace every placeholder, and configure an
OIDC provider whose ID tokens contain `sub`, `workspace_id`, and a non-empty `roles` array.
Never use the development header mode outside a local machine.

Run:

```powershell
docker compose --env-file .env -f deploy/self-hosted/compose.yaml up -d --build --wait
```

The migration login owns schema changes. API and worker use `commitlayer_runtime_user`, which
is `NOSUPERUSER NOBYPASSRLS`; every session installs `commitlayer.workspace_id` with
transaction-local `set_config`. Worker workspaces are the explicit comma-delimited
`COMMITLAYER_WORKSPACE_IDS` allowlist.

## Backup and restore rehearsal

Create an encrypted, access-controlled destination and run:

```powershell
.\deploy\self-hosted\backup.ps1 -OutputFile C:\backups\commitlayer.dump
```

At least quarterly, restore into an isolated empty deployment using:

```powershell
.\deploy\self-hosted\restore.ps1 -InputFile C:\backups\commitlayer.dump
uv run alembic upgrade head
uv run alembic check
```

Validate both demo reports and compare transaction, audit-event, and receipt counts plus
receipt digests. A backup is not accepted until that rehearsal succeeds. Set retention,
encryption, and off-host replication according to local RPO/RTO requirements; CommitLayer
does not claim a universal RPO/RTO.

## Upgrade

1. Read release compatibility and security notes.
2. Back up and complete a restore rehearsal with the target image.
3. Stop API and worker; leave PostgreSQL running.
4. Pull/build the pinned release image and run the one-shot migration service.
5. Run `alembic check`, the RLS permission test, health checks, and a read-only audit export.
6. Start API/worker and retain the previous image for application rollback.

Schema downgrade is not the rollback mechanism. Restore the rehearsed backup if a migration
must be reversed.
