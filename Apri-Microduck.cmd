@echo off
setlocal
cd /d "%~dp0"
set "MICRODUCK_PYBIN=.venv\Scripts"
if exist "build-info.json" set "MICRODUCK_PYBIN=.runtime\python"
if not exist "%MICRODUCK_PYBIN%\pythonw.exe" (
  if exist "build-info.json" (echo Eseguire di nuovo il setup di Microduck Studio.) else (echo Eseguire Installa-Microduck.cmd.)
  pause
  exit /b 1
)
if exist "runs\startup\prefer-rtx" (
  "%MICRODUCK_PYBIN%\python.exe" -B -m desktop.gpu_preference >> "runs\startup\gpu-preference.log" 2>&1
)
start "" "%MICRODUCK_PYBIN%\pythonw.exe" -B -m desktop.launcher %*
