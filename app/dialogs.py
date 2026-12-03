# -*- coding: utf-8 -*-
"""自绘小对话框：文字输入、颜色选择、进度、确认。

统一用"抠图底色 + 圆角底图"的风格，跟主面板一致。
"""
from __future__ import annotations

import tkinter as tk

from .winapi import work_area


class _Dialog:
    def __init__(self, app, w: int, h: int, title: str,
                 style: str = "panel", white: bool = False):
        self.app = app
        self.t = app.theme
        t = self.t
        self.w, self.h = w, h
        self.style = "white" if white else (style or "panel")
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self.win.attributes("-alpha", 0.97)
        self.cv = tk.Canvas(self.win, bg=t.key, highlightthickness=0, bd=0,
                            width=w, height=h)
        self.cv.pack()
        if self.style == "scifi":
            # 科幻：深色霓虹玻璃底板 + 浅色字
            try:
                bg = app.skin.scifi_bg(w, h)
            except Exception:
                bg = app.skin.flat_panel(w, h, "#0a1626",
                                         border="#1d4a6e")
            self.title_fill = "#dff4ff"
            self.hint_fill = "#7fa6c8"
            self.entry_bg = "#0b1a2b"
            self.entry_fg = "#dff4ff"
            self.entry_border = "#1d4a6e"
            self.accent = "#35d0ff"
        elif self.style == "white":
            # 纯白底板（跟"浅色"页面统一）
            bg = app.skin.flat_panel(w, h, "#ffffff", border="#e3e5ea")
            self.title_fill = "#24242c"
            self.hint_fill = "#6f7079"
            self.entry_bg = "#ffffff"
            self.entry_fg = "#24242c"
            self.entry_border = "#e1e3e8"
            self.accent = "#6c5ce7"
        else:
            bg = app.skin.panel_bg(w, h)
            self.title_fill = t.text
            self.hint_fill = t.text_dim
            self.entry_bg = "#ffffff"
            self.entry_fg = t.text
            self.entry_border = "#d9d0ec"
            self.accent = "#6c5ce7"
        self._bg = bg
        self.cv.create_image(0, 0, image=bg, anchor="nw")
        self.cv.create_text(t.S(22), t.S(28), text=title, anchor="w",
                            font=t.f_title, fill=self.title_fill)
        left, top, right, bottom = work_area()
        x = left + (right - left - w) // 2
        y = top + (bottom - top - h) // 2
        self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.cv.bind("<Button-1>", self._on_press)
        self.cv.bind("<B1-Motion>", self._on_drag)
        self._press = None

    # 允许拖动对话框
    def _on_press(self, event):
        self._press = (event.x_root - self.win.winfo_x(),
                       event.y_root - self.win.winfo_y())

    def _on_drag(self, event):
        if self._press:
            self.win.geometry("+%d+%d" % (event.x_root - self._press[0],
                                          event.y_root - self._press[1]))

    def _button(self, x, y, text, command, primary=True):
        t = self.t
        accent = getattr(self, "accent", "#6c5ce7")
        # 科幻风格下主按钮是青色，次要按钮用浅蓝灰
        if getattr(self, "style", "panel") == "scifi":
            color = accent if primary else "#a7cbe8"
            hover = "#9fe8ff" if primary else "#dff4ff"
        else:
            color = accent if primary else t.text_dim
            hover = "#8f7dff" if primary else t.text
        item = self.cv.create_text(x, y, text=text, fill=color,
                                   font=(t.font_family, -t.S(13), "bold"),
                                   tags=("btn",))
        self.cv.tag_bind(item, "<Button-1>", lambda e: command())
        self.cv.tag_bind(item, "<Enter>", lambda e: self.cv.itemconfigure(
            item, fill=hover))
        self.cv.tag_bind(item, "<Leave>", lambda e: self.cv.itemconfigure(
            item, fill=color))
        return item

    def _finish(self):
        try:
            self.win.grab_release()
        except Exception:
            pass
        self.win.destroy()


