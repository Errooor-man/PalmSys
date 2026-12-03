@echo off
rem  Make a real Windows shortcut on the Desktop that points at run.pyw.
rem  ASCII-only content on purpose (see the launcher .bat for the reason).
setlocal
cd /d "%~dp0.."

if not exist "%~dp0..\run.pyw" (
  echo.
  echo  ERROR: run.pyw not found next to this file.
  echo  Put this .bat back into the program folder and run it there.
  echo.
  pause
  exit /b 1
)

rem Prefer the bundled runtime (release package), fall back to system Python.
set "PYW=%~dp0..\runtime\pythonw.exe"
if exist "%PYW%" goto :launch
set "PYW=%~dp0..\runtime\python.exe"
if exist "%PYW%" goto :launch

where pythonw >nul 2>nul
if errorlevel 1 goto :nopython
set "PYW=pythonw"

:launch
start "" "%PYW%" "%~dp0..\run.pyw" --shortcut
exit /b 0

:nopython
echo.
echo  ERROR: pythonw.exe not found.
echo  Install Python 3.10+ and tick "Add python.exe to PATH" while installing,
echo  or unzip the full package again (it ships a "runtime" folder).
echo.
pause
exit /b 1
