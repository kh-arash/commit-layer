param(
    [Parameter(Mandatory = $true)]
    [string]$OutputFile,
    [string]$EnvFile = "deploy/self-hosted/.env"
)

$ErrorActionPreference = "Stop"
$resolvedParent = [IO.Path]::GetFullPath((Split-Path -Parent $OutputFile))
if (-not (Test-Path -LiteralPath $resolvedParent)) {
    throw "Backup parent directory does not exist: $resolvedParent"
}
$resolvedOutput = [IO.Path]::GetFullPath($OutputFile)
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml exec -T postgres `
    pg_dump --username commitlayer_bootstrap --dbname commitlayer --format custom `
    --file /tmp/commitlayer-backup.dump
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml `
    cp postgres:/tmp/commitlayer-backup.dump $resolvedOutput
if ($LASTEXITCODE -ne 0) { throw "backup copy failed" }
docker compose --env-file $EnvFile -f deploy/self-hosted/compose.yaml exec -T postgres `
    rm -f /tmp/commitlayer-backup.dump