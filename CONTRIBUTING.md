# 参与开发 / 改代码须知

## 一分钟上手

仓库根目录有两个启动脚本，**代码和数据都是同一份**，只是启动方式不同：

| 脚本 | 用途 | 特点 |
| --- | --- | --- |
| `启动.bat` | 单纯使用 | 静默启动（`runtime\pythonw.exe` → `pythonw`），无控制台 |
| `启动开发版.bat` | 改代码 / 查错 | 用 `python.exe` 启动，**保留控制台**，报错、`print`、退出码都看得见 |

```bat
:: 开发时双击（或命令行跑）
启动开发版.bat

:: 等价的命令行：
python run.pyw          :: 有控制台，方便看报错
pythonw run.pyw         :: 静默，和普通用户一致
```

数据都写在仓库根目录的 `data\`；`dist\掌上系统\data\` 是打包后的独立档案。

> 仓库根目录没有 `启动.exe`：那是发布包的启动器（源码在 `launcher\`），只认自己所在目录里的
> `run.pyw` + `runtime\`。要测发布版就 `build_release.ps1` 之后跑 `dist\掌上系统\启动.exe`。

打包发布：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1     # dist\掌上系统\ + 压缩包
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1   # dist\掌上系统安装程序.exe
```

自测：

```bat
python tests\smoke_test.py
```

## 代码地图

| 目录/文件 | 作用 |
| --- | --- |
| `app/manager.py` | 总控：启动、托盘/圆钮、整理模式、面板、扫描、退出（`APP_VERSION` 在这里） |
| `app/launcher.py` | 小白（桌宠）：点击、拖拽、贴边、说话气泡 |
| `app/dock.py` | 悬浮球列 |
| `app/panel.py` | 分区面板（图标网格、拖拽换分区） |
| `app/store.py` | 桌面分区与设置（`data/config.json`） |
| `app/system.py` | 系统数据层：用户、属性、任务、商店、成就、便条、自动奖励… |
| `app/system_ui.py` | 系统页面（十一个标签页 + 各种小窗） |
| `app/ai.py` | AI 助手：大目标拆分 / 每日调整（OpenAI 兼容接口，默认 DeepSeek） |
| `app/winapi.py` | Windows 原生调用（桌面图标、任务栏、拖放、剪贴板…） |
| `app/skin.py` / `app/raster.py` / `app/png.py` | 纯 Python 画图与 PNG 编码 |
| `installer/` | 安装/卸载程序的 C# 源码（`csc` 编译） |
| `launcher/` | `启动.exe` / `创建桌面快捷方式.exe` 的 C# 源码与编译产物 |
| `scripts/` | 打包、编译启动器、截图等辅助脚本 |
| `tests/` | 冒烟测试 |

> **`assets/` 不在仓库里**（`.gitignore` 忽略了它）：图标 `icon.ico` / `icon.png` 和桌宠帧 `pet/` 是美术资源，
> 开源仓库只放代码。本地开发时自己放一份，缺了也不会崩（桌宠退回圆形按钮，图标缺失只是不好看）。
> 换图标后记得跑 `scripts\build_launchers.ps1` 重编三个启动器（它们把图标嵌进 exe）。

## 提交信息

用 [约定式提交](https://www.conventionalcommits.org/zh-hans/)：

```
feat(panel): 支持把软件拖到别的小球
fix(winapi): 修正部分 Win11 上图标还原不回来
docs(readme): 补安装包说明
refactor(system): 抽出 roll_auto_reward
chore(build): 打包脚本支持 -NoZip
```

常用 scope：`pet` `panel` `dock` `system` `ui` `winapi` `installer` `build` `docs`。

## 规矩

1. **新功能先进 `dev`**，不要直接提 `main`（`main` 是随时能发出去的正式版）。
2. 改动涉及 `data/` 结构时，记得在 `app/system.py` 的 `_normalize()` 里加迁移，老档案才能平滑升级。
3. 只依赖 **Python 标准库**（tkinter 自带），不要引入第三方包——这样 `runtime/` 才能直接内嵌。
4. 所有界面文字用中文（英文版在 `feature/i18n-en` 分支做）。
5. 提交前跑一遍 `python tests\smoke_test.py`。
6. `data/`、`dist/`、`runtime/` 都在 `.gitignore` 里，别强推上去。
