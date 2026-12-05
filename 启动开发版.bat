@echo off
rem ============================================================
rem  Palm System - developer launcher (for people who want to MODIFY code)
rem
rem  What is different from ??.bat (the normal launcher)?
rem    * uses python.exe (NOT pythonw.exe), so a console window stays open
rem      and you can see tracebacks / print output while debugging
rem    * keeps the console so Ctrl+C and error messages work
rem    * same data folder (.\data), same code (.\app + run.pyw)
rem
rem  Requirements: Python 3.10+ with tkinter (standard installer is enough).
rem  Tips: run tests\smoke_test.py before committing.
rem ============================================================
cd /d "%~dp0"

if not exist "run.pyw" (
    echo [ERROR] run.pyw not found - please keep this file next to run.pyw.
    pause
    exit /b 1
)

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    if exist "runtime\python.exe" set "PY=runtime\python.exe"
)
if not defined PY (
    echo.
    echo [ERROR] python.exe not found on PATH and runtime\python.exe is missing.
    echo   Install Python 3.10+ with "Add python.exe to PATH", then run this again.
    echo.
    pause
    exit /b 1
)

echo ============================================================
echo  Palm System - developer mode
echo  python : %PY%
echo  folder : %CD%
echo  data   : %CD%\data
echo  Close the app window to come back here; errors show in this console.
echo ============================================================
echo.

"%PY%" "run.pyw"
echo.
echo [dev] process exited with code %errorlevel%
pause
