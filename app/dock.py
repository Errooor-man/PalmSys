# -*- coding: utf-8 -*-
"""悬浮球列（码头）：每个小球 = 一个软件分区，点一下开/关对应面板。

· 拖到屏幕边缘 -> 吸附、缩小成一排小珠，再整个滑出屏幕外，只在边上留一条"露头"；
· 鼠标碰到那条露头 -> 滑回来并展开成正常大小；
· 鼠标离开（且没有面板开着）-> 过一会儿再滑出去。

自由摆放状态下不会滑走，还是老样子。
"""
from __future__ import annotations

import tkinter as tk

from . import i18n
from .winapi import DropCatcher, work_area

COMPACT = 0.58   # 吸附后缩到多少
PEEK = 10        # 滑出去以后还露在屏幕内的宽度（逻辑像素）
SLIDE_MS = 14    # 滑行动画的帧间隔


class Dock:
    SNAP = 26  # 距离边缘多少像素内算"要吸附"（逻辑像素）

    def __init__(self, app):
        self.app = app
        self.t = app.theme
        self.store = app.store
        self.visible = True
        cfg = self.store.dock
        self.edge = cfg.get("edge") if cfg.get("edge") in ("left", "right", "top", "bottom") else None
        self._peek = False          # 悬停时的展开
        self._out = bool(self.edge)  # 上次就是贴边的，启动时直接处于"滑出去"状态
        self._anim = 0
        self._leave_job = None
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.t.key)
        self.win.attributes("-transparentcolor", self.t.key)
        self.cv = tk.Canvas(self.win, bg=self.t.key, highlightthickness=0, bd=0,
                            cursor="hand2")
        self.cv.pack(fill="both", expand=True)
        # 从资源管理器把文件 / 快捷方式拖到某个小球上即可加进该分区。
        # 顶层窗口和 canvas 子窗口都挂：Windows 的 WM_DROPFILES 有时会发给子窗口。
        self.drop = DropCatcher(self.win, self._on_drop)
        self.drop_cv = DropCatcher(self.cv, self._on_drop)

        self.hits: list[dict] = []      # [{pid, cx, cy, name, count}]
        self.ball_px = self.t.ball
        self.hover_pid = None
        self._press = None
        self._dragging = False
        self._win_pos = (0, 0)

        self.cv.bind("<Button-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_motion)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Button-3>", self.on_menu)
        self.cv.bind("<Motion>", self.on_move)
        self.cv.bind("<Leave>", self.on_leave)
        self.rebuild()
        self.win.after(200, self._tick_hover)

    def _on_drop(self, paths, point) -> None:
        self.app.queue_drop(paths, point, None)

    def set_visible(self, visible: bool) -> None:
        self.visible = bool(visible)
        if self.visible:
            self.win.deiconify()
            self.win.lift()
        else:
            self.app.tip.hide()
            self.win.withdraw()

    # ------------------------------------------------------------ 尺寸
    @property
    def horizontal(self) -> bool:
        return self.edge in ("top", "bottom")

    def _metrics(self):
        t = self.t
        compact = bool(self.edge) and not self._peek
        f = COMPACT if compact else 1.0
        ball = max(t.S(14), int(round(t.ball * f)))
        gap = max(t.S(3), int(round(t.ball_gap * f)))
        pad = max(t.S(3), int(round(t.dock_pad * f)))
        return ball, gap, pad

    # ------------------------------------------------------------ 布局
    def _target_geometry(self):
        t = self.t
        ball, gap, pad = self._metrics()
        parts = self.store.partitions
        n = 1 + len(parts) + (0 if parts else 1)   # 系统球 + 分区球（可能还有加号）
        if self.horizontal:
            w = 2 * pad + n * ball + (n - 1) * gap
            h = 2 * pad + ball
        else:
            w = 2 * pad + ball
            h = 2 * pad + n * ball + (n - 1) * gap

        left, top, right, bottom = work_area()
        x, y = self.store.dock.get("x", 40), self.store.dock.get("y", 120)
        peek = t.S(PEEK)
        if self.edge == "left":
            x = left - (w - peek) if self._out else left
            y = min(max(y, top), max(top, bottom - h))
        elif self.edge == "right":
            x = right - peek if self._out else right - w
            y = min(max(y, top), max(top, bottom - h))
        elif self.edge == "top":
            y = top - (h - peek) if self._out else top
            x = min(max(x, left), max(left, right - w))
        elif self.edge == "bottom":
            y = bottom - peek if self._out else bottom - h
            x = min(max(x, left), max(left, right - w))
        else:
            x = min(max(x, left), max(left, right - w))
            y = min(max(y, top), max(top, bottom - h))
        return ball, gap, pad, w, h, int(x), int(y)

    def rebuild(self, animate: bool = False) -> None:
        t = self.t
        ball, gap, pad, w, h, x, y = self._target_geometry()
        self.ball_px = ball
        if animate:
            self._slide_to(w, h, x, y)
        else:
            self._anim += 1  # 取消正在跑的动画
            self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self._win_pos = (x, y)

        self.cv.delete("all")
        self.cv.configure(width=w, height=h)
        self.hits = []
        fs = max(8, int(round(ball * 0.46)))
        glyph_font = (t.font_family, -fs, "bold")
        parts = self.store.partitions

        entries = [("system", None)] + [("part", p) for p in parts]
        if not parts:
            entries.append(("plus", None))

        for i, (kind, p) in enumerate(entries):
            if self.horizontal:
                cx = pad + i * (ball + gap) + ball / 2
                cy = h / 2
            else:
                cx = w / 2
                cy = pad + i * (ball + gap) + ball / 2

            if kind == "plus":
                self.cv.create_text(cx, cy, text="＋", fill="#ffffff", font=glyph_font)
                self.hits.append({"pid": None, "cx": cx, "cy": cy,
                                  "name": "新建分区", "count": 0})
                continue

            if kind == "system":
                img = self.app.skin.system_ball(size=ball)
                self.cv.create_image(cx, cy, image=img, anchor="center",
                                     tags=("sysball",))
                off = 1 if ball > t.S(26) else 0
                if off:
                    self.cv.create_text(cx + 1, cy + 2, text="系", fill="#6b4b00",
                                        font=glyph_font, tags=("sysball",))
                self.cv.create_text(cx, cy + off, text="系", fill="#ffffff",
                                    font=glyph_font, tags=("sysball",))
                self.hits.append({"pid": "__system__", "cx": cx, "cy": cy,
                                  "name": "系统", "count": 0})
                continue

            img = self.app.skin.ball(p.get("color", 0), size=ball)
            tag = ("ball", "ball_%s" % p["id"])
            self.cv.create_image(cx, cy, image=img, anchor="center", tags=tag)
            glyph = (p.get("name") or "?")[0]
            off = 1 if ball > t.S(26) else 0
            if off:
                self.cv.create_text(cx + 1, cy + 2, text=glyph, fill="#2a2340",
                                    font=glyph_font, tags=tag)
            self.cv.create_text(cx, cy + off, text=glyph, fill="#ffffff",
                                font=glyph_font, tags=tag)
            self.hits.append({"pid": p["id"], "cx": cx, "cy": cy,
                              "name": p.get("name", ""), "count": len(p["apps"])})
        self.set_visible(self.visible)

    def refresh(self) -> None:
        self.rebuild()

    # ------------------------------------------------------------ 滑行动画
    def _slide_to(self, w: int, h: int, x: int, y: int) -> None:
        self._anim += 1
        token = self._anim
        try:
            sx, sy = self.win.winfo_x(), self.win.winfo_y()
            sw, sh = self.win.winfo_width(), self.win.winfo_height()
        except Exception:
            self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
            return
        frames = 7

        def step(i):
            if token != self._anim:
                return
            k = i / frames
            cw = int(sw + (w - sw) * k)
            ch = int(sh + (h - sh) * k)
            cx = int(sx + (x - sx) * k)
            cy = int(sy + (y - sy) * k)
            self.win.geometry("%dx%d+%d+%d" % (cw, ch, cx, cy))
            if i < frames:
                self.win.after(SLIDE_MS, lambda: step(i + 1))

        step(1)

    # ------------------------------------------------------------ 吸 / 滑
    def _snap_to_edge(self) -> None:
        """松手时看离哪条边最近，够近就吸附上去。"""
        t = self.t
        w, h = self.win.winfo_width(), self.win.winfo_height()
        x, y = self.win.winfo_x(), self.win.winfo_y()
        left, top, right, bottom = work_area()
        dist = {"left": x - left, "right": right - (x + w),
                "top": y - top, "bottom": bottom - (y + h)}
        best = min(dist, key=lambda k: dist[k])
        self.edge = best if dist[best] <= t.S(self.SNAP) else None
        self._out = False
        self._peek = bool(self.edge)
        self.store.dock["edge"] = self.edge
        self.store.dock["x"] = x
        self.store.dock["y"] = y
        self.store.save()
        self.rebuild()

    def shutdown(self) -> None:
        """退出前把挂着的 after 任务都取消（窗口马上要销毁了）。"""
        for attr in ("_leave_job",):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)

    def detach(self) -> None:
        self.edge = None
        self._peek = False
        self._out = False
        self.store.dock["edge"] = None
        self.store.save()
        self.rebuild()

    def attach_nearest(self) -> None:
        self._snap_to_edge()

    def wake(self) -> None:
        """贴边状态下主动露个脸（刚进整理模式、刚吸附时用）。"""
        if self.edge:
            self._out = False
            self._peek = True
            self.rebuild(animate=True)

    # ------------------------------------------------------------ 悬停状态
    def _contains(self, x: float, y: float) -> bool:
        m = self.t.S(6)
        return (self.win.winfo_x() - m <= x <= self.win.winfo_x() + self.win.winfo_width() + m
                and self.win.winfo_y() - m <= y <= self.win.winfo_y() + self.win.winfo_height() + m)

    def _tick_hover(self) -> None:
        try:
            if self.visible and self.edge and not self._press:
                x, y = self.app.root.winfo_pointerxy()
                inside = self._contains(x, y)
                if inside:
                    self._cancel_leave()
                    if self._out or not self._peek:
                        self._out = False
                        self._peek = True
                        self.rebuild(animate=True)
                elif (self._peek or not self._out) and not self.app.any_panel_visible():
                    self._schedule_leave()
            self.win.after(120, self._tick_hover)
        except Exception:
            pass

    def _schedule_leave(self) -> None:
        if self._leave_job is not None:
            return
        self._leave_job = self.win.after(500, self._do_leave)

    def _cancel_leave(self) -> None:
        if self._leave_job is not None:
            try:
                self.win.after_cancel(self._leave_job)
            except Exception:
                pass
            self._leave_job = None

    def _do_leave(self) -> None:
        self._leave_job = None
        if not self.edge or self._press or self.app.any_panel_visible():
            return
        x, y = self.app.root.winfo_pointerxy()
        if self._contains(x, y):
            return
        self._peek = False
        self._out = True
        self.rebuild(animate=True)

    # ------------------------------------------------------------ 命中测试
    def hit(self, x: float, y: float):
        r = self.ball_px / 2 + max(4, self.ball_px * 0.18)
        for h in self.hits:
            if (x - h["cx"]) ** 2 + (y - h["cy"]) ** 2 <= r * r:
                return h
        return None

    # ------------------------------------------------------------ 交互
    def on_press(self, event) -> None:
        self._press = (event.x_root, event.y_root)
        self._dragging = False
        self._win_pos = (self.win.winfo_x(), self.win.winfo_y())
        self.app.guard_click()

    def on_motion(self, event) -> None:
        if not self._press:
            return
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        if not self._dragging and abs(dx) + abs(dy) > self.t.S(5):
            self._dragging = True
            self.app.tip.hide()
        if self._dragging:
            self.win.geometry("+%d+%d" % (self._win_pos[0] + dx, self._win_pos[1] + dy))
            self.app.follow_dock(x=self._win_pos[0] + dx, y=self._win_pos[1] + dy)

    def on_release(self, event) -> None:
        press, self._press = self._press, None
        if self._dragging:
            self._dragging = False
            self._snap_to_edge()
            return
        h = self.hit(event.x, event.y)
        if not h:
            return
        if h["pid"] == "__system__":
            self.app.open_system()
            return
        if h["pid"] is None:
            self.app.new_partition()
            return
        self.app.toggle_panel(h["pid"], h["cx"], h["cy"])

    def on_move(self, event) -> None:
        if self._press:
            return
        h = self.hit(event.x, event.y)
        self.set_hover(h["pid"] if h else None)
        if h:
            sx, sy = self.win.winfo_x(), self.win.winfo_y()
            if h["pid"] == "__system__":
                text = "系统 · 点开"
                if self.app.sysdata is not None:
                    s = self.app.sysdata.system
                    text = "%s · %d %s" % (s.get("name", "系统"),
                                           self.app.sysdata.wallet,
                                           s.get("currency", ""))
            elif h["count"]:
                text = "%s · %d 个项目" % (h["name"], h["count"])
            else:
                text = "%s · 空分区" % h["name"]
            self.app.tip.show_later(text, sx, sy + int(h["cy"]))
        else:
            self.app.tip.hide()

    def on_leave(self, event) -> None:
        self.set_hover(None)
        self.app.tip.hide()

    def set_hover(self, pid) -> None:
        if pid == self.hover_pid:
            return
        self.hover_pid = pid
        # 系统球单独换图
        for item in self.cv.find_withtag("sysball"):
            if self.cv.type(item) == "image":
                self.cv.itemconfigure(
                    item, image=self.app.skin.system_ball(size=self.ball_px,
                                                          hover=(pid == "__system__")))
        if pid == "__system__":
            return
        for p in self.store.partitions:
            tag = "ball_%s" % p["id"]
            try:
                items = self.cv.find_withtag(tag)
            except Exception:
                continue
            img = self.app.skin.ball(p.get("color", 0), hover=(p["id"] == pid),
                                     size=self.ball_px)
            for it in items:
                if self.cv.type(it) == "image":
                    self.cv.itemconfigure(it, image=img)

    # ------------------------------------------------------------ 右键菜单
    def on_menu(self, event) -> None:
        self.app.guard_click()
        h = self.hit(event.x, event.y)
        menu = tk.Menu(self.app.root, tearoff=0)
        if h and h["pid"] == "__system__":
            menu.add_command(label="打开系统", command=self.app.open_system)
            menu.add_separator()
        elif h and h["pid"]:
            p = h["pid"]
            open_label = ("Open «%s»" % h["name"]) if i18n.is_english() \
                else ("打开「%s」" % h["name"])
            menu.add_command(label=open_label,
                             command=lambda: self.app.open_panel(p, h["cx"], h["cy"]))
            menu.add_separator()
            menu.add_command(label="添加软件或文件…", command=lambda: self.app.add_apps(p))
            menu.add_command(label="重命名…", command=lambda: self.app.rename_partition(p))
            menu.add_command(label="更换颜色…", command=lambda: self.app.pick_color(p))
            menu.add_command(label="清空此分区", command=lambda: self.app.clear_partition(p))
            menu.add_separator()
            menu.add_command(label="删除此分区…", command=lambda: self.app.delete_partition(p))
            menu.add_separator()
        if self.edge:
            menu.add_command(label="从边缘取回", command=self.detach)
        else:
            menu.add_command(label="贴到最近的屏幕边缘", command=self.attach_nearest)
        menu.add_command(label="新建分区…", command=self.app.new_partition)
        menu.add_command(label="扫描桌面…", command=self.app.scan_apps)
        menu.add_separator()
        autostart = tk.BooleanVar(value=self.app.autostart_enabled())
        menu.add_checkbutton(label="开机自动启动", variable=autostart,
                             command=lambda: self.app.set_autostart(autostart.get()))
        menu.add_command(label="退出", command=self.app.quit)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
