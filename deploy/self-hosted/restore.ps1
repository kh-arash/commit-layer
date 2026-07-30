param(
    [Parameter(Mandatory = $true)]
    [string]$InputFile,
    [string]$EnvFile = "deploy/self-hosted/.env"
)

$ErrorActionPreference = "Stop"
$resolvedInput = (Resolve-Path -LiteralPath $InputFile).Path
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml `
    cp $resolvedInput postgres:/tmp/commitlayer-restore.dump
if ($LASTEXITCODE -ne 0) { throw "restore copy failed" }
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml exec -T postgres `
    pg_restore --username commitlayer_bootstrap --dbname commitlayer `
    --clean --if-exists /tmp/commitlayer-restore.dump
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed" }
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml exec -T postgres `
    rm -f /tmp/commitlayer-restore.dump