param(
    [Parameter(Mandatory = $true)]
    [string]$BackupSqlPath
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupSqlPath)) {
    throw "Backup file not found: $BackupSqlPath"
}

Write-Host "Restoring PostgreSQL from $BackupSqlPath..."
Get-Content $BackupSqlPath | docker compose exec -T postgres psql -U $env:POSTGRES_USER -d $env:POSTGRES_DB
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Restore completed."
