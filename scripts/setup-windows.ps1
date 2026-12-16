# One-time setup on Windows. Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Need($cmd, $hint) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Write-Host "Missing $cmd. $hint" -ForegroundColor Red; exit 1 }
}
Need "py" "Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add to PATH')."
Need "npm" "Install Node.js 20 LTS from https://nodejs.org/."

Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
Set-Location "$root\backend"
if (-not (Test-Path ".venv")) { py -3 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install --no-deps "silero-vad>=5.1"
if (-not (Test-Path ".env")) {
  Copy-Item "$root\.env.example" ".env"
  $secret = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
  (Get-Content ".env") -replace "^JWT_SECRET=.*", "JWT_SECRET=$secret" | Set-Content ".env"
  Write-Host "Created backend\.env. Add your GROQ_API_KEY there for AI features." -ForegroundColor Yellow
}

Write-Host "Installing frontend packages..." -ForegroundColor Cyan
Set-Location "$root\frontend"
npm install

Write-Host "Running tests..." -ForegroundColor Cyan
Set-Location "$root\backend"
.\.venv\Scripts\python.exe -m pytest -q

Write-Host "`nSetup complete. Start the app with: powershell -ExecutionPolicy Bypass -File scripts\run-windows.ps1" -ForegroundColor Green
