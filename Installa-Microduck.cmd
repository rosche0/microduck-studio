@echo off
setlocal
cd /d "%~dp0"
where uv.exe >nul 2>nul
if errorlevel 1 (
  where py.exe >nul 2>nul
  if errorlevel 1 (
    echo Serve Python Launcher o uv. Vedere README.md.
    pause
    exit /b 1
  )
  py -m pip install --target ".runtime\tools" uv==0.13.10 || goto fail
  set "MICRODUCK_UV=.runtime\tools\bin\uv.exe"
) else (
  set "MICRODUCK_UV=uv.exe"
)
set "UV_CACHE_DIR=%CD%\.runtime\uv-cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.runtime\python"
"%MICRODUCK_UV%" python install 3.12.16 || goto fail
"%MICRODUCK_UV%" venv --allow-existing --python 3.12.16 .venv || goto fail
"%MICRODUCK_UV%" pip sync --python ".venv\Scripts\python.exe" requirements-win.lock.txt || goto fail
".venv\Scripts\python.exe" -m models.sources || goto fail
call Apri-Microduck.cmd
exit /b 0

:fail
echo Installazione interrotta. Vedere il messaggio qui sopra.
pause
exit /b 1
