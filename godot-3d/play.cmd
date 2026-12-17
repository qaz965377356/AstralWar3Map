@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Tools\play.ps1" %*
if errorlevel 1 (
    if "%~1"=="" pause
    exit /b 1
)
