@echo off
setlocal
set "microduck_model=%~dp0mechanical\reference\Microduck-Alpha-riferimento.FCStd"
if /i "%~1"=="becco" set "microduck_model=%~dp0mechanical\reference\jaw\Microduck-Becco-ricostruito.FCStd"
if not exist "%microduck_model%" (
  echo Modello FreeCAD di riferimento mancante. Vedere mechanical\README.md.
  pause
  exit /b 1
)
if defined MICRODUCK_FREECAD_EXE if exist "%MICRODUCK_FREECAD_EXE%" (
  start "" "%MICRODUCK_FREECAD_EXE%" "%microduck_model%"
  exit /b 0
)
for /d %%D in ("%~dp0..\..\work\freecad\FreeCAD*") do if exist "%%D\FreeCAD.exe" (
  start "" "%%D\FreeCAD.exe" "%microduck_model%"
  exit /b 0
)
start "" "%microduck_model%"
