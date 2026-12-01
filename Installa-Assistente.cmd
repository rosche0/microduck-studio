@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Installa prima Microduck Studio con Installa-Microduck.cmd.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ai.install
set "microduck_status=%ERRORLEVEL%"
pause
exit /b %microduck_status%
