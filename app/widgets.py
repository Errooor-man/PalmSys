# -*- coding: utf-8 -*-
"""通用小部件：悬停提示、文字换行、轻提示。"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

from . import i18n
from . import png, raster


def font_of(spec) -> tkfont.Font:
    return tkfont.Font(font=spec)


def wrap(font: tkfont.Font, text: str, max_px: int, max_lines: int = 2) -> str:
    """按像素宽度折行，超出部分用省略号收尾（中文按字断行即可）。"""
    if not text:
        return ""
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if font.measure(cur + ch) <= max_px:
            cur += ch
        else:
            if cur:
                lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)

    used = "".join(lines)
    if len(used) < len(text.replace("\n", "")):
        last = lines[-1] if lines else ""
        while last and font.measure(last + "…") > max_px:
            last = last[:-1]
        lines = lines[:-1] + [last + "…"] if lines else [last]
    return "\n".join(lines[:max_lines])


class Tip:
    """跟随鼠标的深色小气泡。"""

    def __init__(self, app):
        self.app = app
        self.t = app.theme
        self.win = None
        self.cv = None
        self._img = None
        self._label = None
        self._pending = None

    def _ensure(self):
        if self.win is not None:
            return
        t = self.t
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self.cv = tk.Canvas(self.win, bg=t.key, highlightthickness=0, bd=0)
        self.cv.pack()

    def show_later(self, text: str, x: int, y: int, delay: int = 380,
                   sub: str = ""):
        self.hide()
        self._pending = self.app.root.after(
            delay, lambda: self.show(text, x, y, sub))

    def show(self, text: str, x: int, y: int, sub: str = ""):
        self._pending = None
        text = i18n.T(text)
        sub = i18n.T(sub) if sub else sub
        if not text:
            return
        self._ensure()
        t = self.t
        main_font = t.f_small
        sub_font = (t.font_family, -t.S(9))
        f = tkfont.Font(font=main_font)
        fs = tkfont.Font(font=sub_font)
        lh = f.metrics("linespace")
        lh2 = fs.metrics("linespace") if sub else 0
        width = max(f.measure(text), fs.measure(sub) if sub else 0) + t.S(20)
        height = lh + (lh2 + t.S(5) if sub else 0) + t.S(12)
        buf = raster.new_buf(width, height)
        raster.round_rect(buf, width, height, (0, 0, width, height),
                          height // 2, raster.rgb("#332c4d"), raster.rgb("#241f38"))
        key = "tip|%d|%d|%s|%s" % (width, height, text, sub)
        import hashlib
        path = self.app.skin_path("tip_" + hashlib.sha1(key.encode()).hexdigest()[:12])
        png.write(path, width, height, buf)
        self._img = tk.PhotoImage(master=self.win, file=path)
        self.cv.delete("all")
        self.cv.configure(width=width, height=height)
        self.cv.create_image(0, 0, image=self._img, anchor="nw")
        if sub:
            y1 = t.S(6) + lh // 2
            self.cv.create_text(width // 2, y1, text=text, fill="#ffffff",
                                font=main_font)
            self.cv.create_text(width // 2, y1 + lh // 2 + t.S(4) + lh2 // 2,
                                text=sub, fill="#c3bce0", font=sub_font)
        else:
            self.cv.create_text(width // 2, height // 2, text=text,
                                fill="#ffffff", font=main_font)
        left, top, right, bottom = self.app.work
        px = x - width
        if px < left + 4:
            px = x + t.S(28)
        py = min(max(y - height // 2, top + 4), bottom - height - 4)
        self.win.geometry("%dx%d+%d+%d" % (width, height, px, py))
        self.win.deiconify()
        self.win.lift()

    def hide(self):
        if self._pending:
            try:
                self.app.root.after_cancel(self._pending)
            except Exception:
                pass
            self._pending = None
        if self.win is not None:
            self.win.withdraw()
