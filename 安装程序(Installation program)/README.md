# 安装程序 / Installation programs

这里放**可以直接双击安装**的掌上系统安装程序，按平台分文件夹、按版本留档。
Installer packages you can just double-click. Grouped by platform, one file per version.

> `dist/` 是构建目录，被 `.gitignore` 忽略、不会上传；**这个文件夹才是给使用者下载的地方**。
> `dist/` is the local build output and is git-ignored — *this* folder is the one that ships to users.

## 目录结构 / Layout

```
安装程序(Installation program)/
├─ README.md                    ← 本文件
└─ Windows/
   ├─ 掌上系统-0.3.5-安装程序.exe     ← 当前最新
   └─ …（以后每个版本加一个文件）
```

以后加 macOS / Linux 版，就并排放 `macOS/`、`Linux/` 文件夹，结构一样。
For future macOS / Linux builds, add sibling folders `macOS/` and `Linux/` with the same layout.

## Windows

| 版本 | 文件 | 大小 | 说明 |
| --- | --- | --- | --- |
| **0.3.5** | `Windows/掌上系统-0.3.5-安装程序.exe` | 20.5 MB | 当前最新（2026-12-06） |

**安装**：双击 → 选安装位置（默认 `%LOCALAPPDATA%\掌上系统`）→ 开始安装。
会自动建桌面快捷方式、开始菜单项和卸载登记，**不需要管理员权限**。

**静默安装 / Silent install**：

```bat
掌上系统-0.3.5-安装程序.exe /S /DIR="D:\某个目录" /NORUN /NOSHORTCUT
```

**卸载**：开始菜单「卸载 掌上系统」，或安装目录里的 `卸载.exe`（会连 `data\` 一起删，先备份）。
**Uninstall** via the Start-menu entry or `卸载.exe` in the install folder.

**升级**：直接双击新版本安装程序即可，会自动关掉旧版、保留 `data\`。
**Upgrade** by running a newer installer; it closes the old app and keeps your `data\`.

### 文件校验 / Checksums

| 版本 | SHA-256 |
| --- | --- |
| 0.3.5 | `686E6696C04CC12FF5A03606E57575C0C971F920CAE9C5112440432F04D843F9` |

## 怎么加新版本 / Adding a version

1. 改完代码、确认 `APP_VERSION` 已更新；
2. 打包：
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
   ```
3. 把 `dist\掌上系统安装程序.exe` 复制成
   `Windows\掌上系统-<版本>-安装程序.exe`，然后在上面的表格里加一行（版本 / 大小 / SHA-256）；
4. 老版本文件**保留**，方便使用者回退到旧版。
