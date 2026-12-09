# 打包发布版：生成 dist/掌上系统/（可直接发给别人的绿色包）+ dist/掌上系统.zip
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1 -NoZip
#   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1 -Language en
param(
    [switch]$NoZip,
    [switch]$NoRuntime,
    # zh = 中文版（默认）；en = 英文版（首次启动的注册界面、默认任务/成就/物品都是英语）
    [ValidateSet("zh", "en")]
    [string]$Language = "zh"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$app = Join-Path $dist "掌上系统"
$zip = Join-Path $dist "掌上系统.zip"

Write-Host "== 清理 ==" -ForegroundColor Cyan
if (Test-Path $app) { Remove-Item $app -Recurse -Force }
New-Item -ItemType Directory -Path $app -Force | Out-Null

Write-Host "== 拷贝代码（语言 $Language）==" -ForegroundColor Cyan
Copy-Item (Join-Path $root "app") $app -Recurse
# 构建期默认语言：只改发布目录里的副本，仓库里的 app\_build_lang.py 保持 zh
$langFile = Join-Path $app "app\_build_lang.py"
[System.IO.File]::WriteAllText(
    $langFile, "DEFAULT_LANG = `"$Language`"`r`n",
    (New-Object System.Text.UTF8Encoding($false)))
# assets 只拷运行时真正用到的（图标 + 桌宠帧），素材压缩包之类的不进发布包
$assetsSrc = Join-Path $root "assets"
if (Test-Path $assetsSrc) {
    $assetsDst = Join-Path $app "assets"
    New-Item -ItemType Directory -Path $assetsDst -Force | Out-Null
    foreach ($f in @("icon.ico", "icon.png")) {
        $p = Join-Path $assetsSrc $f
        if (Test-Path $p) { Copy-Item $p $assetsDst }
    }
    $pet = Join-Path $assetsSrc "pet"
    if (Test-Path $pet) { Copy-Item $pet $assetsDst -Recurse }
} else {
    Write-Warning "没有找到 assets\（图标 / 桌宠帧），发布包会缺少图标。"
}
Copy-Item (Join-Path $root "run.pyw") $app
Copy-Item (Join-Path $root "README.md") $app
Copy-Item (Join-Path $root "使用说明.txt") $app -ErrorAction SilentlyContinue
Copy-Item (Join-Path $root "LICENSE") $app -ErrorAction SilentlyContinue
Get-ChildItem $app -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 只用得到图片，文档目录别整包塞进去
$docs = Join-Path $root "docs"
if (Test-Path $docs) {
    New-Item -ItemType Directory -Path (Join-Path $app "docs") -Force | Out-Null
    Get-ChildItem $docs -Filter "*.png" | Copy-Item -Destination (Join-Path $app "docs")
}

Write-Host "== 拷贝启动器 ==" -ForegroundColor Cyan
Copy-Item (Join-Path $root "launcher\bin\*.exe") $app
Copy-Item (Join-Path $root "installer\bin\卸载.exe") $app

# 英文版：启动器 / 卸载器的提示语也编成英文（/define:EN_BUILD）
if ($Language -eq "en") {
    $csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    if (-not (Test-Path $csc)) {
        $csc = (Get-ChildItem "C:\Windows\Microsoft.NET\Framework64" -Filter csc.exe -Recurse |
                Select-Object -First 1).FullName
    }
    if ($csc) {
        $icon = Join-Path $root "assets\icon.ico"
        foreach ($n in @("启动.exe", "创建桌面快捷方式.exe")) {
            & $csc /nologo /target:winexe /define:EN_BUILD "/win32icon:$icon" `
                "/out:$(Join-Path $app $n)" (Join-Path $root "launcher\launcher.cs")
        }
        & $csc /nologo /target:winexe /define:EN_BUILD "/win32icon:$icon" `
            "/out:$(Join-Path $app '卸载.exe')" (Join-Path $root "installer\uninstall.cs")
    } else {
        Write-Warning "找不到 csc.exe，英文版的启动器提示语仍是中文。"
    }
}
New-Item -ItemType Directory -Path (Join-Path $app "备用启动器") -Force | Out-Null
Copy-Item (Join-Path $root "launcher\bat\*.bat") (Join-Path $app "备用启动器")

if (-not $NoRuntime) {
    $rt = Join-Path $root "runtime"
    if (Test-Path $rt) {
        Write-Host "== 拷贝内置运行时（约 50 MB，稍等）==" -ForegroundColor Cyan
        # 用 robocopy 排掉运行源码时产生的 __pycache__ / *.pyc，别把垃圾带进发布包
        robocopy $rt (Join-Path $app "runtime") /E /XD "__pycache__" /XF "*.pyc" `
            /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "拷贝 runtime 失败（robocopy $LASTEXITCODE）" }
    } else {
        Write-Warning "没有找到 runtime\，发布包需要用户自己装 Python。"
    }
}

if (-not $NoZip) {
    Write-Host "== 压缩 ==" -ForegroundColor Cyan
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory(
        $app, $zip,
        [System.IO.Compression.CompressionLevel]::Optimal,
        $true)   # 保留顶层「掌上系统」目录
    $mb = [math]::Round((Get-Item $zip).Length / 1MB, 1)
    Write-Host "完成：dist\掌上系统.zip（$mb MB）" -ForegroundColor Green
} else {
    Write-Host "完成：dist\掌上系统\" -ForegroundColor Green
}

$files = (Get-ChildItem $app -Recurse -File | Measure-Object).Count
Write-Host "发布目录共 $files 个文件" -ForegroundColor Green
