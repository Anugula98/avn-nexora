<#
.SYNOPSIS
  Import all launch data (data/Production) in one command.

.EXAMPLE
  # On this PC, check only (nothing saved):
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -DryRun

.EXAMPLE
  # On this PC, real import:
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1

.EXAMPLE
  # On the Oracle server, check only, then real import:
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -DryRun
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP>

.EXAMPLE
  # Only the filament specifications and highlights (7_specs), into a shop that has products:
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -SpecsOnly -DryRun

.EXAMPLE
  # Only the choices on the Custom 3D Printing page (8_print_options):
  powershell -ExecutionPolicy Bypass -File data\Production\import_all.ps1 -Server <server IP> -PrintOnly

.NOTES
  Always checks everything first; saves only if the check has 0 errors, and then all-or-nothing.
  Stops if the shop already has products, unless -Force. The drafts folder is never imported.
  Needs an admin user first (manage.py createsuperuser).
#>
param(
    [switch]$DryRun,
    [switch]$Force,
    [switch]$SpecsOnly,
    [switch]$PrintOnly,
    [string]$Server = "",
    [string]$User = "avn",
    [string]$Key = "$HOME\.ssh\avn_oracle.key",
    [string]$AppDir = "/opt/avn"
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here "..\..")
$dryFlag = if ($DryRun) { "1" } else { "0" }
$forceFlag = if ($Force) { "1" } else { "0" }
$onlyFlag = if ($SpecsOnly) { "specs" } elseif ($PrintOnly) { "print" } else { "" }

if ($Server -eq "") {
    Write-Host "Importing on this PC (database from .env.local / .env)" -ForegroundColor Cyan
    $env:AVN_IMPORT_DRY = $dryFlag
    $env:AVN_IMPORT_FORCE = $forceFlag
    $env:AVN_IMPORT_ONLY = $onlyFlag
    $env:AVN_IMPORT_DIR = $here
    Push-Location $repo
    try {
        python (Join-Path $here "import_all.py")
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
        Remove-Item Env:AVN_IMPORT_DRY, Env:AVN_IMPORT_FORCE, Env:AVN_IMPORT_ONLY, Env:AVN_IMPORT_DIR -ErrorAction SilentlyContinue
    }
    exit $code
}

# On the server: copy the files up, run inside the backend container, then delete the copy.
$target = "$User@$Server"
$tmp = "/tmp/avn-import"
$dc = "docker compose -f docker-compose.yml -f docker-compose.vps.yml"
Write-Host "Importing on the server $Server" -ForegroundColor Cyan

ssh -i $Key $target "rm -rf $tmp && mkdir -p $tmp"
if ($LASTEXITCODE -ne 0) { throw "Cannot reach the server." }

$files = Get-ChildItem $here -Exclude "drafts" | Where-Object { $_.Name -ne "import_all.ps1" }
scp -i $Key -r -q @($files.FullName) "${target}:$tmp/"
if ($LASTEXITCODE -ne 0) { throw "Copying the files to the server failed." }

$remote = "chmod -R a+rwX $tmp && cd $AppDir && $dc cp $tmp/. backend:$tmp && " +
          "$dc exec -T -e AVN_IMPORT_DIR=$tmp -e AVN_IMPORT_DRY=$dryFlag -e AVN_IMPORT_FORCE=$forceFlag -e AVN_IMPORT_ONLY=$onlyFlag " +
          "-e AVN_BACKEND_DIR=/app backend python $tmp/import_all.py; " +
          "status=`$?; $dc exec -T -u root backend rm -rf $tmp; rm -rf $tmp; exit `$status"
ssh -i $Key $target $remote
exit $LASTEXITCODE
