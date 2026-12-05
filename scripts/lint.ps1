$ErrorActionPreference = "Stop"

$ruffExe = if (Test-Path "venv\Scripts\ruff.exe") { "..\venv\Scripts\ruff.exe" } else { ".\.venv\Scripts\ruff.exe" }
$mypyExe = if (Test-Path "venv\Scripts\mypy.exe") { "..\venv\Scripts\mypy.exe" } else { ".\.venv\Scripts\mypy.exe" }

Push-Location backend
& $ruffExe check .
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
& $mypyExe accounts audit common catalog inventory cart orders promotions checkout integrations payments shipping invoices returns notifications config
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Push-Location frontend
npm run lint
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
npm run typecheck
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location
