@echo off
setlocal
cd /d "%~dp0studio"
set "ADEN_PROJECT_ROOT=%~dp0"
set "ADEN_DATA_DIR=%~dp0dados"
if not exist "node_modules" call npm ci
call npm run tauri:dev
endlocal
