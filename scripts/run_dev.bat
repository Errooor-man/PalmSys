@echo off
chcp 65001 >nul
rem 开发模式启动（直接用本机 Python，跑仓库里的源码）
cd /d "%~dp0.."
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw run.pyw
    exit /b 0
)
where python >nul 2>nul
if %errorlevel%==0 (
    start "" python run.pyw
    exit /b 0
)
echo 没找到 Python。请安装 Python 3.10+（记得勾选 Add python.exe to PATH），
echo 或者用 scripts\build_release.ps1 打包后双击发布目录里的 启动.exe（自带 runtime）。
pause
