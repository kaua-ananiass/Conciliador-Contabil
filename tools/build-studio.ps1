param([int]$Jobs=4)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$pythonExe=Join-Path $projectRoot '.venv\Scripts\python.exe'
Push-Location -LiteralPath $projectRoot
try {
 $ErrorActionPreference='Continue'
 & $pythonExe -m PyInstaller --noconfirm --console --onedir --name AdenBackend --distpath dist/backend-0.3.0 --workpath build/backend-0.3.0 --specpath build/backend-0.3.0 --exclude-module PySide6 desktop_backend.py
 if($LASTEXITCODE -ne 0){throw 'Falha ao gerar os servicos Python.'}
 $ErrorActionPreference='Stop'
 $env:CARGO_BUILD_JOBS="$Jobs"
 $ErrorActionPreference='Continue'
 npm run tauri:build --prefix studio
 if($LASTEXITCODE -ne 0){throw 'Falha ao gerar Aden Studio.'}
 $ErrorActionPreference='Stop'
 $output=Join-Path $projectRoot 'dist\0.3.1'
 New-Item -ItemType Directory -Force -Path $output | Out-Null
 Copy-Item -LiteralPath 'studio\src-tauri\target\release\aden-studio.exe' -Destination (Join-Path $output 'AdenStudio.exe') -Force
 $backendOutput=Join-Path $output 'backend'
 New-Item -ItemType Directory -Force -Path $backendOutput | Out-Null
 Get-ChildItem -LiteralPath 'dist\backend-0.3.0\AdenBackend' | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination $backendOutput -Recurse -Force}
 Write-Host "Aden Studio: $output"
} finally {Pop-Location}
