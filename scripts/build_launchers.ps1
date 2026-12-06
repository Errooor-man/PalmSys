# 用 assets\icon.ico 重新编译三个启动器（换图标后跑一遍）
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_launchers.ps1
#
param(
    [string]$Csc = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$icon = Join-Path $root "assets\icon.ico"
$launcherCs = Join-Path $root "launcher\launcher.cs"
$uninstallCs = Join-Path $root "installer\uninstall.cs"
$binLauncher = Join-Path $root "launcher\bin"
$binInstaller = Join-Path $root "installer\bin"

if (-not (Test-Path $icon)) { throw "找不到 $icon —— assets 不在仓库里，需要本地放好图标" }
New-Item -ItemType Directory -Path $binLauncher, $binInstaller -Force | Out-Null

if (-not $Csc) {
    $Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    if (-not (Test-Path $Csc)) {
        $found = Get-ChildItem "C:\Windows\Microsoft.NET\Framework64" -Filter csc.exe -Recurse |
                 Select-Object -First 1
        if (-not $found) { throw "找不到 csc.exe（需要 .NET Framework 4.x）" }
        $Csc = $found.FullName
    }
}

Write-Host "== 编译 启动.exe ==" -ForegroundColor Cyan
& $Csc /nologo /target:winexe "/win32icon:$icon" "/out:$binLauncher\启动.exe" $launcherCs
if ($LASTEXITCODE -ne 0) { throw "编译 启动.exe 失败" }

Write-Host "== 编译 创建桌面快捷方式.exe ==" -ForegroundColor Cyan
& $Csc /nologo /target:winexe "/win32icon:$icon" "/out:$binLauncher\创建桌面快捷方式.exe" $launcherCs
if ($LASTEXITCODE -ne 0) { throw "编译 创建桌面快捷方式.exe 失败" }

Write-Host "== 编译 卸载.exe ==" -ForegroundColor Cyan
& $Csc /nologo /target:winexe "/win32icon:$icon" "/out:$binInstaller\卸载.exe" $uninstallCs
if ($LASTEXITCODE -ne 0) { throw "编译 卸载.exe 失败" }

Get-ChildItem "$binLauncher\*.exe", "$binInstaller\*.exe" |
    Select-Object Name, @{n='KB'; e={ [math]::Round($_.Length / 1KB) }} |
    Format-Table -AutoSize
Write-Host "完成：三个启动器都换上新图标了" -ForegroundColor Green
