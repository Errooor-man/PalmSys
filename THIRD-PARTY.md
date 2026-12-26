# 第三方资源与许可 / Third-party notices

本项目**代码**采用 [MIT](LICENSE)；下面列出它用到的其它东西及各自的许可，方便再分发时合规。

This project's **code** is [MIT](LICENSE). Below are the other components and their licences,
so redistribution stays compliant.

## 1. 运行环境（发布包内置，仓库里没有）

安装程序里带了一份 `runtime/`（约 50 MB），它不是第三方 Python 包，而是官方 CPython 发行版：

| 组件 | 版本 | 许可 | 说明 |
| --- | --- | --- | --- |
| CPython | 3.15 | [PSF License 2.0](https://docs.python.org/3/license.html) | 解释器本体，随安装包一起分发 |
| Tcl/Tk（tkinter） | 随 CPython 附带 | BSD 式许可（[Tcl/Tk license](https://www.tcl.tk/software/tcltk/license.html)） | GUI 运行库，随 CPython 一起分发 |

> 这两者只在**发布包/安装程序**里出现，`runtime/` 已写进 `.gitignore`，**不在 GitHub 仓库里**。
> 再分发安装包时请保留 CPython 自带的 `LICENSE.txt`（`runtime/LICENSE.txt`），并保留本文件。

## 2. 构建工具（只在开发机上用，不分发）

| 工具 | 用途 | 许可 |
| --- | --- | --- |
| .NET Framework `csc.exe` | 编译 `installer/installer.cs`、`launcher/launcher.cs`、`installer/uninstall.cs` | Microsoft 专有（随 Windows 提供，本项目只调用、不打包） |
| PowerShell 5.1 | `scripts/*.ps1` 打包脚本 | Microsoft 专有（随 Windows 提供） |

## 3. Python 依赖

**没有。** 运行时代码只 import 标准库：

`base64, calendar, ctypes, datetime, hashlib, json, math, os, queue, random, re,
shutil, struct, subprocess, sys, tempfile, threading, time, tkinter, traceback,
uuid, winreg, winsound, zlib`

（`scripts/` 里的截图/造数据脚本也只用了标准库；如果你自己加 Pillow 等库做工具，属于开发依赖，不会进发布包。）

## 4. 字体

程序**不打包任何字体文件**，只用系统已安装的字体：`Microsoft YaHei UI`（微软雅黑）、
`Segoe UI` 等，通过字体名引用。字体本身不随本项目分发，因此不涉及字体授权问题。

## 5. 图标与桌宠美术资源

`assets/`（`icon.ico`、`icon.png`、`pet/` 下的小白动画帧）是**作者本人绘制/制作**的美术资源，
版权归作者所有（© LivelyMelon），仅授权在运行本程序时使用：

- **不在 GitHub 仓库里**（`.gitignore` 已忽略 `assets/`），仓库只开源代码；
- MIT 许可只覆盖代码，不覆盖这些美术资源；
- 想在自己项目里用这些图，请先联系作者。

`assets/` 里的 `桌宠系统图标-v*.zip`、`桌宠动画素材包.zip` 是作者的设计源文件，同样不进仓库。

## 6. 没有用到的第三方内容

- 没有引入任何 GPL/AGPL/LGPL 代码；
- 没有抄袭的代码片段（`app/raster.py`、`app/png.py` 等是作者手写的纯 Python 实现）；
- 没有使用图标字体（icon font）、没有外部 UI 框架；除可选的 AI 助手（默认关闭，请求发往用户在设置里自行配置的模型接口）外没有网络请求。
