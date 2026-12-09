$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host '=== AERS local launcher ===' -ForegroundColor Cyan
if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw 'Python launcher (py) was not found. Install Python 3.10+ and enable Add Python to PATH.' }
if (!(Get-Command node -ErrorAction SilentlyContinue) -or !(Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Node.js 20+ with npm was not found. Install the current Node.js LTS release, then reopen PowerShell.' }

if (!(Test-Path "$Root\.env")) {
  Copy-Item "$Root\.env.example" "$Root\.env"
  Write-Host 'Created .env from .env.example. API credentials are placeholders; the app will use safe fallbacks until configured.' -ForegroundColor Yellow
}

if (!(Test-Path "$Root\.venv\Scripts\python.exe")) {
  Write-Host 'Creating Python virtual environment...' -ForegroundColor Cyan
  py -3 -m venv "$Root\.venv"
}
& "$Root\.venv\Scripts\python.exe" -m pip install -r "$Root\backend\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed. Review the Python/pip error above.' }

if (!(Test-Path (Join-Path $Root 'frontend\node_modules'))) {
  Write-Host 'Installing frontend dependencies (first run only)...' -ForegroundColor Cyan
  Push-Location "$Root\frontend"
  npm install
  $NpmExit = $LASTEXITCODE
  Pop-Location
  if ($NpmExit -ne 0) { throw 'Frontend dependency installation failed. Check internet access and run npm install inside the frontend folder.' }
}

Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$Root'; . '$Root\.venv\Scripts\Activate.ps1'; uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$Root\frontend'; npm run dev"
Write-Host ''
Write-Host 'Backend:  http://127.0.0.1:8000' -ForegroundColor Green
Write-Host 'API docs: http://127.0.0.1:8000/docs' -ForegroundColor Green
Write-Host 'Frontend: http://127.0.0.1:5173' -ForegroundColor Green
Write-Host 'Demo only: no real emergency dispatch, live fleet or street routing.' -ForegroundColor Yellow
