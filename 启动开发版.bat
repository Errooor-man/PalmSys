@echo off
chcp 65001 >nul
rem ============================================================
rem  掌上系统 · 开发版（我自己用的那一版）
rem
rem  双击本文件 = 直接运行仓库里的源码（app\ + run.pyw），
rem  用的是仓库根目录下的 data\，不影响 dist\ 里打包给别人用的那份。
rem  有 runtime\ 就用内置 Python，没有就用系统里的 pythonw。
rem ============================================================
cd /d "%~dp0"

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
echo 没找到 Python。
echo   1) 用官方安装包勾选 "Add python.exe to PATH"，或者
echo   2) 把内置运行时放到本目录的 runtime\ 下（打包脚本会用到）
echo.
pause
