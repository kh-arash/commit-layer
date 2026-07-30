#!/bin/sh
set -eu

test -n "${POSTGRES_MIGRATION_PASSWORD:-}"
test -n "${POSTGRES_RUNTIME_PASSWORD:-}"

psql --set=ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=migration_password="$POSTGRES_MIGRATION_PASSWORD" \
  --set=runtime_password="$POSTGRES_RUNTIME_PASSWORD" <<'SQL'
CREATE ROLE commitlayer_migration LOGIN NOSUPERUSER CREATEDB CREATEROLE
  NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD :'migration_password';
CREATE ROLE commitlayer_runtime_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
  INHERIT NOREPLICATION NOBYPASSRLS PASSWORD :'runtime_password';
ALTER DATABASE commitlayer OWNER TO commitlayer_migration;
GRANT CONNECT ON DATABASE commitlayer TO commitlayer_runtime_user;
SQL
