@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "data\processed\zippto_analytics.duckdb" goto setup
".venv\Scripts\python.exe" -X utf8 start_zippto.py
if errorlevel 1 pause
exit /b
:setup
echo Follow README.md to install dependencies and run the pipeline first.
pause
