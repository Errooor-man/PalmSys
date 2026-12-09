# 安装程序 / Installation programs

这里放**可以直接双击安装**的掌上系统安装程序，按**语言**分文件夹、按版本留档。
Installer packages you can just double-click, grouped by **language** and archived by version.

> `dist/` 是构建目录，被 `.gitignore` 忽略、不会上传；**这个文件夹才是给使用者下载的地方**。
> `dist/` is the local build output and is git-ignored — *this* folder is the one that ships to users.

## 目录结构 / Layout

```
安装程序(Installation program)/
├─ README.md                                  ← 本文件
├─ 中文/
│  └─ 掌上系统-0.4.0-安装程序-中文.exe          ← 中文版（安装界面 + 程序默认中文）
├─ English/
│  └─ 掌上系统-0.4.0-安装程序-English.exe       ← English build (installer + app default to English)
└─ Windows/
   └─ 掌上系统-0.3.5-安装程序.exe               ← 旧结构（0.3.5，中文），保留备用
```

**中文版和英文版只有语言不同，功能完全一样**：
两个版本都能在程序里 `设置 → 语言 / Language` 自由切换中英文；
区别只是**第一次打开时的默认语言**（安装界面、注册取名界面、初始任务/成就/物品/便条的文案）。

The Chinese and English builds are identical in features — both can switch language in
`Settings → Language`. They only differ in the **default language on first run**
(installer UI, first-run registration, seeded tasks/achievements/items/notes).

以后加 macOS / Linux 版，就在语言文件夹里再分一层（例如 `中文/macOS/`），或者加同级平台文件夹。
For future macOS / Linux builds add another level inside each language folder (e.g. `中文/macOS/`).

## 版本表 / Versions

| 版本 | 语言 | 文件 | 大小 |
| --- | --- | --- | --- |
| **0.4.0** | 中文 | `中文/掌上系统-0.4.0-安装程序-中文.exe` | 20.5 MB |
| **0.4.0** | English | `English/掌上系统-0.4.0-安装程序-English.exe` | 20.5 MB |
| 0.3.5 | 中文 | `Windows/掌上系统-0.3.5-安装程序.exe` | 20.5 MB |

### 文件校验 / SHA-256

| 文件 | SHA-256 |
| --- | --- |
| 0.4.0 中文 | `D137B7D3F505E5DBE54F2FE0F7E2B5A0E9874F27C643AC4A94C41B853647BD23` |
| 0.4.0 English | `CF734C43AE7983A864C07606FE981E54237F28D78B1B6C6D771E04C562B59903` |

## 使用 / Usage

**安装 / Install**：双击 → 选安装位置（默认 `%LOCALAPPDATA%\掌上系统`，英文版是 `%LOCALAPPDATA%\Palm System`）→ 开始安装。
会自动建桌面快捷方式、开始菜单项和卸载登记，**不需要管理员权限**。

**静默安装 / Silent install**：

```bat
掌上系统-0.4.0-安装程序-中文.exe /S /DIR="D:\某个目录" /NORUN /NOSHORTCUT
掌上系统-0.4.0-安装程序-English.exe /S /DIR="D:\some\dir" /NORUN /NOSHORTCUT
```

**卸载 / Uninstall**：开始菜单里的「卸载 掌上系统」/ “Uninstall Palm System”，或安装目录里的 `卸载.exe`
（会连 `data\` 一起删，先备份 / deletes `data\` too, back it up first）。

**升级 / Upgrade**：直接双击新版本安装程序即可，会自动关掉旧版、保留 `data\`。
Run the newer installer; it closes the old app and keeps your `data\`.

## 怎么加新版本 / Adding a version

1. 改完代码、确认 `APP_VERSION` 已更新（`app/manager.py` 和 `installer/installer.cs` 两处）；
2. 打两个语言版本：
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1 -Language en
   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -Language en
   # 把 dist\掌上系统安装程序.exe 复制成 English\掌上系统-<版本>-安装程序-English.exe

   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1 -Language zh
   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -Language zh
   # 复制成 中文\掌上系统-<版本>-安装程序-中文.exe
   ```
3. 在上面的版本表和校验值里加一行；老版本文件**保留**，方便回退。
