@echo off
rem ---------------------------------------------------------------
rem  Desktop Partition Manager launcher.
rem  NOTE: this file is plain ASCII on purpose - putting Chinese text
rem  or "chcp 65001" in a .bat breaks cmd's parsing of the rest of
rem  the file on a non-UTF8 console.
rem ---------------------------------------------------------------
setlocal
cd /d "%~dp0.."

set "APP=%~dp0..\run.pyw"
if not exist "%APP%" set "APP=%~dp0..\DesktopManager\run.pyw"
if not exist "%APP%" set "APP=%~dp0..\desktop-manager\run.pyw"

if not exist "%APP%" goto :missing

rem Prefer the bundled runtime (release package), fall back to system Python.
set "PYW=%~dp0..\runtime\pythonw.exe"
if exist "%PYW%" goto :launch

where pythonw >nul 2>nul
if errorlevel 1 goto :nopython
set "PYW=pythonw"

:launch
start "" "%PYW%" "%APP%"
exit /b 0

:missing
echo.
echo  ============================================================
echo   ERROR: run.pyw not found
echo  ============================================================
echo.
echo   This .bat is only a small launcher: it must stay in the
echo   program folder, together with run.pyw and the "app" folder.
echo.
echo   You moved the .bat out on its own, so it cannot find the app.
echo.
echo   Two ways to fix it:
echo     1) Put the whole program folder on your Desktop and run the
echo        launcher .bat that lives inside it.
echo     2) If you only want a desktop icon: run
echo        "create desktop shortcut.bat" once (it lives in the
echo        program folder). It creates a real Windows shortcut, and
echo        a shortcut can be moved anywhere.
echo.
echo   Looked for: %~dp0..\run.pyw
echo.
pause
exit /b 1

:nopython
echo.
echo  ERROR: pythonw.exe not found.
echo  Install Python 3.10+ and tick "Add python.exe to PATH" while installing,
echo  or unzip the full package again (it ships a "runtime" folder).
echo.
pause
exit /b 1
