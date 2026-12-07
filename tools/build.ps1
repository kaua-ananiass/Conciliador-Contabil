param([string]$OutputDirectory = 'dist\0.2.36')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $projectRoot
$ErrorActionPreference = 'Continue'
& $pythonExe -m PyInstaller --noconfirm --clean --windowed --onedir --name AdenMapeador --distpath "$projectRoot\$OutputDirectory" --workpath "$projectRoot\build\0.2.36" --specpath "$projectRoot\build\0.2.36" --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module PySide6.QtPdf --exclude-module PySide6.QtPdfWidgets "$projectRoot\main.py"
if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o executÃ¡vel.' }









