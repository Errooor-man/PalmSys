# -*- coding: utf-8 -*-
"""总控：装配窗口、处理菜单动作、保存配置。"""
from __future__ import annotations

import datetime as dt
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

from . import ai, dialogs, i18n, icons, scanner, winapi
from .dock import Dock
from .launcher import ToolButton
from .panel import Panel
from .skin import Skin
from .store import Store
from .system import UserStore
from .theme import Theme
from .widgets import Tip, wrap

APP_NAME = "掌上系统"
APP_VERSION = "0.6.2"
AUTOSTART_NAME = "DesktopPartitionManager"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

#: 允许拖进小球的文件类型（文件夹另外单独允许）
DROP_SUFFIXES = (".exe", ".lnk", ".bat", ".cmd", ".com", ".msc",
                 ".txt", ".md", ".log", ".csv", ".json", ".ini", ".xml",
                 ".doc", ".docx", ".rtf", ".pdf", ".xls", ".xlsx",
                 ".ppt", ".pptx", ".png", ".jpg", ".jpeg", ".gif", ".bmp")


class Manager:
    def __init__(self):
        self.base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        winapi.set_dpi_aware()

        self.scale = winapi.scale_factor()
        self.theme = Theme(self.scale)
        self.data_dir = os.path.join(self.base, "data")
        self.cache_dir = os.path.join(self.data_dir, "cache")
        self.icon_dir = os.path.join(self.data_dir, "icons")
        for d in (self.data_dir, self.cache_dir, self.icon_dir):
            os.makedirs(d, exist_ok=True)
        config_path = os.path.join(self.data_dir, "config.json")

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(i18n.T(APP_NAME))
        self.work = winapi.work_area()

        first_run = not os.path.exists(config_path)
        self.store = Store(config_path)
        self.skin = Skin(self.root, self.theme, self.cache_dir)
        self.tip = Tip(self)
        self.panels: dict[str, Panel] = {}

        # 本地用户 + 系统档案
        self.users = UserStore(self.data_dir)
        self.system_page = None
        _user = self.users.active()
        self.sysdata = self.users.load_system(_user["id"]) if _user else None

        # 界面语言：档案里存着，没有就用构建期默认（英文安装包默认 en）
        _lang = i18n.DEFAULT_LANG
        if self.sysdata is not None:
            _lang = (self.sysdata.system or {}).get("language") or _lang
        i18n.set_language(_lang)
        i18n.install_hooks()

        self._guard = 0.0
        self._prev_down = False
        self._scanning = False
        self._alive = True
        self._drop_queue: list = []
        self._ai_queue: queue.Queue = queue.Queue()
        self._ai_busy = False
        self._ai_kind = ""
        self._ai_auto = False
        self._desktop_add = False
        self._desktop_add_restored = False
        self.timers: dict = {}
        self._icons_hidden = False
        self._icons_prev = True
        self._taskbar_prev = False
        self._scan_then_focus = False
        # 启动时一律先让桌面恢复正常：只有用户主动点小白才进入整理模式。
        # 以前会按上次的 focus.on 自动清空桌面，一旦上次是崩溃/强杀退出，
        # 用户开机只会看到一片空桌面（就是"桌面不见了"）。
        self.focus = False
        stale = bool(self.store.data.get("focus", {}).get("on")) or \
            bool(self.store.data.get("icons_hidden")) or \
            bool(self.store.data.get("taskbar_changed"))

        self.dock = Dock(self)
        self.button = ToolButton(self)
        self.dock.set_visible(self.focus)
        self.button.set_active(self.focus)
        if stale:
            # 兜住上次异常退出没还原的情况：图标、任务栏都恢复，状态清零
            try:
                if self.store.data.get("icons_hidden") or \
                        winapi.desktop_icons_visible() is False:
                    winapi.set_desktop_icons(True)
            except Exception:
                pass
            try:
                if self.store.data.get("taskbar_changed"):
                    winapi.set_taskbar_autohide(False)
            except Exception:
                pass
            self.store.data["icons_hidden"] = False
            self.store.data["taskbar_changed"] = False
            self.store.data.setdefault("focus", {})["on"] = False
            self.store.save()
        # 记下"启动时桌面图标是不是显示着的"：本来就是关着的就别在退出时硬开
        try:
            self._icons_prev = winapi.desktop_icons_visible()
        except Exception:
            self._icons_prev = True
        self.root.after(100, self._tick)
        if self.sysdata is None:
            self._pending_welcome = first_run
            self.root.after(400, self._register_user)
        elif first_run:
            self.root.after(900, self._first_run_setup)
        elif not self.focus:
            self.root.after(1500, self._hint_button)
        # 开机自启 + AI 自启：启动后读大目标，生成今天的任务调整
        self.root.after(3500, self.ai_startup_check)

    # ------------------------------------------------------------ 用户
    def _register_user(self) -> None:
        default = os.environ.get("USERNAME") or "我"
        dlg = dialogs.TextDialog(self, "注册本地用户", default,
                                 "进度会记在这个用户名下，换电脑拷走 data 就行",
                                 style="white")
        name = (dlg.value or "").strip() or default
        user = self.users.register(name, "modern")
        self.users.set_active(user["id"])
        self.reload_user()
        self.root.after(2500, self.ai_startup_check)
        self.toast("欢迎，%s" % name)
        if getattr(self, "_pending_welcome", False):
            self._pending_welcome = False
            self.root.after(300, self._first_run_setup)

    def set_app_language(self, lang: str) -> None:
        """切换界面语言：改 i18n、存档案、重建系统页面。"""
        i18n.set_language(lang)
        if self.sysdata is not None:
            self.sysdata.system["language"] = i18n.language()
            try:
                self.sysdata.save()
            except Exception:
                pass
        page = self.system_page
        if page is not None:
            tab = getattr(page, "tab", "overview")
            try:
                page.close()
            except Exception:
                pass
            try:
                self.open_system()
                if self.system_page is not None:
                    self.system_page.show(tab)
            except Exception:
                pass
        try:
            self.toast("语言 / Language: %s" % i18n.language_label(
                i18n.language()))
        except Exception:
            pass

    def reload_user(self) -> None:
        u = self.users.active()
        self.sysdata = self.users.load_system(u["id"]) if u else None

    def open_system(self) -> None:
        """打开"系统"页面。"""
        if self.sysdata is None:
            self.reload_user()
        if self.sysdata is None:
            return
        if self.system_page is not None:
            try:
                self.system_page.win.deiconify()
                self.system_page.win.attributes("-topmost", True)
                self.system_page.win.lift()
                self.system_page.win.attributes("-topmost", False)
                self.system_page.show(self.system_page.tab)
                return
            except Exception:
                self.system_page = None
        from .system_ui import SystemPage
        self.system_page = SystemPage(self)

    def _hint_button(self) -> None:
        """第一次不知道那个圆钮是干嘛的，给个气泡提示。"""
        try:
            self.tip.show("点我：清空桌面 + 显示悬浮球",
                          self.button.win.winfo_x() - self.theme.S(8),
                          self.button.win.winfo_y() + self.button.size // 2)
            self.root.after(4200, self.tip.hide)
        except Exception:
            pass

    # ------------------------------------------------------------ 每帧
    def _tick(self):
        if not self._alive:
            return
        try:
            down = winapi.left_button_down()
            if (down and not self._prev_down and not self._desktop_add
                    and time.monotonic() - self._guard > 0.12):
                x, y = winapi.cursor_pos()
                if not self._inside_own(x, y):
                    self.close_all_panels()
            self._prev_down = down
            if self._drop_queue:
                self._drain_drops()
            self.root.after(70, self._tick)
        except Exception:
            pass

    def guard_click(self) -> None:
        self._guard = time.monotonic()

    def _inside_own(self, x: int, y: int) -> bool:
        try:
            dx, dy = self.dock.win.winfo_x(), self.dock.win.winfo_y()
            if dx <= x <= dx + self.dock.win.winfo_width() and \
                    dy <= y <= dy + self.dock.win.winfo_height():
                return True
        except Exception:
            pass
        return any(p.contains(x, y) for p in self.panels.values())

    # ------------------------------------------------------------ 整理模式
    def toggle_focus(self) -> None:
        if self.focus:
            self.exit_focus()
        else:
            self.enter_focus()

    def enter_focus(self, silent: bool = False) -> None:
        """清空桌面图标 + 自动隐藏任务栏 + 亮出悬浮球。"""
        self.focus = True
        self.store.data.setdefault("focus", {})["on"] = True
        # 只有"图标本来是显示着的、确实被我们藏了"才记成 _icons_hidden；
        # 用户自己把图标关掉的情况不去动它，还原时也不会硬开。
        was_visible = winapi.desktop_icons_visible()
        if was_visible:
            self._icons_prev = True
        winapi.set_desktop_icons(False)
        # 这个记录只升不降：一旦我们藏过图标，就一直记着"是我们藏的"，
        # 否则第二次进整理模式（图标已隐藏）会把它写成 False，退出时就还不回来了。
        hid_now = bool(was_visible) and not winapi.desktop_icons_visible()
        self._icons_hidden = hid_now or bool(self._icons_hidden)
        self.store.data["icons_hidden"] = (hid_now
                                           or bool(self.store.data.get("icons_hidden")))
        if self.hide_taskbar_enabled():
            # 任务栏那一下（AppBar）实测要 0.4 秒，放到画面出来之后再异步做
            try:
                self.root.after(50, self._apply_hide_taskbar)
            except Exception:
                self._apply_hide_taskbar()
        self.store.save()
        self.dock.set_visible(True)
        self.dock.wake()
        self.button.set_active(True)
        winapi.reset_cursor()
        if not silent:
            self.toast("桌面已清空，再点一次圆钮还原")

    def _apply_hide_taskbar(self) -> None:
        """整理模式里把任务栏设成自动隐藏（慢，所以放在异步里）。"""
        if not self.focus or not self.hide_taskbar_enabled():
            return
        try:
            self._taskbar_prev = winapi.taskbar_autohide()
            if not self._taskbar_prev and winapi.set_taskbar_autohide(True):
                self.store.data["taskbar_changed"] = True
                self.store.save()
        except Exception:
            pass

    def exit_focus(self) -> None:
        """恢复桌面图标和任务栏 + 收起悬浮球。"""
        self.focus = False
        # 先清掉"临时露出桌面"的标记，否则下面 close_all_panels() 会调到
        # end_desktop_add()，把刚还原的图标又藏回去（桌面会闪一下、甚至一直不回来）
        self._desktop_add = False
        self._desktop_add_restored = False
        self.store.data.setdefault("focus", {})["on"] = False
        self.store.data["icons_hidden"] = False
        # 最要紧的：把桌面图标还回来。
        # 这里**无条件**打开：`_icons_prev` 只有在"启动时图标是显示着的"才为真，
        # 如果上次异常退出把图标留成了隐藏，本进程一启动就记成 False，
        # 退出时反而不敢还原（就是"关了掌上系统桌面没跟着回来"）。
        # "还原桌面"本来就该把桌面还回去，所以不再用它做判断。
        try:
            winapi.set_desktop_icons(True)
        except Exception:
            pass
        self._icons_hidden = False
        self.store.save()
        # 接着收面板、收悬浮球，让画面立刻有反应
        self.close_all_panels()
        self.dock.set_visible(False)
        self.button.set_active(False)
        winapi.reset_cursor()
        # 任务栏那一下（AppBar）实测要 ~0.3s，放到最后异步做，别让人干等
        if self.store.data.get("taskbar_changed"):
            try:
                self.root.after(60, self._restore_taskbar)
            except Exception:
                self._restore_taskbar()

    def _restore_taskbar(self) -> None:
        if not self.store.data.get("taskbar_changed"):
            return
        try:
            winapi.set_taskbar_autohide(False)
            self.store.data["taskbar_changed"] = False
            self.store.save()
        except Exception:
            pass

    def restart_explorer(self) -> None:
        """重启资源管理器：修"桌面卡住 / 鼠标一直转圈"这种系统级小毛病。"""
        if not messagebox.askokcancel(
                "重启资源管理器",
                "桌面会闪一下，打开的文件夹窗口会被关掉。\n确定要继续吗？",
                parent=self.root):
            return
        flags = 0x08000000          # CREATE_NO_WINDOW
        try:
            subprocess.Popen(["taskkill", "/f", "/im", "explorer.exe"],
                             creationflags=flags)
        except Exception as exc:
            self.toast("重启失败：%s" % exc)
            return
        # 清掉我们记的状态，重启后图标/任务栏都是系统默认
        self.store.data["icons_hidden"] = False
        self.store.data["taskbar_changed"] = False
        self.store.data.setdefault("focus", {})["on"] = False
        self._icons_hidden = False
        self.focus = False
        try:
            self.store.save()
        except Exception:
            pass
        self.root.after(1200, self._start_explorer)

    def _start_explorer(self) -> None:
        try:
            subprocess.Popen(["explorer.exe"], creationflags=0x08000000)
        except Exception:
            pass
        self.toast("资源管理器已重启")

    def show_desktop_icons_now(self) -> None:
        """手动兜底：把桌面图标打开（菜单里点，救急用）。"""
        ok = False
        try:
            ok = winapi.set_desktop_icons(True)
        except Exception:
            ok = False
        self._icons_hidden = False
        self.store.data["icons_hidden"] = False
        try:
            self.store.save()
        except Exception:
            pass
        if ok:
            self.toast("桌面图标已恢复")
        else:
            self.toast("没能恢复：右键桌面 → 查看 → 显示桌面图标")

    # ------------------------------------------------------------ 设置
    def hide_taskbar_enabled(self) -> bool:
        return bool(self.store.data.setdefault("settings", {}).get("hide_taskbar", True))

    def show_slot_enabled(self) -> bool:
        """小白悬停时是否显示「梁文峰/梁文谷时间」（默认关）。"""
        return bool(self.store.data.setdefault("settings", {}).get("show_slot", False))

    def set_show_slot(self, on: bool) -> None:
        self.store.data.setdefault("settings", {})["show_slot"] = bool(on)
        self.store.save()

    def set_hide_taskbar(self, on: bool) -> None:
        self.store.data.setdefault("settings", {})["hide_taskbar"] = bool(on)
        self.store.save()
        if not self.focus:
            return
        if on:
            if not winapi.taskbar_autohide() and winapi.set_taskbar_autohide(True):
                self.store.data["taskbar_changed"] = True
                self.store.save()
        elif self.store.data.get("taskbar_changed"):
            winapi.set_taskbar_autohide(False)
            self.store.data["taskbar_changed"] = False
            self.store.save()

    def toast(self, text: str, ms: int = 1800, sub: str = "") -> None:
        try:
            x = self.button.win.winfo_x() - self.theme.S(8)
            y = self.button.win.winfo_y() + self.button.size // 2
            if sub:
                self.tip.show(text, x, y, sub=sub)
            else:
                self.tip.show(text, x, y)
            self.root.after(ms + (400 if sub else 0), self.tip.hide)
        except Exception:
            pass

    # ------------------------------------------------------------ 拖放
    def queue_drop(self, paths, point, pid) -> None:
        """拖放回调发生在窗口过程里，先排队，回到 Tk 主循环再处理。"""
        self._drop_queue.append((list(paths), point, pid))

    def _drain_drops(self) -> None:
        while self._drop_queue:
            paths, point, pid = self._drop_queue.pop(0)
            try:
                self._apply_drop(paths, point, pid)
            except Exception:
                pass

    def docs_partition(self) -> dict:
        """拿「文档」分区，没有就新建（拖到小白上时自动放这里）。"""
        for p in self.store.partitions:
            if p.get("name") == "文档":
                return p
        return self.store.add_partition("文档", color=len(self.store.partitions))

    def _apply_drop(self, paths, point, pid) -> None:
        if pid == "__docs__":   # 拖到小白上：统一放「文档」
            pid = self.docs_partition()["id"]
        elif pid is None:  # 落在悬浮球列上：按落点找是哪个球
            if not self.dock.visible:
                return
            hit = self.dock.hit(point[0], point[1])
            if not hit or not hit["pid"]:
                self.toast("请把文件拖到某个小球上再松手")
                return
            pid = hit["pid"]
        part = self.store.get(pid)
        if part is None:
            return
        added = []
        skipped = 0
        for path in paths:
            if not path:
                continue
            # 不再按扩展名白名单过滤：文档、图片、压缩包、任意文件都能放进去
            name = self.entry_name(path)
            app = {"name": name, "path": path, "args": ""}
            if self.store.add_app(pid, app):
                added.append(name)
                self._prepare_icon(app)
            else:
                skipped += 1
        if not added:
            if skipped:
                self.toast("这些内容已经在该分区里了")
            else:
                self.toast("没有可以加入的内容")
            return
        self.rebuild_panel(pid)
        self.dock.rebuild()
        more = "…" if len(added) > 2 else ""
        self.toast("已加入「%s」：%s%s" % (part.get("name", ""), "、".join(added[:2]), more))
        self.mark_tutorial("organize")

    # ------------------------------------------------------------ 计时窗口
    def open_timer(self, ref_kind: str, ref_id: str):
        """计时窗口挂在 Manager 上：系统页面关掉它也不消失。
        ref_kind 是 "task" 或 "item"。"""
        key = (ref_kind, ref_id)
        win = self.timers.get(key)
        if win is not None and win.alive():
            win.bring_forward()
            return win
        try:
            from .timerwin import TimerWindow
            win = TimerWindow(self, ref_kind, ref_id)
        except Exception as exc:
            self.toast("计时窗口打不开：%s" % exc)
            return None
        self.timers[key] = win
        return win

    def _refresh_page(self, tab: str = "tasks") -> None:
        if self.system_page is not None:
            try:
                self.system_page.show(tab)
            except Exception:
                pass

    def settle_timer(self, ref_kind: str, ref_id: str, grant: bool) -> None:
        detail = ""
        task = {}
        if self.sysdata is not None:
            if ref_kind == "item":
                detail = self.sysdata.settle_item_timer(ref_id, grant) or ""
            else:
                if self.sysdata.settle_task_timer(ref_id, grant):
                    task = self.sysdata.task_by_id(ref_id) or {}
                    detail = self.sysdata._grant_summary(
                        task.get("last_grant") or {})
        win = self.timers.pop((ref_kind, ref_id), None)
        if win is not None:
            win.close()
        self._refresh_page("items" if ref_kind == "item" else "tasks")
        if grant:
            self.toast("已结算", sub=detail)
            if ref_kind == "task" and detail:
                self.pet_say("完成「%s」" % task.get("name", ""), detail)
            self.pet_event("happy" if ref_kind == "item" else "cool")
        else:
            self.toast("这次就不结算了")

    def pet_event(self, name: str) -> None:
        """桌宠反应：完成任务 = 墨镜耍酷，用物品 = 开心。"""
        try:
            self.button.pet_react(name)
        except Exception:
            pass

    def pet_say(self, text: str, sub: str = "", hold: int = 4200) -> None:
        """让小白冒个气泡播报（完成分级任务时报这次摇到的奖励）。"""
        try:
            self.button.say(text, sub, hold)
        except Exception:
            pass

    def cancel_timer(self, ref_kind: str, ref_id: str) -> None:
        if self.sysdata is not None:
            if ref_kind == "item":
                self.sysdata.cancel_item_timer(ref_id)
            else:
                self.sysdata.cancel_task_timer(ref_id)
        win = self.timers.pop((ref_kind, ref_id), None)
        if win is not None:
            win.close()
        self._refresh_page("items" if ref_kind == "item" else "tasks")
        self.toast("这次计时取消了")

    def close_timers(self) -> None:
        for win in list(self.timers.values()):
            try:
                win.close()
            except Exception:
                pass
        self.timers = {}

    # ------------------------------------------------------------ 面板
    def begin_desktop_add(self, pid: str) -> None:
        """「从桌面上添加」：先把桌面图标暂时还原，拖完（关面板）再收回去。"""
        self._desktop_add = True
        self._desktop_add_restored = not winapi.desktop_icons_visible()
        if self._desktop_add_restored:
            winapi.set_desktop_icons(True)
        part = self.store.get(pid)
        self.toast("把桌面上的快捷方式拖进「%s」，关掉面板就恢复桌面"
                   % (part.get("name", "") if part else ""))

    def end_desktop_add(self) -> None:
        """退出"从桌面上添加"：把临时露出来的桌面图标重新收回去。"""
        if not getattr(self, "_desktop_add", False):
            return
        self._desktop_add = False
        if getattr(self, "_desktop_add_restored", False):
            self._desktop_add_restored = False
            # 是我们为了拖拽才露出来的，关面板就收回去（不看是不是处于整理模式）
            winapi.set_desktop_icons(False)

    def open_panel(self, pid: str, cx=None, cy=None) -> None:
        for other in list(self.panels.values()):
            if other.pid != pid:
                other.hide()
        panel = self.panels.get(pid)
        if panel is None:
            panel = Panel(self, pid)
            self.panels[pid] = panel
        panel.show(cx, cy)

    def toggle_panel(self, pid: str, cx=None, cy=None) -> None:
        panel = self.panels.get(pid)
        if panel and panel.visible:
            panel.hide()
            self.end_desktop_add()
        else:
            self.open_panel(pid, cx, cy)

    def close_panel(self, pid: str) -> None:
        panel = self.panels.get(pid)
        if panel:
            panel.hide()
        self.end_desktop_add()

    def close_all_panels(self) -> None:
        for panel in self.panels.values():
            if panel.visible:
                panel.hide()
        self.end_desktop_add()

    def any_panel_visible(self) -> bool:
        return any(p.visible for p in self.panels.values())

    def follow_dock(self, x: int, y: int) -> None:
        for panel in self.panels.values():
            if panel.visible:
                panel.place()

    def rebuild_panel(self, pid: str) -> None:
        panel = self.panels.get(pid)
        if panel is None:
            return
        was = panel.visible
        anchor = panel.anchor
        panel.build()
        if was:
            panel.place(*anchor)

    def refresh_all(self) -> None:
        self.dock.rebuild()
        for pid in list(self.panels):
            if self.store.get(pid) is None:
                p = self.panels.pop(pid)
                if p.win is not None:
                    p.win.destroy()
            else:
                self.rebuild_panel(pid)

    # ------------------------------------------------------------ 跨分区搬软件
    def partition_under(self, xr: int, yr: int, exclude: str | None = None):
        """屏幕坐标下面是哪个分区（小球或开着面板都算）。"""
        try:
            dx, dy = self.dock.win.winfo_x(), self.dock.win.winfo_y()
            hit = self.dock.hit(xr - dx, yr - dy)
            pid = (hit or {}).get("pid")
            if pid and pid not in ("__system__",) and pid != exclude:
                return pid
        except Exception:
            pass
        for pid, panel in self.panels.items():
            if pid == exclude or not getattr(panel, "visible", False):
                continue
            try:
                x0, y0 = panel.win.winfo_x(), panel.win.winfo_y()
                if (x0 <= xr <= x0 + panel.win.winfo_width()
                        and y0 <= yr <= y0 + panel.win.winfo_height()):
                    return pid
            except Exception:
                continue
        return None

    def move_app_to(self, src_pid: str, index: int, dst_pid: str) -> bool:
        """把一个软件从 src 分区搬到 dst 分区（拖到别的球/面板上）。"""
        src, dst = self.store.get(src_pid), self.store.get(dst_pid)
        if not src or not dst or src_pid == dst_pid:
            return False
        apps = src.get("apps") or []
        if not (0 <= index < len(apps)):
            return False
        app = dict(apps[index])
        path = (app.get("path") or "")
        moved = False
        if path:
            self.store.move_app(src_pid, dst_pid, path)
            moved = any((a.get("path") or "").lower() == path.lower()
                        for a in (dst.get("apps") or []))
        if not moved:                     # 没有 path（坏快捷方式）就直接搬字典
            try:
                src["apps"].remove(apps[index])
            except ValueError:
                pass
            dst.setdefault("apps", []).append(app)
            self.store.save()
            moved = True
        if not moved:
            return False
        self.mark_tutorial("organize")
        self.rebuild_panel(src_pid)
        self.rebuild_panel(dst_pid)
        try:
            self.dock.rebuild()
        except Exception:
            pass
        self.toast("已放到「%s」" % dst.get("name", ""))
        return True

    # ------------------------------------------------------------ 资源
    def icon_for(self, app: dict) -> str:
        return icons.ensure_icon(app.get("path", ""), self.theme.icon,
                                 self.icon_dir, app.get("name", ""))

    def is_fallback_icon(self, app: dict) -> bool:
        return icons.is_fallback(app.get("path", ""), self.icon_dir, self.theme.icon)

    def wrap_label(self, font: tkfont.Font, text: str, px: int, lines: int) -> str:
        return wrap(font, text, px, lines)

    def skin_path(self, name: str) -> str:
        return os.path.join(self.cache_dir, name)

    # ------------------------------------------------------------ 分区动作
    def new_partition(self) -> None:
        dlg = dialogs.TextDialog(self, "新建分区", "新分区",
                                 "小球上显示名字的第一个字")
        if not dlg.value:
            return
        self.store.add_partition(dlg.value)
        self.dock.rebuild()

    def rename_partition(self, pid: str) -> None:
        part = self.store.get(pid)
        if not part:
            return
        dlg = dialogs.TextDialog(self, "重命名分区", part.get("name", ""))
        if not dlg.value:
            return
        part["name"] = dlg.value
        self.store.save()
        self.dock.rebuild()
        self.rebuild_panel(pid)

    def pick_color(self, pid: str) -> None:
        part = self.store.get(pid)
        if not part:
            return
        dlg = dialogs.ColorDialog(self, "选择小球颜色", part.get("color", 0))
        if dlg.value is None:
            return
        part["color"] = dlg.value
        self.store.save()
        self.dock.rebuild()
        self.dock.set_hover(None)

    def delete_partition(self, pid: str) -> None:
        part = self.store.get(pid)
        if not part:
            return
        dlg = dialogs.MessageDialog(
            self, "删除分区",
            "确定删除「%s」吗？里面的 %d 个快捷方式会一起移除（不会删除软件本身）。"
            % (part.get("name", ""), len(part.get("apps", []))), danger=True)
        if not dlg.result:
            return
        self.close_panel(pid)
        panel = self.panels.pop(pid, None)
        if panel and panel.win is not None:
            panel.win.destroy()
        self.store.remove_partition(pid)
        self.dock.rebuild()

    def clear_partition(self, pid: str) -> None:
        part = self.store.get(pid)
        if not part or not part.get("apps"):
            return
        dlg = dialogs.MessageDialog(self, "清空分区",
                                    i18n.T("确定清空「%s」里的所有内容吗？") % part.get("name", ""),
                                    danger=True)
        if not dlg.result:
            return
        part["apps"] = []
        self.store.save()
        self.rebuild_panel(pid)
        self.dock.rebuild()

    # ------------------------------------------------------------ 软件动作
    @staticmethod
    def entry_name(path: str) -> str:
        """分区里显示的名字：程序去扩展名，文件（docx/pdf/图片…）保留扩展名。"""
        base = os.path.basename((path or "").rstrip("\\/"))
        low = base.lower()
        if os.path.isdir(path):
            return base
        if low.endswith((".exe", ".lnk", ".bat", ".cmd", ".com", ".msc")):
            return os.path.splitext(base)[0]
        return base

    def add_apps(self, pid: str) -> None:
        from tkinter import filedialog
        prog_pat = "*.exe *.lnk *.bat *.cmd"
        doc_pat = ("*.doc *.docx *.rtf *.txt *.md *.log *.csv *.pdf *.xls *.xlsx "
                   "*.ppt *.pptx *.jpg *.jpeg *.png *.gif *.bmp *.webp "
                   "*.zip *.rar *.7z")
        # 默认过滤器 = 全部支持的类型（程序 + 文档 + 图片 + 压缩包），
        # 否则文件对话框打开时只显示 exe/lnk，docx 看起来像"没找到"。
        files = filedialog.askopenfilenames(
            parent=self.root,
            title=i18n.T("选择要加入分区的程序或文件"),
            filetypes=[(i18n.T("全部支持的类型"), prog_pat + " " + doc_pat),
                       (i18n.T("程序与快捷方式"), prog_pat),
                       (i18n.T("文档 / 图片 / 压缩包"), doc_pat),
                       (i18n.T("所有文件"), "*.*")])
        if not files:
            return
        n = 0
        for f in files:
            name = self.entry_name(f)
            app = {"name": name, "path": f, "args": ""}
            if self.store.add_app(pid, app):
                n += 1
                self._prepare_icon(app)
        self.rebuild_panel(pid)
        self.dock.rebuild()
        if n:
            self.mark_tutorial("organize")

    def _prepare_icon(self, app: dict) -> None:
        """加软件时先把图标抽好，面板一画就有图。"""
        try:
            icons.ensure_icon(app.get("path", ""), self.theme.icon,
                              self.icon_dir, app.get("name", ""))
        except Exception:
            pass

    def mark_tutorial(self, key: str) -> None:
        """记一笔新手任务进度（整理桌面那几条走这里）。"""
        if self.sysdata is None:
            return
        try:
            if self.sysdata.mark_tutorial(key):
                self.toast("新手任务达成，去「新手」页领取")
        except Exception:
            pass

    def launch_app(self, pid: str, app: dict, close: bool = False,
                   admin: bool = False) -> None:
        path = app.get("path", "")
        if not path:
            return
        ok = winapi.run_as_admin(path) if admin else winapi.launch(path, app.get("args", ""))
        if not ok:
            dialogs.MessageDialog(self, "打不开", i18n.T("找不到这个文件或程序：\n%s") % path, ok_only=True)

    def reveal_app(self, app: dict) -> None:
        winapi.reveal(app.get("path", ""))

    def rename_app(self, pid: str, app: dict) -> None:
        dlg = dialogs.TextDialog(self, "重命名", app.get("name", ""))
        if not dlg.value:
            return
        app["name"] = dlg.value
        self.store.save()
        self.rebuild_panel(pid)

    def move_app(self, src_pid: str, dst_pid: str, app: dict) -> None:
        self.store.move_app(src_pid, dst_pid, app.get("path", ""))
        self.rebuild_panel(src_pid)
        self.rebuild_panel(dst_pid)
        self.dock.rebuild()
        self.mark_tutorial("organize")

    def remove_app(self, pid: str, app: dict) -> None:
        self.store.remove_app(pid, app.get("path", ""))
        self.rebuild_panel(pid)
        self.dock.rebuild()
        self.mark_tutorial("organize")

    # ------------------------------------------------------------ 扫描
    def _first_run_setup(self) -> None:
        """第一次启动：只扫桌面上的软件。

        扫完**不再自动进整理模式** —— 一上来就把用户桌面清空，很容易被当成
        "桌面不见了"；改成给一句提示，让用户自己点小白开始整理。
        """
        self._scan_then_focus = True
        self.scan_apps(desktop_only=True, silent=True)

    def _welcome(self) -> None:
        # 兼容旧入口：现在第一次启动走 _first_run_setup（只扫桌面）
        self._first_run_setup()

    def scan_apps(self, desktop_only: bool = False, silent: bool = False) -> None:
        if self._scanning:
            return
        self._scanning = True
        dlg = None if silent else dialogs.ProgressDialog(
            self, i18n.T("扫描桌面"),
            i18n.T("正在读取桌面上的软件与文件…"))
        q: queue.Queue = queue.Queue()
        icon_size = self.theme.icon
        icon_dir = self.icon_dir

        def work():
            try:
                items = scanner.collect(90, desktop_only=desktop_only)
                q.put(("total", len(items)))
                out = []
                for i, it in enumerate(items):
                    group = scanner.classify(it["name"], it["path"])
                    icons.ensure_icon(it["path"], icon_size, icon_dir, it["name"])
                    out.append({"name": it["name"], "path": it["path"], "group": group})
                    q.put(("progress", i + 1, len(items), it["name"]))
                q.put(("done", out))
            except Exception as exc:  # 扫描失败不能让主界面卡死
                q.put(("error", str(exc)))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(60, lambda: self._poll_scan(q, dlg, silent))

    def _poll_scan(self, q: queue.Queue, dlg, silent: bool = False) -> None:
        finished = False
        while True:
            try:
                msg = q.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            if kind == "total":
                if dlg is not None:
                    dlg.update(0, i18n.T("找到 %d 个项目，正在提取图标…") % msg[1])
            elif kind == "progress":
                if dlg is not None:
                    dlg.update(msg[1] / max(1, msg[2]), "正在处理：%s" % msg[3])
            elif kind == "done":
                if dlg is not None:
                    dlg.close()
                finished = True
                self._apply_scan(msg[1], silent=silent)
            elif kind == "error":
                if dlg is not None:
                    dlg.close()
                finished = True
                if not silent:
                    dialogs.MessageDialog(self, "扫描失败", msg[1], ok_only=True)
        if finished:
            self._scanning = False
        else:
            self.root.after(60, lambda: self._poll_scan(q, dlg, silent))

    def _app_exists(self, path: str) -> bool:
        low = (path or "").lower()
        for part in self.store.partitions:
            for app in part["apps"]:
                if (app.get("path") or "").lower() == low:
                    return True
        return False

    def _apply_scan(self, records: list, silent: bool = False) -> None:
        order = ["办公", "文档", "设计", "开发", "工具", "影音", "游戏", "学习"]
        by_name = {p.get("name"): p for p in self.store.partitions}
        fallback = by_name.get("工具") or by_name.get("其他")
        added = 0
        for group in order:
            recs = [r for r in records if r["group"] == group]
            if not recs:
                continue
            part = by_name.get(group)
            if part is None:
                part = self.store.add_partition(group, color=len(self.store.partitions))
                by_name[group] = part
            for rec in recs:
                if self._app_exists(rec["path"]):
                    continue
                if len(part["apps"]) >= 40:
                    break
                part["apps"].append({"name": rec["name"], "path": rec["path"], "args": ""})
                added += 1
        # 没归类的（比如学习类、绿色软件）统一丢进"工具"，不另开分区
        rest = [r for r in records if r["group"] not in order]
        if rest and fallback is not None:
            for rec in rest:
                if self._app_exists(rec["path"]):
                    continue
                if len(fallback["apps"]) >= 40:
                    break
                fallback["apps"].append({"name": rec["name"], "path": rec["path"],
                                         "args": ""})
                added += 1
        self.store.save()
        self.dock.rebuild()
        for panel in list(self.panels.values()):
            if self.store.get(panel.pid):
                panel.build()
        if self._scan_then_focus:
            # 第一次用：扫完只提示一下，**不自动清空桌面**
            self._scan_then_focus = False
            self.toast("桌面已归类，点一下小白开始整理")
        if silent:
            return
        if added:
            self.tip.show("已归入 %d 个项目" % added,
                          self.dock.win.winfo_x(), self.dock.win.winfo_y() + 40)
        else:
            dialogs.MessageDialog(self, "扫描完成", "没有发现新的软件或文件。", ok_only=True)

    # ------------------------------------------------------------ 开机自启
    def autostart_enabled(self) -> bool:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, AUTOSTART_NAME)
                return True
        except OSError:
            return False

    def set_autostart(self, on: bool) -> None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as key:
                if on:
                    script = os.path.join(self.base, "run.pyw")
                    python = sys.executable
                    pythonw = os.path.join(os.path.dirname(python), "pythonw.exe")
                    if os.path.exists(pythonw):
                        python = pythonw
                    winreg.SetValueEx(key, AUTOSTART_NAME, 0, winreg.REG_SZ,
                                      '"%s" "%s"' % (python, script))
                else:
                    try:
                        winreg.DeleteValue(key, AUTOSTART_NAME)
                    except OSError:
                        pass
        except Exception as exc:
            dialogs.MessageDialog(self, "设置失败", str(exc), ok_only=True)

    # ------------------------------------------------------------ AI 助手
    def ai_settings(self) -> dict:
        s = self.store.data.setdefault("settings", {})
        d = s.setdefault("ai", {})
        d.setdefault("enabled", False)
        d.setdefault("auto_start", False)
        d.setdefault("base_url", ai.DEFAULT_BASE)
        d.setdefault("model", ai.DEFAULT_MODEL)
        d.setdefault("api_key", "")
        return d

    def save_ai_settings(self, **kw) -> None:
        d = self.ai_settings()
        for k in ("enabled", "auto_start", "base_url", "model", "api_key"):
            if k in kw:
                d[k] = kw[k]
        self.store.save()

    def ai_ready(self) -> bool:
        d = self.ai_settings()
        return bool(d.get("enabled")
                    and str(d.get("api_key") or "").strip()
                    and str(d.get("base_url") or "").strip()
                    and str(d.get("model") or "").strip())

    def _ai_levels(self) -> list:
        """把档案里自设的难度等级整理给 AI（带奖励区间做参考）。"""
        out = []
        if self.sysdata is None:
            return out
        for lv in self.sysdata.auto_levels():
            hint = ""
            wallet = lv.get("wallet") or [0, 0]
            try:
                hint = "货币 %s~%s" % (wallet[0], wallet[1])
            except Exception:
                hint = ""
            tidbits = []
            for row in (lv.get("attrs") or [])[:3]:
                name = str(row.get("name") or "?")
                if name == "*":
                    name = "全部属性"
                tidbits.append("%s %s~%s" % (name, row.get("lo", 0), row.get("hi", 0)))
            if tidbits:
                hint += ("；" + "、".join(tidbits))
            out.append({"key": lv.get("key", ""), "name": lv.get("name", ""),
                        "hint": hint})
        return out

    def _ai_ctx(self) -> dict:
        sd = self.sysdata
        attrs = [a.get("name") for a in sd.attributes() if a.get("name")]
        return {"levels": self._ai_levels(), "attrs": attrs,
                "currency": sd.system.get("currency", "币"),
                "lang": i18n.language()}

    def _ai_run(self, kind: str, work, auto: bool = False) -> None:
        if self._ai_busy:
            self.toast("AI 助手正在思考，请稍候…")
            return
        self._ai_busy = True
        self._ai_kind = kind
        self._ai_auto = bool(auto)
        self.toast("AI 正在思考…")

        def runner():
            try:
                self._ai_queue.put(("done", kind, work()))
            except Exception as exc:
                self._ai_queue.put(("error", kind, str(exc)))

        threading.Thread(target=runner, daemon=True).start()
        self.root.after(150, self._ai_poll)

    def _ai_poll(self) -> None:
        while True:
            try:
                status, kind, payload = self._ai_queue.get_nowait()
            except queue.Empty:
                break
            self._ai_busy = False
            auto = self._ai_auto
            try:
                if status == "error":
                    self._ai_finish_error(kind, str(payload), auto)
                else:
                    self._ai_finish(kind, payload, auto)
            except Exception as exc:
                self.toast(i18n.T("AI 助手出错了：%s") % exc)
            finally:
                self._ai_auto = False
        if self._ai_busy:
            self.root.after(150, self._ai_poll)

    def _ai_finish_error(self, kind: str, msg: str, auto: bool) -> None:
        if auto or kind == "test":
            self.toast(i18n.T("AI 助手出错了：%s") % msg)
        else:
            dialogs.MessageDialog(self, i18n.T("AI 助手"),
                                  i18n.T("AI 助手出错了：%s") % msg, ok_only=True)

    def _ai_apply_summary(self, goal: dict, plan: dict) -> None:
        try:
            self.sysdata.update_goal(
                goal["id"], summary=str(plan.get("summary") or "")[:300],
                milestones=plan.get("milestones") or [])
        except Exception:
            pass

    def _ai_finish(self, kind: str, payload, auto: bool) -> None:
        sd = self.sysdata
        if kind == "test":
            self.toast(i18n.T("连接成功：%s") % str(payload or "")[:40])
            return
        if sd is None:
            return
        if kind == "goal":
            plan = payload.get("plan") or {}
            gid = payload.get("goal_id") or ""
            goal = sd.goal_by_id(gid)
            if goal is not None:
                self._ai_apply_summary(goal, plan)
            items = []
            for spec in plan.get("tasks") or []:
                items.append({"op": "add", "goal_id": gid, "task": spec,
                              "reason": str(plan.get("summary") or "")})
            if items:
                sd.pending_add(items)
            self.toast(i18n.T("AI 已生成 %d 条任务，请在「目标」里接受或拒绝")
                       % len(items))
            self._refresh_system("goals")
            return
        if kind == "adjust":
            plan = payload.get("plan") or {}
            goal_ids = payload.get("goal_ids") or []
            goals = [sd.goal_by_id(g) for g in goal_ids]
            by_title = {g.get("title", ""): g.get("id", "") for g in goals if g}
            first_gid = goal_ids[0] if goal_ids else ""
            items = []
            note = str(plan.get("note") or "")
            for spec in plan.get("add") or []:
                gid = by_title.get(str(spec.get("goal") or ""), first_gid)
                items.append({"op": "add", "goal_id": gid, "task": spec,
                              "reason": note})
            for rem in plan.get("remove") or []:
                task = sd.task_by_id(str(rem.get("task_id") or ""))
                gid = (task or {}).get("goal_id") or first_gid
                items.append({"op": "remove", "goal_id": gid,
                              "task_id": rem.get("task_id") or "",
                              "name": rem.get("name") or "",
                              "reason": rem.get("reason") or ""})
            if items:
                sd.pending_add(items)
            sd.mark_ai_adjust(payload.get("today") or "", goal_ids)
            if items:
                self.toast(i18n.T("AI 生成了 %d 条任务调整，请在「目标」里接受或拒绝")
                           % len(items))
                if auto:
                    try:
                        self.open_system()
                        if self.system_page is not None:
                            self.system_page.show("goals")
                    except Exception:
                        pass
            else:
                tail = ("：" + note) if note else ""
                self.toast(i18n.T("AI 今日没有需要调整的任务") + tail)
            self._refresh_system("goals")
            return

    def _refresh_system(self, tab: str | None = None) -> None:
        page = self.system_page
        if page is None:
            return
        try:
            page.data = self.sysdata
            page.show(tab or page.tab)
        except Exception:
            pass

    def ai_startup_check(self) -> None:
        """开机自启动 + 自启动 AI 助手：读大目标，给今天还没调整过的大目标生成调整。"""
        try:
            cfg = self.ai_settings()
            if not (cfg.get("enabled") and cfg.get("auto_start")):
                return
            if not self.autostart_enabled():
                return
            if not self.ai_ready() or self.sysdata is None:
                return
            sd = self.sysdata
            today = dt.date.today().isoformat()
            goals = [g for g in sd.goals()
                     if g.get("status", "active") == "active"
                     and g.get("last_adjust") != today]
            if not goals:
                return
            if sd.pending():
                self.toast(i18n.T("有 %d 条待确认的 AI 任务调整，打开「目标」查看")
                           % len(sd.pending()))
            self.ai_adjust_now(auto=True)
        except Exception:
            pass

    def ai_adjust_now(self, goal_id: str = "", auto: bool = False) -> None:
        if self.sysdata is None:
            self.reload_user()
        sd = self.sysdata
        if sd is None:
            return
        if not self.ai_ready():
            if not auto:
                self.toast("请先在 设置 → AI 助手 里填好 API Key 和模型")
            return
        today = dt.date.today()
        today_s = today.isoformat()
        if goal_id:
            g = sd.goal_by_id(goal_id)
            if g is None or g.get("status", "active") != "active":
                if not auto:
                    self.toast("这个目标不存在或已完成")
                return
            if g.get("last_adjust") == today_s:
                if not auto:
                    self.toast(i18n.T("「%s」今天已经调整过了，明天再来")
                               % g.get("title", ""))
                return
            goals = [g]
        else:
            # 大按钮：把今天还没调整过的大目标一起交给 AI
            goals = [g for g in sd.goals()
                     if g.get("status", "active") == "active"
                     and g.get("last_adjust") != today_s]
            if not goals:
                if not auto:
                    self.toast("今天的调整机会都用完了，明天再来")
                return
        ctx = self._ai_ctx()
        gmap = {g["id"]: g for g in goals}
        ids = set(gmap)
        tasks = []
        for t in sd.tasks():
            gid = t.get("goal_id") or ""
            if gid not in ids:
                continue
            tasks.append({
                "id": t.get("id", ""), "name": t.get("name", ""),
                "kind": t.get("kind", ""),
                "level": sd.auto_level_name(t.get("auto_level") or ""),
                "done": bool(t.get("done")), "progress": t.get("progress", 0),
                "target": t.get("target", 1), "due": t.get("due", ""),
                "goal": (gmap.get(gid) or {}).get("title", "")})
        goal_rows = [{"title": g.get("title", ""), "deadline": g.get("deadline", ""),
                      "summary": g.get("summary", ""),
                      "profile": str(g.get("profile", ""))[:300]} for g in goals]
        cfg = dict(self.ai_settings())

        def work():
            plan = ai.plan_adjust(cfg, goals=goal_rows, tasks=tasks,
                                  levels=ctx["levels"], attrs=ctx["attrs"],
                                  currency=ctx["currency"], lang=ctx["lang"],
                                  today=today)
            return {"plan": plan, "goal_ids": [g["id"] for g in goals],
                    "today": today_s}

        self._ai_run("adjust", work, auto=auto)

    def ai_plan_goal(self, title: str, profile: str = "", deadline: str = "",
                     goal_id: str = "") -> None:
        if self.sysdata is None:
            self.reload_user()
        sd = self.sysdata
        if sd is None:
            return
        if not self.ai_ready():
            self.toast("请先在 设置 → AI 助手 里填好 API Key 和模型")
            return
        title = (title or "").strip()
        if not title:
            self.toast("先写下你的大目标")
            return
        goal = sd.goal_by_id(goal_id) if goal_id else None
        if goal is None:
            goal = sd.add_goal(title, profile, deadline)
        else:
            sd.update_goal(goal["id"], title=title, profile=profile,
                           deadline=deadline)
        ctx = self._ai_ctx()
        existing = [str(t.get("name") or "") for t in sd.tasks()
                    if not t.get("done")]
        today = dt.date.today()
        gid = goal["id"]
        gtitle = goal["title"]
        gprofile = goal.get("profile", "")
        gdeadline = goal.get("deadline", "")
        cfg = dict(self.ai_settings())

        def work():
            plan = ai.plan_goal(cfg, goal=gtitle, profile=gprofile,
                                deadline=gdeadline, levels=ctx["levels"],
                                attrs=ctx["attrs"], currency=ctx["currency"],
                                lang=ctx["lang"], today=today,
                                existing_names=existing)
            return {"plan": plan, "goal_id": gid, "today": today.isoformat()}

        self._ai_run("goal", work)
        self._refresh_system("goals")

    def ai_test(self) -> None:
        if not self.ai_ready():
            self.toast("请先在 设置 → AI 助手 里填好 API Key 和模型")
            return
        cfg = dict(self.ai_settings())
        self._ai_run("test", lambda: ai.test_connection(cfg))

    def accept_ai(self, pid: str) -> None:
        if self.sysdata is None:
            return
        _ok, msg = self.sysdata.accept_pending(pid)
        self.toast(msg)
        self._refresh_system("goals")

    def reject_ai(self, pid: str) -> None:
        if self.sysdata is None:
            return
        self.sysdata.reject_pending(pid)
        self.toast("已拒绝")
        self._refresh_system("goals")

    def accept_all_ai(self) -> None:
        if self.sysdata is None:
            return
        n = 0
        for p in list(self.sysdata.pending()):
            ok, _msg = self.sysdata.accept_pending(p.get("id", ""))
            if ok:
                n += 1
        self.toast(i18n.T("已接受 %d 条调整") % n)
        self._refresh_system("goals")

    def reject_all_ai(self) -> None:
        if self.sysdata is None:
            return
        self.sysdata.pending_clear()
        self.toast("已全部拒绝")
        self._refresh_system("goals")

    # ------------------------------------------------------------ 退出
    def quit(self) -> None:
        self._alive = False
        self.close_timers()
        # 整理模式下退出：先把桌面还原（图标 / 任务栏 / 悬浮球），
        # 顺手把 focus.on 置 False —— 否则下次启动又会自动清空桌面，
        # 看起来就像"关了小白桌面没还原"。
        try:
            if self.focus:
                self.exit_focus()
        except Exception:
            pass
        try:
            # 退出时一律还桌面：不管自己记没记住，用户在整理模式下关程序
            # 期望看到的就是正常桌面（以前只看 _icons_hidden，状态一乱就不还原）
            winapi.set_desktop_icons(True)
            self.store.data["icons_hidden"] = False
            self._icons_hidden = False
            if self.store.data.get("taskbar_changed"):
                winapi.set_taskbar_autohide(False)
                self.store.data["taskbar_changed"] = False
            self.store.data.setdefault("focus", {})["on"] = False
        except Exception:
            pass
        # 收掉还挂着的 after 任务（悬停/滑动/待机动画），退出时别再往
        # 已经销毁的窗口上发事件（控制台会刷 invalid command name）
        for obj in (getattr(self, "dock", None), getattr(self, "button", None)):
            shutdown = getattr(obj, "shutdown", None)
            if callable(shutdown):
                try:
                    shutdown()
                except Exception:
                    pass
        try:
            self.store.save()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self.root.mainloop()
