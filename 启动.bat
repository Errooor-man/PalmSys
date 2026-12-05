@echo off
rem ============================================================
rem  Palm System - normal launcher (for people who just USE the app)
rem
rem  Double-click this file to start the app from this folder.
rem    * uses the bundled runtime\pythonw.exe when present
rem    * otherwise falls back to pythonw / python on PATH
rem    * runs silently (no console window)
rem
rem  Data lives in .\data  (this folder), it is NOT touched by builds.
rem  If you want to MODIFY the code, use ?????.bat instead.
rem ============================================================
cd /d "%~dp0"

if not exist "run.pyw" (
    echo [ERROR] run.pyw not found - please keep this file next to run.pyw.
    pause
    exit /b 1
)

if exist "runtime\pythonw.exe" (
    start "" "runtime\pythonw.exe" "run.pyw"
    exit /b 0
)
if exist "runtime\python.exe" (
    start "" "runtime\python.exe" "run.pyw"
    exit /b 0
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "run.pyw"
    exit /b 0
)
where python >nul 2>nul
if %errorlevel%==0 (
    start "" python "run.pyw"
    exit /b 0
)

echo.
echo [ERROR] Python not found.
echo   1) Install Python 3.10+ and tick "Add python.exe to PATH", or
echo   2) put the bundled runtime into runtime\ next to this file.
echo.
pause
exit /b 1
