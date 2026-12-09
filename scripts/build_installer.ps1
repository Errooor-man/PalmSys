# 编译单文件安装程序：dist/掌上系统安装程序.exe
#
#   先跑 build_release.ps1 生成 dist\掌上系统\，再跑本脚本
#   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -BuildFirst
#   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -Language en
#
param(
    [switch]$BuildFirst,
    # zh = 中文安装界面（默认）；en = 英文安装界面 + 装好的程序默认英文
    [ValidateSet("zh", "en")]
    [string]$Language = "zh"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$app = Join-Path $dist "掌上系统"
$out = Join-Path $dist "掌上系统安装程序.exe"
$icon = Join-Path $root "assets\icon.ico"
$cs = Join-Path $root "installer\installer.cs"

if ($BuildFirst -or -not (Test-Path (Join-Path $app "run.pyw"))) {
    Write-Host "== 先打包发布目录（语言 $Language）==" -ForegroundColor Cyan
    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "build_release.ps1") -Language $Language
}

# 英文版：安装程序 / 卸载程序 / 启动器都带 /define:EN_BUILD
$defines = @()
if ($Language -eq "en") { $defines += "/define:EN_BUILD" }

$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) {
    $csc = (Get-ChildItem "C:\Windows\Microsoft.NET\Framework64" -Filter csc.exe -Recurse |
            Select-Object -First 1).FullName
}
if (-not $csc) { throw "找不到 csc.exe（需要 .NET Framework 4.x）" }

$tmp = Join-Path $env:TEMP "_zs_installer_build"
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$payload = Join-Path $tmp "payload.zip"
if (Test-Path $payload) { Remove-Item $payload -Force }

Write-Host "== 打包 payload（不含顶层目录）==" -ForegroundColor Cyan
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory(
    $app, $payload,
    [System.IO.Compression.CompressionLevel]::Optimal,
    $false)

# 顺带把卸载程序也编一遍，放进发布目录
Write-Host "== 编译 卸载.exe ==" -ForegroundColor Cyan
& $csc /nologo /target:winexe @defines "/win32icon:$icon" "/out:$tmp\卸载.exe" (Join-Path $root "installer\uninstall.cs")
Copy-Item "$tmp\卸载.exe" (Join-Path $app "卸载.exe") -Force

Write-Host "== 编译安装程序 ==" -ForegroundColor Cyan
& $csc /nologo /target:winexe @defines "/win32icon:$icon" `
    /r:System.IO.Compression.FileSystem.dll /r:System.IO.Compression.dll `
    "/resource:$payload,payload.zip" `
    "/out:$out" $cs
if ($LASTEXITCODE -ne 0) { throw "csc 编译失败" }

$mb = [math]::Round((Get-Item $out).Length / 1MB, 1)
Write-Host "完成：dist\掌上系统安装程序.exe（$mb MB，语言 $Language）" -ForegroundColor Green
