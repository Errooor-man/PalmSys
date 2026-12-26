# Palm System — a desktop organiser with an RPG-like "system"

**English** | [中文](README.md)

Collect the scattered desktop icons into a few **floating balls**: one ball = one section
(Office / Design / Development / Media / Games …). Click a ball and a translucent panel pops up;
click an icon to launch it, click again to put everything away.

A little **round button** sits in the screen corner: one click clears the desktop icons, hides the
taskbar and shows the balls; another click restores everything. You can drag apps from Explorer
straight onto a ball or a panel.

The golden **「系」 (System)** ball at the top of the dock opens a full task panel: stats, daily and
timed tasks, reward currency and a shop — all editable.

![preview](docs/preview.png)

Pure Python standard library + tkinter. **No third-party packages**, no network access unless you enable the optional AI assistant, no system
settings changed behind your back.

> **Version 0.6.2** · Licence [MIT](LICENSE) · Changelog [CHANGELOG](CHANGELOG.md)
> · Third-party notices [THIRD-PARTY.md](THIRD-PARTY.md) · Branches [docs/branches.md](docs/branches.md)

## Features

- **Desktop balls** — one per section, drag apps in/out, reorder, rename, per-section colours;
  the pet (小白 / "Snowy") sits on your desktop and can be dragged, docked to an edge or clicked.
- **Tidy mode** — hides desktop icons and the taskbar, with a one-click restore; quit and the
  desktop always comes back (even after a crash).
- **System page** (11 tabs): Overview · Tasks · Goals · Stats · Shop · Items · Achievements ·
  Notes · Guide · Settings · Records.
  - Daily / timed / one-off / endless tasks with progress, deadlines, penalties and drag order;
  - Achievements with multiple conditions, items with effects/random drops/timers;
  - Check-in rewards, auto-assigned rewards by level (easy → extreme), local profiles;
  - Records keep every completion, penalty and achievement **with the exact reward/penalty**;
  - "Recent results" panel lets you undo a settlement or flip it between done / failed.
- **AI assistant** (Goals tab, optional, off by default) — tell it a big goal and your situation; it
  breaks the goal into daily / timed / special / endless tasks, picks a difficulty from your own
  auto-reward levels (so the reward follows that level) and proposes daily additions/removals for
  you to **accept or reject** one by one — additions and removals are clearly tagged with
  **Add** / **Delete** badges, and removals only target redundant/duplicate unfinished tasks.
  Likewise, AI checks for duplicates before adding.
  Failure penalties also come from those levels (the "failure deduction" ranges you configured);
  AI only adds an extra task penalty when your goal or situation explicitly asks for one.
  The **Daily adjustment is limited to once per day, independently for each big goal** (like the
  daily check-in): each goal card has its own *AI adjust* button and shows "Adjusted today ✓" after
  use; the big *Adjust today (AI)* button processes all goals that have not been adjusted yet today.
  Works with any OpenAI-compatible endpoint (default DeepSeek `https://api.deepseek.com`, e.g.
  `deepseek-chat`). The API key lives only in the local `data\config.json` and is never included in
  exported profiles. With *Start with Windows* plus *Auto-adjust tasks at startup* enabled, each
  launch reads your big goals and prepares the day's task changes for goals not yet adjusted today.
- **Notes** — sections, images, attachments (pdf/docx/zip), search and per-section filters.
- **Two languages** — Chinese and English, switchable in `Settings → Language`; the installer is a
  single package where you pick the initial language (installer UI, install folder, shortcut names
  and the app's default data all follow it).
- **No telemetry** — everything lives in `data/` next to the program; copy that folder to migrate.

## Quick start

### I just want to use it

Download the installer from
[`安装程序(Installation program)/`](<安装程序(Installation program)/README.md>) —
currently `掌上系统-0.6.2-安装程序-中英双语.exe` (≈20.6 MB, one file, no admin rights needed).
Double-click → choose language → choose folder → install. It creates a desktop shortcut and a
Start-menu entry, and uninstalls from the Start menu.

Silent install: `/S /DIR="D:\some\dir" /LANG=en /NORUN /NOSHORTCUT`.

### I want to run it from this repository

Two launchers live in the repository root:

| Script | For | Behaviour |
| --- | --- | --- |
| `启动.bat` | just using the app | silent start (`runtime\pythonw.exe`, else `pythonw`) |
| `启动开发版.bat` | editing code | runs `python.exe` and **keeps the console** so you see tracebacks |

Both use `app\` + `run.pyw` and store data in `.\data`.

## Repository layout

```
app/            all source (pure stdlib; module map in CONTRIBUTING.md)
assets/         icons + pet sprites — NOT in git (local only; see THIRD-PARTY.md)
docs/           screenshots, branch notes
installer/      C# sources for installer / uninstaller (+ compiled 卸载.exe)
launcher/       C# sources for 启动.exe / 创建桌面快捷方式.exe
scripts/        build, launcher-compile, dev-run and screenshot scripts
tests/          smoke test (tests/smoke_test.py)
runtime/        bundled CPython 3.15 (build input, not in git)
dist/           build output: 掌上系统/, .zip, installer (not in git)
data/           your profile (personal, not in git)
run.pyw         entry point
启动.bat / 启动开发版.bat   normal / developer launchers
```

## Development

```powershell
# run from source
python run.pyw            # with console (tracebacks visible)
pythonw run.pyw           # silent, like the normal launcher

# smoke test: 10 tabs × 3 palettes × 3 font sizes
python tests\smoke_test.py

# build release + single installer (language is chosen at install time)
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1

# recompile the launchers after changing the icon
powershell -ExecutionPolicy Bypass -File scripts\build_launchers.ps1
```

Requirements: Windows + Python 3.10–3.15 with tkinter, or the bundled `runtime\`.
`.NET Framework 4.x` (`csc.exe`) is only needed to compile the C# launchers/installer.

## Branches and releases

- `main` — stable releases only;
- `dev` — where new work lands first, merged into `main` when verified;
- `feature/*` — variants (e.g. `feature/win`, `feature/i18n-en`, `feature/macos`);
- tags `v0.1.0 … v0.6.2` mark released versions.

See [docs/branches.md](docs/branches.md) (Chinese) for the full workflow.

## Privacy

- No analytics, no telemetry; the app makes no network requests by default. The only network
  feature is the optional AI assistant: when you enable it and trigger a plan/adjust, your goal,
  situation and task summary are sent to the API endpoint **you** configured (DeepSeek by default).
  Everything else stays local.
- Your profile, notes and attachments live in `data\` and are **never** committed to this repository.
  The AI API key is stored only in `data\config.json` and is not included when you export a profile.
- The installer bundles CPython/Tk; see [THIRD-PARTY.md](THIRD-PARTY.md) for their licences.
  Windows, `.NET Framework` and system fonts are used but not redistributed.

## Licence

Code: [MIT](LICENSE) © LivelyMelon.
Artwork (app icon, pet sprites) is **not** MIT — it is the author's original work and is not part of
this repository; see [THIRD-PARTY.md](THIRD-PARTY.md).

> Looking for the complete, detailed manual (Chinese)? See [README.md](README.md).
