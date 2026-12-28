param([string]$PythonExe='', [int]$Jobs=4)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if (-not $env:TAURI_SIGNING_PRIVATE_KEY) {
 $localSigningKey=Join-Path $env:USERPROFILE '.conciliador-signing/updater.key'
 if (-not (Test-Path -LiteralPath $localSigningKey)) { throw 'Chave de assinatura de atualizacao nao encontrada.' }
 $env:TAURI_SIGNING_PRIVATE_KEY=$localSigningKey
}
if (-not $PythonExe) { $PythonExe=Join-Path $projectRoot '.venv\Scripts\python.exe' }
Push-Location -LiteralPath $projectRoot
try {
 # Native build tools also write informational output to stderr in Windows PowerShell.
 # Check their exit codes instead of treating every stderr line as a failed build.
 $ErrorActionPreference='Continue'
 & $PythonExe -m PyInstaller --noconfirm --console --onedir --name AdenBackend --distpath dist/nsis-backend --workpath build/nsis-backend --specpath build/nsis-backend --exclude-module PySide6 --hidden-import sqlalchemy.dialects.sqlite --collect-all openpyxl --collect-all psycopg2 desktop_backend.py
 $ErrorActionPreference='Stop'
 if ($LASTEXITCODE -ne 0) { throw 'Falha ao empacotar backend.' }
 $env:CARGO_BUILD_JOBS="$Jobs"
 Push-Location -LiteralPath (Join-Path $projectRoot 'studio')
 try {
  $ErrorActionPreference='Continue'
  npm.cmd ci --no-audit --no-fund
  $ErrorActionPreference='Stop'
  if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependencias da interface.' }
  $ErrorActionPreference='Continue'
  npm.cmd exec -- tauri build --bundles nsis --config src-tauri/tauri.nsis.conf.json
  $ErrorActionPreference='Stop'
  if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar NSIS.' }
 } finally { Pop-Location }
} finally { Pop-Location }
