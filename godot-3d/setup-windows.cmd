@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Tools\setup-windows.ps1"
if errorlevel 1 pause
