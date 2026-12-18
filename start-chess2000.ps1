$root = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { "C:\Users\TANAY\.gemini\antigravity\scratch\chess2000" }
$pgBin = Join-Path $root ".local\pgsql\bin"
$pgData = Join-Path $root ".local\pgdata"
$pgLog = Join-Path $root ".local\pg.log"

Write-Host "Starting PostgreSQL 17.2..."
& "$pgBin\pg_ctl.exe" -D $pgData -l $pgLog -o "-p 5432 -h 127.0.0.1" start

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
Start-Process -FilePath (Join-Path $root "backend\.venv\Scripts\python.exe") `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
  -WorkingDirectory (Join-Path $root "backend")

Write-Host "Starting Vite frontend on http://localhost:5173 ..."
Start-Process -FilePath "npm.cmd" `
  -ArgumentList "run", "dev" `
  -WorkingDirectory (Join-Path $root "frontend")

Write-Host "Chess2000 is running! Open http://localhost:5173 in your browser."
