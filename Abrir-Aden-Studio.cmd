@echo off
setlocal
cd /d "%~dp0"
set "ADEN_PROJECT_ROOT=%~dp0"
set "ADEN_DATA_DIR=%~dp0dados"
if exist "%~dp0dist\0.3.27\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.27\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.26\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.26\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.25\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.25\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.24\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.24\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.23\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.23\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.22\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.22\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.21\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.21\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.20\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.20\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.19\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.19\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.18\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.18\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.17\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.17\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.16\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.16\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.15\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.15\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.14\ConciliadorContabil.exe" (
 start "" "%~dp0dist\0.3.14\ConciliadorContabil.exe"
) else if exist "%~dp0dist\0.3.13\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.13\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.12\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.12\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.11\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.11\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.10\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.10\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.9\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.9\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.8\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.8\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.7\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.7\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.6\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.6\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.5\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.5\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.4\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.4\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.3\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.3\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.2\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.2\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.1\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.1\AdenStudio.exe"
) else if exist "%~dp0dist\0.3.0\AdenStudio.exe" (
 start "" "%~dp0dist\0.3.0\AdenStudio.exe"
) else (
 echo O executavel Tauri ainda nao foi gerado. Use Dev-Aden-Studio.cmd.
 pause
)
endlocal
