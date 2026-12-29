@echo off
setlocal
set "SCRIPT=%~dp0start-dev.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" -OpenBrowser
if errorlevel 1 exit /b 1
endlocal
