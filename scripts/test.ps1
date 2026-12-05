$ErrorActionPreference = "Stop"

$pythonExe = if (Test-Path "venv\Scripts\python.exe") { "..\venv\Scripts\python.exe" } else { ".\.venv\Scripts\python.exe" }

Push-Location backend
& $pythonExe -m pytest --cov=accounts --cov=audit --cov=common --cov=catalog --cov=inventory --cov=cart --cov=orders --cov=promotions --cov=checkout --cov=integrations --cov=payments --cov=shipping --cov=invoices --cov=returns --cov=notifications --cov-report=term-missing
$backendCode = $LASTEXITCODE
Pop-Location
if ($backendCode -ne 0) { exit $backendCode }

Push-Location frontend
npm test
$frontendCode = $LASTEXITCODE
Pop-Location
exit $frontendCode
