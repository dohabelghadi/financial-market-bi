@echo off
cd /d "%~dp0"
if not exist logs mkdir logs
if not exist .venv\Scripts\python.exe exit /b 2
echo ===== Execution started: %date% %time% ===== >> logs\etl.log
.venv\Scripts\python.exe main.py --live --load-sql >> logs\etl.log 2>&1
set "EXIT_CODE=%ERRORLEVEL%"
echo ===== Exit code: %EXIT_CODE% at %date% %time% ===== >> logs\etl.log
exit /b %EXIT_CODE%