class TextDialog(_Dialog):
    def __init__(self, app, title: str, initial: str = "", hint: str = "",
                 style: str = "panel", white: bool = False):
        t = app.theme
        super().__init__(app, t.S(380), t.S(180), title, style=style,
                         white=white)
        self.value = None
        self.var = tk.StringVar(value=initial)
        if hint:
            self.cv.create_text(t.S(22), t.S(52), text=hint, anchor="w",
                                font=t.f_small, fill=self.hint_fill)
        self.entry = tk.Entry(self.win, textvariable=self.var, bd=0,
                              relief="flat", bg=self.entry_bg,
                              fg=self.entry_fg,
                              font=(t.font_family, -t.S(13)),
                              insertbackground=self.entry_fg,
                              highlightthickness=1,
                              highlightbackground=self.entry_border,
                              highlightcolor=self.accent)
        self.cv.create_window(t.S(22), t.S(74), window=self.entry,
                              width=self.w - t.S(44), height=t.S(34), anchor="nw")
        self._button(self.w - t.S(26), self.h - t.S(30), "确定", self.ok)
        self._button(self.w - t.S(92), self.h - t.S(30), "取消", self.cancel, False)
        self.win.bind("<Return>", lambda e: self.ok())
        self.win.bind("<Escape>", lambda e: self.cancel())
        self.win.deiconify()
        self.win.lift()
        self.entry.focus_force()
        try:
            self.win.grab_set()
        except Exception:
            pass
        app.root.wait_window(self.win)
        self.win = None

    def ok(self):
        self.value = self.var.get().strip()
        self._finish()

    def cancel(self):
        self.value = None
        self._finish()


class ColorDialog(_Dialog):
    def __init__(self, app, title: str = "选择颜色", current: int = 0):
        t = app.theme
        super().__init__(app, t.S(320), t.S(238), title)
        self.value = None
        self._imgs = []
        for i in range(8):
            col, row = i % 4, i // 4
            x = t.S(46) + col * t.S(70)
            y = t.S(80) + row * t.S(66)
            img = app.skin.swatch(i, y, self.h, selected=(i == current))
            self._imgs.append(img)
            item = self.cv.create_image(x, y, image=img)
            self.cv.tag_bind(item, "<Button-1>", lambda e, k=i: self.pick(k))
        self._button(self.w - t.S(26), self.h - t.S(24), "取消", self._finish, False)
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.grab_set()
        except Exception:
            pass
        app.root.wait_window(self.win)
        self.win = None

    def pick(self, index: int):
        self.value = index
        self._finish()


class ProgressDialog(_Dialog):
    def __init__(self, app, title: str, message: str = ""):
        t = app.theme
        super().__init__(app, t.S(400), t.S(150), title)
        self.message = self.cv.create_text(t.S(22), t.S(62), text=message, anchor="w",
                                           font=t.f_name, fill=t.text_dim)
        self.track = self.cv.create_rectangle(t.S(22), t.S(98), self.w - t.S(22),
                                              t.S(108), fill="#e6ddf3", width=0)
        self.bar = self.cv.create_rectangle(t.S(22), t.S(98), t.S(22), t.S(108),
                                            fill="#7c6cf0", width=0)
        self.win.deiconify()
        self.win.lift()
        self.win.update_idletasks()

    def update(self, frac: float, message: str | None = None):
        try:
            x0 = self.t.S(22)
            x1 = x0 + (self.w - self.t.S(44)) * max(0.0, min(1.0, frac))
            self.cv.coords(self.bar, x0, self.t.S(98), x1, self.t.S(108))
            if message is not None:
                self.cv.itemconfigure(self.message, text=message)
            self.win.update_idletasks()
        except Exception:
            pass

    def close(self):
        self._finish()


class MessageDialog(_Dialog):
    def __init__(self, app, title: str, message: str, ok_only: bool = False,
                 danger: bool = False):
        t = app.theme
        super().__init__(app, t.S(400), t.S(180), title)
        self.result = False
        self.cv.create_text(t.S(22), t.S(62), text=message, anchor="w",
                            font=t.f_name, fill=t.text, width=self.w - t.S(44))
        if ok_only:
            self._button(self.w - t.S(26), self.h - t.S(30), "知道了", self._ok)
        else:
            self._button(self.w - t.S(26), self.h - t.S(30), "确定", self._ok,
                         primary=not danger)
            self._button(self.w - t.S(92), self.h - t.S(30), "取消", self._cancel, False)
        self.win.bind("<Return>", lambda e: self._ok())
        self.win.bind("<Escape>", lambda e: self._cancel())
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.grab_set()
        except Exception:
            pass
        app.root.wait_window(self.win)
        self.win = None

    def _ok(self):
        self.result = True
        self._finish()

    def _cancel(self):
        self.result = False
        self._finish()
