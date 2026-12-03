# 分支与发布流程

这个仓库用「**一条正式线 + 一条测试线 + 若干特性线**」的方式迭代：

```
main        ●─────●────────────●───────────●   ← 正式版（只放验证过的功能，打 tag）
             \                 /           /
dev           ●───●───●───●───●───●───●───●     ← 我的测试版（新功能先在这里）
                   \       \
feature/i18n-en     ●───●   \                  ← 英文版（从 dev 拉）
feature/macos            ●──●                  ← macOS 版（从 dev 拉）
```

## 分支一览

| 分支 | 用途 | 什么时候合回 | 发布产物 |
| --- | --- | --- | --- |
| `main` | **正式版**，随时能打包发给别人；只有经过测试的功能 | — | `vX.Y.Z` tag + 安装程序 |
| `dev` | **测试版**，新功能、重构、实验都先落这里 | 攒够一个版本、冒烟测试通过 → 合并到 `main` | 自己用的安装包 |
| `feature/*` | 单个特性（如 `feature/pet-skins`） | 完成并自测 → 合并到 `dev` | 无 |
| `fix/*` | 紧急修 bug（可以直接从 `main` 拉） | 修好 → 合并回 `main` **和** `dev` | 补丁版本 |
| `release/x.y` | 准备发版（只改版本号、CHANGELOG、文档） | 发布后合并回 `main` + `dev` | 安装程序 |

## 长期存在的"变体"分支

基础功能都一样，只在**语言**或**平台**上分叉：

| 分支 | 内容 | 从哪来 | 合并回 |
| --- | --- | --- | --- |
| `feature/i18n-en` | 英文界面（`app/i18n.py` + 英文文案） | `dev` | `dev` → `main`（做成可切换语言后） |
| `feature/i18n-zh` | 中文界面（当前基线） | `dev` | — |
| `feature/win` | Windows 专属实现（`app/winapi.py`、安装程序） | `main` | — |
| `feature/macos` | macOS 移植（窗口/桌面图标/任务栏部分要重写） | `dev` | 独立发布线，不回 `main` |

> 变体分支的共用部分（`app/system.py`、`app/system_ui.py`、`app/store.py` 等）**尽量不动**，
> 只改平台/语言相关的那一层，这样以后 `dev` 的新功能能方便地 `git cherry-pick` 过去。

## 日常流程

```bash
# 1. 新功能：从 dev 拉一条特性分支
git switch dev && git switch -c feature/小白的皮肤

# 2. 改代码、自测（scripts/run_dev.bat）
#    跑一遍冒烟：python tests/smoke_test.py

# 3. 提交（见 CONTRIBUTING 的提交信息规范）
git add -A && git commit -m "feat(pet): 支持自定义小白的皮肤"

# 4. 合回 dev
git switch dev && git merge --no-ff feature/小白的皮肤

# 5. 攒够一个版本：dev → main
git switch main && git merge --no-ff dev
# 改版本号（3 处）+ CHANGELOG，然后打 tag
git tag -a v0.2.0 -m "0.2.0"
git push origin main --tags
```

## 发版清单

1. 三处版本号同步：`app/manager.py`、`installer/installer.cs`、`app/__init__.py`
2. `CHANGELOG.md` 写清楚这一版加了什么
3. `tests/smoke_test.py` 通过
4. `scripts/build_release.ps1` → 生成 `dist/掌上系统/` 与 `dist/掌上系统.zip`
5. `scripts/build_installer.ps1` → 生成 `dist/掌上系统安装程序.exe`
6. `git tag -a vX.Y.Z`，把安装程序发出去（对方覆盖安装即可，数据不丢）
