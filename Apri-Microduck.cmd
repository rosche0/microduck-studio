@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ambiente locale mancante. Eseguire Installa-Microduck.cmd.
  pause
  exit /b 1
)
if exist "runs\startup\prefer-rtx" (
  ".venv\Scripts\python.exe" -m desktop.gpu_preference >> "runs\startup\gpu-preference.log" 2>&1
)
start "" ".venv\Scripts\pythonw.exe" -m desktop.launcher %*
