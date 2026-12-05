param(
    [string]$BackupDir = ".\backups\$(Get-Date -Format 'yyyyMMdd_HHmmss')"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

Write-Host "Backing up PostgreSQL to $BackupDir\postgres.sql..."
docker compose exec -T postgres pg_dump -U $env:POSTGRES_USER $env:POSTGRES_DB > "$BackupDir\postgres.sql"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "PostgreSQL backup completed at $BackupDir\postgres.sql"
