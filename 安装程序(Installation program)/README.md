# 安装程序 / Installation programs

这里放**可以直接双击安装**的掌上系统安装程序。
Installer packages you can just double-click.

> `dist/` 是构建目录，被 `.gitignore` 忽略、不会上传；**这个文件夹才是给使用者下载的地方**。
> `dist/` is the local build output and is git-ignored — *this* folder is the one that ships to users.

## 目录结构 / Layout

```
安装程序(Installation program)/
├─ README.md                                  ← 本文件
├─ 掌上系统-0.4.1-安装程序-中英双语.exe         ← 当前版本（一个包，装的时候选语言）
└─ Windows/
   └─ 掌上系统-0.3.5-安装程序.exe               ← 旧版（仅中文），保留备用
```

## 一个安装包，两种语言 / One installer, two languages

**0.4.1 起中英文合并成一个安装程序**：窗口右上角 `中文 / English` 选初始语言，
安装界面、安装目录名、快捷方式名、以及**装好后的程序默认语言**都跟着变。
**功能完全一样**；装好后还能在程序里 `设置 → 语言 / Language` 随时切换。

Since 0.4.1 the Chinese and English builds are merged into **one installer**. Pick the language
(top-right corner) and it applies to the setup UI, the install folder, shortcut names, and the
app's default language on first run. Features are identical; you can switch any time in
`Settings → Language`.

| 选择 | 安装目录 | 快捷方式 | 首次启动 |
| --- | --- | --- | --- |
| 中文 | `%LOCALAPPDATA%\掌上系统` | `掌上系统` / `卸载 掌上系统` | 中文注册界面 + 中文初始任务/成就/物品 |
| English | `%LOCALAPPDATA%\Palm System` | `Palm System` / `Uninstall Palm System` | English sign-up + English seeded data |

未选语言时**默认跟随系统**（中文系统 → 中文，其它 → English）。

## 版本表 / Versions

| 版本 | 文件 | 语言 | 大小 |
| --- | --- | --- | --- |
| **0.4.1** | `掌上系统-0.4.1-安装程序-中英双语.exe` | 中文 + English（安装时选） | 20.5 MB |
| 0.3.5 | `Windows/掌上系统-0.3.5-安装程序.exe` | 中文 | 20.5 MB |

### 文件校验 / SHA-256

| 文件 | SHA-256 |
| --- | --- |
| 0.4.1 中英双语 | `C2DAB87655E7B462AD8F11CE4D65423C0F0C0A90E4EA45A013FEBBFB8B2DE18A` |

## 使用 / Usage

**安装 / Install**：双击 → 右上角选语言 → 选安装位置 → 开始安装。
会自动建桌面快捷方式、开始菜单项和卸载登记，**不需要管理员权限**。

**静默安装 / Silent install**（`/LANG` 选语言，不写就跟随系统）：

```bat
掌上系统-0.4.1-安装程序-中英双语.exe /S /DIR="D:\某个目录" /LANG=zh /NORUN /NOSHORTCUT
掌上系统-0.4.1-安装程序-中英双语.exe /S /DIR="D:\some\dir" /LANG=en /NORUN /NOSHORTCUT
```

**卸载 / Uninstall**：开始菜单里的「卸载 掌上系统」/ “Uninstall Palm System”，或安装目录里的 `卸载.exe`
（会连 `data\` 一起删，先备份 / deletes `data\` too, back it up first）。
卸载程序会把**两种语言**留下的快捷方式和卸载登记都清干净。

**升级 / Upgrade**：直接双击新的安装程序，会自动关掉旧版、保留 `data\`；换语言升级也会沿用旧目录。

## 怎么加新版本 / Adding a version

1. 改完代码、确认 `APP_VERSION` 已更新（`app/manager.py` 和 `installer/installer.cs` 两处）；
2. 打包（只需要一次，安装包自带两种语言）：
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
   powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
   ```
3. 把 `dist\掌上系统安装程序.exe` 复制成 `掌上系统-<版本>-安装程序-中英双语.exe`；
4. 在版本表和校验值里加一行；老版本文件**保留**，方便回退。
