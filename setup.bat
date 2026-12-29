@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Install 64-bit Python 3.12 from python.org with the Python launcher. & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 goto failed
echo Setup complete. Create your first administrator: create-admin.bat
echo Then double-click start.bat.
pause
exit /b 0
:failed
echo Setup failed. See the error above.
pause
exit /b 1
