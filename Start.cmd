@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "%~dp0Wolf x shake.pyw"
    exit /b
)
python "Wolf x shake.pyw"
if errorlevel 1 pause
