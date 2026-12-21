# Restores a plain SQL backup (scripts/backup.ps1) into an EMPTY database.
# For a checked restore into a new database, use scripts/ops/restore_drill.py.
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupSqlPath
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupSqlPath)) {
    throw "Backup file not found: $BackupSqlPath"
}

# Restoring over existing tables fails half-way or doubles rows.
$countSql = "select count(*) from information_schema.tables where table_schema not in ('pg_catalog','information_schema')"
$tables = docker compose exec -T postgres psql -U $env:POSTGRES_USER -d $env:POSTGRES_DB -tAc $countSql
if ($LASTEXITCODE -ne 0) { throw "Could not check whether the database is empty. Nothing was restored." }
if ("$tables".Trim() -ne "0") {
    throw "The database '$env:POSTGRES_DB' is not empty. Nothing was restored. Create a new, empty database first."
}

Write-Host "Restoring PostgreSQL from $BackupSqlPath..."
Get-Content $BackupSqlPath | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U $env:POSTGRES_USER -d $env:POSTGRES_DB
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Restore completed."
