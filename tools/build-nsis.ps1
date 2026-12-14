param([string]$PythonExe='', [int]$Jobs=4)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if (-not $PythonExe) { $PythonExe=Join-Path $projectRoot '.venv\Scripts\python.exe' }
Push-Location -LiteralPath $projectRoot
try {
 & $PythonExe -m PyInstaller --noconfirm --console --onedir --name AdenBackend --distpath dist/nsis-backend --workpath build/nsis-backend --specpath build/nsis-backend --exclude-module PySide6 --hidden-import sqlalchemy.dialects.sqlite --collect-all openpyxl --collect-all psycopg2 desktop_backend.py
 if ($LASTEXITCODE -ne 0) { throw 'Falha ao empacotar backend.' }
 $env:CARGO_BUILD_JOBS="$Jobs"
 Push-Location -LiteralPath (Join-Path $projectRoot 'studio')
 try {
  npm.cmd ci --no-audit --no-fund
  if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependencias da interface.' }
  npm.cmd exec -- tauri build --bundles nsis --config src-tauri/tauri.nsis.conf.json
  if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar NSIS.' }
 } finally { Pop-Location }
} finally { Pop-Location }
