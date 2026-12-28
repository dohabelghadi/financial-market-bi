@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3.11 -m venv .venv
    if errorlevel 1 goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto fail
.venv\Scripts\python.exe main.py
if errorlevel 1 goto fail
echo Offline demo finished. Open reports\Synthetic_Market_Analytics_Report.html or the Power BI template.
pause
exit /b 0
:fail
echo Demo failed. Install Python 3.11 or check the error above.
pause
exit /b 1
