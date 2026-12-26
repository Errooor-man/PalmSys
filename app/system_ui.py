# -*- coding: utf-8 -*-
""""系统"页面：概览 / 任务 / 属性 / 商店 / 设置。

页面用纯色圆角底板（不是半透明渐变），因为里面要放 Tk 控件，纯色才不会串色。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

from .winapi import work_area, DropCatcher
from . import dialogs
from . import i18n, noteimg
from . import system
from .manager import APP_VERSION

BG = '#f4eefb'
CARD = '#eceef2'
CARD_SOFT = '#f7f8fa'
ACCENT = '#6c5ce7'
ACCENT_SOFT = '#ebe5fd'
OKC = "#18a058"
BAD = "#d03050"
DIM = '#8a83a0'
LINEC = '#dfe2e8'
FG = '#2b2545'
NAV = '#dcdfe6'
#: 卡片/面板里的文字（黑模式下会被 apply_palette 换成浅色）
TEXT = '#2b2545'
TEXT_MID = '#4a4460'
TEXT_DIM = '#8a83a0'
TEXT_FAINT = '#b0a9c4'
SOFT = '#f8f9fb'
SOFT2 = '#f0ecfa'
PANEL = '#ffffff'

#: 页面背景配色（只有浅色 / 深色两种）
PALETTES = {
    "white": {"bg": "#f5f5f7", "fg": "#24242c", "fg_dim": "#8b8b96",
              "card": "#e9ebef", "card_soft": "#f7f8fa", "line": "#dcdfe5",
              "nav": "#d9dce2", "label": "浅色",
              "text": "#24242c", "text_mid": "#4a4a52", "text_dim": "#8b8b96",
              "text_faint": "#b2b2ba", "soft": "#f7f8fa", "soft2": "#eef0f3",
              "panel": "#ffffff", "accent": "#6c5ce7", "accent_soft": "#ebe5fd",
              "badge": "#3a3450", "track": "#3a3450", "track_edge": "#241f38"},
    "black": {"bg": "#151517", "fg": "#f2f3f5", "fg_dim": "#a0a1a3",
              "card": "#212123", "card_soft": "#2a2a2c", "line": "#343435",
              "nav": "#2c2c2e", "label": "深色",
              "text": "#f2f3f5", "text_mid": "#c9cad0", "text_dim": "#a0a1a3",
              "text_faint": "#7f8085", "soft": "#2a2a2c", "soft2": "#303033",
              "panel": "#1b1b1c", "accent": "#8ba7f9",
              "accent_soft": "#33406b", "badge": "#2a2a30",
              "track": "#2a2a30", "track_edge": "#101012"},
    # 科幻系统风：深蓝底 + 青色霓虹 + 玻璃面板（背景图由 app/scifi.py 画）
    "scifi": {"bg": "#0a1626", "fg": "#dff4ff", "fg_dim": "#7fa6c8",
              "card": "#0f2740", "card_soft": "#133250", "line": "#1d4a6e",
              "nav": "#0d2036", "label": "科幻",
              "text": "#dff4ff", "text_mid": "#a7cbe8", "text_dim": "#7fa6c8",
              "text_faint": "#5d84a6", "soft": "#0f2036", "soft2": "#16385a",
              "panel": "#0b1a2b", "accent": "#35d0ff",
              "accent_soft": "#0f3d57", "badge": "#0d2236",
              "track": "#0a1c2e", "track_edge": "#2a6b8f"},
}


def apply_palette(key: str) -> None:
    """切换页面配色（改的是模块级常量，之后新建的窗口都会用新颜色）。"""
    global BG, FG, DIM, CARD, CARD_SOFT, LINEC, NAV
    global TEXT, TEXT_MID, TEXT_DIM, TEXT_FAINT, SOFT, SOFT2, PANEL
    global ACCENT, ACCENT_SOFT, LEVEL_BADGE_BG, LEVEL_TRACK_BG, LEVEL_TRACK_EDGE
    p = PALETTES.get(key) or PALETTES["white"]
    BG = p["bg"]
    FG = p["fg"]
    DIM = p["fg_dim"]
    CARD = p["card"]
    CARD_SOFT = p["card_soft"]
    LINEC = p["line"]
    NAV = p.get("nav") or p["card_soft"]
    TEXT = p.get("text") or p["fg"]
    TEXT_MID = p.get("text_mid") or p["fg"]
    TEXT_DIM = p.get("text_dim") or p["fg_dim"]
    TEXT_FAINT = p.get("text_faint") or p["fg_dim"]
    SOFT = p.get("soft") or p["card_soft"]
    SOFT2 = p.get("soft2") or p["card_soft"]
    PANEL = p.get("panel") or "#ffffff"
    ACCENT = p.get("accent") or "#6c5ce7"
    ACCENT_SOFT = p.get("accent_soft") or "#ebe5fd"
    LEVEL_BADGE_BG = p.get("badge") or "#3a3450"
    LEVEL_TRACK_BG = p.get("track") or LEVEL_BADGE_BG
    LEVEL_TRACK_EDGE = p.get("track_edge") or "#241f38"


def contrast_on(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    # 这里必须用固定色，不能跟着配色变（是用来给任意底色挑对比色的）
    return "#2b2545" if (r * 0.299 + g * 0.587 + b * 0.114) > 150 else "#f2eefc"

KIND_LABEL = {"daily": "每日", "timed": "限时", "once": "特殊", "endless": "无尽"}
KIND_COLOR = {"daily": ACCENT, "timed": BAD, "once": OKC, "endless": "#8e5ce7"}

#: 当前打开了几个 FormDialog（嵌套时不把页面顶到上层表单前面）
_FORM_DEPTH = 0


def parse_attrs(text: str) -> dict:
    """"悟性+1, 体质-2" -> {"悟性": 1, "体质": -2}"""
    out = {}
    if not text:
        return out
    for part in re.split(r"[,，;；\s]+", text.strip()):
        m = re.match(r"^(.+?)([+-]\d+)$", part.strip())
        if m:
            out[m.group(1).strip()] = int(m.group(2))
    return out


def fmt_attrs(attrs: dict) -> str:
    return " ".join("%s%+d" % (k, v) for k, v in (attrs or {}).items())


def fmt_item_effects(item: dict, currency: str = "币") -> str:
    """物品效果：货币（固定/随机）+ 属性经验（固定/随机）。"""
    parts = []
    en = i18n.is_english()
    exp_w = "exp" if en else "经验"
    rnd_w = " (random)" if en else "（随机）"
    try:
        wallet = int(item.get("wallet", 0) or 0)
    except Exception:
        wallet = 0
    if wallet:
        parts.append("%+d %s" % (wallet, currency))
    rng = item.get("wallet_random") or []
    if len(rng) == 2:
        try:
            lo, hi = int(rng[0]), int(rng[1])
        except Exception:
            lo = hi = 0
        if hi or lo:
            parts.append("%s +%d~%d%s" % (currency, min(lo, hi),
                                          max(lo, hi), rnd_w))
    for k, v in (item.get("effects") or {}).items():
        try:
            parts.append("%s%+d %s" % (k, int(v), exp_w))
        except Exception:
            continue
    for k, pair in (item.get("random") or {}).items():
        try:
            parts.append("%s +%d~%d %s%s" % (k, int(pair[0]), int(pair[1]),
                                             exp_w, rnd_w))
        except Exception:
            continue
    drops = item.get("drops") or []
    if drops:
        bits = []
        for d in drops:
            bits.append("%s×%d %.1f%%" % (d.get("name", "?"),
                                          int(d.get("qty", 1) or 1),
                                          float(d.get("pct", 0) or 0)))
        parts.append(("Random drops: " if en else "随机获得：")
                     + (", " if en else "、").join(bits))
    if item.get("timer"):
        mins = int(item.get("timer_minutes", 25) or 25)
        parts.append(("Takes %d minutes to use" if en
                      else "使用需计时 %d 分钟") % mins)
    return (", " if en else "、").join(parts)


def fmt_reward(reward: dict, currency: str) -> str:
    bits = []
    en = i18n.is_english()
    exp_word = "exp" if en else "经验"
    rnd = " (random)" if en else "（随机）"
    none = "none" if en else "无"
    w = int((reward or {}).get("wallet", 0) or 0)
    if w:
        bits.append("%+d %s" % (w, currency))
    wr = (reward or {}).get("wallet_random") or []
    if len(wr) == 2:
        try:
            lo, hi = int(wr[0]), int(wr[1])
        except Exception:
            lo = hi = 0
        if hi or lo:
            bits.append("%s +%d~%d%s" % (currency, min(lo, hi), max(lo, hi), rnd))
    a = fmt_attrs((reward or {}).get("attrs") or {})
    if a:
        bits.append(a + " " + exp_word)
    for name, rng in ((reward or {}).get("attrs_random") or {}).items():
        try:
            lo, hi = int(rng[0]), int(rng[1])
        except Exception:
            continue
        bits.append("%s +%d~%d %s%s" % (name, min(lo, hi), max(lo, hi),
                                       exp_word, rnd))
    for it in (reward or {}).get("items") or []:
        if it.get("name"):
            bits.append("%s×%d" % (it["name"], int(it.get("qty", 1) or 1)))
    return " / ".join(bits) or none


_CN = "零一二三四五六七八九十"


#: 属性层数对应的文字颜色：一层白、二层绿、三层蓝、四层紫、五层金、六层红
LEVEL_COLORS = {1: "#ffffff", 2: "#3ddc84", 3: "#5aa9ff", 4: "#c084fc",
                5: "#f5c518", 6: "#ff6b6b"}
#: 属性名/层数的深色底板：一层是白字，没有深底会看不见（配色切换时会跟着换）
LEVEL_BADGE_BG = "#3a3450"
#: 进度条轨道的深色底 + 描边（同上，跟着配色走）
LEVEL_TRACK_BG = "#3a3450"
LEVEL_TRACK_EDGE = "#241f38"


def level_color(level) -> str:
    try:
        level = int(level)
    except (TypeError, ValueError):
        level = 1
    if level <= 1:
        return LEVEL_COLORS[1]
    return LEVEL_COLORS[6] if level >= 6 else LEVEL_COLORS[level]


def level_text(level: int) -> str:
    level = int(level)
    if 1 <= level <= 10:
        return _CN[level] + "层"
    return "%d 层" % level


def preset_level_text(data, level) -> str:
    """按当前系统设定给层数起名（修仙凡阶/魔法见习/成长普通…）。"""
    try:
        preset = data.system.get("type", "modern")
    except Exception:
        preset = "modern"
    return system.level_label(preset, level)


def parse_due(text: str):
    text = (text or "").strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%m-%d %H:%M"):
        try:
            d = dt.datetime.strptime(text, fmt)
            if fmt == "%m-%d %H:%M":
                d = d.replace(year=dt.date.today().year)
            return d.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            continue
    return ""


class DragSorter:
    """按住卡片左边的手把上下拖，松手就改数据顺序，然后整页重画。"""

    def __init__(self, page, collection, cards, ids, on_done):
        self.page = page
        self.collection = collection
        self.cards = cards
        self.ids = ids
        self.on_done = on_done
        self.index = None
        self.target = None

    def attach(self, handle, index):
        handle.bind("<Button-1>", lambda e, i=index: self._press(e, i))
        handle.bind("<B1-Motion>", self._motion)
        handle.bind("<ButtonRelease-1>", self._release)

    def _press(self, event, index):
        self.index = index
        self.target = index
        self._paint()

    def _motion(self, event):
        if self.index is None:
            return
        y = event.y_root
        idx = 0
        for i, card in enumerate(self.cards):
            try:
                mid = card.winfo_rooty() + card.winfo_height() / 2.0
            except Exception:
                continue
            if y > mid:
                idx = i + 1
        if idx > self.index:
            idx -= 1
        self.target = max(0, min(len(self.cards) - 1, idx))
        self._paint()

    def _paint(self):
        for i, card in enumerate(self.cards):
            try:
                if i == self.index:
                    card.configure(highlightbackground=ACCENT, highlightthickness=3)
                elif i == self.target and self.index is not None:
                    card.configure(highlightbackground="#9d8cf0",
                                   highlightthickness=3)
                else:
                    card.configure(highlightbackground=LINEC, highlightthickness=1)
            except Exception:
                pass

    def _release(self, event):
        if self.index is None:
            return
        idx, target = self.index, self.target
        self.index = None
        self._paint()
        if target is not None and target != idx:
            self.page.data.move(self.collection, self.ids[idx], target)
            self.on_done()


def add_reorder_handle(page, card, index, sorter):
    """在卡片最左边加一个竖条手把。"""
    t = page.t
    kids = card.winfo_children()
    first = kids[0] if kids else None
    handle = tk.Label(card, text="⋮", bg=CARD, fg="#b3abc6", cursor="fleur",
                      font=(t.font_family, -t.S(13), "bold"),
                      padx=t.S(3), pady=t.S(2))
    if first is not None:
        handle.pack(side="left", fill="y", before=first)
    else:
        handle.pack(side="left", fill="y")
    sorter.attach(handle, index)
    return handle


class HScrollFrame(tk.Frame):
    """横向滚动条：按住左右拖就能滑，滚轮也能滑。"""

    def __init__(self, parent, bg=None, height=None):
        bg = bg or BG
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0,
                                xscrollincrement=1, height=height or 40,
                                cursor="hand2")
        self.canvas.pack(fill="x", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync)
        self.canvas.bind("<MouseWheel>", self._wheel)

    def _sync(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _wheel(self, event):
        delta = int(getattr(event, "delta", 0) or 0)
        if not delta:
            return "break"
        self.canvas.xview_scroll(int(round(-delta / 120 * 4)), "units")
        return "break"

    def attach(self, widget):
        """把滚轮绑到这棵子树上（水平拖动已经去掉了）。"""
        widget.bind("<MouseWheel>", self._wheel, add="+")
        for child in widget.winfo_children():
            self.attach(child)


class _FallbackTheme:
    """找不到 Theme 时的兜底（1:1 像素）。"""

    font_family = "Microsoft YaHei UI"

    @staticmethod
    def S(value):
        return int(value)


def _theme_of(widget):
    node = widget
    while node is not None:
        theme = getattr(node, "t", None)
        if theme is not None:
            return theme
        node = getattr(node, "master", None)
    return _FallbackTheme()


def _human_size(size) -> str:
    """1234 -> 1.2 KB（附件那排显示用）。"""
    try:
        size = float(size)
    except Exception:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return "%d B" % size
            return "%.1f %s" % (size, unit)
        size /= 1024.0
    return ""


class HBar(tk.Canvas):
    """内容下方的横向小拖动条（居中，只在内容超宽时出现）。"""

    HEIGHT = 6

    def __init__(self, parent, command=None, bg=None, length=None):
        self.t = _theme_of(parent)
        color_bg = bg or BG
        super().__init__(parent, height=self.t.S(self.HEIGHT),
                         width=length or self.t.S(180), bg=color_bg,
                         highlightthickness=0, bd=0)
        self.command = command
        self._first = 0.0
        self._last = 1.0
        self._drag = None
        self._hover = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def set_length(self, length: int) -> None:
        self.configure(width=max(self.t.S(60), int(length)))

    def set(self, first, last):
        try:
            self._first, self._last = float(first), float(last)
        except Exception:
            self._first, self._last = 0.0, 1.0
        self._draw()

    def _track(self):
        t = self.t
        pad = t.S(2)
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        y = h / 2
        return pad, w - pad, y

    def _thumb(self):
        x0, x1, y = self._track()
        span = max(1.0, x1 - x0)
        size = max(24.0, span * max(0.06, self._last - self._first))
        start = x0 + span * self._first
        if start + size > x1:
            start = x1 - size
        return start, start + size, y

    def _draw(self):
        try:
            self.delete("all")
        except Exception:
            return
        x0, x1, y = self._track()
        if x1 - x0 <= 4:
            return
        self.create_line(x0, y, x1, y, fill=LINEC, width=self.t.S(4),
                         capstyle="round")
        tx0, tx1, ty = self._thumb()
        scrollable = not (self._first <= 0.0001 and self._last >= 0.9999)
        if scrollable:
            color = ACCENT if (self._hover or self._drag) else TEXT_DIM
        else:
            color = LINEC
            tx0, tx1 = x0, x1
        self.create_line(tx0, ty, tx1, ty, fill=color, width=self.t.S(6),
                         capstyle="round")

    def _enter(self, _e=None):
        self._hover = True
        self._draw()

    def _leave(self, _e=None):
        self._hover = False
        self._draw()

    def _press(self, event):
        if not self.command:
            return
        tx0, tx1, _y = self._thumb()
        if tx0 <= event.x <= tx1:
            self._drag = event.x - tx0
        else:
            move = 0.8 * (self._last - self._first)
            frac = self._first - move if event.x < tx0 else self._first + move
            self.command("moveto", max(0.0, min(1.0, frac)))

    def _motion(self, event):
        if self._drag is None or not self.command:
            return
        x0, x1, _y = self._track()
        span = max(1.0, x1 - x0)
        tx0, tx1, _ty = self._thumb()
        size = tx1 - tx0
        travel = max(1.0, span - size)
        pos = event.x - self._drag - x0
        frac = max(0.0, min(1.0, pos / travel)) * (1.0 - (self._last - self._first))
        self.command("moveto", frac)

    def _release(self, _event=None):
        self._drag = None
        self._draw()


class ScrollBar(tk.Canvas):
    """右侧那条「拖动条」：自绘的圆角轨道 + 可拖动滑块。

    比系统自带的 tk.Scrollbar 更细、跟配色走，还能直接拖。
    """

    WIDTH = 7          # 逻辑宽度
    PAD = 2            # 上下留白（逻辑像素）

    def __init__(self, parent, command=None, bg=None):
        self.t = _theme_of(parent)
        color_bg = bg or BG
        super().__init__(parent, width=self.t.S(self.WIDTH),
                         bg=color_bg, highlightthickness=0, bd=0)
        self.command = command
        self._first = 0.0
        self._last = 1.0
        self._drag = None
        self._hover = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<MouseWheel>", self._wheel)

    # --- 对外：给 canvas 的 yscrollcommand 用
    def set(self, first, last):
        try:
            self._first, self._last = float(first), float(last)
        except Exception:
            self._first, self._last = 0.0, 1.0
        self._draw()

    # --- 几何
    def _track(self):
        t = self.t
        pad = t.S(self.PAD)
        h = max(1, self.winfo_height())
        w = max(1, self.winfo_width())
        x = w / 2
        return x, pad, h - pad, w

    def _thumb(self):
        x, top, bottom, w = self._track()
        span = max(1.0, bottom - top)
        size = max(24.0, span * max(0.06, self._last - self._first))
        start = top + span * self._first
        if start + size > bottom:
            start = bottom - size
        return x, start, start + size, max(3.0, w * 0.62)

    def _draw(self):
        try:
            self.delete("all")
        except Exception:
            return
        x, top, bottom, w = self._track()
        if bottom - top <= 4:
            return
        # 轨道
        self.create_line(x, top, x, bottom, fill=LINEC,
                         width=max(2, int(w * 0.45)), capstyle="round")
        tx, y0, y1, tw = self._thumb()
        scrollable = not (self._first <= 0.0001 and self._last >= 0.9999)
        if scrollable:
            color = ACCENT if (self._hover or self._drag) else TEXT_DIM
        else:
            color = LINEC          # 不用滚的时候也留一条淡淡的，看得见"这里有拖动条"
            y0, y1 = top, bottom
        self.create_line(tx, y0, tx, y1, fill=color,
                         width=max(5, int(tw)), capstyle="round")

    # --- 交互
    def _enter(self, _e=None):
        self._hover = True
        self._draw()

    def _leave(self, _e=None):
        self._hover = False
        self._draw()

    def _press(self, event):
        if not self.command:
            return
        tx, y0, y1, _tw = self._thumb()
        if y0 <= event.y <= y1:
            self._drag = ("thumb", event.y - y0)
        else:
            # 点空白轨道：翻一屏
            move = 0.9 * (self._last - self._first)
            frac = self._first - move if event.y < y0 else self._first + move
            self.command("moveto", max(0.0, min(1.0, frac)))
        self._draw()

    def _motion(self, event):
        if not self._drag or not self.command:
            return
        _tx, top, bottom, _w = self._track()
        span = max(1.0, bottom - top)
        x, y0, y1, _tw = self._thumb()
        size = y1 - y0
        travel = max(1.0, span - size)
        pos = event.y - self._drag[1] - top
        frac = max(0.0, min(1.0, pos / travel)) * (1.0 - (self._last - self._first))
        self.command("moveto", frac)

    def _release(self, _event=None):
        self._drag = None
        self._draw()

    def _wheel(self, event):
        if not self.command:
            return
        step = -1 if int(getattr(event, "delta", 0) or 0) > 0 else 1
        self.command("scroll", step, "units")


class ScrollFrame(tk.Frame):
    """带滚轮的竖向滚动容器。"""

    def __init__(self, parent, bg=None, height=None):
        bg = bg or BG
        if height:
            super().__init__(parent, bg=bg, height=height)
            self.pack_propagate(False)
        else:
            super().__init__(parent, bg=bg)
        self._h = height
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.t = _theme_of(parent)
        self.vsb = ScrollBar(self, command=self.canvas.yview, bg=bg)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side="right", fill="y", padx=(0, 2), pady=2)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync)
        self.canvas.bind("<Configure>", self._width)
        self.canvas.bind("<MouseWheel>", self._wheel)

    def _sync(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _width(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)

    def _wheel(self, event):
        delta = int(getattr(event, "delta", 0) or 0)
        if delta == 0:
            return "break"
        if abs(delta) >= 120:
            self.canvas.yview_scroll(-int(delta / 120), "units")
        else:
            self._wheel_pixels(-delta * 0.7)
        return "break"

    def _wheel_pixels(self, pixels: float) -> None:
        try:
            total = max(1, self.inner.winfo_height())
            view = max(1, self.canvas.winfo_height())
            span = max(1.0, total - view)
            cur = self.canvas.yview()[0] * span
            target = max(0.0, min(span, cur + pixels))
            self.canvas.yview_moveto(target / total)
        except Exception:
            pass

    def bind_wheel(self, widget):
        widget.bind("<MouseWheel>", self._wheel)
        for child in widget.winfo_children():
            self.bind_wheel(child)


class CalendarPicker:
    """日历 + 时间选择面板，返回 "YYYY-MM-DD HH:MM"。可拖动、可缩放。"""

    WEEK = ("一", "二", "三", "四", "五", "六", "日")
    HEADER = 52
    GRIP = 26

    def __init__(self, app, initial: str = ""):
        import calendar as _cal
        self.app = app
        self.t = t = app.theme
        self.value = None
        now = dt.datetime.now()
        self.sel = now
        if initial:
            for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
                try:
                    self.sel = dt.datetime.strptime(initial, fmt)
                    break
                except ValueError:
                    continue
        self._cal = _cal
        self.year, self.month = self.sel.year, self.sel.month
        self.pick_day = self.sel.day
        self._mode = None
        self._press = (0, 0)
        self._geo = (0, 0, 0, 0)
        self._bg_rect = None
        self._bg_job = None
        w, h = t.S(400), t.S(492)
        self.w, self.h = w, h

        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self.cv = tk.Canvas(self.win, width=w, height=h, bg=t.key,
                            highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        self._bg_img = app.skin.flat_panel(w, h, BG, t.S(18))
        self.bg_item = self.cv.create_image(0, 0, image=self._bg_img, anchor="nw")

        self.month_id = self.cv.create_text(w / 2, t.S(30), text="", anchor="center",
                                            font=(t.font_family, -t.S(16), "bold"),
                                            fill=TEXT)
        self.prev_id = self.cv.create_text(t.S(28), t.S(30), text="‹", fill=DIM,
                                           font=(t.font_family, -t.S(20), "bold"))
        self.next_id = self.cv.create_text(w - t.S(28), t.S(30), text="›", fill=DIM,
                                           font=(t.font_family, -t.S(20), "bold"))
        self.cv.tag_bind(self.prev_id, "<Button-1>", lambda e: self._shift(-1))
        self.cv.tag_bind(self.next_id, "<Button-1>", lambda e: self._shift(1))

        self.grid = tk.Frame(self.win, bg=BG)
        self.grid_item = self.cv.create_window(t.S(20), t.S(58), window=self.grid,
                                               anchor="nw", width=w - t.S(40),
                                               height=t.S(300))

        timebox = tk.Frame(self.win, bg=BG)
        self.time_item = self.cv.create_window(t.S(20), t.S(372), window=timebox,
                                               anchor="nw", width=w - t.S(40),
                                               height=t.S(44))
        tk.Label(timebox, text="时间", bg=BG, fg=TEXT_MID,
                 font=(t.font_family, -t.S(12))).pack(side="left", padx=(0, t.S(10)))
        self.hour = tk.StringVar(value="%02d" % self.sel.hour)
        self.minute = tk.StringVar(value="%02d" % self.sel.minute)
        for var, hi in ((self.hour, 23), (self.minute, 59)):
            tk.Spinbox(timebox, from_=0, to=hi, width=3, textvariable=var,
                       format="%02.0f", bd=0, relief="flat", bg=PANEL,
                       buttonbackground=SOFT2, font=(t.font_family, -t.S(12)),
                       highlightthickness=1, highlightbackground=LINEC,
                       justify="center").pack(side="left", ipady=t.S(3))
            if var is self.hour:
                tk.Label(timebox, text=":", bg=BG, fg=DIM,
                         font=(t.font_family, -t.S(13))).pack(side="left",
                                                              padx=t.S(4))

        self.ok_id = self._btn(w - t.S(26), h - t.S(26), "确定", self.ok, ACCENT)
        self.cancel_id = self._btn(w - t.S(96), h - t.S(26), "取消", self.cancel, TEXT_DIM)
        self._grip = []
        self._render()
        self._reflow(w, h)

        self.cv.bind("<Button-1>", self._on_press)
        self.cv.bind("<B1-Motion>", self._on_motion)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<Configure>", self._on_configure)

        left, top, right, bottom = work_area()
        self.win.geometry("%dx%d+%d+%d" % (
            w, h, left + (right - left - w) // 2, top + (bottom - top - h) // 2))
        self.win.bind("<Escape>", lambda e: self.cancel())
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        app.root.wait_window(self.win)

    # ---------------------------------------------------------- 布局
    def _reflow(self, w, h):
        t = self.t
        self.w, self.h = w, h
        self.cv.coords(self.month_id, w / 2, t.S(30))
        self.cv.coords(self.prev_id, t.S(28), t.S(30))
        self.cv.coords(self.next_id, w - t.S(28), t.S(30))
        self.cv.coords(self.grid_item, t.S(20), t.S(58))
        self.cv.itemconfigure(self.grid_item, width=max(t.S(220), w - t.S(40)),
                              height=max(t.S(200), h - t.S(200)))
        self.cv.coords(self.time_item, t.S(20), h - t.S(124))
        self.cv.itemconfigure(self.time_item, width=max(t.S(220), w - t.S(40)),
                              height=t.S(44))
        self.cv.coords(self.ok_id, w - t.S(26), h - t.S(26))
        self.cv.coords(self.cancel_id, w - t.S(96), h - t.S(26))
        self._draw_grip()

    def _draw_grip(self):
        for item in self._grip:
            self.cv.delete(item)
        self._grip = []
        t = self.t
        for off in (t.S(9), t.S(15), t.S(21)):
            self._grip.append(self.cv.create_line(
                self.w - off - t.S(4), self.h - t.S(8),
                self.w - t.S(8), self.h - off - t.S(4),
                fill="#b3a8ca", width=max(1, t.S(1.4)), capstyle="round"))

    # ---------------------------------------------------------- 拖动 / 缩放
    def _on_press(self, event):
        t = self.t
        self._press = (event.x_root, event.y_root)
        self._geo = (self.win.winfo_x(), self.win.winfo_y(),
                     self.win.winfo_width(), self.win.winfo_height())
        if event.x >= self.w - t.S(self.GRIP) and event.y >= self.h - t.S(self.GRIP):
            self._mode = "resize"
            self.cv.configure(cursor="size_nw_se")
            self.cv.itemconfigure(self.bg_item, state="hidden")
            if self._bg_rect is not None:
                self.cv.delete(self._bg_rect)
            self._bg_rect = self.cv.create_rectangle(0, 0, self.w, self.h,
                                                     fill=BG, width=0)
            self.cv.tag_lower(self._bg_rect)
        elif event.y <= t.S(self.HEADER):
            self._mode = "move"
            self.cv.configure(cursor="fleur")
        else:
            self._mode = None

    def _on_motion(self, event):
        if not self._mode:
            return
        t = self.t
        left, top, right, bottom = work_area()
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        x, y, w, h = self._geo
        if self._mode == "move":
            nx = min(max(x + dx, left), max(left, right - w))
            ny = min(max(y + dy, top), max(top, bottom - h))
            self.win.geometry("+%d+%d" % (nx, ny))
        else:
            nw = int(min(max(w + dx, t.S(320)), right - left - t.S(40)))
            nh = int(min(max(h + dy, t.S(380)), bottom - top - t.S(40)))
            self.win.geometry("%dx%d" % (nw, nh))

    def _on_release(self, event):
        self._mode = None
        self.cv.configure(cursor="arrow")
        self._refresh_bg()

    def _on_configure(self, event):
        if event.width < 40 or event.height < 40:
            return
        self._reflow(event.width, event.height)
        if self._bg_rect is not None:
            self.cv.coords(self._bg_rect, 0, 0, self.w, self.h)
        if self._bg_job:
            try:
                self.win.after_cancel(self._bg_job)
            except Exception:
                pass
        self._bg_job = self.win.after(140, self._refresh_bg)

    def _refresh_bg(self):
        self._bg_job = None
        if self._bg_rect is not None:
            try:
                self.cv.delete(self._bg_rect)
            except Exception:
                pass
            self._bg_rect = None
        try:
            img = self.app.skin.flat_panel(self.w, self.h, BG, self.t.S(18))
            self._bg_img = img
            self.cv.itemconfigure(self.bg_item, image=img, state="normal")
            self.cv.tag_lower(self.bg_item)
        except Exception:
            self.cv.itemconfigure(self.bg_item, state="normal")

    def _btn(self, x, y, text, command, color):
        t = self.t
        item = self.cv.create_text(x, y, text=text, anchor="e", fill=color,
                                   font=(t.font_family, -t.S(13), "bold"))
        self.cv.tag_bind(item, "<Button-1>", lambda e: command())
        return item

    def _shift(self, delta):
        m = self.month + delta
        y = self.year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.month, self.year = m, y
        self._render()

    def _render(self):
        t = self.t
        for child in self.grid.winfo_children():
            child.destroy()
        self.cv.itemconfigure(self.month_id, text="%d 年 %d 月" % (self.year, self.month))
        for c in range(7):
            self.grid.grid_columnconfigure(c, weight=1, uniform="d")
        for i in range(7):
            self.grid.grid_rowconfigure(i, weight=1, uniform="h")
        for c, name in enumerate(self.WEEK):
            tk.Label(self.grid, text=name, bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(10))).grid(row=0, column=c, sticky="nsew")
        first = self._cal.monthrange(self.year, self.month)[0]  # 0=周一
        days = self._cal.monthrange(self.year, self.month)[1]
        for day in range(1, days + 1):
            idx = first + day - 1
            r, c = divmod(idx, 7)
            selected = (day == self.pick_day)
            b = tk.Button(self.grid, text=str(day), bd=0, relief="flat",
                          highlightthickness=0, takefocus=0,
                          bg=ACCENT if selected else PANEL,
                          fg="#ffffff" if selected else TEXT_MID,
                          activebackground=ACCENT_SOFT,
                          font=(t.font_family, -t.S(11), "bold" if selected else "normal"),
                          command=lambda d=day: self._pick(d))
            b.grid(row=r + 1, column=c, sticky="nsew", padx=2, pady=2)

    def _pick(self, day):
        self.pick_day = day
        self._render()

    def ok(self):
        try:
            hh = max(0, min(23, int(self.hour.get())))
            mm = max(0, min(59, int(self.minute.get())))
        except ValueError:
            hh, mm = 0, 0
        self.value = "%04d-%02d-%02d %02d:%02d" % (self.year, self.month,
                                                   self.pick_day, hh, mm)
        self._close()

    def cancel(self):
        self.value = None
        self._close()

    def _close(self):
        try:
            self.win.destroy()
        except Exception:
            pass


class ConditionDialog:
    """给成就加一条条件（类型 + 目标 + 数值）。"""

    def __init__(self, page, cond_spec, parent_form=None):
        self.result = None
        tasks = cond_spec.get("task_options") or [("", "（还没有任务）")]
        attrs = cond_spec.get("attr_options") or [("", "（还没有属性）")]
        items = cond_spec.get("item_options") or [("", "（还没有物品）")]
        currency = cond_spec.get("currency", "币")
        # 属性列表最后固定追加三项（新加属性也只会排在它们前面）：
        # 货币数 / 今日完成数 / 累计完成数
        attrs = list(attrs) + [("__wallet__", "%s数" % currency),
                               ("__today__", "今日完成数"),
                               ("__total__", "累计完成数")]
        self._special = {"__wallet__": "wallet", "__today__": "today",
                         "__total__": "total"}
        specs = [
            {"key": "kind", "label": "条件", "type": "choice", "default": "task",
             "options": [("task", "完成某个任务"), ("attr", "属性等级"),
                         ("item", "使用物品")]},
            {"key": "task_id", "label": "哪个任务", "type": "select",
             "options": tasks, "show_if": {"key": "kind", "values": ["task"]}},
            {"key": "attr_name", "label": "哪个属性", "type": "select",
             "options": attrs, "show_if": {"key": "kind", "values": ["attr"]}},
            {"key": "item_name", "label": "哪个物品", "type": "select",
             "options": items, "show_if": {"key": "kind", "values": ["item"]}},
            {"key": "need", "label": "需要多少", "type": "number", "min": 1,
             "default": "1",
             "hint": "任务次数 / 属性层数 / 使用次数 / 货币数 / 今日完成数 / 累计完成数"},
        ]
        dlg = FormDialog(page, "添加条件", specs, parent_form=parent_form)
        if not dlg.result:
            return
        r = dlg.result
        try:
            need = max(1, int((r.get("need") or "1").strip()))
        except ValueError:
            need = 1
        kind = r.get("kind", "task")
        attr_name = r.get("attr_name") or ""
        if kind == "attr" and attr_name in self._special:
            # 选了属性列表最后那三项 → 换成对应的条件类型
            kind = self._special[attr_name]
            attr_name = ""
        self.result = {"kind": kind, "need": need,
                       "task_id": r.get("task_id") or "",
                       "attr_name": attr_name,
                       "item_name": r.get("item_name") or ""}


class DropDialog:
    """给物品加一条「随机获得」：哪个物品、几件（概率回头在列表里调）。"""

    def __init__(self, page, options, parent_form=None, allow_currency=False):
        self.result = None
        specs = [
            {"key": "item_name", "label": "物品", "type": "select",
             "options": options or [("", "（还没有别的物品）")]},
            {"key": "qty", "label": "数量", "type": "number", "min": 1,
             "max": 999, "default": "1",
             "hint": "概率加进来后会平均分配，之后可以单独改"},
        ]
        dlg = FormDialog(page, "添加掉落", specs, parent_form=parent_form)
        if not dlg.result:
            return
        r = dlg.result
        name = (r.get("item_name") or "").strip()
        if not name and not allow_currency:
            return
        try:
            qty = max(1, int(str(r.get("qty") or "1").strip()))
        except (TypeError, ValueError):
            qty = 1
        self.result = {"name": name, "qty": qty, "pct": 0.0, "fixed": False}


class MiniSlider(tk.Canvas):
    """0~100 的小拖动条（自绘，圆角轨道 + 圆形滑块）。"""

    def __init__(self, master, bg, value: int = 0, width: int = 120,
                 height: int = 22, color: str = ACCENT):
        super().__init__(master, bg=bg, highlightthickness=0, bd=0,
                         width=width, height=height, cursor="hand2")
        self.var = tk.IntVar(value=max(0, min(100, int(value))))
        self.color = color
        self._pad = max(10, int(height / 2))
        self.bind("<Button-1>", self._on_drag)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def get(self) -> int:
        """输入框可能被清空成 ""，这里兜住，别让绘制炸掉。"""
        try:
            value = int(self.var.get())
        except Exception:
            value = 0
        return max(0, min(100, value))

    def set(self, value: int) -> None:
        self.var.set(max(0, min(100, int(value))))
        self._draw()

    def _track_span(self):
        w = max(20, self.winfo_width())
        return self._pad, w - self._pad

    def _on_drag(self, event):
        x0, x1 = self._track_span()
        frac = (event.x - x0) / max(1, (x1 - x0))
        self.var.set(int(round(max(0.0, min(1.0, frac)) * 100)))
        self._draw()

    def _draw(self):
        self.delete("all")
        w = max(20, self.winfo_width())
        h = max(12, self.winfo_height())
        y = h / 2
        x0, x1 = self._pad, w - self._pad
        knob = max(6, h / 2 - 2)
        frac = self.get() / 100.0
        kx = x0 + (x1 - x0) * frac
        self.create_line(x0, y, x1, y, width=max(4, h * 0.32),
                         fill="#ddd2f2", capstyle="round")
        if frac > 0:
            self.create_line(x0, y, max(x0 + 1, kx), y, width=max(4, h * 0.32),
                             fill=self.color, capstyle="round")
        self.create_oval(kx - knob, y - knob, kx + knob, y + knob,
                         fill="#ffffff", outline=self.color, width=2)


class FormDialog:
    """表单弹窗：字段由 specs 描述，可拖动标题移动、拖右下角缩放。"""

    HEADER = 52
    GRIP = 26

    def __init__(self, page, title: str, specs: list, values: dict | None = None,
                 parent_form=None):
        global _FORM_DEPTH
        _FORM_DEPTH += 1
        self.page = page
        self.app = page.app
        self.parent_form = parent_form
        self._closed = False
        t = page.t
        self.t = t
        self.result = None
        self.specs = specs
        values = values or {}
        self.vars = {}
        self.texts = {}
        self.dates = {}
        self.attr_vars = {}
        self.item_qty = {}
        self.select_vars = {}
        self.range_vars = {}
        self.check_vars = {}
        self.number_keys = set()
        self.collapsed = {}
        self._rows = []
        self._mode = None
        self._press = (0, 0)
        self._geo = (0, 0, 0, 0)

        content_h = sum(self._row_h(s) for s in specs)
        min_h = t.S(60) + content_h + t.S(56)
        w = t.S(470)
        # 带表格的（属性滑块 / 物品 / 区间）需要更宽，不然加减号摆不下
        if any(s.get("type") in ("attrs", "items", "ranges") for s in specs):
            w = t.S(560)
        h = min_h

        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self.cv = tk.Canvas(self.win, width=w, height=h, bg=t.key,
                            highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        self._bg_img = self.app.skin.flat_panel(w, h, PANEL, t.S(18))
        self.bg_item = self.cv.create_image(0, 0, image=self._bg_img, anchor="nw")
        self._bg_rect = None
        self._bg_job = None
        self.title_id = self.cv.create_text(t.S(26), t.S(28), text=title, anchor="w",
                                            font=(t.font_family, -t.S(16), "bold"),
                                            fill=TEXT)
        self._ok_id = self.cv.create_text(w - t.S(26), h - t.S(24), text="确定",
                                          anchor="e", fill=ACCENT,
                                          font=(t.font_family, -t.S(13), "bold"))
        self.cv.tag_bind(self._ok_id, "<Button-1>", lambda e: self.ok())
        self._cancel_id = self.cv.create_text(w - t.S(96), h - t.S(24), text="取消",
                                              anchor="e", fill=TEXT_DIM,
                                              font=(t.font_family, -t.S(13), "bold"))
        self.cv.tag_bind(self._cancel_id, "<Button-1>", lambda e: self.cancel())
        self._grip = []
        self.w, self.h = w, h
        self._build_fields(values)
        self._reflow(w, h)
        self._draw_grip()
        self._fit_height()

        self.cv.bind("<Button-1>", self._on_press)
        self.cv.bind("<B1-Motion>", self._on_motion)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<Configure>", self._on_configure)
        self.win.bind("<Escape>", lambda e: self.cancel())

        left, top, right, bottom = work_area()
        self.win.geometry("%dx%d+%d+%d" % (
            self.w, self.h,
            left + (right - left - self.w) // 2,
            top + (bottom - top - self.h) // 2))
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        self.app.root.wait_window(self.win)

    # ---------------------------------------------------------- 布局
    def _row_h(self, spec):
        t = self.t
        if spec["type"] in ("attrs", "items", "ranges") and self._is_collapsed(spec):
            return t.S(40)
        if spec["type"] == "multiline":
            return t.S(150)
        if spec["type"] == "attrs":
            return t.S(26) + t.S(34) * len(spec.get("options") or []) + t.S(8)
        if spec["type"] == "items":
            groups = self._item_groups(spec.get("options") or [])
            opened = getattr(self, "_items_open", {})
            rows = 0
            for name, opts in groups:
                rows += 1                                   # 分类标题
                if opened.get(name):
                    rows += len(opts)
            return t.S(26) + t.S(34) * max(1, rows) + t.S(8)
        if spec["type"] == "ranges":
            return t.S(26) + t.S(36) * max(1, len(spec.get("options") or [])) + t.S(10)
        if spec["type"] == "select":
            rows = max(1, min(4, len(spec.get("options") or [])))
            return t.S(28) * rows + t.S(14)
        if spec["type"] == "checks":
            options = spec.get("options") or []
            cols = 2 if len(options) > 4 else 1
            rows = max(1, (len(options) + cols - 1) // cols)
            return t.S(26) + t.S(26) + t.S(30) * rows + t.S(8)
        if spec["type"] == "conditions":
            rows = max(1, len(getattr(self, "conds", []) or []))
            return t.S(26) + t.S(28) * rows + t.S(44)
        if spec["type"] == "drops":
            rows = max(1, len(getattr(self, "drops_list", []) or []))
            return t.S(26) + t.S(28) * rows + t.S(44)
        return t.S(54)

    @staticmethod
    def _item_groups(options):
        """把商店物品按分类分组，保持分类顺序（没分类的放最后）。"""
        order = list(system.ITEM_CATEGORIES)
        buckets = {}
        for opt in options:
            cat = (opt.get("category") or "").strip() or "未分类"
            buckets.setdefault(cat, []).append(opt)
        keys = [c for c in order if c in buckets]
        keys += [c for c in buckets if c not in keys]
        return [(c, buckets[c]) for c in keys]

    def _build_items_table(self, options, values):
        """奖励物品：按商店分类折叠，点分类标题展开 / 收起。"""
        t = self.t
        frame = tk.Frame(self.win, bg=BG)
        frame.grid_columnconfigure(0, weight=1)
        tk.Label(frame, text="物品（按分类折叠，点标题展开）", bg=BG, fg=DIM,
                 font=(t.font_family, -t.S(9))).grid(row=0, column=0, sticky="w")
        tk.Label(frame, text="数量", bg=BG, fg=DIM,
                 font=(t.font_family, -t.S(9))).grid(row=0, column=1)
        chosen = values.get("items") or {}
        groups = self._item_groups(options)
        if not hasattr(self, "_items_open"):
            self._items_open = {}
        for name, opts in groups:
            if name not in self._items_open:
                # 已经有数量的分类默认展开，其余先收起
                self._items_open[name] = any(int(chosen.get(o["id"], 0) or 0) > 0
                                             for o in opts)
        self._item_rows = {}
        row = 1
        for name, opts in groups:
            head = tk.Frame(frame, bg=BG)
            head.grid(row=row, column=0, columnspan=2, sticky="ew",
                      pady=(t.S(4), 0))
            mark = "▾" if self._items_open[name] else "▸"
            btn = tk.Label(head, text="%s %s (%d)" % (mark, name, len(opts)),
                           bg=BG, fg=ACCENT, anchor="w", cursor="hand2",
                           font=(t.font_family, -t.S(10), "bold"))
            btn.pack(side="left")
            btn.bind("<Button-1>", lambda e, n=name: self._toggle_item_group(n))
            self._item_rows[name] = []
            row += 1
            for opt in opts:
                cell = tk.Frame(frame, bg=BG)
                cell.grid(row=row, column=0, sticky="ew")
                tk.Label(cell, text="    " + opt["name"], bg=BG, fg=TEXT_MID,
                         font=(t.font_family, -t.S(11))).pack(side="left")
                qty = tk.Frame(frame, bg=BG)
                qty.grid(row=row, column=1, sticky="w", padx=t.S(4))
                sid = opt["id"]
                var = tk.IntVar(value=max(0, min(99, int(chosen.get(sid, 0) or 0))))
                self._spinner_box(qty, var, 0, 99, width=3, bg=BG).pack()
                self.item_qty[sid] = var
                self._item_rows[name].append((row, cell, qty))
                if not self._items_open[name]:
                    cell.grid_remove()
                    qty.grid_remove()
                row += 1
        if not options:
            tk.Label(frame, text="商店里还没有物品", bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(10))).grid(row=1, column=0, sticky="w")
        self.win.after(20, self._fit_height)
        return frame

    def _toggle_item_group(self, name):
        self._items_open[name] = not self._items_open.get(name)
        for row, cell, qty in getattr(self, "_item_rows", {}).get(name, []):
            if self._items_open[name]:
                cell.grid()
                qty.grid()
            else:
                cell.grid_remove()
                qty.grid_remove()
        # 标题上的箭头跟着变
        for child in self.win.winfo_children():
            self._refresh_group_marks(child)
        self._fit_height()

    def _refresh_group_marks(self, widget):
        for child in widget.winfo_children():
            text = None
            try:
                if child.__class__.__name__ == "Label":
                    text = str(child.cget("text"))
            except Exception:
                text = None
            if text and text[:1] in ("▸", "▾") and "(" in text:
                name = text.split(" ", 1)[1].split(" (")[0]
                if name in getattr(self, "_items_open", {}):
                    mark = "▾" if self._items_open[name] else "▸"
                    child.configure(text=mark + text[1:])
            self._refresh_group_marks(child)

    @staticmethod
    def _clamp_qty(var):
        try:
            value = int(var.get())
        except Exception:
            value = 0
        var.set(max(0, min(99, value)))

    def _build_attr_table(self, names, values, labels=("奖励经验", "扣除经验"),
                          plus_only=False):
        """每个属性两行拖动条：左边加经验，右边扣经验（0~100）。"""
        t = self.t
        frame = tk.Frame(self.win, bg=BG)
        if plus_only:
            for c, w in ((0, 0), (1, 1), (2, 0)):
                frame.grid_columnconfigure(c, weight=w,
                                           minsize=t.S(92) if c in (0, 2) else 0)
            heads = ((0, "属性"), (1, labels[0]))
        else:
            for c, w in ((0, 0), (1, 1), (2, 0), (3, 1), (4, 0)):
                frame.grid_columnconfigure(c, weight=w,
                                           minsize=t.S(92) if c in (0, 2, 4) else 0)
            heads = ((0, "属性"), (1, labels[0]), (3, labels[1]))
        for col, text in heads:
            tk.Label(frame, text=text, bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(9))).grid(row=0, column=col,
                                                         sticky="w", padx=t.S(2))
        reward = (values.get("attrs") or {}).get("reward") or {}
        penalty = (values.get("attrs") or {}).get("penalty") or {}
        for i, name in enumerate(names, start=1):
            rv = tk.IntVar(value=max(0, min(100, int(reward.get(name, 0) or 0))))
            pv = tk.IntVar(value=max(0, min(100, abs(int(penalty.get(name, 0) or 0)))))
            frame.grid_rowconfigure(i, minsize=t.S(34))
            tk.Label(frame, text=name, bg=BG, fg=TEXT_MID,
                     font=(t.font_family, -t.S(11))).grid(row=i, column=0, sticky="w")
            r_slider = MiniSlider(frame, BG, rv.get(), height=t.S(24), color=ACCENT)
            r_slider.grid(row=i, column=1, sticky="ew", padx=t.S(4))
            r_slider.var = rv
            self._spinner_box(frame, rv, 0, 100, width=3, bg=BG,
                              fg=ACCENT).grid(row=i, column=2, padx=t.S(2))
            if not plus_only:
                p_slider = MiniSlider(frame, BG, pv.get(), height=t.S(24), color=BAD)
                p_slider.grid(row=i, column=3, sticky="ew", padx=t.S(4))
                p_slider.var = pv
                self._spinner_box(frame, pv, 0, 100, width=3, bg=BG,
                                  fg=BAD).grid(row=i, column=4, padx=t.S(2))
                p_slider.var.trace_add("write", lambda *a, s=p_slider: s._draw()
                                       if s.winfo_exists() else None)
            r_slider.var.trace_add("write", lambda *a, s=r_slider: s._draw()
                                   if s.winfo_exists() else None)
            self.attr_vars[name] = (rv, pv)
        return frame

    def _build_ranges_table(self, names, values):
        """随机物品：每个属性一个下限、一个上限，用了就在区间里摇。"""
        t = self.t
        frame = tk.Frame(self.win, bg=BG)
        frame.grid_columnconfigure(0, minsize=t.S(60))
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_columnconfigure(2, weight=1)
        for col, text in ((0, "属性"), (1, "下限"), (2, "上限")):
            tk.Label(frame, text=text, bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(9))).grid(row=0, column=col,
                                                         sticky="w", padx=t.S(2))
        chosen = values.get("random") or {}
        for i, name in enumerate(names, start=1):
            frame.grid_rowconfigure(i, minsize=t.S(30))
            rng = chosen.get(name) or [0, 0]
            tk.Label(frame, text=name, bg=BG, fg=TEXT_MID,
                     font=(t.font_family, -t.S(11))).grid(row=i, column=0, sticky="w")
            lo = tk.IntVar(value=max(0, min(100, int(rng[0] or 0))))
            hi = tk.IntVar(value=max(0, min(100, int(rng[1] or 0))))
            for col, var in ((1, lo), (2, hi)):
                self._spinner_box(frame, var, 0, 100, width=3, bg=BG).grid(
                    row=i, column=col, sticky="w", padx=t.S(4))
            self.range_vars[name] = (lo, hi)
        return frame

    def _num_entry(self, parent, var, color):
        """滑块右边的数字：直接敲（滑块本身负责加减）。"""
        t = self.t
        entry = tk.Entry(parent, textvariable=var, width=3, justify="center",
                         bd=0, relief="flat", bg=PANEL, fg=color,
                         font=(t.font_family, -t.S(10), "bold"),
                         highlightthickness=1, highlightbackground=LINEC,
                         highlightcolor=color)
        entry.bind("<FocusOut>", lambda e: self._clamp(var))
        entry.bind("<Return>", lambda e: self._clamp(var))
        return entry

    @staticmethod
    def _clamp(var):
        try:
            value = int(var.get())
        except Exception:
            value = 0
        var.set(max(0, min(100, value)))

    @staticmethod
    def _clamp_range(var, lo, hi):
        try:
            value = int(var.get())
        except Exception:
            value = lo
        var.set(max(lo, min(hi, value)))

    def _spinner_box(self, parent, var, lo=0, hi=999, width=4, bg=None,
                     fg=None):
        """数字输入框：左边 − 、右边 +，点一下各减/加一。"""
        t = self.t
        bg = bg or BG
        fg = fg or TEXT
        box = tk.Frame(parent, bg=bg)

        def bump(delta):
            try:
                value = int(var.get())
            except Exception:
                value = lo
            var.set(max(lo, min(hi, value + delta)))

        def arrow(text, delta):
            lbl = tk.Label(box, text=text, bg=SOFT, fg=TEXT_MID,
                           cursor="hand2", font=(t.font_family, -t.S(11), "bold"),
                           padx=t.S(6), pady=t.S(1))
            lbl.bind("<Button-1>", lambda e: bump(delta))
            return lbl

        arrow("−", -1).pack(side="left")
        entry = tk.Entry(box, textvariable=var, width=width, justify="center",
                         bd=0, relief="flat", bg=PANEL, fg=fg,
                         font=(t.font_family, -t.S(10), "bold"),
                         highlightthickness=1, highlightbackground=LINEC,
                         highlightcolor=ACCENT)
        entry.pack(side="left", padx=t.S(2))
        entry.bind("<FocusOut>", lambda e: self._clamp_range(var, lo, hi))
        entry.bind("<Return>", lambda e: self._clamp_range(var, lo, hi))
        arrow("+", 1).pack(side="left")
        return box

    def _build_fields(self, values):
        t = self.t
        for spec in self.specs:
            key = spec["key"]
            current = values.get(key, spec.get("default", ""))
            kind = spec["type"]
            if kind == "choice":
                var = tk.StringVar(value=str(current))
                box = tk.Frame(self.win, bg=BG)
                for val, label in spec["options"]:
                    tk.Radiobutton(box, text=label, value=val, variable=var,
                                   bg=BG, activebackground=BG, bd=0,
                                   highlightthickness=0, takefocus=0,
                                   font=(t.font_family, -t.S(12)),
                                   fg=TEXT, selectcolor=PANEL).pack(
                        side="left", padx=(0, t.S(14)))
                widget = box
                self.vars[key] = var
            elif kind == "datetime":
                self.dates[key] = str(current or "")
                widget = tk.Button(self.win, text=self._date_text(key), bd=0,
                                   relief="flat", bg=PANEL, fg=TEXT,
                                   anchor="w", padx=t.S(8), cursor="hand2",
                                   activebackground=ACCENT_SOFT,
                                   highlightthickness=1, highlightbackground=LINEC,
                                   font=(t.font_family, -t.S(12)),
                                   command=lambda k=key: self._pick_date(k))
                self.vars[key + "__btn"] = widget
            elif kind == "multiline":
                widget = tk.Text(self.win, bd=0, relief="flat", bg=PANEL,
                                 fg=TEXT, wrap="char",
                                 font=(t.font_family, -t.S(12)),
                                 highlightthickness=1,
                                 highlightbackground=LINEC,
                                 highlightcolor=ACCENT, padx=t.S(8), pady=t.S(6))
                widget.insert("1.0", str(current))
                self.texts[key] = widget
            elif kind == "attrs":
                widget = self._build_attr_table(spec.get("options") or [], values,
                                                spec.get("labels") or
                                                ("奖励经验", "扣除经验"),
                                                spec.get("plus_only", False))
            elif kind == "items":
                widget = self._build_items_table(spec.get("options") or [], values)
            elif kind == "number":
                lo = int(spec.get("min", 0))
                hi = int(spec.get("max", 9999))
                try:
                    start = int(float(str(current or 0)))
                except (TypeError, ValueError):
                    start = lo
                var = tk.IntVar(value=max(lo, min(hi, start)))
                self.vars[key] = var
                self.number_keys.add(key)
                widget = self._spinner_box(self.win, var, lo, hi, width=5, bg=BG)
            elif kind == "ranges":
                widget = self._build_ranges_table(spec.get("options") or [], values)
            elif kind == "select":
                options = spec.get("options") or []
                widget = tk.Listbox(self.win, bd=0, relief="flat",
                                    bg=PANEL, fg=TEXT,
                                    selectbackground=ACCENT, selectforeground="#ffffff",
                                    font=(t.font_family, -t.S(11)),
                                    highlightthickness=1,
                                    highlightbackground=LINEC,
                                    activestyle="none", exportselection=False)
                for value, label in options:
                    widget.insert("end", str(label))
                cur = str(current or "")
                for i, (value, _label) in enumerate(options):
                    if str(value) == cur:
                        widget.selection_set(i)
                        break
                else:
                    if options:
                        widget.selection_set(0)
                self.select_vars[key] = (widget, options)
            elif kind == "checks":
                options = spec.get("options") or []
                raw = values.get(key)
                # 默认全不勾：想要哪些属性，自己勾或者点右上角「全选」
                chosen = [] if raw is None else list(raw)
                frame = tk.Frame(self.win, bg=PANEL)
                head = tk.Frame(frame, bg=PANEL)
                head.pack(fill="x")
                tk.Button(head, text="全选", bd=0, relief="flat", bg=SOFT2,
                          fg=ACCENT, activebackground=ACCENT_SOFT,
                          activeforeground=TEXT, cursor="hand2",
                          highlightthickness=0, takefocus=0,
                          font=(t.font_family, -t.S(10), "bold"),
                          padx=t.S(10), pady=t.S(1),
                          command=lambda k=key: self._check_all(k)
                          ).pack(side="right")
                grid = tk.Frame(frame, bg=PANEL)
                grid.pack(fill="x")
                vars_map = {}
                cols = 2 if len(options) > 4 else 1
                for i, name in enumerate(options):
                    var = tk.BooleanVar(value=(name in chosen))
                    cb = tk.Checkbutton(
                        grid, text=name, variable=var,
                        bg=PANEL, fg=TEXT_MID, activebackground=PANEL,
                        activeforeground=ACCENT, selectcolor=SOFT2,
                        font=(t.font_family, -t.S(11)), cursor="hand2",
                        highlightthickness=0, bd=0, takefocus=0,
                        anchor="w")
                    cb.grid(row=i // cols, column=i % cols, sticky="w",
                            padx=t.S(4), pady=t.S(1))
                    vars_map[name] = (var, cb)
                self.check_vars[key] = vars_map
                widget = frame
            elif kind == "conditions":
                widget = self._build_conditions(spec, values)
            elif kind == "drops":
                widget = self._build_drops(spec, values)
            else:
                var = tk.StringVar(value=str(current))
                widget = tk.Entry(self.win, textvariable=var, bd=0, relief="flat",
                                  bg=PANEL, fg=TEXT,
                                  font=(t.font_family, -t.S(12)),
                                  highlightthickness=1,
                                  highlightbackground=LINEC,
                                  highlightcolor=ACCENT)
                self.vars[key] = var
            self._rows.append({"spec": spec, "widget": widget, "item": None,
                               "label": None, "hint": None, "visible": True,
                               "sum": None})
            if spec.get("collapsed"):
                self.collapsed[key] = True
        # 条件显示：某些行只在某个选项下才出现（比如"周期"只对每日任务）
        watched = [r for r in self._rows if r["spec"].get("show_if")]
        for row in watched:
            key = row["spec"]["show_if"]["key"]
            var = self.vars.get(key)
            if var is not None:
                var.trace_add("write", lambda *a: self._apply_visibility())
        self._apply_visibility()

    def _apply_visibility(self):
        changed = False
        for row in self._rows:
            cond = row["spec"].get("show_if")
            if not cond:
                continue
            var = self.vars.get(cond["key"])
            try:
                value = var.get() if var is not None else ""
            except Exception:
                value = ""
            visible = value in cond.get("values", [])
            if visible != row.get("visible", True):
                row["visible"] = visible
                changed = True
        if changed:
            self._reflow(self.w, self.h)

    def _build_conditions(self, spec, values):
        """多条件编辑器：一行一条，右下角可以继续加。"""
        t = self.t
        self.cond_spec = spec
        self.conds = [dict(c) for c in (values.get("conditions") or [])]
        frame = tk.Frame(self.win, bg=BG)
        self.cond_frame = tk.Frame(frame, bg=BG)
        self.cond_frame.pack(fill="x")
        tk.Button(frame, text="＋ 添加条件", command=self._add_condition,
                  bd=0, relief="flat", bg=SOFT2, fg=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(10), "bold"),
                  padx=t.S(8), pady=t.S(2)).pack(anchor="w", pady=(t.S(4), 0))
        self._render_conditions()
        return frame

    def _render_conditions(self):
        t = self.t
        for child in self.cond_frame.winfo_children():
            child.destroy()
        if not self.conds:
            tk.Label(self.cond_frame, text="还没有条件，点下面按钮加", bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(10))).pack(anchor="w")
            return
        for i, cond in enumerate(self.conds):
            row = tk.Frame(self.cond_frame, bg=BG)
            row.pack(fill="x", pady=t.S(1))
            tk.Label(row, text="· " + self._cond_text(cond), bg=BG, fg=TEXT_MID,
                     font=(t.font_family, -t.S(11))).pack(side="left")
            tk.Button(row, text="删", command=lambda k=i: self._del_condition(k),
                      bd=0, relief="flat", bg=BG, fg=TEXT_FAINT, cursor="hand2",
                      highlightthickness=0, takefocus=0,
                      font=(t.font_family, -t.S(10))).pack(side="right")

    def _cond_text(self, cond):
        kind = cond.get("kind", "task")
        need = max(1, int(cond.get("need", 1) or 1))
        currency = self.page.data.system.get("currency", "币")
        if kind == "task":
            name = dict(self.cond_spec.get("task_options") or []).get(
                cond.get("task_id"), "（任务已删除）")
            return "完成任务「%s」×%d" % (name, need)
        if kind == "item":
            return "使用「%s」×%d" % (cond.get("item_name") or "?", need)
        if kind == "tutorial":
            return "完成所有新手任务"
        if kind == "wallet":
            return "%s达到 %d" % (currency, need)
        if kind == "today":
            return "今日完成 %d 个任务" % need
        if kind == "total":
            return "累计完成 %d 个任务" % need
        return "「%s」达到 %d 层" % (cond.get("attr_name") or "?", need)

    def _add_condition(self):
        dlg = ConditionDialog(self.page, self.cond_spec, self)
        if not dlg.result:
            return
        self.conds.append(dlg.result)
        self._render_conditions()
        self._grow_for_conditions()

    def _del_condition(self, index):
        if 0 <= index < len(self.conds):
            self.conds.pop(index)
        self._render_conditions()
        self._grow_for_conditions()

    def _grow_for_conditions(self):
        self._fit_height()

    # ---------------------------------------------------- 随机获得物品
    def _build_drops(self, spec, values):
        t = self.t
        self.drop_spec = spec
        self.drops_list = [dict(d) for d in (values.get(spec["key"]) or [])]
        frame = tk.Frame(self.win, bg=BG)
        self.drop_frame = tk.Frame(frame, bg=BG)
        self.drop_frame.pack(fill="x")
        tk.Button(frame, text="＋ 添加掉落", command=self._add_drop,
                  bd=0, relief="flat", bg=SOFT2, fg=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(10), "bold"),
                  padx=t.S(8), pady=t.S(2)).pack(anchor="w", pady=(t.S(4), 0))
        self._render_drops()
        return frame

    def _render_drops(self):
        t = self.t
        for child in self.drop_frame.winfo_children():
            child.destroy()
        if not self.drops_list:
            tk.Label(self.drop_frame,
                     text="还没有掉落。同一个物品可以加多次（数量/概率不同即可）",
                     bg=BG, fg=DIM, font=(t.font_family, -t.S(10))).pack(anchor="w")
            return
        for i, drop in enumerate(self.drops_list):
            fixed = bool(drop.get("fixed"))
            pct = float(drop.get("pct", 0) or 0)
            row = tk.Frame(self.drop_frame, bg=BG)
            row.pack(fill="x", pady=t.S(1))
            shown = (drop.get("name") or "").strip() or "货币"
            tk.Label(row, text="· %s ×%d" % (shown,
                                             int(drop.get("qty", 1) or 1)),
                     bg=BG, fg=TEXT_MID, width=10, anchor="w",
                     font=(t.font_family, -t.S(11))).pack(side="left")

            var = tk.StringVar(value="%.1f" % pct)
            entry = tk.Entry(row, textvariable=var, width=5, justify="center",
                             bd=0, relief="flat", bg=PANEL,
                             fg=ACCENT if fixed else TEXT_MID,
                             font=(t.font_family, -t.S(10), "bold"),
                             highlightthickness=1, highlightbackground=LINEC,
                             highlightcolor=ACCENT)
            entry.pack(side="left", padx=t.S(4))
            entry.bind("<Return>",
                       lambda e, k=i, v=var: self._commit_pct(k, v.get()))
            entry.bind("<FocusOut>",
                       lambda e, k=i, v=var: self._defer_pct(k, v))
            tk.Label(row, text="%", bg=BG, fg=DIM,
                     font=(t.font_family, -t.S(10))).pack(side="left")

            # 「固」：锁定这一条的概率，别人再怎么变都不动它
            fix_btn = tk.Button(row, text="固",
                                command=lambda k=i: self._toggle_fixed(k),
                                bd=0, relief="flat",
                                bg=ACCENT if fixed else SOFT,
                                fg="#ffffff" if fixed else "#6b6580",
                                cursor="hand2", highlightthickness=0,
                                takefocus=0, padx=t.S(6), pady=t.S(1),
                                font=(t.font_family, -t.S(9), "bold"))
            fix_btn.pack(side="right", padx=t.S(2))
            tk.Button(row, text="删", command=lambda k=i: self._del_drop(k),
                      bd=0, relief="flat", bg=BG, fg=TEXT_FAINT, cursor="hand2",
                      highlightthickness=0, takefocus=0,
                      font=(t.font_family, -t.S(10))).pack(side="right")

    def _defer_pct(self, index, var):
        try:
            value = var.get()
        except Exception:
            return
        try:
            self.win.after(10, lambda: self._commit_pct(index, value))
        except Exception:
            pass

    def _commit_pct(self, index, text):
        try:
            value = float(str(text).replace("%", "").strip())
        except (TypeError, ValueError):
            self._render_drops()
            return
        value = max(0.0, min(100.0, value))
        self.drops_list[index]["pct"] = value
        self._redistribute(protected=index)
        self._render_drops()

    def _toggle_fixed(self, index):
        drop = self.drops_list[index]
        drop["fixed"] = not bool(drop.get("fixed"))
        self._render_drops()

    def _redistribute(self, protected=None):
        """让总和回到 100%：固定项不动，其余按比例缩放。"""
        drops = self.drops_list
        if not drops:
            return
        fixed_idx = {i for i, d in enumerate(drops) if d.get("fixed")}
        if protected is not None:
            fixed_idx.add(protected)
        free = [i for i in range(len(drops)) if i not in fixed_idx]
        if not free:
            return
        fixed_sum = sum(float(drops[i].get("pct", 0) or 0) for i in fixed_idx)
        remain = 100.0 - fixed_sum
        cur = sum(float(drops[i].get("pct", 0) or 0) for i in free)
        if remain <= 0 or cur <= 0:
            share = max(0.0, remain) / len(free)
            for i in free:
                drops[i]["pct"] = share
        else:
            for i in free:
                drops[i]["pct"] = float(drops[i].get("pct", 0) or 0) * remain / cur
        last = free[-1]
        for d in drops:
            d["pct"] = round(max(0.0, float(d.get("pct", 0) or 0)), 1)
        total = sum(float(d.get("pct", 0) or 0) for d in drops)
        drops[last]["pct"] = round(
            max(0.0, float(drops[last].get("pct", 0) or 0) + (100.0 - total)), 1)

    def _drops_total(self):
        return sum(float(d.get("pct", 0) or 0) for d in self.drops_list)

    def _drops_valid(self):
        if not self.drops_list:
            return True
        return abs(self._drops_total() - 100.0) <= 0.15

    def _add_drop(self):
        spec = self.drop_spec
        options = []
        for o in (spec.get("options") or []):
            label = o.get("name") or ""
            value = label
            if spec.get("allow_currency") and not o.get("id"):
                value = ""          # 空名 = 直接给货币
            options.append((value, label))
        dlg = DropDialog(self.page, options, self,
                         allow_currency=bool(spec.get("allow_currency")))
        if not dlg.result:
            return
        self.drops_list.append(dlg.result)
        self._redistribute()
        self._render_drops()
        self._fit_height()

    def _del_drop(self, index):
        if 0 <= index < len(self.drops_list):
            self.drops_list.pop(index)
        self._redistribute()
        self._render_drops()
        self._fit_height()

    def _fit_height(self):
        """按当前折叠状态算高度，窗口跟着变。"""
        need_h = self.t.S(60) + sum(self._row_h(s) for s in self.specs) + self.t.S(56)
        need_h = max(self.t.S(190), need_h)
        if abs(need_h - self.h) > 2:
            self.h = need_h
            left, top, right, bottom = work_area()
            try:
                x = self.win.winfo_x()
                y = self.win.winfo_y()
            except Exception:
                x, y = left, top
            x = max(left, min(x, max(left, right - self.w)))
            y = max(top, min(y, max(top, bottom - self.h)))
            self.win.geometry("%dx%d+%d+%d" % (self.w, self.h, x, y))
        else:
            self._reflow(self.w, self.h)

    # ---------------------------------------------------- 折叠的奖励区
    def _is_collapsed(self, spec):
        return bool(spec.get("collapsed")) and self.collapsed.get(spec["key"]) \
            and spec["type"] in ("attrs", "items", "ranges")

    def _toggle_row(self, row):
        key = row["spec"]["key"]
        self.collapsed[key] = not self.collapsed.get(key, True)
        self._fit_height()

    @staticmethod
    def _num_of(var):
        try:
            return max(0, min(100, int(var.get())))
        except Exception:
            return 0

    def _collapsed_summary(self, spec):
        if spec["type"] == "attrs":
            parts = []
            for name, pair in self.attr_vars.items():
                plus = self._num_of(pair[0])
                minus = self._num_of(pair[1]) if len(pair) > 1 else 0
                if plus and minus:
                    parts.append("%s +%d/−%d" % (name, plus, minus))
                elif plus:
                    parts.append("%s +%d" % (name, plus))
                elif minus:
                    parts.append("%s −%d" % (name, minus))
            return "、".join(parts) if parts else "没设置，点这里展开"
        if spec["type"] == "ranges":
            parts = []
            for name, pair in self.range_vars.items():
                lo = self._num_of(pair[0])
                hi = self._num_of(pair[1])
                if hi or lo:
                    if hi < lo:
                        lo, hi = hi, lo
                    parts.append("%s +%d~%d" % (name, lo, hi))
            return "、".join(parts) if parts else "没设置，点这里展开"
        names = {o.get("id"): o.get("name") for o in (spec.get("options") or [])}
        parts = []
        for sid, var in self.item_qty.items():
            qty = self._num_of(var)
            if qty:
                parts.append("%s×%d" % (names.get(sid, "?"), qty))
        return "、".join(parts) if parts else "没选择，点这里展开"

    def _date_text(self, key):
        return self.dates.get(key) or "点这里选日期时间…"

    def _pick_date(self, key):
        dlg = CalendarPicker(self.app, self.dates.get(key, ""))
        if dlg.value:
            self.dates[key] = dlg.value
            try:
                self.vars[key + "__btn"].configure(text=dlg.value)
            except Exception:
                pass

    def _reflow(self, w, h):
        t = self.t
        self.w, self.h = w, h
        self.cv.coords(self.title_id, t.S(26), t.S(28))
        self.cv.coords(self._ok_id, w - t.S(26), h - t.S(24))
        self.cv.coords(self._cancel_id, w - t.S(96), h - t.S(24))
        y = t.S(60)
        inner = max(t.S(140), w - t.S(176))
        for row in self._rows:
            spec = row["spec"]
            if not row.get("visible", True):
                for key in ("label", "item", "hint", "sum", "mark"):
                    if row.get(key) is not None:
                        self.cv.itemconfigure(row[key], state="hidden")
                continue
            rh = self._row_h(spec)
            if row["label"] is None:
                row["label"] = self.cv.create_text(
                    t.S(26), y + t.S(17), anchor="w", text=spec["label"],
                    font=(t.font_family, -t.S(12)), fill=TEXT_MID)
            else:
                self.cv.coords(row["label"], t.S(26), y + t.S(17))
                self.cv.itemconfigure(row["label"], state="normal")

            # 折叠的奖励区：一行摘要，点摘要或三角展开；展开后三角变 ▾ 可再收起
            if spec["type"] in ("attrs", "items", "ranges") and spec.get("collapsed"):
                collapsed = self._is_collapsed(spec)
                mark = "▸" if collapsed else "▾"
                if row.get("mark") is None:
                    item = self.cv.create_text(
                        t.S(124), y + t.S(17), text=mark, fill="#7a7390",
                        font=(t.font_family, -t.S(11)))
                    self.cv.tag_bind(item, "<Button-1>",
                                     lambda e, r=row: self._toggle_row(r))
                    row["mark"] = item
                else:
                    self.cv.itemconfigure(row["mark"], text=mark, state="normal")
                    self.cv.coords(row["mark"], t.S(124), y + t.S(17))
                self.cv.tag_bind(row["label"], "<Button-1>",
                                 lambda e, r=row: self._toggle_row(r))
            elif row.get("mark") is not None:
                self.cv.itemconfigure(row["mark"], state="hidden")

            if self._is_collapsed(spec):
                for key in ("item", "hint"):
                    if row.get(key) is not None:
                        self.cv.itemconfigure(row[key], state="hidden")
                text = "▸ " + self._collapsed_summary(spec)
                if row.get("sum") is None:
                    item = self.cv.create_text(
                        t.S(150), y + t.S(17), anchor="w", text=text,
                        fill="#6b6580", font=(t.font_family, -t.S(11)))
                    self.cv.tag_bind(item, "<Button-1>",
                                     lambda e, r=row: self._toggle_row(r))
                    row["sum"] = item
                else:
                    self.cv.itemconfigure(row["sum"], text=text, state="normal")
                    self.cv.coords(row["sum"], t.S(150), y + t.S(17))
                self.cv.configure(cursor="hand2")
                y += rh
                continue
            if row.get("sum") is not None:
                self.cv.itemconfigure(row["sum"], state="hidden")

            if spec["type"] == "multiline":
                wh = rh - t.S(14)
            elif spec["type"] in ("attrs", "items", "select", "conditions",
                                  "ranges", "drops", "checks"):
                wh = rh - t.S(8)
            else:
                wh = t.S(30)
            if row["item"] is None:
                row["item"] = self.cv.create_window(
                    t.S(150), y + t.S(4), window=row["widget"], anchor="nw",
                    width=inner, height=wh)
            else:
                self.cv.coords(row["item"], t.S(150), y + t.S(4))
                self.cv.itemconfigure(row["item"], width=inner, height=wh,
                                      state="normal")
            if spec.get("hint"):
                if row["hint"] is None:
                    row["hint"] = self.cv.create_text(
                        t.S(150), y + t.S(38), anchor="w", text=spec["hint"],
                        fill=DIM, font=(t.font_family, -t.S(9)))
                else:
                    self.cv.coords(row["hint"], t.S(150), y + t.S(38))
                    self.cv.itemconfigure(row["hint"], state="normal")
            y += rh

    def _draw_grip(self):
        for item in self._grip:
            self.cv.delete(item)
        self._grip = []
        t = self.t
        for off in (t.S(9), t.S(15), t.S(21)):
            self._grip.append(self.cv.create_line(
                self.w - off - t.S(4), self.h - t.S(8),
                self.w - t.S(8), self.h - off - t.S(4),
                fill="#b3a8ca", width=max(1, t.S(1.4)), capstyle="round"))

    # ---------------------------------------------------------- 拖动 / 缩放
    def _on_press(self, event):
        t = self.t
        self._press = (event.x_root, event.y_root)
        self._geo = (self.win.winfo_x(), self.win.winfo_y(),
                     self.win.winfo_width(), self.win.winfo_height())
        if event.x >= self.w - t.S(self.GRIP) and event.y >= self.h - t.S(self.GRIP):
            self._mode = "resize"
            self.cv.configure(cursor="size_nw_se")
            self.cv.itemconfigure(self.bg_item, state="hidden")
            if self._bg_rect is not None:
                self.cv.delete(self._bg_rect)
            self._bg_rect = self.cv.create_rectangle(0, 0, self.w, self.h,
                                                     fill=BG, width=0)
            self.cv.tag_lower(self._bg_rect)
        elif event.y <= t.S(self.HEADER):
            self._mode = "move"
            self.cv.configure(cursor="fleur")
        else:
            self._mode = None

    def _on_motion(self, event):
        if not self._mode:
            return
        t = self.t
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        x, y, w, h = self._geo
        if self._mode == "move":
            left, top, right, bottom = work_area()
            nx = min(max(x + dx, left), max(left, right - w))
            ny = min(max(y + dy, top), max(top, bottom - h))
            self.win.geometry("+%d+%d" % (nx, ny))
        else:
            left, top, right, bottom = work_area()
            nw = int(min(max(w + dx, t.S(400)), right - left - t.S(40)))
            nh = int(min(max(h + dy, t.S(60) + sum(self._row_h(s) for s in self.specs)
                             + t.S(56)), bottom - top - t.S(40)))
            self.win.geometry("%dx%d" % (nw, nh))

    def _on_release(self, event):
        self._mode = None
        self.cv.configure(cursor="arrow")
        self._refresh_bg()

    def _on_configure(self, event):
        if event.width < 40 or event.height < 40:
            return
        self._reflow(event.width, event.height)
        self._draw_grip()
        if self._bg_rect is not None:
            self.cv.coords(self._bg_rect, 0, 0, self.w, self.h)
        if self._bg_job:
            try:
                self.win.after_cancel(self._bg_job)
            except Exception:
                pass
        self._bg_job = self.win.after(140, self._refresh_bg)

    def _refresh_bg(self):
        self._bg_job = None
        if self._bg_rect is not None:
            try:
                self.cv.delete(self._bg_rect)
            except Exception:
                pass
            self._bg_rect = None
        try:
            img = self.app.skin.flat_panel(self.w, self.h, BG, self.t.S(18))
            self._bg_img = img
            self.cv.itemconfigure(self.bg_item, image=img, state="normal")
            self.cv.tag_lower(self.bg_item)
        except Exception:
            self.cv.itemconfigure(self.bg_item, state="normal")

    # ---------------------------------------------------------- 结果
    def _check_all(self, key: str) -> None:
        """勾选表右上角的「全选」。"""
        for _name, (var, _cb) in (self.check_vars.get(key) or {}).items():
            var.set(True)

    def ok(self):
        if getattr(self, "drops_list", None) and not self._drops_valid():
            messagebox.showwarning(
                "概率不对",
                "概率总和不为 100%%（现在是 %.1f%%），无法生成。\n"
                "调一下各条的概率，或者点「固」先锁住某几条再调别的。"
                % self._drops_total(), parent=self.win)
            return
        data = {}
        for key, var in self.vars.items():
            if key.endswith("__btn"):
                continue
            data[key] = var.get()
        for key in self.number_keys:          # 数字框统一转成字符串，交给调用方解析
            try:
                data[key] = str(int(self.vars[key].get()))
            except Exception:
                data[key] = "0"
        for key, widget in self.texts.items():
            data[key] = widget.get("1.0", "end-1c")
        for key, val in self.dates.items():
            data[key] = val
        for key, vars_map in self.check_vars.items():
            data[key] = [name for name, (var, _cb) in vars_map.items() if var.get()]
        for key, (lb, options) in self.select_vars.items():
            sel = lb.curselection()
            if sel:
                data[key] = options[sel[0]][0]
            else:
                data[key] = options[0][0] if options else ""
        if self.attr_vars:
            def _num(var):
                try:
                    return max(0, min(100, int(var.get())))
                except Exception:
                    return 0
            data["reward_attrs"] = {n: _num(v[0]) for n, v in self.attr_vars.items()
                                    if _num(v[0])}
            data["penalty_attrs"] = {n: -_num(v[1]) for n, v in self.attr_vars.items()
                                     if _num(v[1])}
        if self.item_qty:
            data["reward_items"] = {sid: self._clamp_qty_value(v)
                                    for sid, v in self.item_qty.items()}
        if getattr(self, "conds", None) is not None:
            data["conditions"] = [dict(c) for c in self.conds]
        if getattr(self, "drops_list", None) is not None:
            key = (getattr(self, "drop_spec", None) or {}).get("key", "drops")
            data[key] = [dict(d) for d in self.drops_list]
        if self.range_vars:
            data["random_ranges"] = {
                name: [self._clamp_qty_value(pair[0]), self._clamp_qty_value(pair[1])]
                for name, pair in self.range_vars.items()
                if self._clamp_qty_value(pair[0]) or self._clamp_qty_value(pair[1])}
        self.result = data
        self._close()

    @staticmethod
    def _clamp_qty_value(var):
        try:
            return max(0, min(99, int(var.get())))
        except Exception:
            return 0

    def cancel(self):
        self.result = None
        self._close()

    def _close(self):
        global _FORM_DEPTH
        if getattr(self, "_closed", False):
            return
        self._closed = True
        try:
            self.win.destroy()
        except Exception:
            pass
        _FORM_DEPTH = max(0, _FORM_DEPTH - 1)
        if self.parent_form is not None:
            # 嵌套对话框：回到上层表单，别把页面顶到它前面
            self.parent_form.raise_self()
        elif _FORM_DEPTH == 0:
            page = getattr(self, "page", None)
            if page is not None:
                page.raise_page()

    def raise_self(self):
        try:
            if not self.win.winfo_exists():
                return
            self.win.attributes("-topmost", True)
            self.win.lift()
            self.win.attributes("-topmost", False)
        except Exception:
            pass


def load_thumb(path: str, max_px: int):
    """按最大边缩到 max_px 的 PhotoImage；读不了返回 None。"""
    try:
        img = tk.PhotoImage(file=path)
    except Exception:
        return None
    scale = max(img.width(), img.height()) / max(1, int(max_px))
    step = int(scale + 0.999)
    if step > 1:
        try:
            img = img.subsample(step)
        except Exception:
            return None
    return img


class ImageViewer:
    """双击缩略图：放到最大看。"""

    def __init__(self, app, path: str):
        t = app.theme
        self.win = tk.Toplevel(app.root)
        self.win.title("查看图片")
        self.win.configure(bg="#16141d")
        self.win.attributes("-topmost", True)
        left, top, right, bottom = work_area()
        try:
            img = tk.PhotoImage(file=path)
        except Exception:
            app.toast("这张图打不开了")
            self.win.destroy()
            return
        max_w = int((right - left) * 0.82)
        max_h = int((bottom - top) * 0.82)
        scale = max(img.width() / max(1, max_w), img.height() / max(1, max_h))
        step = max(1, int(scale + 0.999))
        if step > 1:
            try:
                img = img.subsample(step)
            except Exception:
                pass
        self._img = img
        cv = tk.Canvas(self.win, width=img.width(), height=img.height(),
                       bg="#16141d", highlightthickness=0, bd=0,
                       cursor="hand2")
        cv.pack()
        cv.create_image(0, 0, image=img, anchor="nw")
        cv.bind("<Button-1>", lambda e: self.win.destroy())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self.win.geometry("+%d+%d" % (left + (right - left - img.width()) // 2,
                                      top + (bottom - top - img.height()) // 2))


#: 便条编辑器收到的拖放：(编辑器, 路径列表)。窗口过程里只塞这里，主循环再处理
_PENDING_NOTE_DROPS: list = []
#: 系统页面收到的拖放：(页面, 路径列表)
_PENDING_PAGE_DROPS: list = []


class NoteEditor:
    """便条编辑器：文本 + 图片（拖放 / 选择 / 粘贴），双击缩略图放大。"""

    def __init__(self, page, title="写一条便条", text="", images=None,
                 note_file=None, section="想法", files=None):
        self.page = page
        self.app = page.app
        self.t = t = page.t
        self.data = page.data
        self.result = None
        self.note_file = note_file
        self.section = section or "想法"
        self.images = list(images or [])
        self.files = list(files or [])
        self.removed = []
        self.removed_files = []
        self._keep = []
        self.temp_dir = (self.data.note_images_dir(note_file) if note_file
                         else self.data.note_temp_dir())

        w, h = t.S(620), t.S(600)
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self._bg = self.app.skin.flat_panel(w, h, PANEL, t.S(16))
        cv = tk.Canvas(self.win, width=w, height=h, bg=t.key,
                       highlightthickness=0, bd=0)
        cv.pack()
        cv.create_image(0, 0, image=self._bg, anchor="nw")
        body = tk.Frame(self.win, bg=PANEL)
        body.place(x=t.S(20), y=t.S(16), width=w - t.S(40), height=h - t.S(32))

        head = tk.Frame(body, bg=PANEL)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=PANEL, fg=TEXT,
                 font=(t.font_family, -t.S(14), "bold")).pack(side="left")
        tk.Label(head, text="可直接粘贴文字/图片，或把图片或 pdf/docx 等文件拖进来",
                 bg=PANEL, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left", padx=t.S(10))

        # 属于哪个分区（放在标题右边那一块）
        secs = list(self.data.note_sections())
        if self.section and self.section not in secs:
            secs.insert(0, self.section)
        self.section_var = tk.StringVar(value=self.section or (secs[0] if secs else "想法"))
        picker = tk.Frame(head, bg=PANEL)
        picker.pack(side="right")
        tk.Label(picker, text="分区", bg=PANEL, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left", padx=(0, t.S(4)))
        om = tk.OptionMenu(picker, self.section_var, *secs)
        om.configure(bg=SOFT2, fg=ACCENT, activebackground="#e6ddf8",
                     activeforeground=ACCENT, bd=0, relief="flat",
                     highlightthickness=0, cursor="hand2", takefocus=0,
                     font=(t.font_family, -t.S(10), "bold"),
                     padx=t.S(6), pady=t.S(1))
        om["menu"].configure(bg=PANEL, fg=TEXT,
                             activebackground=ACCENT, activeforeground="#ffffff",
                             font=(t.font_family, -t.S(10)))
        om.pack(side="left")

        # 底部按钮行先占住最下面（这样加多少附件都不会把它挤出窗口）
        row = tk.Frame(body, bg=PANEL)
        row.pack(side="bottom", fill="x", pady=(t.S(6), 0))
        self._button(row, "＋ 添加图片…", self.pick_images, "ghost").pack(side="left")
        self._button(row, "粘贴图片", self.paste_image, "ghost").pack(
            side="left", padx=t.S(6))
        self._button(row, "＋ 添加附件…", self.pick_files, "ghost").pack(side="left")
        self._button(row, "取消", self.cancel, "ghost").pack(side="right")
        self._button(row, "确定", self.ok, "primary").pack(side="right",
                                                          padx=t.S(6))
        # 附件区（pdf / docx / zip … 之类的普通文件）
        self.files_row = tk.Frame(body, bg=PANEL)
        self.files_row.pack(side="bottom", fill="x", pady=(0, t.S(6)))
        self.files_strip = tk.Frame(self.files_row, bg=PANEL)
        self.files_strip.pack(side="left", fill="x", expand=True)

        box = tk.Frame(body, bg=PANEL)
        box.pack(fill="both", expand=True, pady=(t.S(8), t.S(6)))
        self.text = tk.Text(box, bd=0, relief="flat", bg=SOFT, fg=TEXT,
                            wrap="char", font=(t.font_family, -t.S(12)),
                            highlightthickness=1,
                            highlightbackground=LINEC,
                            highlightcolor=ACCENT, padx=t.S(10), pady=t.S(8),
                            undo=True, insertbackground=TEXT)
        self.text.pack(side="left", fill="both", expand=True)
        vsb = tk.Scrollbar(box, command=self.text.yview, width=12, bd=0)
        vsb.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=vsb.set)
        if text:
            self.text.insert("1.0", text)

        # 图片区
        self.strip = tk.Frame(body, bg=PANEL, height=t.S(96))
        self.strip.pack(side="bottom", fill="x", pady=(0, t.S(6)))
        self.strip.pack_propagate(False)

        self.win.bind("<Escape>", lambda e: self.cancel())
        self.text.bind("<Control-v>", self._on_paste)
        self.text.bind("<Control-V>", self._on_paste)
        self.win.bind("<Control-v>", self._on_paste)
        self.win.bind("<Control-V>", self._on_paste)
        self._catchers = []
        self._drop_job = None
        self._drag_from = None
        self._poll_drops()
        self._render_images()
        self._render_files()
        self._bind_drag(cv, body, head, self.strip, self.files_row)
        left, top, right, bottom = work_area()
        self.win.geometry("%dx%d+%d+%d" % (
            w, h, left + (right - left - w) // 2,
            top + (bottom - top - h) // 2))
        self.win.deiconify()
        self.win.lift()
        # 窗口映射出来以后才能拿到 wm frame —— WM_DROPFILES 是发到那层包装窗口的，
        # 只挂 Tk 的子窗口收不到（这是之前"拖图片进来没反应"的原因）。
        self.win.update_idletasks()
        self._install_drop_targets()
        self.win.focus_force()
        self.text.focus_set()
        self.app.root.wait_window(self.win)

    def _install_drop_targets(self) -> None:
        targets = []
        try:
            frame = int(self.win.wm_frame(), 16)
        except Exception:
            frame = 0
        if frame:
            targets.append(frame)
        try:
            targets.append(self.win.winfo_id())
        except Exception:
            pass
        try:
            targets.append(self.text.winfo_id())
        except Exception:
            pass
        seen = set()
        for hwnd in targets:
            if not hwnd or hwnd in seen:
                continue
            seen.add(hwnd)
            try:
                self._catchers.append(
                    DropCatcher(hwnd=hwnd, callback=self._on_drop))
            except Exception:
                pass

    # ---------------------------------------------------------- 小工具
    def _bind_drag(self, *widgets):
        """按住这些地方（标题、空白、图片/附件条）就能拖整个窗口。"""
        for widget in widgets:
            if widget is None:
                continue
            widget.bind("<Button-1>", self._drag_press, add="+")
            widget.bind("<B1-Motion>", self._drag_motion, add="+")
            widget.bind("<ButtonRelease-1>", self._drag_release, add="+")
            for child in widget.winfo_children():
                # 只给"死"控件（Label/Frame）加，按钮和输入框不加，免得抢点击
                if child.winfo_class() in ("Label", "Frame"):
                    self._bind_drag(child)

    def _drag_press(self, event):
        self._drag_from = (event.x_root - self.win.winfo_x(),
                           event.y_root - self.win.winfo_y())

    def _drag_motion(self, event):
        if not self._drag_from:
            return
        self.win.geometry("+%d+%d" % (event.x_root - self._drag_from[0],
                                      event.y_root - self._drag_from[1]))

    def _drag_release(self, _event=None):
        self._drag_from = None

    def _button(self, parent, text, command, kind="ghost"):
        t = self.t
        colors = {"primary": (ACCENT, "#ffffff"), "ghost": (SOFT2, TEXT_MID)}
        bg, fg = colors.get(kind, colors["ghost"])
        return tk.Button(parent, text=text, command=command, bd=0, relief="flat",
                         bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                         cursor="hand2", highlightthickness=0, takefocus=0,
                         padx=t.S(12), pady=t.S(4),
                         font=(t.font_family, -t.S(11), "bold"))

    # ---------------------------------------------------------- 图片
    def _render_images(self):
        for child in self.strip.winfo_children():
            child.destroy()
        self._keep = []
        if not self.images:
            tk.Label(self.strip, text="还没有图片：拖进来、粘贴或点「添加图片」",
                     bg=PANEL, fg=TEXT_FAINT,
                     font=(self.t.font_family, -self.t.S(10))).pack(pady=self.t.S(20))
            return
        for path in self.images:
            thumb = load_thumb(path, self.t.S(84))
            if thumb is None:
                continue
            self._keep.append(thumb)
            cell = tk.Frame(self.strip, bg=PANEL)
            cell.pack(side="left", padx=(0, self.t.S(8)), pady=self.t.S(4))
            lbl = tk.Label(cell, image=thumb, bg=SOFT2, cursor="hand2",
                           bd=0)
            lbl.pack()
            lbl.bind("<Double-Button-1>",
                     lambda e, p=path: ImageViewer(self.app, p))
            lbl.bind("<Button-3>", lambda e, p=path: self._image_menu(e, p))
            closing = tk.Label(cell, text="✕", bg=SOFT2, fg=TEXT_FAINT,
                               cursor="hand2",
                               font=(self.t.font_family, -self.t.S(9)))
            closing.place(relx=1.0, y=0, anchor="ne")
            closing.bind("<Button-1>", lambda e, p=path: self.remove_image(p))

    def remove_image(self, path):
        if path in self.images:
            self.images.remove(path)
            self.removed.append(path)
        self._render_images()

    def _image_menu(self, event, path):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="查看大图",
                         command=lambda: ImageViewer(self.app, path))
        menu.add_command(label="复制图片", command=lambda: self.copy_image(path))
        menu.add_command(label="复制图片路径",
                         command=lambda: self.copy_path(path))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def copy_image(self, path):
        if noteimg.copy_png_to_clipboard(path):
            self.app.toast("图片已复制，去别处 Ctrl+V 粘贴")
        else:
            self.app.toast("复制失败了")

    def copy_path(self, path):
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(path)
            self.app.toast("路径已复制")
        except Exception:
            self.app.toast("复制失败了")

    def pick_images(self):
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(
            parent=self.win, title="选图片",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                       ("所有文件", "*.*")])
        for path in paths or ():
            self._add_file(path)

    # ---------------------------------------------------------- 附件
    def _render_files(self):
        for child in self.files_strip.winfo_children():
            child.destroy()
        t = self.t
        if not self.files:
            tk.Label(self.files_strip, text="（可以拖 pdf / docx / zip 等文件进来当附件）",
                     bg=PANEL, fg=TEXT_FAINT,
                     font=(t.font_family, -t.S(9))).pack(side="left")
            return
        for path in self.files:
            chip = tk.Frame(self.files_strip, bg=SOFT2, highlightthickness=1,
                            highlightbackground=LINEC)
            chip.pack(side="left", padx=(0, t.S(6)), pady=t.S(2))
            name = os.path.basename(path)
            size = ""
            try:
                size = _human_size(os.path.getsize(path))
            except Exception:
                pass
            lbl = tk.Label(chip, text="📎 " + name + ("  " + size if size else ""),
                           bg=SOFT2, fg=TEXT_MID, cursor="hand2",
                           font=(t.font_family, -t.S(9)))
            lbl.pack(side="left", padx=(t.S(6), t.S(2)), pady=t.S(2))
            lbl.bind("<Button-1>", lambda e, p=path: self.open_attachment(p))
            lbl.bind("<Button-3>", lambda e, p=path: self._file_menu(e, p))
            closing = tk.Label(chip, text="✕", bg=SOFT2, fg=TEXT_FAINT,
                               cursor="hand2", font=(t.font_family, -t.S(9)))
            closing.pack(side="left", padx=(0, t.S(5)))
            closing.bind("<Button-1>", lambda e, p=path: self.remove_attachment(p))

    def _file_menu(self, event, path):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="打开", command=lambda: self.open_attachment(path))
        menu.add_command(label="复制文件路径",
                         command=lambda: self.copy_path(path))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_attachment(self, path):
        try:
            os.startfile(path)
        except Exception:
            self.app.toast("打不开这个文件")

    def remove_attachment(self, path):
        if path in self.files:
            self.files.remove(path)
            self.removed_files.append(path)
        self._render_files()

    def pick_files(self):
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(parent=self.win, title="选附件",
                                            filetypes=[("所有文件", "*.*")])
        added = 0
        for path in paths or ():
            if self._add_attachment(path):
                added += 1
        if added:
            self.app.toast("加了 %d 个附件" % added)

    def _add_attachment(self, path):
        if not path or not os.path.isfile(path):
            return False
        dst = os.path.join(self.temp_dir, os.path.basename(path))
        try:
            os.makedirs(self.temp_dir, exist_ok=True)
            if os.path.abspath(path) != os.path.abspath(dst):
                shutil.copy2(path, dst)
        except Exception:
            self.app.toast("这个文件复制不进来")
            return False
        self.files.append(dst)
        self._render_files()
        return True

    def _add_file(self, path):
        """图片进图片区，其它文件（pdf/docx/zip…）当附件。"""
        if not path or not os.path.isfile(path):
            return False
        if not noteimg.is_image(path):
            return self._add_attachment(path)
        name = noteimg.import_image(path, self.temp_dir)
        if not name:
            self.app.toast("这张图读不出来")
            return False
        self.images.append(os.path.join(self.temp_dir, name))
        self._render_images()
        return True

    def _on_drop(self, paths, point):
        """窗口过程里被回调：这里绝对不能调 Tk（会崩），只往纯 Python 队列里塞。"""
        try:
            _PENDING_NOTE_DROPS.append((self, list(paths or [])))
        except Exception:
            pass

    def _poll_drops(self):
        self._drop_job = None
        try:
            i = 0
            while i < len(_PENDING_NOTE_DROPS):
                editor, paths = _PENDING_NOTE_DROPS[i]
                if editor is self:
                    _PENDING_NOTE_DROPS.pop(i)
                    self._apply_drop(paths)
                else:
                    i += 1
        except Exception:
            pass
        try:
            self._drop_job = self.win.after(120, self._poll_drops)
        except Exception:
            self._drop_job = None

    def _apply_drop(self, paths):
        added_img = added_file = 0
        for path in paths or ():
            try:
                before_i, before_f = len(self.images), len(self.files)
                if self._add_file(path):
                    if len(self.images) > before_i:
                        added_img += 1
                    elif len(self.files) > before_f:
                        added_file += 1
            except Exception:
                pass
        bits = []
        if added_img:
            bits.append("%d 张图片" % added_img)
        if added_file:
            bits.append("%d 个附件" % added_file)
        if bits:
            self.app.toast("加了 " + "、".join(bits))
        try:
            self.win.lift()
        except Exception:
            pass

    def paste_image(self):
        """从剪贴板贴一张图；没有就给个明确提示。"""
        name = noteimg.save_clipboard_png(self.temp_dir)
        if not name:
            self.app.toast("剪贴板里没有图片（先截图或复制一张图）")
            return False
        self.images.append(os.path.join(self.temp_dir, name))
        self._render_images()
        self.app.toast("粘贴了一张图片")
        return True

    def _on_paste(self, event=None):
        if self.paste_image():
            return "break"
        return None            # 剪贴板里是文字，交给 Tk 自己粘贴

    # ---------------------------------------------------------- 保存
    def ok(self):
        text = self.text.get("1.0", "end").strip()
        if not text and not self.images and not self.files:
            self.app.toast("空便条就不存了")
            return
        self.result = {"text": text, "images": list(self.images),
                       "files": list(self.files),
                       "section": self.section_var.get() or self.section}
        self._close()

    def cancel(self):
        self.result = None
        temp = self.data.note_temp_dir()
        for path in list(self.images) + list(self.files):
            if path.startswith(temp):
                try:
                    os.remove(path)
                except Exception:
                    pass
        self._close()

    def _close(self):
        job, self._drop_job = getattr(self, "_drop_job", None), None
        if job is not None:
            try:
                self.win.after_cancel(job)
            except Exception:
                pass
        try:
            self.win.destroy()
        except Exception:
            pass


def history_category(entry: dict) -> str:
    """给一条记录归类：shop 兑换/回收、item 物品使用、task 任务相关、other 其它。

    签到、属性升层也算在「任」里（它们都是任务体系的产物）。
    """
    text = str(entry.get("text") or "")
    if "兑换" in text or "回收" in text:
        return "shop"
    if "使用" in text:
        return "item"
    if ("任务" in text or "签到" in text or "属性" in text
            or "升级" in text):
        return "task"
    return "other"


class SectionPicker:
    """选便条分区的小窗（模态，`wait_window` 等到选完）。"""

    def __init__(self, app, sections, title="写到哪个分区？"):
        self.value = ""
        t = app.theme
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=LINEC)
        box = tk.Frame(self.win, bg=CARD)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(box, text=title, bg=CARD, fg=TEXT,
                 font=(t.font_family, -t.S(12), "bold")).pack(
            anchor="w", padx=t.S(14), pady=(t.S(10), t.S(6)))
        for name in sections:
            b = tk.Button(box, text=name, command=lambda n=name: self._pick(n),
                          bd=0, relief="flat", bg=SOFT2, fg=TEXT_MID,
                          activebackground=ACCENT_SOFT, activeforeground=TEXT,
                          font=(t.font_family, -t.S(12)), anchor="w",
                          padx=t.S(12), pady=t.S(5), cursor="hand2",
                          highlightthickness=0)
            b.pack(fill="x", padx=t.S(14), pady=t.S(2))
        tk.Button(box, text="取消", command=self._pick, bd=0, relief="flat",
                  bg=CARD, fg=DIM, font=(t.font_family, -t.S(11)),
                  cursor="hand2", highlightthickness=0,
                  padx=t.S(12), pady=t.S(4)).pack(anchor="e", padx=t.S(10),
                                                  pady=(t.S(4), t.S(8)))
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        try:
            x = app.root.winfo_pointerx() - w // 2
            y = app.root.winfo_pointery() - h // 2
        except Exception:
            x = y = 200
        left, top, right, bottom = work_area()
        x = min(max(x, left + t.S(6)), max(left + t.S(6), right - w - t.S(6)))
        y = min(max(y, top + t.S(6)), max(top + t.S(6), bottom - h - t.S(6)))
        self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.win.bind("<Escape>", lambda e: self._pick())
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.grab_set()
        except Exception:
            pass
        self.win.wait_window(self.win)

    def _pick(self, name: str = ""):
        self.value = name
        try:
            self.win.grab_release()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass


class NoteSectionPanel:
    """分区面板（便条 / 商店通用）：可拖动的小窗，能点选、新增/删除，还能拖动排序。

    之前分区一多，顶部那排按钮会被挤出窗口，新建的分区根本看不到 —— 分区超过
    一行时点「展开 ▾」就打开这个面板。kind: "notes" / "shop"。
    """

    def __init__(self, page, kind: str = "notes"):
        self.page = page
        self.app = page.app
        self.t = t = page.t
        self.data = page.data
        self.kind = "shop" if kind == "shop" else "notes"
        self.tab = "shop" if self.kind == "shop" else "notes"
        self.title_text = "商品分类" if self.kind == "shop" else "便条分区"
        self.hint_text = ("点一行切换分类；按住 ⋮⋮ 上下拖可以换顺序"
                          if self.kind == "shop"
                          else i18n.T("点一行切换分区；按住 ⋮⋮ 上下拖可以换顺序"))
        self._rows = []
        self._drag = None
        self._target = None

        w, h = t.S(300), t.S(430)
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=LINEC)
        outer = tk.Frame(self.win, bg=CARD)
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(outer, bg=CARD)
        head.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(4)))
        title = tk.Label(head, text=self.title_text, bg=CARD, fg=TEXT,
                         font=(t.font_family, -t.S(13), "bold"))
        title.pack(side="left")
        close = tk.Label(head, text="✕", bg=CARD, fg=DIM, cursor="hand2",
                         font=(t.font_family, -t.S(12)))
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.close())
        for widget in (head, title):
            widget.bind("<Button-1>", self._drag_press)
            widget.bind("<B1-Motion>", self._drag_move)

        hint = tk.Label(outer, text=self.hint_text,
                        bg=CARD, fg=TEXT_FAINT,
                        font=(t.font_family, -t.S(9)))
        hint.pack(anchor="w", padx=t.S(14))

        self.scroll = ScrollFrame(outer, CARD)
        self.scroll.pack(fill="both", expand=True,
                         padx=t.S(10), pady=(t.S(6), t.S(4)))

        add = tk.Frame(outer, bg=CARD)
        add.pack(fill="x", padx=t.S(14), pady=(0, t.S(10)))
        self.var = tk.StringVar()
        entry = tk.Entry(add, textvariable=self.var, bd=0, relief="flat",
                         bg=SOFT2, fg=TEXT, insertbackground=TEXT,
                         font=(t.font_family, -t.S(11)),
                         highlightthickness=1, highlightbackground=LINEC,
                         highlightcolor=ACCENT)
        entry.pack(side="left", fill="x", expand=True, ipady=t.S(3))
        self.entry = entry
        tk.Button(add, text="＋ 新增", command=self.add, bd=0, relief="flat",
                  bg=ACCENT, fg="#ffffff", activebackground=SOFT2,
                  activeforeground=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(10), "bold"),
                  padx=t.S(10), pady=t.S(3)).pack(side="left", padx=(t.S(6), 0))

        self.win.bind("<Return>", lambda e: self.add())
        self.win.bind("<Escape>", lambda e: self.close())
        self.refresh()
        self.win.geometry("%dx%d" % (w, h))
        self.win.update_idletasks()
        try:
            x = page.win.winfo_rootx() + page.win.winfo_width() - w - t.S(30)
            y = page.win.winfo_rooty() + t.S(84)
        except Exception:
            x = y = 200
        left, top, right, bottom = work_area()
        x = max(left + t.S(6), min(x, right - w - t.S(6)))
        y = max(top + t.S(6), min(y, bottom - h - t.S(6)))
        self.win.geometry("+%d+%d" % (x, y))
        self.win.deiconify()
        self.win.lift()
        try:
            self.entry.focus_force()
        except Exception:
            pass

    # ---------------------------------------------------------- 拖动面板
    def _drag_press(self, event):
        self._win_drag = (event.x_root - self.win.winfo_x(),
                          event.y_root - self.win.winfo_y())

    def _drag_move(self, event):
        start = getattr(self, "_win_drag", None)
        if not start:
            return
        self.win.geometry("+%d+%d" % (event.x_root - start[0],
                                      event.y_root - start[1]))

    # ---------------------------------------------------------- 列表
    def _sections(self):
        if self.kind == "shop":
            return self.data.shop_categories()
        return self.data.note_sections()

    def _counts(self):
        counts = {}
        if self.kind == "shop":
            for item in self.data.shop():
                key = item.get("category") or ""
                counts[key] = counts.get(key, 0) + 1
        else:
            for note in self.data.list_notes():
                key = note["section"]
                counts[key] = counts.get(key, 0) + 1
        return counts

    def _current(self):
        if self.kind == "shop":
            return getattr(self.page, "shop_filter", "all")
        return getattr(self.page, "note_filter", "all")

    def refresh(self):
        for child in self.scroll.inner.winfo_children():
            child.destroy()
        self._rows = []
        sections = self._sections()
        counts = self._counts()
        current = self._current()

        # 第一行永远是「全部」
        self._make_row("all", "全部", sum(counts.values()),
                       current == "all", False, 0)
        for i, name in enumerate(sections, start=1):
            self._make_row(name, name, counts.get(name, 0),
                           current == name, True, i)
        self.scroll.bind_wheel(self.scroll.inner)

    def _make_row(self, key, label, count, active, draggable, index):
        t = self.t
        active_bg = ACCENT_SOFT
        row = tk.Frame(self.scroll.inner, bg=active_bg if active else CARD)
        row.pack(fill="x", pady=t.S(2))
        # 拖动手把
        if draggable:
            handle = tk.Label(row, text="⋮⋮", bg=row["bg"], fg=TEXT_FAINT,
                              cursor="fleur",
                              font=(t.font_family, -t.S(11)))
            handle.pack(side="left", padx=(t.S(4), t.S(2)))
            handle.bind("<Button-1>",
                        lambda e, n=key: self._row_drag_start(n, e))
            handle.bind("<B1-Motion>", self._row_drag_move)
            handle.bind("<ButtonRelease-1>", self._row_drag_end)
        else:
            tk.Label(row, text="  ", bg=row["bg"], width=2).pack(side="left")
        name = tk.Label(row, text="%s  %d" % (label, count), bg=row["bg"],
                        fg=ACCENT if active else TEXT_MID, cursor="hand2",
                        anchor="w", font=(t.font_family, -t.S(11),
                                          "bold" if active else "normal"))
        name.pack(side="left", fill="x", expand=True, pady=t.S(4))
        name.bind("<Button-1>", lambda e, k=key: self.pick(k))
        if draggable:
            dele = tk.Label(row, text="✕", bg=row["bg"], fg=TEXT_FAINT,
                            cursor="hand2", font=(t.font_family, -t.S(10)))
            dele.pack(side="right", padx=t.S(6))
            dele.bind("<Button-1>", lambda e, n=key: self.delete(n))
            menu_btn = tk.Label(row, text="⋯", bg=row["bg"], fg=TEXT_FAINT,
                                cursor="hand2",
                                font=(t.font_family, -t.S(11)))
            menu_btn.pack(side="right", padx=t.S(2))
            menu_btn.bind("<Button-1>", lambda e, n=key: self.rename(n))
        self._rows.append({"key": key, "row": row, "draggable": draggable,
                           "index": index})

    # ---------------------------------------------------------- 行拖动排序
    def _row_drag_start(self, name, event):
        self._row_drag = name
        self._row_target = None
        try:
            event.widget.configure(cursor="fleur")
        except Exception:
            pass

    def _row_drag_move(self, event):
        if not getattr(self, "_row_drag", None):
            return
        target = self._row_at(event.y_root)
        if target == getattr(self, "_row_target", None):
            return
        self._row_target = target
        for item in self._rows:
            row = item["row"]
            if not item["draggable"]:
                continue
            mark = item["key"] == target
            try:
                row.configure(bg=SOFT2 if mark else CARD)
                for child in row.winfo_children():
                    child.configure(bg=row["bg"])
            except Exception:
                pass

    def _row_drag_end(self, _event=None):
        name, target = getattr(self, "_row_drag", None), getattr(
            self, "_row_target", None)
        self._row_drag = None
        self._row_target = None
        if not name or not target or name == target:
            self.refresh()
            return
        if self.data.move_section(self.kind, name, target):
            self.page.show(self.tab)
        self.refresh()

    def _row_at(self, y):
        for item in self._rows:
            if not item["draggable"]:
                continue
            row = item["row"]
            try:
                top = row.winfo_rooty()
                height = row.winfo_height()
            except Exception:
                continue
            if top <= y <= top + height:
                return item["key"]
        return None

    # ---------------------------------------------------------- 操作
    def pick(self, key):
        if self.kind == "shop":
            self.page.set_shop_filter(key)
        else:
            self.page.set_note_filter(key)
        self.close()

    def add(self):
        name = (self.var.get() or "").strip()
        if not name:
            self.app.toast("先起个名字")
            return
        if self.kind == "shop":
            ok = self.data.add_shop_section(name)
        else:
            ok = self.data.add_note_section(name)
        if not ok:
            self.app.toast("这个名字已经有了")
            return
        self.var.set("")
        if self.kind == "shop":
            self.page.shop_filter = name
        else:
            self.page.note_filter = name
        self.page.show(self.tab)
        self.refresh()
        self.app.toast("已新建%s「%s」" % ("分类" if self.kind == "shop" else "分区",
                                          name))

    def delete(self, name):
        label = "分类" if self.kind == "shop" else "分区"
        thing = "商品" if self.kind == "shop" else "便条"
        if not messagebox.askokcancel(
                "删除" + label,
                "删掉「%s」？里面的%s会移到第一个%s，不会丢。"
                % (name, thing, label)):
            return
        if self.kind == "shop":
            ok = self.data.del_shop_section(name)
        else:
            ok = self.data.del_note_section(name)
        if not ok:
            self.app.toast("至少得留一个" + label)
            return
        attr = "shop_filter" if self.kind == "shop" else "note_filter"
        if getattr(self.page, attr, "all") == name:
            setattr(self.page, attr, "all")
        self.page.show(self.tab)
        self.refresh()

    def rename(self, name):
        if self.kind == "shop":
            self.page.rename_shop_section(name)
        else:
            self.page.rename_section(name)
        self.refresh()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        attr = ("_shop_panel" if self.kind == "shop" else "_section_panel")
        try:
            if getattr(self.page, attr, None) is self:
                setattr(self.page, attr, None)
        except Exception:
            pass


def _attr_display(name: str) -> str:
    """属性名在界面上的写法（"*" = 全部属性）。"""
    return "全部属性" if (name or "").strip() == "*" else (name or "")


def _ellipsis(text: str, font, max_px: int) -> str:
    """按像素宽度把一句话截断成 "……"，避免长文本把右边的按钮挤掉。"""
    if not text:
        return ""
    try:
        if font.measure(text) <= max_px:
            return text
        cut = text
        while cut and font.measure(cut + "…") > max_px:
            cut = cut[:-1]
        return (cut + "…") if cut else "…"
    except Exception:
        return text


def _fmt_pct(value) -> str:
    """概率显示：50 -> 50，12.5 -> 12.5。"""
    try:
        v = float(value)
    except Exception:
        return "0"
    if abs(v - round(v)) < 0.05:
        return str(int(round(v)))
    return ("%.1f" % v)


class PickListDialog:
    """从一串名字里挑一个（模态，带滚动，末尾一行「自定义…」）。"""

    CUSTOM = "＋ 自定义…"

    def __init__(self, app, title: str, options: list):
        self.value = ""
        t = app.theme
        w, h = t.S(320), t.S(420)
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=LINEC)
        outer = tk.Frame(self.win, bg=CARD)
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        head = tk.Frame(outer, bg=CARD)
        head.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(4)))
        tk.Label(head, text=title, bg=CARD, fg=TEXT,
                 font=(t.font_family, -t.S(12), "bold")).pack(side="left")
        close = tk.Label(head, text="✕", bg=CARD, fg=DIM, cursor="hand2",
                         font=(t.font_family, -t.S(11)))
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self._pick())
        self._drag = None
        for widget in (head,):
            widget.bind("<Button-1>", self._press)
            widget.bind("<B1-Motion>", self._motion)

        scroll = ScrollFrame(outer, CARD)
        scroll.pack(fill="both", expand=True, padx=t.S(8), pady=(0, t.S(10)))
        if not options:
            tk.Label(scroll.inner, text="（没有可选的）", bg=CARD, fg=DIM,
                     font=(t.font_family, -t.S(11))).pack(pady=t.S(16))
        for name in options:
            custom = name == self.CUSTOM
            b = tk.Button(scroll.inner, text=name,
                          command=lambda n=name: self._pick(n),
                          bd=0, relief="flat",
                          bg=CARD if not custom else SOFT2,
                          fg=ACCENT if custom else TEXT_MID,
                          activebackground=ACCENT_SOFT, activeforeground=TEXT,
                          font=(t.font_family, -t.S(11)), anchor="w",
                          padx=t.S(10), pady=t.S(5), cursor="hand2",
                          highlightthickness=0)
            b.pack(fill="x", pady=t.S(1))
        scroll.bind_wheel(scroll.inner)

        left, top, right, bottom = work_area()
        self.win.geometry("%dx%d+%d+%d" % (
            w, h, left + (right - left - w) // 2,
            top + (bottom - top - h) // 2))
        self.win.bind("<Escape>", lambda e: self._pick())
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.grab_set()
        except Exception:
            pass
        app.root.wait_window(self.win)

    def _press(self, event):
        self._drag = (event.x_root - self.win.winfo_x(),
                      event.y_root - self.win.winfo_y())

    def _motion(self, event):
        if not self._drag:
            return
        self.win.geometry("+%d+%d" % (event.x_root - self._drag[0],
                                      event.y_root - self._drag[1]))

    def _pick(self, name: str = ""):
        self.value = name
        try:
            self.win.grab_release()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass


class AutoRewardDialog:
    """编辑一个「自动分配奖励」等级：物品概率 / 属性区间 / 货币区间。"""

    ALL_ATTRS = "全部属性（按任务上勾选的）"

    def __init__(self, page, level: dict):
        self.page = page
        self.app = page.app
        self.t = t = page.t
        self.data = page.data
        self.level = dict(level)
        self.result = None
        self.item_rows = []       # [(name, qty_var, pct_var, frame)]
        self.attr_rows = []       # [(name, lo_var, hi_var, frame)] 完成时
        self.attr_rows_fail = []  # 失败时
        self._win_drag = None

        w, h = t.S(540), t.S(600)
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=LINEC)
        outer = tk.Frame(self.win, bg=CARD)
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(outer, bg=CARD)
        head.pack(fill="x", padx=t.S(16), pady=(t.S(12), t.S(4)))
        title_text = (("Reward level · " + i18n.T(level.get("name", "")))
                      if i18n.is_english()
                      else ("奖励等级 · %s" % level.get("name", "")))
        title = tk.Label(head, text=title_text,
                         bg=CARD, fg=TEXT,
                         font=(t.font_family, -t.S(14), "bold"))
        title.pack(side="left")
        close = tk.Label(head, text="✕", bg=CARD, fg=DIM, cursor="hand2",
                         font=(t.font_family, -t.S(12)))
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.cancel())
        for widget in (head, title):
            widget.bind("<Button-1>", self._drag_press)
            widget.bind("<B1-Motion>", self._drag_move)

        # 名称
        nrow = tk.Frame(outer, bg=CARD)
        nrow.pack(fill="x", padx=t.S(16), pady=(0, t.S(6)))
        tk.Label(nrow, text="等级名", bg=CARD, fg=TEXT_MID,
                 font=(t.font_family, -t.S(11))).pack(side="left",
                                                      padx=(0, t.S(8)))
        self.name_var = tk.StringVar(value=level.get("name", ""))
        self._entry(nrow, self.name_var, width=18).pack(side="left")

        body = ScrollFrame(outer, CARD)
        body.pack(fill="both", expand=True, padx=t.S(10), pady=(0, t.S(6)))

        # 物品
        self._section(body.inner, "奖励物品（每件按自己的概率独立判定，可以同时中好几个）")
        self.items_box = tk.Frame(body.inner, bg=CARD)
        self.items_box.pack(fill="x", padx=t.S(6))
        self._button(body.inner, "＋ 添加物品", lambda: self.add_item()).pack(
            anchor="w", padx=t.S(6), pady=(t.S(2), t.S(10)))

        # 属性 · 完成时
        self._section(body.inner, "属性 · 完成时（在区间里随机取一个数）")
        self.attrs_box = tk.Frame(body.inner, bg=CARD)
        self.attrs_box.pack(fill="x", padx=t.S(6))
        self._button(body.inner, "＋ 添加属性", lambda: self.add_attr(False)).pack(
            anchor="w", padx=t.S(6), pady=(t.S(2), t.S(10)))

        # 属性 · 失败时
        self._section(body.inner, "属性 · 失败时（在区间里随机取一个数，负数 = 扣经验）")
        self.attrs_fail_box = tk.Frame(body.inner, bg=CARD)
        self.attrs_fail_box.pack(fill="x", padx=t.S(6))
        self._button(body.inner, "＋ 添加失败属性",
                     lambda: self.add_attr(True)).pack(
            anchor="w", padx=t.S(6), pady=(t.S(2), t.S(10)))

        # 货币 · 完成 / 失败 两行
        self._section(body.inner, "货币 · 完成时（区间里随机取一个数）")
        wrow = tk.Frame(body.inner, bg=CARD)
        wrow.pack(fill="x", padx=t.S(6), pady=(0, t.S(8)))
        wlo, whi = self.data._range_pair(*(level.get("wallet") or [0, 0]))
        self.wallet_lo = tk.StringVar(value=str(wlo))
        self.whi_var = tk.StringVar(value=str(whi))
        tk.Label(wrow, text="从", bg=CARD, fg=TEXT_MID,
                 font=(t.font_family, -t.S(10))).pack(side="left")
        self._entry(wrow, self.wallet_lo, width=6).pack(side="left",
                                                        padx=t.S(4))
        tk.Label(wrow, text="到", bg=CARD, fg=TEXT_MID,
                 font=(t.font_family, -t.S(10))).pack(side="left")
        self._entry(wrow, self.whi_var, width=6).pack(side="left",
                                                      padx=t.S(4))

        self._section(body.inner, "货币 · 失败时（区间里随机取一个数，负数 = 扣钱）")
        frow = tk.Frame(body.inner, bg=CARD)
        frow.pack(fill="x", padx=t.S(6), pady=(0, t.S(10)))
        flo, fhi = self.data._range_pair(*(level.get("wallet_fail") or [0, 0]))
        self.wallet_fail_lo = tk.StringVar(value=str(flo))
        self.wallet_fail_hi = tk.StringVar(value=str(fhi))
        tk.Label(frow, text="从", bg=CARD, fg=TEXT_MID,
                 font=(t.font_family, -t.S(10))).pack(side="left")
        self._entry(frow, self.wallet_fail_lo, width=6).pack(side="left",
                                                             padx=t.S(4))
        tk.Label(frow, text="到", bg=CARD, fg=TEXT_MID,
                 font=(t.font_family, -t.S(10))).pack(side="left")
        self._entry(frow, self.wallet_fail_hi, width=6).pack(side="left",
                                                             padx=t.S(4))

        btns = tk.Frame(outer, bg=CARD)
        btns.pack(fill="x", padx=t.S(16), pady=(0, t.S(12)))
        tk.Button(btns, text="确定", command=self.ok, bd=0, relief="flat",
                  bg=ACCENT, fg="#ffffff", activebackground=SOFT2,
                  activeforeground=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(11), "bold"),
                  padx=t.S(18), pady=t.S(4)).pack(side="right")
        tk.Button(btns, text="取消", command=self.cancel, bd=0, relief="flat",
                  bg=SOFT2, fg=TEXT_MID, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(11), "bold"),
                  padx=t.S(16), pady=t.S(4)).pack(side="right", padx=t.S(8))

        self.win.bind("<Escape>", lambda e: self.cancel())
        left, top, right, bottom = work_area()
        self.win.geometry("%dx%d+%d+%d" % (
            w, h, left + (right - left - w) // 2,
            top + (bottom - top - h) // 2))
        for item in level.get("items") or []:
            self.add_item(item)
        for row in level.get("attrs") or []:
            self.add_attr(False, row)
        for row in level.get("attrs_fail") or []:
            self.add_attr(True, row)
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.grab_set()
        except Exception:
            pass
        self.app.root.wait_window(self.win)

    # ---------------------------------------------------------- 小工具
    def _drag_press(self, event):
        self._win_drag = (event.x_root - self.win.winfo_x(),
                          event.y_root - self.win.winfo_y())

    def _drag_move(self, event):
        if not self._win_drag:
            return
        self.win.geometry("+%d+%d" % (event.x_root - self._win_drag[0],
                                      event.y_root - self._win_drag[1]))

    def _entry(self, parent, var, width=10):
        t = self.t
        return tk.Entry(parent, textvariable=var, bd=0, relief="flat",
                        bg=SOFT2, fg=TEXT, insertbackground=TEXT,
                        font=(t.font_family, -t.S(11)), width=width,
                        highlightthickness=1, highlightbackground=LINEC,
                        highlightcolor=ACCENT)

    def _section(self, parent, text):
        t = self.t
        tk.Label(parent, text=text, bg=CARD, fg=TEXT, anchor="w",
                 font=(t.font_family, -t.S(11), "bold"),
                 justify="left", wraplength=max(t.S(300), self.win.winfo_width())).pack(
            fill="x", padx=t.S(6), pady=(t.S(8), t.S(4)))

    def _button(self, parent, text, command):
        t = self.t
        return tk.Button(parent, text=text, command=command, bd=0,
                         relief="flat", bg=SOFT2, fg=ACCENT, cursor="hand2",
                         highlightthickness=0, takefocus=0,
                         font=(t.font_family, -t.S(10), "bold"),
                         padx=t.S(10), pady=t.S(2))

    # ---------------------------------------------------------- 物品 / 属性
    def add_item(self, values=None):
        """点「添加物品」：先弹选择窗口挑商店里的物品（也可以自定义）。"""
        t = self.t
        if values and values.get("name"):
            name = values["name"]
        else:
            name = self._pick_name("选择奖励物品", self._item_choices())
            if not name:
                return
        values = values or {}
        row = tk.Frame(self.items_box, bg=CARD)
        row.pack(fill="x", pady=t.S(2))
        tk.Label(row, text=name, bg=CARD, fg=TEXT, width=14, anchor="w",
                 font=(t.font_family, -t.S(10))).pack(side="left")
        qty = tk.StringVar(value=str(int(values.get("qty", 1) or 1)))
        pct = tk.StringVar(value=_fmt_pct(values.get("pct", 0)))
        self._entry(row, qty, width=4).pack(side="left", padx=t.S(4))
        tk.Label(row, text="件", bg=CARD, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left")
        self._entry(row, pct, width=5).pack(side="left", padx=t.S(6))
        tk.Label(row, text="% 概率", bg=CARD, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left")
        tk.Button(row, text="✕", command=lambda: self._drop_row(row, self.item_rows),
                  bd=0, relief="flat", bg=CARD, fg=TEXT_FAINT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(10))).pack(side="right")
        self.item_rows.append((name, qty, pct, row))

    def add_attr(self, fail: bool = False, values=None):
        """点「添加属性」：先弹选择窗口挑属性（可以选「全部属性」或自定义）。"""
        t = self.t
        if values and values.get("name") is not None:
            name = values["name"]
        else:
            name = self._pick_name("选择属性",
                                   [self.ALL_ATTRS] + self._attr_choices())
            if not name:
                return
            if name == self.ALL_ATTRS:
                name = "*"
        values = values or {}
        box = self.attrs_fail_box if fail else self.attrs_box
        holder = self.attr_rows_fail if fail else self.attr_rows
        row = tk.Frame(box, bg=CARD)
        row.pack(fill="x", pady=t.S(2))
        shown = "全部属性" if name == "*" else name
        tk.Label(row, text=shown, bg=CARD, fg=TEXT, width=10, anchor="w",
                 font=(t.font_family, -t.S(10))).pack(side="left")
        lo = tk.StringVar(value=str(int(values.get("lo", 0) or 0)))
        hi = tk.StringVar(value=str(int(values.get("hi", 0) or 0)))
        tk.Label(row, text="从", bg=CARD, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left", padx=t.S(4))
        self._entry(row, lo, width=5).pack(side="left")
        tk.Label(row, text="到", bg=CARD, fg=TEXT_DIM,
                 font=(t.font_family, -t.S(9))).pack(side="left", padx=t.S(4))
        self._entry(row, hi, width=5).pack(side="left")
        tk.Button(row, text="✕", command=lambda: self._drop_row(row, holder),
                  bd=0, relief="flat", bg=CARD, fg=TEXT_FAINT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=(t.font_family, -t.S(10))).pack(side="right")
        holder.append((name, lo, hi, row))

    # ---------------------------------------------------------- 选择窗口
    def _item_choices(self) -> list:
        names = [s["name"] for s in self.data.shop()]
        for it in self.data.inventory():
            name = it.get("name") or ""
            if name and name not in names:
                names.append(name)
        return names

    def _attr_choices(self) -> list:
        return [a["name"] for a in self.data.attributes()]

    def _pick_name(self, title: str, choices: list) -> str:
        """弹一个列表窗口；末尾带「自定义…」可以手输名字。"""
        options = list(choices) + [PickListDialog.CUSTOM]
        picker = PickListDialog(self.app, title, options)
        value = (picker.value or "").strip()
        if not value:
            return ""
        if value == PickListDialog.CUSTOM:
            dlg = dialogs.TextDialog(self.app, title, hint="直接输入名字")
            return (dlg.value or "").strip()
        return value

    @staticmethod
    def _drop_row(row, holder):
        for i, item in enumerate(holder):
            if item[3] is row:
                holder.pop(i)
                break
        try:
            row.destroy()
        except Exception:
            pass

    @staticmethod
    def _int_of(var, default=0):
        try:
            return int(str(var.get()).strip())
        except Exception:
            return default

    # ---------------------------------------------------------- 保存
    def ok(self):
        items = []
        for name, qty, pct, _row in self.item_rows:
            label = str(name or "").strip()
            if not label:
                continue
            try:
                p = float(str(pct.get()).strip() or 0)
            except Exception:
                p = 0.0
            items.append({"name": label,
                          "qty": max(1, self._int_of(qty, 1)),
                          "pct": max(0.0, min(100.0, p))})

        def rows_of(holder):
            out = []
            for name, lo, hi, _row in holder:
                label = str(name or "").strip()
                if not label:
                    continue
                out.append({"name": label, "lo": self._int_of(lo),
                            "hi": self._int_of(hi)})
            return out

        self.result = {
            "name": (self.name_var.get() or "").strip() or "等级",
            "items": items,
            "attrs": rows_of(self.attr_rows),
            "attrs_fail": rows_of(self.attr_rows_fail),
            "wallet": [self._int_of(self.wallet_lo), self._int_of(self.whi_var)],
            "wallet_fail": [self._int_of(self.wallet_fail_lo),
                            self._int_of(self.wallet_fail_hi)],
        }
        self._close()

    def cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.win.grab_release()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass


class SettleDialog:
    """最近结算面板：看最近 10 次任务结算，能把它们撤销 / 改成完成 / 改成未完成。"""

    def __init__(self, page):
        self.page = page
        self.app = page.app
        self.t = t = page.t
        self.data = page.data
        self._drag = None

        w, h = t.S(620), t.S(560)
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=LINEC)
        outer = tk.Frame(self.win, bg=CARD)
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(outer, bg=CARD)
        head.pack(fill="x", padx=t.S(16), pady=(t.S(12), t.S(2)))
        title = tk.Label(head, text="最近结算", bg=CARD, fg=TEXT,
                         font=(t.font_family, -t.S(14), "bold"))
        title.pack(side="left")
        close = tk.Label(head, text="✕", bg=CARD, fg=DIM, cursor="hand2",
                         font=(t.font_family, -t.S(12)))
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.close())
        for widget in (head, title):
            widget.bind("<Button-1>", self._drag_press)
            widget.bind("<B1-Motion>", self._drag_move)

        tk.Label(outer, text="最近 10 次任务结算。可以撤销（钱和物品退回去、惩罚还回来），"
                             "也可以改成完成 / 未完成。",
                 bg=CARD, fg=TEXT_FAINT, font=(t.font_family, -t.S(9)),
                 justify="left", anchor="w",
                 wraplength=w - t.S(32)).pack(fill="x", padx=t.S(16))

        self.scroll = ScrollFrame(outer, CARD)
        self.scroll.pack(fill="both", expand=True, padx=t.S(10),
                         pady=(t.S(8), t.S(10)))

        self.win.bind("<Escape>", lambda e: self.close())
        left, top, right, bottom = work_area()
        x = max(left + t.S(6), min(page.win.winfo_rootx() + t.S(80),
                                   right - w - t.S(6)))
        y = max(top + t.S(6), min(page.win.winfo_rooty() + t.S(110),
                                  bottom - h - t.S(6)))
        self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.refresh()
        self.win.deiconify()
        self.win.lift()

    def _drag_press(self, event):
        self._drag = (event.x_root - self.win.winfo_x(),
                      event.y_root - self.win.winfo_y())

    def _drag_move(self, event):
        if not self._drag:
            return
        self.win.geometry("+%d+%d" % (event.x_root - self._drag[0],
                                      event.y_root - self._drag[1]))

    def refresh(self):
        t = self.t
        for child in self.scroll.inner.winfo_children():
            child.destroy()
        rows = self.data.settlements(10)
        if not rows:
            tk.Label(self.scroll.inner, text="最近还没有结算过的任务",
                     bg=CARD, fg=DIM, font=(t.font_family, -t.S(11))).pack(
                pady=t.S(24))
            return
        for entry in rows:
            done = entry.get("kind") == "done"
            box = tk.Frame(self.scroll.inner, bg=CARD_SOFT)
            box.pack(fill="x", pady=t.S(3))
            line = tk.Frame(box, bg=CARD_SOFT)
            line.pack(fill="x", padx=t.S(10), pady=(t.S(6), t.S(2)))
            badge = "完成" if done else "未完成"
            tk.Label(line, text=badge, bg=NAV if done else SOFT2,
                     fg=ACCENT if done else "#b07a2a",
                     font=(t.font_family, -t.S(9), "bold"),
                     padx=t.S(6)).pack(side="left")
            tk.Label(line, text=entry.get("name", ""), bg=CARD_SOFT, fg=TEXT,
                     font=(t.font_family, -t.S(11), "bold")).pack(
                side="left", padx=t.S(8))
            stamp = (entry.get("at") or "")[5:16]
            tk.Label(line, text=stamp, bg=CARD_SOFT, fg=TEXT_FAINT,
                     font=(t.font_family, -t.S(9))).pack(side="right")

            detail = (self.data._grant_summary(entry.get("granted") or {})
                      if done else
                      self.data._penalty_summary(entry.get("penalty") or {}))
            tk.Label(box, text=("获得：" if done else "扣了：") + (detail or "—"),
                     bg=CARD_SOFT, fg=OKC if done else "#b07a2a",
                     font=(t.font_family, -t.S(10)), anchor="w",
                     justify="left").pack(fill="x", padx=t.S(10))

            ops = tk.Frame(box, bg=CARD_SOFT)
            ops.pack(fill="x", padx=t.S(10), pady=(t.S(2), t.S(6)))
            for label, mode in (("撤销", "undo"),
                                ("改为完成" if not done else "改为未完成",
                                 "done" if not done else "failed")):
                tk.Button(ops, text=label, bd=0, relief="flat", bg=CARD,
                          fg=TEXT_MID, activebackground=NAV,
                          activeforeground=ACCENT, cursor="hand2",
                          highlightthickness=0, takefocus=0,
                          font=(t.font_family, -t.S(9), "bold"),
                          padx=t.S(10), pady=t.S(2),
                          command=lambda s=entry.get("id", ""), m=mode:
                          self._act(s, m)).pack(side="right", padx=t.S(4))

    def _act(self, sid: str, mode: str):
        msg = self.data.resettle(sid, mode)
        if not msg:
            self.app.toast("这条记录已经动过了")
            return
        self.app.toast(msg)
        self.page.show("tasks")
        self.refresh()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        page = self.page
        if getattr(page, "_settle_panel", None) is self:
            page._settle_panel = None


class LevelTip:
    """悬停属性时浮出的小卡片：升级进度条（不占版面，颜色跟层级走）。"""

    def __init__(self, page):
        self.page = page
        self.app = page.app
        self.t = page.t
        self.win = None
        self.cv = None
        self._img = None
        self._hide_job = None
        self._show_job = None
        self._args = None

    def _ensure(self):
        if self.win is not None:
            return
        t = self.t
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        # 背景半透明：能看到底下的页面，进度条颜色不受影响
        try:
            self.win.attributes("-alpha", 0.82)
        except Exception:
            pass
        self.cv = tk.Canvas(self.win, bg=t.key, highlightthickness=0, bd=0)
        self.cv.pack()

    def show_later(self, attr, view, x: int, y: int, delay: int = 160):
        self._cancel_hide()
        self._args = (attr, view, x, y)
        if self._show_job is not None:
            try:
                self.app.root.after_cancel(self._show_job)
            except Exception:
                pass
        self._show_job = self.app.root.after(
            delay, lambda: self._args and self.show(*self._args))

    def show(self, attr, view, x: int, y: int):
        self._show_job = None
        self._ensure()
        t = self.t
        lv = view.get("level", 1)
        color = level_color(lv)
        need = max(1, int(view.get("need", 1) or 1))
        exp = max(0, int(view.get("exp", 0) or 0))
        wpx, hpx = t.S(216), t.S(62)
        key = "lvtip|%d|%d|%s|%s|%d|%d" % (wpx, hpx, color, attr["name"], exp, need)
        img = self.app.skin.flat_panel(wpx, hpx, PANEL, t.S(12),
                                       border="#d9d0ec", bg=BG)
        self._img = img
        self.cv.delete("all")
        self.cv.configure(width=wpx, height=hpx)
        self.cv.create_image(0, 0, image=img, anchor="nw")
        self.cv.create_text(t.S(12), t.S(16), anchor="w", text=attr["name"],
                            fill=TEXT,
                            font=(t.font_family, -t.S(11), "bold"))
        self.cv.create_text(wpx - t.S(12), t.S(16), anchor="e",
                            text=preset_level_text(self.page.data, lv),
                            fill=color,
                            font=(t.font_family, -t.S(11), "bold"))
        self.cv.create_text(wpx - t.S(12), t.S(33), anchor="e",
                            text="%d / %d" % (exp, need), fill=TEXT_DIM,
                            font=(t.font_family, -t.S(9)))
        bar_y = t.S(46)
        x0, x1 = t.S(12), wpx - t.S(12)
        y0, y1 = bar_y - t.S(4), bar_y + t.S(4)
        # 轨道带深色描边，填充内缩 1px：一层的白条才不会被白卡片"吃掉"两头
        self.cv.create_rectangle(x0, y0, x1, y1, fill=LEVEL_TRACK_BG,
                                 outline=LEVEL_TRACK_EDGE)
        frac = max(0.0, min(1.0, exp / need))
        if frac > 0:
            self.cv.create_rectangle(x0 + 1, y0 + 1,
                                     max(x0 + 2, x0 + (x1 - x0) * frac), y1 - 1,
                                     fill=color, outline="")
        left, top, right, bottom = work_area()
        px = x - wpx // 2
        px = min(max(px, left + t.S(4)), right - wpx - t.S(4))
        py = y - hpx - t.S(6)
        if py < top + t.S(4):
            py = y + t.S(40)
        self.win.geometry("%dx%d+%d+%d" % (wpx, hpx, px, py))
        self.win.deiconify()
        self.win.lift()

    def _cancel_hide(self):
        if self._hide_job is not None:
            try:
                self.app.root.after_cancel(self._hide_job)
            except Exception:
                pass
            self._hide_job = None

    def hide_later(self, delay: int = 120):
        self._cancel_hide()
        if self._show_job is not None:
            try:
                self.app.root.after_cancel(self._show_job)
            except Exception:
                pass
            self._show_job = None
        self._hide_job = self.app.root.after(delay, self.hide)

    def hide(self):
        self._hide_job = None
        self._show_job = None
        self._args = None
        if self.win is not None:
            try:
                self.win.withdraw()
            except Exception:
                pass


class SystemPage:
    MIN_W, MIN_H = 820, 520        # 最小尺寸（逻辑像素）
    HEADER = 70                    # 顶部可拖动的标题区高度
    GRIP = 30                      # 右下角缩放手柄的命中区

    def __init__(self, app):
        self.app = app
        self.t = app.theme
        self.users = app.users
        self.data = app.sysdata
        self.tab = "overview"
        self._imgs = []
        apply_palette(self.data.system.get("page_bg", "white"))
        self._mode = None          # None / "move" / "resize"
        self._press = (0, 0)
        self._geo = (0, 0, 0, 0)   # 按下瞬间的 (x, y, w, h)
        self._bg_tmp = None
        self._maximized = False
        self._prev = None
        # 设置页那个正计时器：h/m/s 变量 + 剩余秒数
        self.timer_vars = {"h": tk.IntVar(value=0), "m": tk.IntVar(value=5),
                           "s": tk.IntVar(value=0)}
        self.timer_left = 0.0
        self.timer_running = False
        self.timer_deadline = 0.0
        self.timer_job = None
        self.timer_label = None
        t = self.t
        left, top, right, bottom = work_area()
        saved = app.store.data.get("page") or {}
        max_w = right - left - t.S(40)
        max_h = bottom - top - t.S(40)
        w = int(saved.get("w") or min(t.S(1120), max_w))
        h = int(saved.get("h") or min(t.S(660), max_h))
        w = max(t.S(self.MIN_W), min(w, max_w))
        h = max(t.S(self.MIN_H), min(h, max_h))
        x, y = saved.get("x"), saved.get("y")
        if not isinstance(x, int) or not isinstance(y, int):
            x = left + (right - left - w) // 2
            y = top + (bottom - top - h) // 2
        # 上次可能被拖到屏幕外，这里只保证"还抓得住"
        keep_x = min(w, t.S(160))
        keep_y = min(h, t.S(44))
        x = min(max(x, left - w + keep_x), right - keep_x)
        y = min(max(y, top - h + keep_y), bottom - keep_y)
        self.w, self.h = w, h
        self._geo = (x, y, w, h)

        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        cv = tk.Canvas(self.win, width=w, height=h, bg=t.key,
                       highlightthickness=0, bd=0)
        cv.pack(fill="both", expand=True)
        self.cv = cv
        bg = self._bg_image(w, h)
        self._imgs.append(bg)
        self.bg_item = cv.create_image(0, 0, image=bg, anchor="nw")

        # 标题
        self.title_id = cv.create_text(t.S(28), t.S(34), anchor="w",
                                       text=i18n.T("掌上系统"),
                                       font=(t.font_family, -t.S(21), "bold"),
                                       fill=FG)
        self.sub_id = cv.create_text(t.S(28), t.S(58), anchor="w", text="",
                                     font=(t.font_family, -t.S(11)), fill=DIM)
        self.close_id = cv.create_text(w - t.S(30), t.S(32), text="✕", fill=DIM,
                                       font=(t.font_family, -t.S(15)))
        cv.tag_bind(self.close_id, "<Button-1>", lambda e: self.close())
        cv.tag_bind(self.close_id, "<Enter>",
                    lambda e: cv.itemconfigure(self.close_id, fill=BAD))
        cv.tag_bind(self.close_id, "<Leave>",
                    lambda e: cv.itemconfigure(self.close_id, fill=DIM))

        # 左侧导航
        self.nav = tk.Frame(self.win, bg=BG)
        self.nav_item = cv.create_window(t.S(20), t.S(84), window=self.nav,
                                         anchor="nw", width=t.S(150),
                                         height=h - t.S(110))
        self.nav_buttons = {}
        for key, label in (("overview", "概　览"), ("tasks", "任　务"),
                           ("goals", "目　标"),
                           ("attrs", "属　性"), ("shop", "商　店"),
                           ("items", "物　品"), ("achv", "成　就"),
                           ("notes", "便　条"), ("guide", "新　手"),
                           ("settings", "设　置")):
            b = tk.Button(self.nav, text=label, bd=0, relief="flat", anchor="w",
                          padx=t.S(16), cursor="hand2", highlightthickness=0,
                          takefocus=0,
                          font=(t.font_family, -t.S(13)),
                          bg=BG, activebackground=NAV,
                          fg=FG,
                          command=lambda k=key: self.show(k))
            b.pack(fill="x", pady=t.S(2), ipady=t.S(6))
            self.nav_buttons[key] = b

        # 右侧内容
        self.content = tk.Frame(self.win, bg=BG)
        self.content.t = t          # 让子控件能顺着 master 链找到主题
        self.win.t = t
        self.content_item = cv.create_window(t.S(186), t.S(84), window=self.content,
                                             anchor="nw", width=w - t.S(212),
                                             height=h - t.S(110))

        self._grip_items = []
        self._draw_grip()

        # 滚动：Windows 已经把触摸板双指滑动转成滚轮事件了，只接滚轮
        self._active_scroll = None
        self.level_tip = None

        cv.bind("<Button-1>", self._on_press)
        cv.bind("<B1-Motion>", self._on_motion)
        cv.bind("<ButtonRelease-1>", self._on_release)
        cv.bind("<Double-Button-1>", self._on_double)
        cv.bind("<Configure>", self._on_configure)

        self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        self.show("overview")
        # 键盘也能滚（触摸板双指滑动已放弃，见 README）
        self.win.bind("<Up>", lambda e: self._scroll_keys(-0.08), add="+")
        self.win.bind("<Down>", lambda e: self._scroll_keys(0.08), add="+")
        self.win.bind("<Prior>", lambda e: self._scroll_keys(-0.85), add="+")
        self.win.bind("<Next>", lambda e: self._scroll_keys(0.85), add="+")
        self.win.bind("<Home>", lambda e: self._scroll_keys(-9), add="+")
        self.win.bind("<End>", lambda e: self._scroll_keys(9), add="+")
        # 从资源管理器拖图片/文本进来：落在便条页就新建一条便条
        try:
            self._page_drop = DropCatcher(self.win, self._on_page_drop)
        except Exception:
            self._page_drop = None
        self._page_drop_job = None
        self._poll_page_drops()

    # ---------------------------------------------------------- 拖文件进来
    def _on_page_drop(self, paths, point):
        """窗口过程里被回调：只入队，别碰 Tk。"""
        try:
            _PENDING_PAGE_DROPS.append((self, list(paths or [])))
        except Exception:
            pass

    def _poll_page_drops(self):
        self._page_drop_job = None
        try:
            i = 0
            while i < len(_PENDING_PAGE_DROPS):
                page, paths = _PENDING_PAGE_DROPS[i]
                if page is self:
                    _PENDING_PAGE_DROPS.pop(i)
                    self._apply_page_drop(paths)
                else:
                    i += 1
        except Exception:
            pass
        try:
            self._page_drop_job = self.win.after(140, self._poll_page_drops)
        except Exception:
            self._page_drop_job = None

    def _apply_page_drop(self, paths):
        """拖到系统页面上：便条页 → 新建一条便条（图片当附件，txt/md 当正文）。"""
        if getattr(self, "tab", "") != "notes":
            self.app.toast("拖到「便条」页里才会粘成便条")
            return
        images, texts, rejected = [], [], 0
        for path in paths or ():
            low = str(path).lower()
            if noteimg.is_image(path):
                images.append(path)
            elif low.endswith((".txt", ".md", ".markdown")):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as fh:
                        texts.append(fh.read())
                except Exception:
                    rejected += 1
            else:
                rejected += 1
        text = "\n\n".join(t.strip() for t in texts if t.strip()).strip()
        if not text and not images:
            self.app.toast("只能拖图片，或 txt / md 文本")
            return
        section = getattr(self, "note_filter", "all")
        if section == "all" or not section:
            section = (self.data.note_sections() or ["想法"])[0]
        ok = self.data.add_note(text, images, section)
        if not ok:
            self.app.toast("便条没存下来")
            return
        self._mark("new_note")
        self.show("notes")
        bits = []
        if images:
            bits.append("%d 张图片" % len(images))
        if text:
            bits.append("正文 %d 字" % len(text))
        self.app.toast("已从拖进来的文件新建便条（%s）" % "、".join(bits))
        if rejected:
            self.app.toast("有 %d 个文件不是图片/文本，已跳过" % rejected)

    def _scroll_keys(self, frac: float) -> None:
        sc = self._find_scroll()
        if sc is None:
            return
        try:
            cur = sc.canvas.yview()[0]
            sc.canvas.yview_moveto(max(0.0, min(1.0, cur + frac)))
        except Exception:
            pass

    # ------------------------------------------------------------ 拖动 / 缩放
    def _draw_grip(self):
        for item in self._grip_items:
            self.cv.delete(item)
        self._grip_items = []
        t = self.t
        w, h = self.w, self.h
        span = t.S(22)
        for off in (t.S(9), t.S(15), t.S(21)):
            self._grip_items.append(self.cv.create_line(
                w - off - span // 2, h - t.S(8),
                w - t.S(8), h - off - span // 2,
                fill="#b3a8ca", width=max(1, t.S(1.5)), capstyle="round"))

    def _place_widgets(self):
        t = self.t
        w, h = self.w, self.h
        self.cv.coords(self.title_id, t.S(28), t.S(34))
        self.cv.coords(self.sub_id, t.S(28), t.S(58))
        self.cv.coords(self.close_id, w - t.S(30), t.S(32))
        self.cv.coords(self.nav_item, t.S(20), t.S(84))
        self.cv.itemconfigure(self.nav_item, width=t.S(150),
                              height=max(t.S(150), h - t.S(110)))
        self.cv.coords(self.content_item, t.S(186), t.S(84))
        self.cv.itemconfigure(self.content_item,
                              width=max(t.S(320), w - t.S(212)),
                              height=max(t.S(150), h - t.S(110)))
        self._draw_checkin()

    def _on_press(self, event):
        t = self.t
        x, y = event.x, event.y
        self._press = (event.x_root, event.y_root)
        self._geo = (self.win.winfo_x(), self.win.winfo_y(),
                     self.win.winfo_width(), self.win.winfo_height())
        hit_close = (x > self.w - t.S(52) and y < t.S(52))
        if x >= self.w - t.S(self.GRIP) and y >= self.h - t.S(self.GRIP):
            self._mode = "resize"
            self.cv.configure(cursor="size_nw_se")
            self.cv.itemconfigure(self.bg_item, state="hidden")
            if self._bg_tmp is not None:
                self.cv.delete(self._bg_tmp)
            self._bg_tmp = self.cv.create_rectangle(0, 0, self.w, self.h,
                                                    fill=BG, width=0)
            self.cv.tag_lower(self._bg_tmp)
        elif y <= t.S(self.HEADER) and not hit_close:
            self._mode = "move"
            self.cv.configure(cursor="fleur")
        else:
            self._mode = None

    def _on_motion(self, event):
        if not self._mode:
            return
        t = self.t
        left, top, right, bottom = work_area()
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        x, y, w, h = self._geo
        if self._mode == "move":
            # 允许拖到屏幕外面，但至少留一条能抓住的边（标题栏宽度 / 一行高）
            keep_x = min(w, t.S(160))
            keep_y = min(h, t.S(44))
            nx = min(max(x + dx, left - w + keep_x), right - keep_x)
            ny = min(max(y + dy, top - h + keep_y), bottom - keep_y)
            self.win.geometry("+%d+%d" % (nx, ny))
        else:
            step = 8  # 尺寸对齐到 8px，皮肤缓存不会爆
            nw = int(min(max(w + dx, t.S(self.MIN_W)), right - left - t.S(20)))
            nh = int(min(max(h + dy, t.S(self.MIN_H)), bottom - top - t.S(20)))
            nw = max(t.S(self.MIN_W), (nw // step) * step)
            nh = max(t.S(self.MIN_H), (nh // step) * step)
            self.win.geometry("%dx%d" % (nw, nh))

    def _on_release(self, event):
        mode, self._mode = self._mode, None
        self.cv.configure(cursor="arrow")
        if not mode:
            return
        if mode == "resize":
            self._finish_resize()
        self._maximized = False
        self._save_geometry()

    def _on_configure(self, event):
        if event.width < 40 or event.height < 40:
            return
        self.w, self.h = event.width, event.height
        self._place_widgets()
        self._draw_grip()
        if self._bg_tmp is not None:
            self.cv.coords(self._bg_tmp, 0, 0, self.w, self.h)

    def _bg_image(self, w: int, h: int):
        """页面背景：普通配色用纯色圆角板，科幻配色用画出来的霓虹玻璃底图。"""
        key = (self.data.system.get("page_bg") or "white").strip()
        if key == "scifi":
            try:
                return self.app.skin.scifi_bg(w, h)
            except Exception:
                pass
        return self.app.skin.flat_panel(w, h, BG, self.t.S(20))

    def _finish_resize(self):
        t = self.t
        if self._bg_tmp is not None:
            try:
                self.cv.delete(self._bg_tmp)
            except Exception:
                pass
            self._bg_tmp = None
        try:
            img = self._bg_image(self.w, self.h)
            self._imgs.append(img)
            self.cv.itemconfigure(self.bg_item, image=img, state="normal")
            self.cv.tag_lower(self.bg_item)
        except Exception:
            self.cv.itemconfigure(self.bg_item, state="normal")

    def _save_geometry(self):
        try:
            geo = self._prev if self._maximized and self._prev else (
                self.win.winfo_x(), self.win.winfo_y(),
                self.win.winfo_width(), self.win.winfo_height())
            self.app.store.data["page"] = {
                "x": geo[0], "y": geo[1], "w": geo[2], "h": geo[3]}
            self.app.store.save()
        except Exception:
            pass

    def _on_double(self, event):
        """双击标题栏：在"铺满屏幕"和"原来的大小"之间切换。"""
        if event.y > self.t.S(self.HEADER):
            return
        left, top, right, bottom = work_area()
        if self._maximized and self._prev:
            x, y, w, h = self._prev
            self.win.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self._maximized = False
        else:
            self._prev = (self.win.winfo_x(), self.win.winfo_y(),
                          self.win.winfo_width(), self.win.winfo_height())
            self.win.geometry("%dx%d+%d+%d" % (right - left, bottom - top, left, top))
            self._maximized = True
        self._save_geometry()

    # ------------------------------------------------------------ 框架
    def close(self):
        self._save_geometry()
        self.close_section_panel()
        self.close_shop_panel()
        self.close_settlements()
        job, self._page_drop_job = getattr(self, "_page_drop_job", None), None
        if job is not None:
            try:
                self.win.after_cancel(job)
            except Exception:
                pass
        catcher = getattr(self, "_page_drop", None)
        if catcher is not None:
            try:
                catcher.detach()
            except Exception:
                pass
            self._page_drop = None
        self._close_filter_panel()
        self._close_note_filter()
        if getattr(self, "level_tip", None) is not None:
            self.level_tip.hide()
            try:
                self.level_tip.win.destroy()
            except Exception:
                pass
            self.level_tip = None
        # 计时窗口独立存在（挂在 Manager 上），这里不去动它们
        try:
            self.win.destroy()
        except Exception:
            pass
        self.app.system_page = None

    def raise_page(self):
        """顶到最前：切一下 topmost，Windows 才会把它抬到普通窗口上面。"""
        try:
            if not self.win.winfo_exists():
                return
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.win.lift()
            self.win.attributes("-topmost", False)
        except Exception:
            pass

    def _font(self, size, bold=False):
        """按设置里的字号（小/中/大）缩放页面字体。"""
        try:
            factor = system.font_scale(self.data.system.get("font_size", "medium"))
        except Exception:
            factor = 1.0
        px = max(7, int(round(self.t.S(size) * factor)))
        return (self.t.font_family, -px, "bold") if bold else \
            (self.t.font_family, -px)

    def _label(self, parent, text, size=12, color=None, bold=False, **kw):
        return tk.Label(parent, text=text, bg=kw.pop("bg", CARD),
                        fg=color or TEXT, font=self._font(size, bold), **kw)

    def _stepper(self, parent, var, lo=0, hi=999, width=2, bg=CARD):
        """设置页用的小数字框：左边 − 、右边 +。"""
        t = self.t
        box = tk.Frame(parent, bg=bg)

        def bump(delta):
            try:
                value = int(var.get())
            except Exception:
                value = lo
            var.set(max(lo, min(hi, value + delta)))

        def arrow(text, delta):
            lbl = tk.Label(box, text=text, bg=SOFT, fg=TEXT_MID, cursor="hand2",
                           font=(t.font_family, -t.S(11), "bold"),
                           padx=t.S(5), pady=t.S(1))
            lbl.bind("<Button-1>", lambda e: bump(delta))
            return lbl

        arrow("−", -1).pack(side="left")
        entry = tk.Entry(box, textvariable=var, width=width, justify="center",
                         bd=0, relief="flat", bg=PANEL, fg=TEXT,
                         font=(t.font_family, -t.S(10), "bold"),
                         highlightthickness=1, highlightbackground=LINEC,
                         highlightcolor=ACCENT)
        entry.pack(side="left", padx=t.S(2))
        entry.bind("<FocusOut>", lambda e: self._clamp_var(var, lo, hi))
        entry.bind("<Return>", lambda e: self._clamp_var(var, lo, hi))
        arrow("+", 1).pack(side="left")
        return box

    @staticmethod
    def _clamp_var(var, lo, hi):
        try:
            value = int(var.get())
        except Exception:
            value = lo
        var.set(max(lo, min(hi, value)))

    def _set_bg(self, key):
        """换页面背景：重新应用配色，然后整页重建一次。"""
        if not self.data.feature_unlocked("page_bg"):
            self.app.toast(self.data.feature_locked_text("page_bg"))
            return
        self.data.system["page_bg"] = key
        self.data.save()
        self.data.mark_tutorial("bg")
        apply_palette(key)
        tab = self.tab
        self.close()
        self.app.open_system()
        if self.app.system_page is not None:
            self.app.system_page.show(tab)
        self.app.toast("背景已切换")

    def _cell_label(self, parent, text):
        """固定宽度的表单标签（Tk 的 width 是字符数，用 Frame 卡像素更准）。"""
        t = self.t
        box = tk.Frame(parent, bg=parent.cget("bg"), width=t.S(86), height=t.S(24))
        box.pack_propagate(False)
        tk.Label(box, text=text, bg=parent.cget("bg"), fg=TEXT_MID,
                 font=self._font(11), anchor="w").pack(fill="both", expand=True)
        return box

    def _button(self, parent, text, command, kind="ghost", width=None):
        colors = {
            "primary": (ACCENT, "#ffffff", "#8375f0"),
            "ghost": (SOFT2, TEXT_MID, "#e3daf7"),
            "danger": ("#fdeef1", BAD, "#f9dde3"),
            "ok": ("#eafaf1", OKC, "#d9f5e6"),
        }[kind]
        b = tk.Button(parent, text=text, command=command, bd=0, relief="flat",
                      highlightthickness=0, takefocus=0,
                      bg=colors[0], fg=colors[1], activebackground=colors[2],
                      activeforeground=colors[1], cursor="hand2",
                      font=self._font(11, bold=(kind == "primary")),
                      padx=self.t.S(10), pady=self.t.S(3))
        if width:
            b.configure(width=width)
        return b

    def _card(self, parent, pady=(0, 10)):
        card = tk.Frame(parent, bg=CARD, bd=0, highlightthickness=1,
                        highlightbackground=LINEC)
        card.pack(fill="x", pady=pady)
        return card

    def _bar(self, parent, frac, width, height=6):
        outer = tk.Frame(parent, bg=SOFT, height=height, width=width)
        outer.pack_propagate(False)
        inner = tk.Frame(outer, bg=ACCENT, height=height)
        inner.place(x=0, y=0, relwidth=max(0.0, min(1.0, frac)), relheight=1.0)
        return outer

    # ------------------------------------------------------------ 切换
    def show(self, tab: str):
        self.tab = tab
        panel = getattr(self, "_settle_panel", None)
        if panel is not None:
            try:
                panel.refresh()
            except Exception:
                self._settle_panel = None
        if getattr(self, "level_tip", None) is not None:
            self.level_tip.hide()
        self._close_filter_panel()
        self._close_note_filter()
        self.data.refresh_daily()
        self.data.check_expired()
        rolled = self.data.check_cycles()
        self._refresh_header()
        for key, btn in self.nav_buttons.items():
            active = key == tab or (tab == "records" and key == "settings")
            btn.configure(bg=NAV if active else BG,
                          fg=ACCENT if active else FG,
                          font=self._font(13, bold=active))
            if key == "guide":
                try:
                    ready = self.data.tutorial_ready()
                except Exception:
                    ready = False
                btn.configure(text="新　手 ●" if ready else "新　手")
        for child in self.content.winfo_children():
            child.destroy()
        try:
            getattr(self, "_tab_" + tab)()
        except Exception as exc:            # 某一页画崩了也别让整页空白
            import traceback
            traceback.print_exc()
            self._label(self.content, "这一页渲染出错了：%s" % exc, 11, BAD,
                        bg=BG).pack(anchor="w", pady=self.t.S(20))
        self.raise_page()
        self._active_scroll = self._find_scroll()
        if rolled:
            self.app.toast("有 %d 个周期任务到点了，没做完的已扣经验" % rolled)

    # ------------------------------------------------------------ 触摸手势
    def _find_scroll(self, widget=None):
        widget = self.content if widget is None else widget
        for child in widget.winfo_children():
            if child.__class__ is ScrollFrame:
                return child
            found = self._find_scroll(child)
            if found is not None:
                return found
        return None

    def _refresh_header(self):
        s = self.data.system
        self.cv.itemconfigure(self.title_id, text=i18n.T("掌上系统"))
        user = self.data.data["user"].get("name", "我")
        wallet = self.data.wallet
        self.cv.itemconfigure(
            self.sub_id,
            text="%s ·  %s ·  %d %s" % (user, s.get("user_title", "宿主"),
                                        wallet, s.get("currency", "币")),
            fill=BAD if wallet < 0 else DIM)
        self._draw_checkin()

    # ------------------------------------------------------------ 每日签到按钮
    def _draw_checkin(self):
        """标题右边的小签到按钮。"""
        t = self.t
        for item in getattr(self, "_checkin_items", []):
            try:
                self.cv.delete(item)
            except Exception:
                pass
        self._checkin_items = []
        unlocked = True
        try:
            unlocked = self.data.checkin_unlocked()
        except Exception:
            unlocked = True
        try:
            done = self.data.checkin_done_today() if unlocked else False
        except Exception:
            done = False
        if not unlocked:
            text = i18n.T("签到 · 未解锁")
        else:
            text = i18n.T("已签到 ✓") if done else i18n.T("每日签到")
        # 按实际文字量宽度：英文比中文长，写死宽度会把标题压掉/截断
        try:
            f = tkfont.Font(font=(t.font_family, -t.S(10), "bold"))
            wpx = f.measure(text) + t.S(24)
        except Exception:
            wpx = t.S(88)
        hpx = t.S(24)
        color = OKC if done else (ACCENT if unlocked else DIM)
        try:
            img = self.app.skin.flat_panel(wpx, hpx, color, t.S(12),
                                           border=color, bg=BG)
        except Exception:
            return
        self._checkin_img = img
        # 标题右边：直接量标题文字的实际 bbox（比估算字体宽度更准）
        try:
            box = self.cv.bbox(self.title_id)
            x = (box[2] if box else t.S(120)) + t.S(14)
        except Exception:
            x = t.S(150)
        y = t.S(33)
        rect = self.cv.create_image(x, y, image=img, anchor="w")
        txt = self.cv.create_text(x + wpx // 2, y, text=text, fill="#ffffff",
                                  justify="center",
                                  font=(t.font_family, -t.S(10), "bold"))
        self._checkin_items = [rect, txt]
        for item in self._checkin_items:
            self.cv.tag_bind(item, "<Button-1>", lambda e: self.do_checkin())
            self.cv.tag_bind(item, "<Enter>",
                             lambda e: self.cv.configure(cursor="hand2"))
            self.cv.tag_bind(item, "<Leave>",
                             lambda e: self.cv.configure(cursor=""))

    def do_checkin(self):
        if not self.data.checkin_unlocked():
            self.app.toast("完成新手任务里「签到」那一条后才会解锁签到")
            return
        ok, msg = self.data.do_checkin()
        if not ok:
            self.app.toast(msg)
            return
        self.app.toast("签到成功，获得 %s" % msg)
        self._draw_checkin()
        self.show(self.tab)

    def reload(self):
        self.data = self.app.sysdata
        self.show(self.tab)

    # ------------------------------------------------------------ 目标 / AI 助手
    def save_ai_cfg(self):
        app = self.app
        base = (self.ai_base_var.get() or "").strip()
        model = (self.ai_model_var.get() or "").strip()
        app.save_ai_settings(
            enabled=bool(self.ai_enabled_var.get()),
            auto_start=bool(self.ai_auto_var.get()),
            base_url=base or app.ai_settings().get("base_url") or "",
            model=model or app.ai_settings().get("model") or "",
            api_key=(self.ai_key_var.get() or "").strip())
        app.toast("AI 设置已保存")
        self.show("settings")

    @staticmethod
    def _norm_deadline(text) -> str:
        m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(text or ""))
        if not m:
            return ""
        try:
            return dt.date(int(m.group(1)), int(m.group(2)),
                           int(m.group(3))).isoformat()
        except Exception:
            return ""

    def _goal_specs(self, g=None) -> list:
        g = g or {}
        return [
            {"key": "goal", "label": "你的大目标", "type": "multiline",
             "hint": "比如：考上 XX 大学 / 拿到 XX 工作机会（会发送给你配置的 AI 服务）",
             "default": g.get("title", "")},
            {"key": "profile", "label": "你的个人情况", "type": "multiline",
             "hint": "目前水平、每天能投入多久、弱项、截止时间…（也会发送给 AI）",
             "default": g.get("profile", "")},
            {"key": "deadline", "label": "截止日期（可选）", "type": "text",
             "hint": "YYYY-MM-DD", "default": g.get("deadline", "")},
        ]

    def _goal_new(self):
        dlg = FormDialog(self, i18n.T("新建大目标（AI 规划）"),
                         self._goal_specs(), values={})
        r = dlg.result
        if not r:
            return
        title = (r.get("goal") or "").strip()
        if not title:
            self.app.toast("先写下你的大目标")
            return
        self.app.ai_plan_goal(title, (r.get("profile") or "").strip(),
                              self._norm_deadline(r.get("deadline")))

    def _goal_edit(self, gid: str):
        g = self.data.goal_by_id(gid)
        if not g:
            return
        dlg = FormDialog(self, i18n.T("编辑大目标"), self._goal_specs(g),
                         values={"goal": g.get("title", ""),
                                 "profile": g.get("profile", ""),
                                 "deadline": g.get("deadline", "")})
        r = dlg.result
        if not r:
            return
        title = (r.get("goal") or "").strip()
        if not title:
            self.app.toast("先写下你的大目标")
            return
        self.data.update_goal(gid, title=title,
                              profile=(r.get("profile") or "").strip(),
                              deadline=self._norm_deadline(r.get("deadline")))
        self.show("goals")
        self.app.toast("大目标已更新")

    def _goal_delete(self, gid: str):
        g = self.data.goal_by_id(gid)
        if not g:
            return
        dlg = dialogs.MessageDialog(
            self.app, i18n.T("删除大目标"),
            i18n.T("确定删除大目标「%s」吗？关联的任务不会被删除。")
            % g.get("title", ""), danger=True)
        if not dlg.result:
            return
        self.data.del_goal(gid)
        self.show("goals")
        self.app.toast("已删除大目标")

    def _goal_adjust(self, gid: str = ""):
        self.app.ai_adjust_now(gid)

    def _tab_goals(self):
        t = self.t
        app = self.app
        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        box = scroll.inner

        self._label(box, "AI 助手", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(0, t.S(4)))
        desc = self._label(
            box,
            "系统自动规划分配任务：告诉系统你的大目标和你的个人情况，AI 会按你自设的难度等级"
            "生成每日、限时、特殊、无尽任务，并每天给出增删调整（包括删去冗余重复的任务）；"
            "每个大目标每天可调整一次，增删都会先让你逐条接受或拒绝。",
            10, TEXT_MID, justify="left", bg=BG)
        desc.configure(wraplength=t.S(540))
        desc.pack(anchor="w", pady=(0, t.S(10)))

        today_s = dt.date.today().isoformat()
        goals_all = self.data.goals()
        active = [g for g in goals_all
                  if g.get("status", "active") == "active"]
        left = [g for g in active
                if (g.get("last_adjust") or "") != today_s]

        # 状态 + 两个入口
        card = self._card(box, (0, t.S(12)))
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", padx=t.S(16), pady=t.S(12))
        cfg = app.ai_settings()
        if app.ai_ready():
            status = i18n.T("AI 已启用（模型：%s）") % (cfg.get("model") or "")
        elif cfg.get("enabled"):
            status = i18n.T("AI 已启用，但还没有填好 API Key / 模型（去设置里填）")
        else:
            status = i18n.T("AI 未启用（去 设置 → AI 助手 里启用并填写 API Key）")
        self._label(row, status, 10, TEXT_MID).pack(side="left")
        if active:
            self._label(row, i18n.T("今日还可调整 %d / %d 个大目标")
                        % (len(left), len(active)), 10, DIM).pack(
                side="left", padx=t.S(10))
        big = self._button(row, "今日调整（AI）", lambda: self._goal_adjust(""),
                           "primary")
        big.pack(side="right")
        if not left:
            big.configure(state="disabled", text=i18n.T("今日已全部调整 ✓"),
                          bg=SOFT2, fg=DIM)
        self._button(row, "新建大目标（AI 规划…）", self._goal_new,
                     "ghost").pack(side="right", padx=t.S(6))
        if getattr(app, "_ai_busy", False):
            self._label(row, i18n.T("AI 正在思考…"), 10, DIM).pack(
                side="left", padx=t.S(10))

        # 待确认的任务调整
        pending = self.data.pending()
        title = (i18n.T("待确认的任务调整（%d）") % len(pending)) \
            if pending else i18n.T("待确认的任务调整")
        self._label(box, title, 13, FG, True, bg=BG).pack(
            anchor="w", pady=(0, t.S(6)))
        if not pending:
            c = self._card(box, (0, t.S(12)))
            f = tk.Frame(c, bg=CARD)
            f.pack(fill="x", padx=t.S(16), pady=t.S(10))
            self._label(f, "暂无待确认的任务调整。", 10, DIM).pack(anchor="w")
        else:
            bar = tk.Frame(box, bg=BG)
            bar.pack(fill="x", pady=(0, t.S(4)))
            self._button(bar, "全部接受", app.accept_all_ai, "ok").pack(
                side="right")
            self._button(bar, "全部拒绝", app.reject_all_ai, "danger").pack(
                side="right", padx=t.S(6))
            for item in pending:
                self._pending_card(box, item)

        # 大目标
        gtitle = (i18n.T("大目标（%d）") % len(goals_all)) if goals_all \
            else i18n.T("大目标")
        self._label(box, gtitle, 13, FG, True, bg=BG).pack(
            anchor="w", pady=(t.S(6), t.S(6)))
        if not goals_all:
            c = self._card(box, (0, t.S(12)))
            f = tk.Frame(c, bg=CARD)
            f.pack(fill="x", padx=t.S(16), pady=t.S(10))
            lbl = self._label(
                f,
                "还没有大目标。点上面的「新建大目标（AI 规划…）」，把你的目标和情况告诉 AI，"
                "它会帮你拆成每日 / 限时 / 特殊 / 无尽任务。",
                10, DIM, justify="left", bg=CARD)
            lbl.configure(wraplength=t.S(520))
            lbl.pack(anchor="w")
        for g in goals_all:
            self._goal_card(box, g)

    def _pending_card(self, box, p: dict):
        t = self.t
        card = self._card(box, (0, t.S(8)))
        body = tk.Frame(card, bg=CARD)
        body.pack(fill="x", padx=t.S(16), pady=t.S(10))
        op = p.get("op")
        task = p.get("task") or {}
        head = tk.Frame(body, bg=CARD)
        head.pack(fill="x")
        # 按钮先 pack 到右边：名字再长也挤不掉按钮
        self._button(head, "拒绝",
                     lambda pid=p.get("id", ""): self.app.reject_ai(pid),
                     "danger").pack(side="right")
        self._button(head, "接受",
                     lambda pid=p.get("id", ""): self.app.accept_ai(pid),
                     "ok").pack(side="right", padx=t.S(6))
        if op == "add":
            badge = tk.Label(head, text=i18n.T("添加"), bg="#eafaf1", fg=OKC,
                             font=self._font(10, True), padx=t.S(8),
                             pady=t.S(1))
            badge.pack(side="left", padx=(0, t.S(8)))
            self._label(head, i18n.T("「%s」") % task.get("name", ""), 12, FG,
                        True).pack(side="left")
            kind = task.get("kind", "daily")
            kind_label = {"daily": "每日", "timed": "限时", "once": "特殊",
                          "endless": "无尽"}.get(kind, kind)
            level = i18n.T(self.data.auto_level_name(task.get("level") or "")) or "—"
            self._label(head, i18n.T("%s · 难度：%s")
                        % (i18n.T(kind_label), level), 10, TEXT_MID).pack(
                side="left", padx=t.S(10))
            meta = []
            if task.get("due"):
                meta.append(i18n.T("截止：%s") % task["due"])
            if task.get("period") and int(task.get("period") or 1) > 1:
                meta.append(i18n.T("周期：每 %s 天") % task["period"])
            if task.get("target") and int(task.get("target") or 1) > 1:
                meta.append(i18n.T("目标次数：%s") % task["target"])
            if task.get("mode") == "timer":
                meta.append(i18n.T("计时 %s 分钟") % task.get("timer_minutes", 25))
            pen = task.get("penalty") or {}
            if isinstance(pen, dict) and isinstance(pen.get("attrs"), dict) and pen["attrs"]:
                meta.append(i18n.T("额外惩罚：%s") % "、".join(
                    "%s %d" % (k, int(v)) for k, v in pen["attrs"].items()))
            if meta:
                self._label(body, " · ".join(meta), 9, DIM).pack(
                    anchor="w", pady=(t.S(3), 0))
            if task.get("desc"):
                lbl = self._label(body, task.get("desc", ""), 10, TEXT_MID,
                                  justify="left")
                lbl.configure(wraplength=t.S(520))
                lbl.pack(anchor="w", pady=(t.S(3), 0))
        else:
            badge = tk.Label(head, text=i18n.T("删除"), bg="#fdeef1", fg=BAD,
                             font=self._font(10, True), padx=t.S(8),
                             pady=t.S(1))
            badge.pack(side="left", padx=(0, t.S(8)))
            self._label(head, i18n.T("「%s」") % p.get("name", ""), 12, FG,
                        True).pack(side="left")
            if p.get("reason"):
                lbl = self._label(body, p.get("reason", ""), 10, TEXT_MID,
                                  justify="left")
                lbl.configure(wraplength=t.S(520))
                lbl.pack(anchor="w", pady=(t.S(3), 0))

    def _goal_card(self, box, g: dict):
        t = self.t
        card = self._card(box, (0, t.S(10)))
        body = tk.Frame(card, bg=CARD)
        body.pack(fill="x", padx=t.S(16), pady=t.S(10))
        head = tk.Frame(body, bg=CARD)
        head.pack(fill="x")
        today_s = dt.date.today().isoformat()
        adjusted_today = (g.get("last_adjust") or "") == today_s

        # 按钮先 pack 到右边：标题再长也不会挤掉「编辑 / 删除 / AI 调整」
        if adjusted_today:
            lbl = tk.Label(head, text=i18n.T("今日已调整 ✓"), bg="#eafaf1",
                           fg=OKC, font=self._font(10, True),
                           padx=t.S(8), pady=t.S(2))
            lbl.pack(side="right")
        else:
            self._button(head, "AI 调整",
                         lambda gid=g.get("id", ""): self._goal_adjust(gid),
                         "ghost").pack(side="right")
        self._button(head, "删除", lambda gid=g.get("id", ""):
                     self._goal_delete(gid), "danger").pack(side="right",
                                                            padx=t.S(6))
        self._button(head, "编辑", lambda gid=g.get("id", ""):
                     self._goal_edit(gid), "ghost").pack(side="right")

        title = self._label(head, g.get("title", ""), 13, FG, True,
                            justify="left", anchor="w")
        try:
            wrap = max(t.S(200), self.content.winfo_width() - t.S(330))
        except Exception:
            wrap = t.S(420)
        title.configure(wraplength=wrap)
        title.pack(side="left", fill="x", expand=True, padx=(0, t.S(8)))

        meta = []
        if g.get("deadline"):
            meta.append(i18n.T("截止 %s") % g["deadline"])
        if g.get("status") == "done":
            meta.append(i18n.T("已完成"))
        if meta:
            self._label(body, " · ".join(meta), 10, TEXT_MID).pack(
                anchor="w", pady=(t.S(4), 0))

        tasks = self.data.goal_tasks(g.get("id", ""))
        done = sum(1 for x in tasks if x.get("done"))
        self._label(body, i18n.T("关联任务：%d 个 · 已完成 %d 个")
                    % (len(tasks), done), 10, DIM).pack(
            anchor="w", pady=(t.S(4), 0))
        if g.get("profile"):
            lbl = self._label(body, i18n.T("个人情况：%s") % g["profile"],
                              10, TEXT_MID, justify="left")
            lbl.configure(wraplength=t.S(520))
            lbl.pack(anchor="w", pady=(t.S(4), 0))
        if g.get("summary"):
            lbl = self._label(body, i18n.T("规划摘要：%s") % g["summary"],
                              10, TEXT_MID, justify="left")
            lbl.configure(wraplength=t.S(520))
            lbl.pack(anchor="w", pady=(t.S(4), 0))
        milestones = g.get("milestones") or []
        if milestones:
            lines = ["· %s%s" % (m.get("name", ""),
                                 ("（%s）" % m.get("due", ""))
                                 if m.get("due") else "")
                     for m in milestones[:8]]
            lbl = self._label(body, i18n.T("里程碑：") + "\n" + "\n".join(lines),
                              10, TEXT_MID, justify="left")
            lbl.configure(wraplength=t.S(520))
            lbl.pack(anchor="w", pady=(t.S(4), 0))
        if g.get("last_adjust"):
            self._label(body, i18n.T("上次 AI 调整：%s") % g["last_adjust"],
                        9, DIM).pack(anchor="w", pady=(t.S(4), 0))

    # ------------------------------------------------------------ 概览
    def _tab_overview(self):
        data = self.data
        # 便条固定在页面最下方（先 pack 到 bottom，滚动区域再占剩下的）
        sections = data.note_sections()
        flt = getattr(self, "ov_note_filters", {})
        picked = [s for s in sections if flt.get(s, True)]
        note = data.random_note_entry(picked) if picked else None
        note_card = tk.Frame(self.content, bg=CARD, highlightthickness=1,
                             highlightbackground=LINEC)
        note_card.pack(side="bottom", fill="x", pady=(self.t.S(8), 0))
        top = tk.Frame(note_card, bg=CARD)
        top.pack(fill="x", padx=self.t.S(14), pady=(self.t.S(8), 0))
        self._label(top, "便条 · 随机一条", 10, DIM, bg=CARD).pack(side="left")
        self._button(top, "写一条…", lambda: self.add_note(force_pick=True),
                     "ghost").pack(side="right")
        note_filter_btn = self._button(top, "筛选", None, "ghost")
        note_filter_btn.configure(
            command=lambda b=note_filter_btn: self.open_note_filter(b))
        note_filter_btn.pack(side="right", padx=self.t.S(6))
        text = (note or {}).get("text") or ""
        images = (note or {}).get("images") or []
        if text:
            self._label(note_card, text,
                        12, TEXT_MID, bg=CARD, justify="left", anchor="w",
                        wraplength=max(self.t.S(300), self.w - self.t.S(360))).pack(
                fill="x", padx=self.t.S(14), pady=(self.t.S(4), self.t.S(4)))
        if images:
            strip = tk.Frame(note_card, bg=CARD)
            strip.pack(fill="x", padx=self.t.S(14),
                       pady=(0 if text else self.t.S(4), self.t.S(10)))
            for path in images:
                thumb = load_thumb(path, self.t.S(76))
                if thumb is None:
                    continue
                self._imgs.append(thumb)
                lbl = tk.Label(strip, image=thumb, bg=SOFT2, cursor="hand2",
                               bd=0)
                lbl.pack(side="left", padx=(0, self.t.S(6)))
                lbl.bind("<Double-Button-1>",
                         lambda e, p=path: ImageViewer(self.app, p))
                lbl.bind("<Button-3>",
                         lambda e, p=path: self.note_image_menu(e, p))
                lbl.bind("<Button-3>",
                         lambda e, p=path: self.note_image_menu(e, p))
            if not text:
                self._label(note_card, "", 10, DIM, bg=CARD).pack()
        if not text and not images:
            has_any = bool(data.list_notes())
            if not picked:
                hint = "没有勾选任何分区，点「筛选」选一个"
            elif has_any:
                hint = "勾选的分区里还没有便条，换个勾选或点右上角写一条"
            else:
                hint = "还没有便条，点右上角写一句"
            self._label(note_card, hint,
                        12, TEXT_MID, bg=CARD, justify="left", anchor="w").pack(
                fill="x", padx=self.t.S(14), pady=(self.t.S(4), self.t.S(10)))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", pady=(0, self.t.S(10)))
        stats = [
            (str(data.wallet), data.system.get("currency", "币"),
             BAD if data.wallet < 0 else ACCENT),
            (str(sum(1 for t in data.tasks() if t.get("done"))), "今日完成", OKC),
            (str(data.data["stats"].get("completed", 0)), "累计完成", "#e0872b"),
            (str(sum(int(i.get("qty", 0)) for i in data.inventory())), "物品", "#3a8ee6"),
        ]
        for i, (num, label, color) in enumerate(stats):
            card = tk.Frame(row, bg=CARD, highlightthickness=1, highlightbackground=LINEC)
            card.pack(side="left", expand=True, fill="x",
                      padx=(0 if i == 0 else self.t.S(8), 0))
            tk.Label(card, text=num, bg=CARD, fg=color,
                     font=self._font(24, True)).pack(pady=(self.t.S(10), 0))
            tk.Label(card, text=label, bg=CARD, fg=DIM,
                     font=self._font(10)).pack(pady=(0, self.t.S(10)))

        # 属性概览
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(self.t.S(6), self.t.S(4)))
        self._label(head, data.system.get("attr_label", "属性"), 13, TEXT, True,
                    bg=BG).pack(side="left")
        chips_bar = HScrollFrame(body, BG, height=self.t.S(46))
        chips_bar.pack(fill="x", pady=(0, self.t.S(4)))
        self.attr_bar = HBar(body, command=chips_bar.canvas.xview, bg=BG)
        chips_bar.canvas.configure(xscrollcommand=self.attr_bar.set)

        def _attr_bar_sync(_event=None):
            """属性多到超出窗口宽度时，才在中间下面显示小拖动条。"""
            try:
                total = max(1, chips_bar.inner.winfo_width())
                view = max(1, chips_bar.canvas.winfo_width())
                need = total > view + 4
                if need and not self.attr_bar.winfo_ismapped():
                    self.attr_bar.set_length(min(self.t.S(240),
                                                 max(self.t.S(90), int(view * 0.45))))
                    self.attr_bar.pack(anchor="center", after=chips_bar,
                                       pady=(0, self.t.S(10)))
                elif not need and self.attr_bar.winfo_ismapped():
                    self.attr_bar.pack_forget()
            except Exception:
                pass

        chips_bar.inner.bind("<Configure>", _attr_bar_sync, add="+")
        chips_bar.canvas.bind("<Configure>", _attr_bar_sync, add="+")
        chips = chips_bar.inner
        for a in data.attributes():
            view = data.attr_view(a)
            lv = view["level"]
            color = level_color(lv)
            chip = tk.Frame(chips, bg=LEVEL_BADGE_BG, highlightthickness=1,
                            highlightbackground=color)
            chip.pack(side="left", padx=(0, self.t.S(8)), pady=self.t.S(4))
            tk.Label(chip, text=a["name"], bg=LEVEL_BADGE_BG, fg=color,
                     font=self._font(10)).pack(side="left",
                                               padx=(self.t.S(10), self.t.S(6)),
                                               pady=self.t.S(6))
            tk.Label(chip, text=preset_level_text(self.data, lv), bg=LEVEL_BADGE_BG,
                     fg=color,
                     font=self._font(13, True)).pack(side="left",
                                                     padx=(0, self.t.S(10)),
                                                     pady=self.t.S(4))
            for w in (chip, *chip.winfo_children()):
                w.bind("<Enter>",
                       lambda e, a=a, v=view, c=chip: self._level_hover(a, v, c))
                w.bind("<Leave>", lambda e: self.level_tip.hide_later())
        chips_bar.attach(chips)

        # 今日任务进度
        self._label(body, "今日任务", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(self.t.S(6), self.t.S(4)))
        today = [t for t in data.tasks() if t.get("kind") == "daily"]
        today = self._sorted_by_countdown(today)
        frame = self._card(body, (0, self.t.S(12)))
        if not today:
            self._label(frame, "还没有每日任务", 11, DIM).pack(pady=self.t.S(14))
        for task in today:
            line = tk.Frame(frame, bg=CARD)
            line.pack(fill="x", padx=self.t.S(14), pady=self.t.S(7))
            mark = "✓" if task.get("done") else "○"
            self._label(line, mark, 13, OKC if task.get("done") else DIM).pack(side="left")
            self._label(line, task["name"], 12, TEXT).pack(side="left",
                                                               padx=self.t.S(8))
            self._label(line, "%d/%d" % (task.get("progress", 0), task.get("target", 1)),
                        11, DIM).pack(side="right")

        # 最近完成的任务（最近 20 条，可滚动）
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, self.t.S(4)))
        self._label(head, "最近完成", 13, FG, True, bg=BG).pack(side="left")
        self._label(head, "最近 20 条", 9, DIM, bg=BG).pack(side="left",
                                                            padx=self.t.S(8))
        self._button(head, "清空", self.clear_log, "ghost").pack(side="right")
        log_scroll = ScrollFrame(body, BG, height=self.t.S(88))
        log_scroll.pack(fill="x", pady=(0, self.t.S(10)))
        log_card = self._card(log_scroll.inner, (0, 0))
        # 只显示"真正完成/达成"的条目；没完成的扣惩罚只进「记录」页，不在这里刷屏
        logs = [x for x in data.data.get("log", [])
                if x.get("task") and "没完成" not in str(x.get("text") or "")][:20]
        if not logs:
            self._label(log_card, "还没有完成记录，去完成任务吧", 11, DIM).pack(
                pady=self.t.S(14))
        for item in logs:
            line = tk.Frame(log_card, bg=CARD)
            line.pack(fill="x", padx=self.t.S(14), pady=self.t.S(4))
            self._label(line, "✕", 10, "#c9c1dc").pack(side="right")
            del_btn = line.winfo_children()[-1]
            del_btn.bind("<Button-1>",
                         lambda e, lid=item.get("id"): self.del_log(lid))
            del_btn.configure(cursor="hand2")
            self._label(line, item.get("t", ""), 9, TEXT_FAINT).pack(side="left")
            self._label(line, item.get("text", ""), 11, TEXT_MID).pack(
                side="left", padx=self.t.S(10))

        # 滚轮：整页可滚，鼠标在最近完成里时滚那一块
        scroll.bind_wheel(body)
        log_scroll.bind_wheel(log_scroll.inner)

    def del_log(self, lid):
        if lid:
            self.data.del_log(lid)
        self.show(self.tab)

    def clear_log(self):
        if not self.data.data.get("log"):
            return
        if messagebox.askokcancel("清空动态", "把「最近动态」全部清空？"):
            self.data.clear_log()
            self.show(self.tab)

    # ------------------------------------------------------------ 任务
    def open_settlements(self):
        """任务页「最近结算」：看最近 10 次结算，可撤销 / 改成完成或未完成。"""
        panel = getattr(self, "_settle_panel", None)
        if panel is not None:
            try:
                panel.win.lift()
                panel.refresh()
                return
            except Exception:
                self._settle_panel = None
        try:
            self._settle_panel = SettleDialog(self)
        except Exception:
            self._settle_panel = None

    def close_settlements(self):
        panel, self._settle_panel = getattr(self, "_settle_panel", None), None
        if panel is not None:
            try:
                panel.close()
            except Exception:
                pass

    def set_language(self, code: str) -> None:
        """切换语言：交给 manager 存盘并重建页面。"""
        try:
            self.app.set_app_language(code)
        except Exception:
            i18n.set_language(code)
        self.show("settings")

    def _tab_tasks(self):
        t = self.t
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._label(bar, "任务", 13, FG, True, bg=BG).pack(side="left")
        self._gate(bar, "＋ 新任务", "add_task", self.add_task).pack(side="right")
        self._button(bar, "最近结算", self.open_settlements, "ghost").pack(
            side="right", padx=t.S(6))

        # 上方分类：全部 / 每日 / 限时 / 特殊 / 无尽
        kinds = (("all", "全部"), ("daily", "每日"), ("timed", "限时"),
                 ("once", "特殊"), ("endless", "无尽"))
        current = getattr(self, "task_filter", "all")
        chips = tk.Frame(self.content, bg=BG)
        chips.pack(fill="x", pady=(0, t.S(8)))
        all_tasks = self.data.tasks()

        # 右侧：按完成状态筛选（未完成 / 已完成），默认都勾选
        show_todo = bool(getattr(self, "task_show_todo", True))
        show_done = bool(getattr(self, "task_show_done", True))
        self.task_show_todo, self.task_show_done = show_todo, show_done
        status_bar = tk.Frame(chips, bg=BG)
        status_bar.pack(side="right", padx=(t.S(6), 0))
        for attr, label in (("task_show_todo", "未完成"),
                            ("task_show_done", "已完成")):
            var = tk.BooleanVar(value=bool(getattr(self, attr, True)))
            tk.Checkbutton(status_bar, text=label, variable=var,
                           command=lambda a=attr, v=var:
                               self._set_task_status_filter(a, v.get()),
                           bg=BG, activebackground=BG, activeforeground=TEXT,
                           selectcolor=CARD, fg=TEXT_MID, bd=0,
                           highlightthickness=0, font=self._font(11),
                           takefocus=0, cursor="hand2",
                           padx=t.S(4), pady=t.S(4)).pack(side="left",
                                                          padx=(t.S(4), 0))

        for key, label in kinds:
            active = key == current
            count = len([x for x in all_tasks
                         if key == "all" or x.get("kind") == key])
            b = tk.Button(chips, text="%s %d" % (label, count),
                          command=lambda k=key: self.set_task_filter(k),
                          bd=0, relief="flat",
                          bg=NAV if active else CARD,
                          activebackground=NAV,
                          fg=ACCENT if active else TEXT_MID,
                          font=self._font(11, bold=active), cursor="hand2",
                          highlightthickness=0, takefocus=0,
                          padx=t.S(14), pady=t.S(4))
            b.pack(side="left", padx=(0, t.S(6)))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        category_tasks = [x for x in all_tasks
                          if current == "all" or x.get("kind") == current]
        tasks = [x for x in category_tasks if self._task_status_visible(x)]
        tasks = self._sorted_by_countdown(tasks)
        if not tasks:
            if not all_tasks:
                tip = "还没有任务，点右上角新建一个"
            elif not (self.task_show_todo or self.task_show_done):
                tip = "请至少勾选「未完成」或「已完成」"
            elif not category_tasks:
                tip = "这一类还没有任务"
            else:
                tip = "这一类没有符合筛选条件的任务"
            self._label(scroll.inner, tip, 11, DIM, bg=BG).pack(pady=t.S(20))
        cards, ids = [], []
        for task in tasks:
            cards.append(self._task_row(scroll.inner, task))
            ids.append(task["id"])
        # 只在“全部 + 两种状态都勾选”时允许拖拽排序，筛选状态下不排序
        if current == "all" and self.task_show_todo and self.task_show_done:
            self._enable_reorder(cards, ids, "tasks", "tasks")
        scroll.bind_wheel(scroll.inner)

    def open_note_filter(self, anchor):
        """概览便条的「筛选」：勾选哪些分区参与随机。"""
        if getattr(self, "_note_filter_panel", None) is not None:
            self._close_note_filter()
            return
        t = self.t
        sections = self.data.note_sections()
        state = dict(getattr(self, "ov_note_filters", {}))
        win = tk.Toplevel(self.win)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=LINEC)
        box = tk.Frame(win, bg=CARD)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(box, text="便条分区", bg=CARD, fg=TEXT,
                 font=self._font(11, True)).pack(anchor="w", padx=t.S(12),
                                                 pady=(t.S(8), t.S(4)))
        vars_ = {}
        for name in sections:
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x", padx=t.S(10), pady=t.S(1))
            var = tk.BooleanVar(value=state.get(name, True))
            vars_[name] = var
            tk.Checkbutton(row, text=name, variable=var, bg=CARD,
                           activebackground=CARD, activeforeground=TEXT,
                           selectcolor=PANEL, fg=TEXT, bd=0,
                           highlightthickness=0, font=self._font(11),
                           anchor="w", cursor="hand2").pack(side="left")
        btns = tk.Frame(box, bg=CARD)
        btns.pack(fill="x", padx=t.S(12), pady=(t.S(6), t.S(8)))
        self._button(btns, "取消", self._close_note_filter, "ghost").pack(
            side="right")
        self._button(btns, "确定", lambda: self._apply_note_filter(vars_),
                     "primary").pack(side="right", padx=t.S(6))
        win.update_idletasks()
        w = max(t.S(170), win.winfo_reqwidth())
        h = win.winfo_reqheight()
        try:
            x = anchor.winfo_rootx() + anchor.winfo_width() - w
            y = anchor.winfo_rooty() - h - t.S(6)
        except Exception:
            return
        left, top, right, bottom = work_area()
        x = min(max(x, left + t.S(4)), max(left + t.S(4), right - w - t.S(4)))
        y = max(y, top + t.S(4))
        win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        win.bind("<Escape>", lambda e: self._close_note_filter())
        win.deiconify()
        win.lift()
        self._note_filter_panel = win

    def _apply_note_filter(self, vars_):
        self.ov_note_filters = {k: bool(v.get()) for k, v in vars_.items()}
        self._close_note_filter()
        self.show("overview")

    def _close_note_filter(self):
        win = getattr(self, "_note_filter_panel", None)
        self._note_filter_panel = None
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    def _level_hover(self, attr, view, chip):
        """概览里把鼠标放到属性上：浮出升级进度条。"""
        if getattr(self, "level_tip", None) is None:
            self.level_tip = LevelTip(self)
        try:
            x = chip.winfo_rootx() + chip.winfo_width() // 2
            y = chip.winfo_rooty()
        except Exception:
            return
        self.level_tip.show_later(attr, view, x, y)

    def set_task_filter(self, key: str):
        self.task_filter = key
        self.show("tasks")

    def _set_task_status_filter(self, attr: str, value):
        """任务页右侧“未完成 / 已完成”勾选变化：记住状态并重画。"""
        setattr(self, attr, bool(value))
        self.show("tasks")

    def _task_status_visible(self, task) -> bool:
        """按“未完成 / 已完成”的勾选决定一条任务是否显示。"""
        show_todo = bool(getattr(self, "task_show_todo", True))
        show_done = bool(getattr(self, "task_show_done", True))
        done = bool(task.get("done"))
        return (show_todo and not done) or (show_done and done)

    def _sorted_by_countdown(self, tasks):
        """每日 / 限时任务按倒计时由少到多排，其余（特殊 / 无尽）保持原顺序放后面。"""
        def key(pair):
            index, task = pair
            left = self.data.task_countdown(task)
            if left is None:
                return (1, 0, index)
            return (0, max(0, int(left)), index)
        return [t for _i, t in sorted(enumerate(tasks), key=key)]

    def _enable_reorder(self, cards, ids, collection, tab):
        if len(cards) < 2:
            self._sorter = None
            return
        sorter = DragSorter(self, collection, cards, ids,
                            lambda: self.show(tab))
        self._sorter = sorter
        for i, card in enumerate(cards):
            add_reorder_handle(self, card, i, sorter)

    def _task_row(self, parent, task):
        t = self.t
        card = tk.Frame(parent, bg=CARD, highlightthickness=1,
                        highlightbackground=LINEC)
        card.pack(fill="x", pady=(0, t.S(8)))
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x", padx=t.S(14), pady=(t.S(10), 0))

        done = task.get("done")
        failed = task.get("failed")
        name = task.get("name", "")
        color = DIM if done and not failed else TEXT
        self._label(top, ("✓ " if done and not failed else ("✗ " if failed else "")),
                    12, BAD if failed else OKC).pack(side="left")
        self._label(top, name, 13, color, True).pack(side="left", padx=(t.S(4), t.S(8)))

        kind = task.get("kind", "daily")
        badge = tk.Label(top, text=KIND_LABEL.get(kind, "任务"), bg=CARD_SOFT,
                         fg=ACCENT if kind == "daily" else KIND_COLOR.get(kind, ACCENT),
                 font=self._font(9),
                         padx=t.S(6), pady=t.S(1))
        badge.pack(side="left")

        if task.get("due") and kind in ("timed", "daily"):
            left = ""
            try:
                due = dt.datetime.strptime(task["due"], "%Y-%m-%d %H:%M")
                delta = due - dt.datetime.now()
                if delta.total_seconds() > 0:
                    left = "剩 %d 小时" % max(1, int(delta.total_seconds() // 3600))
                else:
                    left = "已过期"
            except Exception:
                left = task["due"]
            prefix = ""
            if kind == "daily":
                prefix = "每 %d 天 · " % max(1, int(task.get("period", 1) or 1))
            self._label(top, "%s%s · %s" % (prefix, task["due"], left), 9, DIM).pack(
                side="left", padx=t.S(8))

        # 右侧操作
        ops = tk.Frame(top, bg=CARD)
        ops.pack(side="right")
        timer_mode = task.get("mode") == "timer"
        if not done:
            if timer_mode:
                state = self.data.timer_state(task)
                if state == "idle":
                    self._button(ops, "开始",
                                 lambda: self.start_timer(task["id"]),
                                 "primary").pack(side="left", padx=t.S(4))
                elif state == "running":
                    self._button(ops, "计时中",
                                 lambda: self.open_timer_window(task["id"]),
                                 "primary").pack(side="left", padx=t.S(4))
                else:
                    self._button(ops, "去结算",
                                 lambda: self.open_timer_window(task["id"]),
                                 "primary").pack(side="left", padx=t.S(4))
            else:
                self._button(ops, "完成", lambda: self.bump_task(task["id"]),
                             "primary").pack(side="left", padx=t.S(4))
            if kind == "timed":
                self._button(ops, "放弃", lambda: self.give_up(task["id"]),
                             "danger").pack(side="left", padx=t.S(4))
            elif kind == "endless" and int(task.get("progress", 0)) > 0:
                self._button(ops, "撤销", lambda: self.undo_task(task["id"]),
                             "ghost").pack(side="left", padx=t.S(4))
        else:
            self._button(ops, "撤销", lambda: self.undo_task(task["id"]),
                         "ghost").pack(side="left", padx=t.S(4))
        self._button(ops, "编辑", lambda: self.edit_task(task["id"]),
                     "ghost").pack(side="left", padx=t.S(4))
        self._button(ops, "删除", lambda: self.del_task(task["id"]),
                     "ghost").pack(side="left", padx=t.S(4))

        # 描述 + 进度
        bottom = tk.Frame(card, bg=CARD)
        bottom.pack(fill="x", padx=t.S(14), pady=(t.S(4), t.S(10)))
        if task.get("desc"):
            self._label(bottom, task["desc"], 10, DIM).pack(side="left")
        right = tk.Frame(bottom, bg=CARD)
        right.pack(side="right")
        if timer_mode and not done:
            state = self.data.timer_state(task)
            if state == "running":
                remain = self.data.timer_remaining(task)
                self._label(right, "剩余 %02d:%02d" % divmod(remain, 60), 10,
                            ACCENT).pack(side="left", padx=(0, t.S(8)))
            elif state == "finished":
                self._label(right, "时间到，去结算", 10, OKC).pack(
                    side="left", padx=(0, t.S(8)))
            else:
                self._label(right, "计时 %d 分钟" % int(task.get("timer_minutes", 25)),
                            10, DIM).pack(side="left", padx=(0, t.S(8)))
            self._label(right, "%d/%d" % (task.get("progress", 0),
                                          task.get("target", 1)),
                        10, DIM).pack(side="left")
        elif kind == "endless":
            self._label(right, "已完成 %d 次" % int(task.get("progress", 0)),
                        10, "#8e5ce7").pack(side="left")
        else:
            self._label(right, "%d/%d" % (task.get("progress", 0),
                                          task.get("target", 1)),
                        10, DIM).pack(side="left", padx=(0, t.S(8)))
            progress = min(1.0, float(task.get("progress", 0))
                           / max(1, int(task.get("target", 1))))
            self._bar(right, progress, t.S(90), t.S(6)).pack(side="left")

        if self.data.auto_reward_on("task") and task.get("auto_level"):
            reward = "自动（%s）" % self.data.auto_level_name(task["auto_level"])
        else:
            reward = fmt_reward(task.get("reward") or {},
                                self.data.system.get("currency", "币"))
        penalty = fmt_attrs((task.get("penalty") or {}).get("attrs") or {})
        if i18n.is_english():
            tip = "Reward " + reward + ((", penalty " + penalty + " exp")
                                        if penalty else "")
        else:
            tip = "奖励 " + reward + (("　失败 " + penalty + " 经验")
                                      if penalty else "")
        self._label(card, tip, 9, TEXT_DIM).pack(anchor="w", padx=t.S(14),
                                                  pady=(0, t.S(8)))
        return card

    def _auto_level_spec(self):
        """自动分配奖励开启时，表单里用「奖励等级」替代手填奖励。"""
        opts = self.data.auto_level_options() or [("", "（还没有等级）")]
        return {"key": "auto_level", "label": "奖励等级", "type": "select",
                "options": opts, "default": opts[0][0],
                "hint": "完成后按这个等级随机发放（在 设置 → 自动分配奖励 里调）"}

    def _auto_attrs_spec(self, values=None):
        """自动分配时保留「属性」这一页，但改成勾选：只有勾上的属性才会被随机加/扣。"""
        names = [a["name"] for a in self.data.attributes()]
        if not names:
            names = ["（还没有属性）"]
        return {"key": "auto_attrs", "label": "参与分配的属性", "type": "checks",
                "options": names,
                "hint": "勾上的属性才会按等级里的区间随机加经验 / 扣经验，没勾的不动"}

    def add_task(self):
        if not self.data.feature_unlocked("add_task"):
            self.app.toast(self.data.feature_locked_text("add_task"))
            return
        auto = self.data.auto_reward_on("task")
        specs = [
            {"key": "name", "label": "任务名", "type": "text", "default": ""},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
            {"key": "kind", "label": "类型", "type": "choice", "default": "daily",
             "options": [("daily", "每日"), ("timed", "限时"), ("once", "特殊"),
                         ("endless", "无尽")]},
            {"key": "mode", "label": "判定方式", "type": "choice",
             "default": "manual",
             "options": [("manual", "自判断"), ("timer", "计时型")]},
            {"key": "timer_minutes", "label": "所需时间(分钟)", "type": "number",
             "min": 1, "max": 600, "default": "25",
             "hint": "计时型任务：点「开始」后走完这段时间才算完成",
             "show_if": {"key": "mode", "values": ["timer"]}},
            {"key": "period", "label": "周期(天)", "type": "number", "min": 1,
             "default": "1",
             "hint": "每日任务用：每 N 天一轮，到截止时间自动重置",
             "show_if": {"key": "kind", "values": ["daily"]}},
            {"key": "target", "label": "目标次数", "type": "number", "min": 1,
             "default": "1",
             "show_if": {"key": "kind", "values": ["daily", "timed", "once"]}},
            {"key": "wallet", "label": "奖励货币", "type": "number", "min": 0,
             "max": 9999, "default": "2"},
            {"key": "attrs", "label": "奖励 / 惩罚", "type": "attrs",
             "options": [a["name"] for a in self.data.attributes()],
             "collapsed": True},
            {"key": "items", "label": "奖励物品", "type": "items",
             "options": [{"id": s["id"], "name": s["name"],
                          "category": s.get("category", "")}
                         for s in self.data.shop()],
             "collapsed": True},
            {"key": "due", "label": "截止时间", "type": "datetime", "default": ""},
        ]
        if auto:                    # 开了自动分配奖励：只选等级，不手填奖励
            specs = [sp for sp in specs
                     if sp["key"] not in ("wallet", "attrs", "items")]
            specs.insert(len(specs) - 1, self._auto_attrs_spec())
            specs.insert(len(specs) - 1, self._auto_level_spec())
        self.app.pet_event("question")
        dlg = FormDialog(self, "新建任务", specs)
        if not dlg.result:
            self.app.pet_event("rest")
            return
        r = dlg.result
        name = (r.get("name") or "").strip()
        if not name:
            return
        try:
            target = max(1, int((r.get("target") or "1").strip()))
        except ValueError:
            target = 1
        try:
            wallet = int((r.get("wallet") or "0").strip())
        except ValueError:
            wallet = 0
        try:
            period = max(1, int((r.get("period") or "1").strip()))
        except ValueError:
            period = 1
        if r.get("kind", "daily") != "daily":   # 限时/一次任务没有周期
            period = 1
        mode, minutes = self._timer_from(r)
        reward = {"wallet": wallet, "attrs": r.get("reward_attrs") or {},
                  "items": self._reward_items_from(r)}
        penalty = {"attrs": r.get("penalty_attrs") or {}}
        auto_level = ""
        auto_attrs = None
        if auto:
            auto_level = r.get("auto_level") or ""
            auto_attrs = list(r.get("auto_attrs") or [])
            reward = {"wallet": 0, "attrs": {}, "items": []}
            penalty = {}
        self.data.add_task(name, r.get("kind", "daily"), target,
                           (r.get("desc") or "").strip(),
                           reward, penalty,
                           parse_due(r.get("due", "")), period, mode, minutes,
                           auto_level=auto_level, auto_attrs=auto_attrs)
        self._mark("new_task")
        self.show("tasks")
        self.app.pet_event("realization")

    @staticmethod
    def _timer_from(result):
        mode = "timer" if result.get("mode") == "timer" else "manual"
        try:
            minutes = max(1, min(600, int(str(result.get("timer_minutes") or 25).strip())))
        except (TypeError, ValueError):
            minutes = 25
        return mode, minutes

    def _reward_items_from(self, result):
        items = []
        for sid, qty in (result.get("reward_items") or {}).items():
            try:
                qty = int(qty)
            except Exception:
                continue
            shop_item = self.data.shop_by_id(sid)
            if qty > 0 and shop_item:
                items.append({"name": shop_item["name"], "qty": qty,
                              "effects": shop_item.get("effects") or {},
                              "random": shop_item.get("random") or {},
                              "wallet": shop_item.get("wallet", 0),
                              "wallet_random": shop_item.get("wallet_random") or [],
                              "drops": shop_item.get("drops") or [],
                              "desc": shop_item.get("desc", "")})
        return items

    def _items_prefill(self, task):
        chosen = {}
        by_name = {s["name"]: s["id"] for s in self.data.shop()}
        for it in (task.get("reward") or {}).get("items") or []:
            sid = by_name.get(it.get("name"))
            if sid:
                chosen[sid] = int(it.get("qty", 1) or 1)
        return chosen

    def edit_task(self, tid):
        task = self.data.task_by_id(tid)
        if not task:
            return
        auto = self.data.auto_reward_on("task")
        specs = [
            {"key": "name", "label": "任务名", "type": "text", "default": ""},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
            {"key": "kind", "label": "类型", "type": "choice", "default": "daily",
             "options": [("daily", "每日"), ("timed", "限时"), ("once", "特殊"),
                         ("endless", "无尽")]},
            {"key": "mode", "label": "判定方式", "type": "choice",
             "default": "manual",
             "options": [("manual", "自判断"), ("timer", "计时型")]},
            {"key": "timer_minutes", "label": "所需时间(分钟)", "type": "number",
             "min": 1, "max": 600, "default": "25",
             "hint": "计时型任务：点「开始」后走完这段时间才算完成",
             "show_if": {"key": "mode", "values": ["timer"]}},
            {"key": "period", "label": "周期(天)", "type": "number", "min": 1,
             "default": "1",
             "hint": "每日任务用：每 N 天一轮，到截止时间自动重置",
             "show_if": {"key": "kind", "values": ["daily"]}},
            {"key": "target", "label": "目标次数", "type": "number", "min": 1,
             "default": "1",
             "show_if": {"key": "kind", "values": ["daily", "timed", "once"]}},
            {"key": "wallet", "label": "奖励货币", "type": "number", "min": 0,
             "max": 9999, "default": "0"},
            {"key": "attrs", "label": "奖励 / 惩罚", "type": "attrs",
             "options": [a["name"] for a in self.data.attributes()],
             "collapsed": True},
            {"key": "items", "label": "奖励物品", "type": "items",
             "options": [{"id": s["id"], "name": s["name"],
                          "category": s.get("category", "")}
                         for s in self.data.shop()],
             "collapsed": True},
            {"key": "due", "label": "截止时间", "type": "datetime", "default": ""},
        ]
        if auto:
            specs = [sp for sp in specs
                     if sp["key"] not in ("wallet", "attrs", "items")]
            specs.insert(len(specs) - 1, self._auto_attrs_spec())
            specs.insert(len(specs) - 1, self._auto_level_spec())
        values = {
            "name": task.get("name", ""), "desc": task.get("desc", ""),
            "kind": task.get("kind", "daily"), "target": task.get("target", 1),
            "period": task.get("period", 1),
            "mode": task.get("mode", "manual"),
            "timer_minutes": task.get("timer_minutes", 25),
            "wallet": (task.get("reward") or {}).get("wallet", 0),
            "attrs": {"reward": (task.get("reward") or {}).get("attrs") or {},
                      "penalty": (task.get("penalty") or {}).get("attrs") or {}},
            "items": self._items_prefill(task),
            "due": task.get("due", ""),
        }
        if auto:
            values["auto_level"] = task.get("auto_level") or ""
            if task.get("auto_attrs") is not None:
                values["auto_attrs"] = list(task.get("auto_attrs") or [])
        dlg = FormDialog(self, "编辑任务", specs, values)
        if not dlg.result:
            return
        r = dlg.result
        try:
            target = max(1, int((r.get("target") or "1").strip()))
        except ValueError:
            target = 1
        try:
            wallet = int((r.get("wallet") or "0").strip())
        except ValueError:
            wallet = 0
        try:
            period = max(1, int((r.get("period") or "1").strip()))
        except ValueError:
            period = 1
        if r.get("kind", "daily") != "daily":
            period = 1
        mode, minutes = self._timer_from(r)
        reward = {"wallet": wallet, "attrs": r.get("reward_attrs") or {},
                  "items": self._reward_items_from(r)}
        penalty = {"attrs": r.get("penalty_attrs") or {}}
        auto_level = ""
        auto_attrs = None
        if auto:
            auto_level = r.get("auto_level") or ""
            auto_attrs = list(r.get("auto_attrs") or [])
            reward = {"wallet": 0, "attrs": {}, "items": []}
            penalty = {}
        self.data.update_task(
            tid, name=(r.get("name") or task["name"]).strip(),
            desc=(r.get("desc") or "").strip(), kind=r.get("kind", "daily"),
            target=target, period=period, mode=mode, timer_minutes=minutes,
            reward=reward, penalty=penalty,
            auto_level=auto_level, auto_attrs=auto_attrs,
            due=parse_due(r.get("due", "")))
        self.show("tasks")

    def bump_task(self, tid):
        completed = self.data.complete(tid)
        self.show("tasks")
        if not completed:
            return
        task = self.data.task_by_id(tid) or {}
        name = task.get("name", "")
        granted = task.get("last_grant") or {}
        detail = self.data._grant_summary(granted)
        auto = bool(task.get("auto_level")) and self.data.auto_reward_on("task")
        if auto:
            # 分级任务：小白播报这次随机到的奖励
            self.app.pet_say("完成「%s」" % name,
                             detail or "这次什么都没摇到…", hold=4600)
            self.app.toast("「%s」完成" % name, sub=detail or "这次没有奖励")
        else:
            self.app.toast("「%s」完成，奖励 %s" % (
                name, fmt_reward(task.get("reward") or {},
                                 self.data.system.get("currency", "币"))))
        self.app.pet_event("cool")

    def undo_task(self, tid):
        self.data.undo(tid)
        self.show("tasks")
        self.app.pet_event("speechless")

    # ------------------------------------------------------------ 计时型任务
    def start_timer(self, tid):
        if not self.data.start_task_timer(tid):
            self.app.toast("这个任务已经完成了")
            return
        self.show("tasks")
        self.app.open_timer("task", tid)

    def open_timer_window(self, tid):
        self.app.open_timer("task", tid)

    def del_task(self, tid):
        task = self.data.task_by_id(tid)
        if not task:
            return
        if not messagebox.askokcancel("删除任务", "确定删除「%s」？" % task["name"]):
            return
        self.data.del_task(tid)
        self.show("tasks")

    def give_up(self, tid):
        task = self.data.task_by_id(tid)
        if not task:
            return
        if not messagebox.askokcancel(
                "放弃任务", "「%s」判定失败，会按惩罚扣属性，确定？" % task["name"]):
            return
        self.data.give_up(tid)
        self.show("tasks")
        self.app.pet_event("speechless")

    # ------------------------------------------------------------ 新手任务
    def _tab_guide(self):
        t = self.t
        data = self.data
        idx = data.tutorial_index()
        total = len(system.TUTORIAL_QUESTS)

        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._label(bar, "新手任务", 13, FG, True, bg=BG).pack(side="left")
        self._label(bar, "%d / %d" % (min(idx, total), total), 10, DIM,
                    bg=BG).pack(side="left", padx=t.S(10))
        if idx < total:
            self._label(bar, "当前：%s" % i18n.T(system.TUTORIAL_QUESTS[idx]["title"]),
                        10, ACCENT, bg=BG).pack(side="left", padx=t.S(6))
            self._button(bar, "我是老手，直接跳过", self.skip_tutorial,
                         "ghost").pack(side="right")
        else:
            self._label(bar, "全部完成，去探索吧", 10, OKC, bg=BG).pack(
                side="left", padx=t.S(6))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        for i, quest in enumerate(system.TUTORIAL_QUESTS):
            done = i < idx
            current = (i == idx)
            locked = i > idx
            card = tk.Frame(scroll.inner, bg=CARD, highlightthickness=1,
                            highlightbackground=ACCENT if current else LINEC)
            card.pack(fill="x", pady=(0, t.S(8)))
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(2)))

            mark = "✓" if done else ("▶" if current else "🔒")
            color = OKC if done else (ACCENT if current else DIM)
            tk.Label(row, text=mark, bg=CARD, fg=color,
                     font=self._font(12, True)).pack(side="left")
            self._label(row, "第 %d 步 · %s" % (i + 1, i18n.T(quest["title"])), 12,
                        TEXT if not locked else DIM, True).pack(
                side="left", padx=t.S(8))

            ops = tk.Frame(row, bg=CARD)
            ops.pack(side="right")
            if done:
                self._label(ops, "已完成", 10, OKC).pack(side="right")
            elif current:
                ready = data.tutorial_done(quest["key"])
                self._button(ops, "完成" if ready else "未达成",
                             lambda: self.finish_quest(), 
                             "primary" if ready else "ghost").pack(side="right")
            else:
                self._label(ops, "待解锁", 10, DIM).pack(side="right")

            if not locked:
                self._label(card, quest["desc"], 10,
                            TEXT_MID if not done else DIM,
                            justify="left", anchor="w",
                            wraplength=max(t.S(320), self.w - t.S(320))).pack(
                    fill="x", padx=t.S(14), pady=(t.S(2), t.S(4)))
                if current:
                    ready = data.tutorial_done(quest["key"])
                    status = "✅ 已经检测到啦，点右边「完成」" if ready else "⏳ 还没检测到，去做一次吧"
                    self._label(card, status, 9, OKC if ready else "#b07a2a").pack(
                        anchor="w", padx=t.S(14), pady=(0, t.S(8)))
                else:
                    self._label(card, "已完成", 9, DIM).pack(
                        anchor="w", padx=t.S(14), pady=(0, t.S(8)))
            else:
                self._label(card, "完成前面的任务后解锁", 9, DIM).pack(
                    anchor="w", padx=t.S(14), pady=(t.S(2), t.S(8)))
        scroll.bind_wheel(scroll.inner)

    def skip_tutorial(self):
        """我是老手：一次把九条新手任务全部标记完成（不发终章成就）。"""
        if not messagebox.askokcancel(
                "跳过新手任务",
                "把剩下的新手任务全部标记完成？\n"
                "所有功能会立刻解锁（「初出茅庐」这个成就不会自动发放）。"):
            return
        if not self.data.tutorial_skip():
            self.app.toast("新手任务已经全部完成了")
            return
        self.show("guide")
        self.app.toast("已跳过新手任务，全部功能解锁")

    def finish_quest(self):
        result = self.data.tutorial_finish()
        if not result:
            self.app.toast("这一条还没达成哦")
            return
        if result == "complete":
            self.show("guide")
            self.app.pet_event("happy")
            dialogs.MessageDialog(
                self.app, "恭喜宿主！", system.FINISH_TEXT, ok_only=True)
            self.show("achv")
            return
        cur = self.data.tutorial_current()
        self.show("guide")
        self.app.pet_event("smile")          # 过一个新手任务就笑一下
        if cur is not None:
            self.app.toast("新任务：%s" % cur["title"])

    def _mark(self, key):
        """记一笔新手任务的进度（顺手提示一下）。"""
        try:
            if self.data.mark_tutorial(key):
                self.app.toast("新手任务达成，去「新手」页领取")
        except Exception:
            pass

    def _gate(self, parent, text, feature, command, kind="primary"):
        """功能没解锁时给一个带锁的按钮。"""
        if self.data.feature_unlocked(feature):
            return self._button(parent, text, command, kind)

        def blocked():
            self.app.toast(self.data.feature_locked_text(feature))
        return self._button(parent, "🔒 " + i18n.T(text), blocked, "ghost")

    # ------------------------------------------------------------ 属性
    def _tab_attrs(self):
        label = self.data.system.get("attr_label", "属性")
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, self.t.S(8)))
        self._label(bar, label, 13, FG, True, bg=BG).pack(side="left")
        self._gate(bar, "＋ 新属性", "add_attr", self.add_attr).pack(side="right")

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        attrs = self.data.attributes()
        if not attrs:
            self._label(scroll.inner, "还没有属性，点右上角新建", 11, DIM,
                        bg=BG).pack(pady=self.t.S(20))
        cards, ids = [], []
        for a in attrs:
            cards.append(self._attr_row(scroll.inner, a))
            ids.append(a["id"])
        self._enable_reorder(cards, ids, "attributes", "attrs")
        scroll.bind_wheel(scroll.inner)

    def _attr_row(self, parent, attr):
        t = self.t
        view = self.data.attr_view(attr)
        card = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINEC)
        card.pack(fill="x", pady=(0, t.S(8)))
        line = tk.Frame(card, bg=CARD)
        line.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(4)))

        lv = view["level"]
        color = level_color(lv)
        plate = tk.Frame(line, bg=LEVEL_BADGE_BG)
        plate.pack(side="left")
        tk.Label(plate, text=attr["name"], bg=LEVEL_BADGE_BG, fg=color,
                 font=self._font(13, True), padx=t.S(10),
                 pady=t.S(2)).pack(side="left")
        tk.Label(plate, text=preset_level_text(self.data, lv), bg=LEVEL_BADGE_BG,
                 fg=color,
                 font=self._font(12, True), padx=t.S(4)).pack(side="left")
        if attr.get("desc"):
            self._label(line, attr["desc"], 10, DIM).pack(side="left", padx=t.S(10))

        ops = tk.Frame(line, bg=CARD)
        ops.pack(side="right")
        self._button(ops, "删除", lambda: self.del_attr(attr["id"]), "ghost").pack(
            side="right")
        self._button(ops, "编辑", lambda: self.edit_attr(attr["id"]), "ghost").pack(
            side="right", padx=t.S(3))
        self._button(ops, "＋", lambda: self.bump_attr(attr["id"], 1), "primary").pack(
            side="right", padx=t.S(3))
        self._button(ops, "－", lambda: self.bump_attr(attr["id"], -1), "ghost").pack(
            side="right", padx=(0, t.S(3)))
        self._label(ops, "%d/%d" % (view["exp"], view["need"]), 10, DIM).pack(
            side="right", padx=t.S(10))

        # 进度条：底色和填充都跟层数走（一层是白的，所以槽用深色）
        track_h = t.S(8)
        outer = tk.Frame(card, bg=LEVEL_BADGE_BG, height=track_h,
                         highlightthickness=1, highlightbackground="#241f38")
        outer.pack(fill="x", padx=t.S(14), pady=(0, t.S(12)))
        # 填充内缩 1px，白条才不会和卡片的浅色底连成一片
        inner = tk.Frame(outer, bg=color, height=max(2, track_h - 2))
        inner.place(x=1, y=1,
                    relwidth=max(0.0, min(1.0, view["exp"] / max(1, view["need"]))),
                    height=max(2, track_h - 2))
        return card

    def add_attr(self):
        if not self.data.feature_unlocked("add_attr"):
            self.app.toast(self.data.feature_locked_text("add_attr"))
            return
        specs = [
            {"key": "name", "label": "名称", "type": "text", "default": ""},
            {"key": "exp", "label": "初始经验", "type": "number", "min": 0,
             "default": "0"},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
        ]
        self.app.pet_event("question")
        dlg = FormDialog(self, "新建属性", specs)
        if not dlg.result:
            self.app.pet_event("rest")
            return
        r = dlg.result
        name = (r.get("name") or "").strip()
        if not name:
            self.app.pet_event("rest")
            return
        try:
            exp = int((r.get("exp") or "0").strip())
        except ValueError:
            exp = 0
        if not self.data.add_attribute(name, exp, (r.get("desc") or "").strip()):
            messagebox.showwarning("重名", "已经有同名属性了")
            self.app.pet_event("rest")
        else:
            self._mark("new_attr")
            self.app.pet_event("realization")
        self.show("attrs")

    def edit_attr(self, aid):
        attr = next((a for a in self.data.attributes() if a["id"] == aid), None)
        if not attr:
            return
        view = self.data.attr_view(attr)
        specs = [
            {"key": "name", "label": "名称", "type": "text", "default": ""},
            {"key": "exp", "label": "累计经验", "type": "number", "min": 0,
             "default": "0",
             "hint": "当前 %s，每层分别要 10 / 100 / 1000 … 经验"
                     % preset_level_text(self.data, view["level"])},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
        ]
        dlg = FormDialog(self, "编辑属性", specs,
                         {"name": attr["name"], "exp": str(attr.get("exp", 0)),
                          "desc": attr.get("desc", "")})
        if not dlg.result:
            return
        r = dlg.result
        try:
            exp = int((r.get("exp") or attr.get("exp", 0)).strip())
        except ValueError:
            exp = int(attr.get("exp", 0))
        self.data.set_attribute(aid, exp, (r.get("name") or attr["name"]).strip(),
                                (r.get("desc") or "").strip())
        new_name = (r.get("name") or attr["name"]).strip()
        if new_name and new_name != attr["name"]:
            self.app.toast("已把「%s」改名为「%s」，任务/商店/背包里的同名属性一起改了"
                           % (attr["name"], new_name))
        self.show("attrs")

    def del_attr(self, aid):
        attr = next((a for a in self.data.attributes() if a["id"] == aid), None)
        if not attr:
            return
        if not messagebox.askokcancel("删除属性", "确定删除「%s」？" % attr["name"]):
            return
        self.data.del_attribute(aid)
        self.show("attrs")

    def bump_attr(self, aid, delta):
        attr = next((a for a in self.data.attributes() if a["id"] == aid), None)
        if not attr:
            return
        self.data.set_attribute(aid, max(0, int(attr.get("exp", 0)) + delta))
        self.show("attrs")

    # ------------------------------------------------------------ 物品栏
    def _tab_items(self):
        t = self.t
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._label(bar, "物品栏", 13, FG, True, bg=BG).pack(side="left")
        total = sum(int(i.get("qty", 0)) for i in self.data.inventory())
        self._label(bar, "共 %d 件" % total, 10, DIM, bg=BG).pack(side="left",
                                                                  padx=t.S(10))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        items = self.data.inventory()
        if not items:
            self._label(scroll.inner, "还没有物品。完成任务、或在商店兑换，都会放进这里",
                        11, DIM, bg=BG).pack(pady=t.S(20))
        cards, ids = [], []
        for it in items:
            card = tk.Frame(scroll.inner, bg=CARD, highlightthickness=1,
                            highlightbackground=LINEC)
            card.pack(fill="x", pady=(0, t.S(8)))
            cards.append(card)
            ids.append(it["id"])
            line = tk.Frame(card, bg=CARD)
            line.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(2)))
            self._label(line, it["name"], 13, TEXT, True).pack(side="left")
            cat = (it.get("category") or "").strip()
            if cat:
                tk.Label(line, text=cat, bg=CARD_SOFT, fg=ACCENT,
                         font=self._font(9, True), padx=t.S(6),
                         pady=t.S(1)).pack(side="left", padx=t.S(8))
            tk.Label(line, text="×%d" % int(it.get("qty", 0)), bg=CARD_SOFT,
                     fg=ACCENT, font=self._font(10, True), padx=t.S(6),
                     pady=t.S(1)).pack(side="left", padx=t.S(8))
            if it.get("desc"):
                self._label(line, it["desc"], 10, DIM).pack(side="left", padx=t.S(6))

            ops = tk.Frame(line, bg=CARD)
            ops.pack(side="right")
            self._button(ops, "丢弃", lambda i=it: self.drop_item(i), "ghost").pack(
                side="right")
            self._button(ops, "使用", lambda i=it: self.use_item(i), "primary").pack(
                side="right", padx=t.S(4))
            unit = self.data.recycle_price(it)
            cur_name = self.data.system.get("currency", "币")
            self._button(ops, "回收 %d" % unit,
                         lambda i=it: self.recycle_item(i), "ghost").pack(
                side="right", padx=t.S(4))
            if int(it.get("qty", 1)) > 1:
                self._button(ops, "全收 %d" % (unit * int(it.get("qty", 1))),
                             lambda i=it: self.recycle_item(i, all_qty=True),
                             "ghost").pack(side="right", padx=t.S(4))

            effects = fmt_item_effects(it, self.data.system.get("currency", "币"))
            self._label(card, ("使用效果：" + effects) if effects
                        else "使用效果：无（纯纪念品）", 9, TEXT_DIM).pack(
                anchor="w", padx=t.S(14), pady=(0, t.S(8)))
        self._enable_reorder(cards, ids, "inventory", "items")
        scroll.bind_wheel(scroll.inner)

    def use_item(self, item):
        iid = item["id"]
        cur = self.data.inventory_by_id(iid) or item
        timed = bool(cur.get("timer")) and int(cur.get("timer_minutes", 0) or 0) > 0
        started = float(cur.get("timer_start", 0) or 0) > 0
        if started:                      # 正在计时（或到点待结算）：把窗口叫出来
            self.app.open_timer("item", iid)
            return
        if timed:
            if self.data.start_item_timer(iid):
                self.app.open_timer("item", iid)
                self.app.toast("开始计时 %d 分钟" % int(cur.get("timer_minutes", 25)))
            self.show("items")
            return
        ok, msg = self.data.use_item(iid)
        self.app.toast(msg)
        self.show("items")
        if ok:
            self.app.pet_event("happy")

    def drop_item(self, item):
        if not messagebox.askokcancel("丢弃物品", "把「%s」全部丢掉？" % item["name"]):
            return
        self.data.del_inventory(item["id"])
        self.show("items")

    def recycle_item(self, item, all_qty: bool = False):
        """回收物品：按商店售价七折换货币（不足 1 按 1）。"""
        iid = item["id"]
        cur = self.data.inventory_by_id(iid) or item
        have = int(cur.get("qty", 1) or 1)
        qty = have if all_qty else 1
        unit = self.data.recycle_price(cur)
        total = unit * qty
        currency = self.data.system.get("currency", "币")
        if not messagebox.askokcancel(
                "回收物品",
                "回收「%s」×%d，可得 %d %s（商店售价的七折）？"
                % (cur.get("name", ""), qty, total, currency)):
            return
        ok, msg = self.data.recycle_item(iid, qty)
        self.app.toast(msg)
        self.show("items")
        if ok:
            self.app.pet_event("smile")

    # ------------------------------------------------------------ 商店
    def _tab_shop(self):
        # 分类面板开着的话，跟着页面一起刷新
        panel = getattr(self, "_shop_panel", None)
        if panel is not None:
            try:
                panel.refresh()
            except Exception:
                self._shop_panel = None
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, self.t.S(8)))
        self._label(bar, "商店", 13, FG, True, bg=BG).pack(side="left")
        self._label(bar, "余额 %d %s" % (self.data.wallet,
                                         self.data.system.get("currency", "币")),
                    11, BAD if self.data.wallet < 0 else ACCENT, True,
                    bg=BG).pack(side="left", padx=self.t.S(12))
        self._gate(bar, "＋ 新商品", "add_shop", self.add_shop).pack(side="right")

        # 分类（多了会横向溢出：可滚动 + 右边「展开 ▾」打开分类面板）
        t = self.t
        self._button(bar, "展开 ▾", self.open_shop_panel, "ghost").pack(
            side="right", padx=(t.S(6), 0))
        cats = self.data.shop_categories()
        current = getattr(self, "shop_filter", "all")
        all_items = self.data.shop()
        self._shop_chip_bar = HScrollFrame(self.content, BG, height=t.S(36))
        self._shop_chip_bar.pack(fill="x", pady=(0, t.S(8)))
        chips = self._shop_chip_bar.inner
        self._section_chips = []
        for key, label in [("all", "全部")] + [(c, c) for c in cats]:
            active = key == current
            count = len([x for x in all_items
                         if key == "all" or (x.get("category") or "") == key])
            chip = tk.Button(chips, text="%s %d" % (label, count),
                             command=lambda k=key: self.set_shop_filter(k),
                             bd=0, relief="flat", bg=NAV if active else CARD,
                             activebackground=NAV,
                             fg=ACCENT if active else TEXT_MID,
                             font=self._font(11, bold=active), cursor="hand2",
                             highlightthickness=0, takefocus=0,
                             padx=t.S(12), pady=t.S(4))
            chip.pack(side="left", padx=(0, t.S(6)))
            self._section_chips.append((key, chip))
            if key != "all":        # 「全部」不能被右键改，也不能拖
                chip.bind("<Button-3>",
                          lambda e, n=key: self.shop_section_menu(e, n))
                chip.bind("<ButtonPress-1>",
                          lambda e, n=key: self._section_drag_start("shop", n, e),
                          add="+")
                chip.bind("<ButtonRelease-1>",
                          lambda e: self._section_drag_end(e), add="+")
        tk.Button(chips, text="＋", command=self.add_shop_section, bd=0,
                  relief="flat", bg=CARD, fg=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=self._font(11, True), padx=t.S(10),
                  pady=t.S(1)).pack(side="left")
        self._shop_chip_bar.attach(chips)
        self._shop_chip_bar.canvas.bind(
            "<Configure>", lambda e: self._sync_shop_expand(), add="+")
        self.win.after(30, self._sync_shop_expand)

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        items = [x for x in all_items
                 if current == "all" or (x.get("category") or "") == current]
        if not items:
            tip = ("商店是空的，点右上角加点想买的东西" if not all_items
                   else "这个分类还没有东西")
            self._label(scroll.inner, tip, 11, DIM, bg=BG).pack(pady=t.S(20))
        cards, ids = [], []
        for s in items:
            cards.append(self._shop_row(scroll.inner, s))
            ids.append(s["id"])
        if current == "all":
            self._enable_reorder(cards, ids, "shop", "shop")
        scroll.bind_wheel(scroll.inner)

    def set_shop_filter(self, key: str):
        if getattr(self, "_section_dragged", False):
            self._section_dragged = False
            return
        self.shop_filter = key
        self.show("shop")

    # ---------------------------------------------------------- 分区拖动排序
    def _section_drag_start(self, kind: str, name: str, event):
        self._section_drag = (kind, name, event.x_root, event.y_root)
        self._section_dragged = False
        try:
            event.widget.configure(cursor="fleur")
        except Exception:
            pass

    def _section_drag_end(self, event):
        drag = getattr(self, "_section_drag", None)
        self._section_drag = None
        if not drag:
            return
        kind, name, x0, y0 = drag
        if abs(event.x_root - x0) + abs(event.y_root - y0) < 8:
            return                      # 只是点了一下，交给 command
        target = self._section_at(event.x_root)
        if not target or target == name:
            return
        if self.data.move_section(kind, name, target):
            self._section_dragged = True
            self.show("shop" if kind == "shop" else "notes")

    def _section_at(self, x: int):
        for name, chip in getattr(self, "_section_chips", []):
            if name == "all":
                continue
            try:
                x0 = chip.winfo_rootx()
                w = chip.winfo_width()
            except Exception:
                continue
            if x0 <= x <= x0 + w:
                return name
        return None

    # ---------------------------------------------------------- 商店分类
    def open_shop_panel(self):
        """「展开 ▾」：打开可拖动的商品分类面板（点选 / 新增 / 拖动排序）。"""
        panel = getattr(self, "_shop_panel", None)
        if panel is not None:
            try:
                panel.win.lift()
                return
            except Exception:
                self._shop_panel = None
        try:
            self._shop_panel = NoteSectionPanel(self, kind="shop")
        except Exception:
            self._shop_panel = None

    def close_shop_panel(self):
        panel, self._shop_panel = getattr(self, "_shop_panel", None), None
        if panel is not None:
            try:
                panel.close()
            except Exception:
                pass

    def _sync_shop_expand(self):
        try:
            bar = getattr(self, "_shop_chip_bar", None)
            if bar is None:
                return
            total = max(1, bar.inner.winfo_width())
            view = max(1, bar.canvas.winfo_width())
            self._shop_chips_overflow = total > view + 4
        except Exception:
            pass

    def add_shop_section(self):
        dlg = dialogs.TextDialog(self.app, "新建商品分类",
                                 hint="比如：饮品 / 大件 / 限定")
        name = (dlg.value or "").strip()
        if not name:
            return
        if not self.data.add_shop_section(name):
            self.app.toast("这个分类已经有了")
            return
        self.shop_filter = name
        self.show("shop")

    def shop_section_menu(self, event, name: str):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="重命名「%s」…" % name,
                         command=lambda: self.rename_shop_section(name))
        menu.add_command(label="删除「%s」" % name,
                         command=lambda: self.del_shop_section(name))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def rename_shop_section(self, name: str):
        dlg = dialogs.TextDialog(self.app, "重命名商品分类", name,
                                 hint="这个分类里的商品会一起改名")
        new = (dlg.value or "").strip()
        if not new or new == name:
            return
        if not self.data.rename_shop_section(name, new):
            self.app.toast("这个名字已经有了")
            return
        if getattr(self, "shop_filter", "all") == name:
            self.shop_filter = new
        self.show("shop")

    def del_shop_section(self, name: str):
        if not messagebox.askokcancel(
                "删除分类",
                "删掉「%s」？里面的商品会移到第一个分类，不会丢。" % name):
            return
        if not self.data.del_shop_section(name):
            self.app.toast("至少得留一个分类")
            return
        if getattr(self, "shop_filter", "all") == name:
            self.shop_filter = "all"
        self.show("shop")

    def _shop_row(self, parent, item):
        t = self.t
        card = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINEC)
        card.pack(fill="x", pady=(0, t.S(8)))
        line = tk.Frame(card, bg=CARD)
        line.pack(fill="x", padx=t.S(14), pady=t.S(10))
        self._label(line, item["name"], 13, TEXT, True).pack(side="left")
        cat = (item.get("category") or "").strip()
        if cat:
            tk.Label(line, text=cat, bg=CARD_SOFT, fg=ACCENT,
                     font=self._font(9, True), padx=t.S(6), pady=t.S(1)).pack(
                side="left", padx=t.S(8))
        if item.get("desc"):
            self._label(line, item["desc"], 10, DIM).pack(side="left", padx=t.S(10))

        ops = tk.Frame(line, bg=CARD)
        ops.pack(side="right")
        self._label(ops, "%d %s" % (item.get("cost", 0),
                                    self.data.system.get("currency", "币")),
                    11, ACCENT, True).pack(side="left", padx=(0, t.S(10)))
        self._button(ops, "兑换", lambda: self.buy(item["id"]), "primary").pack(
            side="left", padx=t.S(3))
        self._button(ops, "编辑", lambda: self.edit_shop(item["id"]), "ghost").pack(
            side="left", padx=t.S(3))
        self._button(ops, "删除", lambda: self.del_shop(item["id"]), "ghost").pack(
            side="left")

        effects = fmt_item_effects(item, self.data.system.get("currency", "币"))
        self._label(card, "使用效果：" + (effects or "无"),
                    9, TEXT_DIM).pack(anchor="w", padx=t.S(14), pady=(0, t.S(8)))
        return card

    def _shop_specs(self):
        names = [a["name"] for a in self.data.attributes()]
        cur = self.data.system.get("currency", "币")
        cats = self.data.shop_categories()
        return [
            {"key": "name", "label": "商品名", "type": "text", "default": ""},
            {"key": "category", "label": "分类", "type": "choice",
             "default": cats[0] if cats else "美食",
             "options": [(c, c) for c in cats]},
            {"key": "cost", "label": "价格", "type": "number", "min": 0,
             "max": 99999, "default": "10"},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
            {"key": "wallet", "label": "固定%s" % cur, "type": "number", "min": 0,
             "default": "0", "hint": "用了固定给多少货币，0 表示不给"},
            {"key": "wallet_lo", "label": "随机%s下限" % cur, "type": "number",
             "min": 0, "default": "0"},
            {"key": "wallet_hi", "label": "随机%s上限" % cur, "type": "number",
             "min": 0, "default": "0", "hint": "上下限都 0 表示不给随机货币"},
            {"key": "attrs", "label": "固定属性经验", "type": "attrs",
             "labels": ("增加", "扣除"), "options": names,
             "collapsed": True},
            {"key": "ranges", "label": "随机属性经验", "type": "ranges",
             "options": names, "collapsed": True,
             "hint": "每次使用在下限~上限之间随机（含两端）"},
            {"key": "drops", "label": "随机获得物品", "type": "drops",
             "options": [{"id": s["id"], "name": s["name"]}
                         for s in self.data.shop()]},
            {"key": "use_timer", "label": "使用计时", "type": "choice",
             "default": "no",
             "options": [("no", "不计时"), ("yes", "计时")]},
            {"key": "timer_minutes", "label": "计时时间(分钟)", "type": "number",
             "min": 1, "max": 600, "default": "25",
             "hint": "计时型物品：点「使用」后先开始计时，到点再问要不要给效果",
             "show_if": {"key": "use_timer", "values": ["yes"]}},
        ]

    @staticmethod
    def _item_timer_from(result):
        use_timer = result.get("use_timer") == "yes"
        try:
            minutes = max(1, min(600, int(str(result.get("timer_minutes") or 25).strip())))
        except (TypeError, ValueError):
            minutes = 25
        return use_timer, minutes

    def _effects_from(self, r):
        effects = dict(r.get("reward_attrs") or {})
        effects.update(r.get("penalty_attrs") or {})
        return effects

    def _ranges_from(self, r):
        out = {}
        for name, pair in (r.get("random_ranges") or {}).items():
            lo, hi = int(pair[0]), int(pair[1])
            if hi < lo:
                lo, hi = hi, lo
            if hi > 0 or lo > 0:
                out[name] = [lo, hi]
        return out

    @staticmethod
    def _int_field(r, key, default=0):
        try:
            return max(0, int(str(r.get(key) or default).strip()))
        except (TypeError, ValueError):
            return default

    def _wallet_from(self, r):
        """固定货币 + 随机货币区间（都 0 就是不给货币）。"""
        fixed = self._int_field(r, "wallet", 0)
        lo = self._int_field(r, "wallet_lo", 0)
        hi = self._int_field(r, "wallet_hi", 0)
        if hi < lo:
            lo, hi = hi, lo
        return fixed, ([lo, hi] if hi > 0 else [])

    def add_shop(self):
        if not self.data.feature_unlocked("add_shop"):
            self.app.toast(self.data.feature_locked_text("add_shop"))
            return
        self.app.pet_event("question")
        dlg = FormDialog(self, "新建商品", self._shop_specs())
        if not dlg.result:
            self.app.pet_event("rest")
            return
        r = dlg.result
        name = (r.get("name") or "").strip()
        if not name:
            return
        try:
            cost = int((r.get("cost") or "0").strip())
        except ValueError:
            cost = 0
        fixed, wallet_rng = self._wallet_from(r)
        use_timer, minutes = self._item_timer_from(r)
        self.data.add_shop_item(name, cost, (r.get("desc") or "").strip(),
                                self._effects_from(r), self._ranges_from(r),
                                fixed, wallet_rng, r.get("drops") or [],
                                use_timer, minutes,
                                (r.get("category") or "").strip())
        self._mark("new_shop")
        self.show("shop")
        self.app.pet_event("realization")

    def edit_shop(self, sid):
        item = next((s for s in self.data.shop() if s["id"] == sid), None)
        if not item:
            return
        effects = item.get("effects") or {}
        rng = item.get("random") or {}
        wallet_rng = item.get("wallet_random") or []
        values = {"name": item["name"], "cost": item.get("cost", 0),
                  "category": item.get("category") or (self.data.shop_categories()[0]),
                  "desc": item.get("desc", ""),
                  "wallet": item.get("wallet", 0),
                  "wallet_lo": wallet_rng[0] if len(wallet_rng) == 2 else 0,
                  "wallet_hi": wallet_rng[1] if len(wallet_rng) == 2 else 0,
                  "random": rng,
                  "drops": [dict(d) for d in (item.get("drops") or [])],
                  "use_timer": "yes" if item.get("timer") else "no",
                  "timer_minutes": item.get("timer_minutes", 25),
                  "attrs": {"reward": {k: v for k, v in effects.items() if v > 0},
                            "penalty": {k: -v for k, v in effects.items() if v < 0}}}
        dlg = FormDialog(self, "编辑商品", self._shop_specs(), values)
        if not dlg.result:
            return
        r = dlg.result
        try:
            cost = int((r.get("cost") or item.get("cost", 0)).strip())
        except ValueError:
            cost = item.get("cost", 0)
        fixed, wallet_rng = self._wallet_from(r)
        use_timer, minutes = self._item_timer_from(r)
        self.data.update_shop_item(sid, (r.get("name") or item["name"]).strip(),
                                   cost, (r.get("desc") or "").strip(),
                                   self._effects_from(r), self._ranges_from(r),
                                   fixed, wallet_rng, r.get("drops") or [],
                                   use_timer, minutes,
                                   (r.get("category") or "").strip())
        self.show("shop")

    def del_shop(self, sid):
        item = next((s for s in self.data.shop() if s["id"] == sid), None)
        if not item:
            return
        if not messagebox.askokcancel("删除商品", "确定删除「%s」？" % item["name"]):
            return
        self.data.del_shop_item(sid)
        self.show("shop")

    def buy(self, sid):
        ok, msg = self.data.buy(sid)
        self.app.toast(msg)
        self.show("shop")
        if ok:
            self.app.pet_event("smile")

    # ------------------------------------------------------------ 成就
    def _cond_text(self, cond):
        """单条条件的文字描述。"""
        need = max(1, int(cond.get("need", 1) or 1))
        kind = cond.get("kind", "task")
        currency = self.data.system.get("currency", "币")
        if kind == "task":
            task = self.data.task_by_id(cond.get("task_id", ""))
            name = task["name"] if task else "（任务已删除）"
            return "完成任务「%s」×%d" % (name, need)
        if kind == "attr":
            return "「%s」达到 %d 层" % (cond.get("attr_name") or "?", need)
        if kind == "item":
            return "使用「%s」×%d" % (cond.get("item_name") or "?", need)
        if kind == "tutorial":
            return "完成所有新手任务"
        if kind == "wallet":
            return "%s达到 %d" % (currency, need)
        if kind == "today":
            return "今日完成 %d 个任务" % need
        return "累计完成 %d 个任务" % need

    def _tab_achv(self):
        t = self.t
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._label(bar, "成就", 13, FG, True, bg=BG).pack(side="left")
        got = sum(1 for a in self.data.achievements() if a.get("claimed"))
        self._label(bar, "已达成 %d / %d" % (got, len(self.data.achievements())),
                    10, DIM, bg=BG).pack(side="left", padx=t.S(10))
        self._gate(bar, "＋ 新成就", "add_achievement", self.add_achv).pack(
            side="right")

        achievements = self.data.achievements()
        # 分类：全部 / 未达成 / 已达成（和任务页一样）
        current = getattr(self, "achv_filter", "all")
        undone = [a for a in achievements if not self.data.achievement_met(a)]
        finished = [a for a in achievements if self.data.achievement_met(a)]
        chips = tk.Frame(self.content, bg=BG)
        chips.pack(fill="x", pady=(0, t.S(8)))
        for key, label, count in (("all", "全部", len(achievements)),
                                  ("undone", "未达成", len(undone)),
                                  ("done", "已达成", len(finished))):
            active = key == current
            tk.Button(chips, text="%s %d" % (label, count),
                      command=lambda k=key: self.set_achv_filter(k),
                      bd=0, relief="flat", bg=NAV if active else CARD,
                      activebackground=NAV, fg=ACCENT if active else TEXT_MID,
                      font=self._font(11, bold=active), cursor="hand2",
                      highlightthickness=0, takefocus=0,
                      padx=t.S(14), pady=t.S(4)).pack(side="left",
                                                      padx=(0, t.S(6)))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        shown = {"all": achievements, "undone": undone, "done": finished}[current]
        if not shown:
            tip = ("还没有成就。设几条条件，全部满足后回来点「确认」"
                   if not achievements else
                   ("全部成就都达成了，厉害" if current == "undone"
                    else "还没有达成的成就，继续加油"))
            self._label(scroll.inner, tip, 11, DIM, bg=BG).pack(pady=t.S(20))
        cards, ids = [], []
        for ach in shown:
            rows = self.data.achievement_progress(ach)
            met = self.data.achievement_met(ach)
            claimed = bool(ach.get("claimed"))
            card = tk.Frame(scroll.inner, bg=CARD, highlightthickness=1,
                            highlightbackground=LINEC)
            card.pack(fill="x", pady=(0, t.S(8)))
            cards.append(card)
            ids.append(ach["id"])
            top = tk.Frame(card, bg=CARD)
            top.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(2)))
            self._label(top, ach.get("name", ""), 13, TEXT, True).pack(side="left")
            badge = "已达成" if claimed else ("可确认" if met else "未达成")
            color = OKC if claimed else (ACCENT if met else DIM)
            tk.Label(top, text=badge, bg=CARD_SOFT, fg=color,
                     font=self._font(9, True), padx=t.S(6), pady=t.S(1)).pack(
                side="left", padx=t.S(8))

            ops = tk.Frame(top, bg=CARD)
            ops.pack(side="right")
            if claimed:
                self._label(ops, "✓ " + (ach.get("claimed_at") or ""), 9, OKC).pack(
                    side="right")
            else:
                self._button(ops, "确认" if met else "未达成",
                             lambda a=ach: self.claim_achv(a),
                             "primary" if met else "ghost").pack(side="right",
                                                                padx=t.S(4))
            self._button(ops, "编辑", lambda a=ach: self.edit_achv(a), "ghost").pack(
                side="right", padx=t.S(4))
            self._button(ops, "删除", lambda a=ach: self.del_achv(a), "ghost").pack(
                side="right")

            if ach.get("desc"):
                self._label(card, ach["desc"], 10, DIM).pack(
                    anchor="w", padx=t.S(14))
            if self.data.auto_reward_on("achv") and ach.get("auto_level"):
                reward_text = "自动（%s）" % self.data.auto_level_name(
                    ach["auto_level"])
            else:
                reward_text = fmt_reward(ach.get("reward") or {},
                                         self.data.system.get("currency", "币"))
            # 已经达成的：显示这次**实际**拿到了什么；没达成的显示配置的奖励
            granted_text = ""
            if claimed:
                granted_text = self.data._grant_summary(ach.get("granted") or {})
            if granted_text:
                self._label(card, "已获奖励：" + granted_text, 9, OKC).pack(
                    anchor="w", padx=t.S(14))
            else:
                self._label(card, "奖励：" + reward_text, 9, TEXT_DIM).pack(
                    anchor="w", padx=t.S(14))

            body = tk.Frame(card, bg=CARD)
            body.pack(fill="x", padx=t.S(14), pady=(t.S(4), t.S(10)))
            if not rows:
                self._label(body, "（没有条件）", 10, DIM).pack(anchor="w")
            for row in rows:
                line = tk.Frame(body, bg=CARD)
                line.pack(fill="x", pady=t.S(1))
                mark = "✓ " if row["ok"] else "○ "
                self._label(line, mark + self._cond_text(row["cond"]), 10,
                            TEXT_MID if not row["ok"] else OKC).pack(side="left")
                self._label(line, "%d/%d" % (min(row["cur"], row["need"]),
                                             row["need"]),
                            9, OKC if row["ok"] else DIM).pack(side="right")
        if current == "all":       # 筛选状态下不排序，免得跨分类乱跳
            self._enable_reorder(cards, ids, "achievements", "achv")
        scroll.bind_wheel(scroll.inner)

    def set_achv_filter(self, key: str):
        self.achv_filter = key
        self.show("achv")

    def _achv_specs(self, auto: bool = False):
        tasks = self.data.tasks()
        attrs = self.data.attributes()
        names = {i["name"] for i in self.data.inventory()}
        names |= {s["name"] for s in self.data.shop()}
        specs = [
            {"key": "name", "label": "成就名", "type": "text", "default": ""},
            {"key": "desc", "label": "说明", "type": "text", "default": ""},
            {"key": "conditions", "label": "完成条件", "type": "conditions",
             "task_options": [(x["id"], x["name"]) for x in tasks]
                             or [("", "（还没有任务）")],
             "attr_options": [(a["name"], a["name"]) for a in attrs]
                             or [("", "（还没有属性）")],
             "item_options": [(n, n) for n in sorted(names)]
                             or [("", "（还没有物品）")],
             "currency": self.data.system.get("currency", "币")},
        ]
        if auto:
            specs.append(self._auto_attrs_spec())
            specs.append(self._auto_level_spec())
            return specs
        specs += [
            {"key": "wallet", "label": "奖励货币", "type": "number", "min": 0,
             "max": 9999, "default": "0"},
            {"key": "wallet_lo", "label": "随机货币下限", "type": "number", "min": 0,
             "default": "0"},
            {"key": "wallet_hi", "label": "随机货币上限", "type": "number", "min": 0,
             "default": "0", "hint": "上下限都 0 表示不发随机货币"},
            {"key": "attrs", "label": "奖励属性经验", "type": "attrs",
             "options": [a["name"] for a in attrs], "plus_only": True,
             "labels": ("发放经验", ""), "collapsed": True},
            {"key": "ranges", "label": "随机属性经验", "type": "ranges",
             "options": [a["name"] for a in attrs], "collapsed": True,
             "hint": "达成时在区间里随机（含两端）"},
            {"key": "items", "label": "奖励物品", "type": "items",
             "options": [{"id": s["id"], "name": s["name"],
                          "category": s.get("category", "")}
                         for s in self.data.shop()],
             "collapsed": True},
        ]
        return specs

    def _reward_from(self, r):
        wallet = self._int_field(r, "wallet", 0)
        lo = self._int_field(r, "wallet_lo", 0)
        hi = self._int_field(r, "wallet_hi", 0)
        if hi < lo:
            lo, hi = hi, lo
        attrs_random = {}
        for name, pair in (r.get("random_ranges") or {}).items():
            try:
                a, b = int(pair[0]), int(pair[1])
            except Exception:
                continue
            if b < a:
                a, b = b, a
            if b > 0 or a > 0:
                attrs_random[name] = [a, b]
        return {"wallet": wallet,
                "wallet_random": [lo, hi] if hi > 0 else [],
                "attrs": r.get("reward_attrs") or {},
                "attrs_random": attrs_random,
                "items": self._reward_items_from(r)}

    def add_achv(self):
        if not self.data.feature_unlocked("add_achievement"):
            self.app.toast(self.data.feature_locked_text("add_achievement"))
            return
        auto = self.data.auto_reward_on("achv")
        self.app.pet_event("question")
        dlg = FormDialog(self, "新建成就", self._achv_specs(auto=auto))
        if not dlg.result:
            self.app.pet_event("rest")
            return
        r = dlg.result
        name = (r.get("name") or "").strip()
        conds = r.get("conditions") or []
        if not name:
            return
        if not conds:
            self.app.toast("至少加一条条件")
            return
        reward = {"wallet": 0, "attrs": {}, "items": []}
        auto_level, auto_attrs = "", None
        if auto:
            auto_level = r.get("auto_level") or ""
            auto_attrs = list(r.get("auto_attrs") or [])
        else:
            reward = self._reward_from(r)
        self.data.add_achievement(name, (r.get("desc") or "").strip(), conds,
                                  reward, auto_level=auto_level,
                                  auto_attrs=auto_attrs)
        self._mark("new_achv")
        self.show("achv")
        self.app.pet_event("realization")

    def edit_achv(self, ach):
        auto = self.data.auto_reward_on("achv")
        reward = ach.get("reward") or {}
        wr = reward.get("wallet_random") or []
        values = {"name": ach.get("name", ""), "desc": ach.get("desc", ""),
                  "conditions": [dict(c) for c in (ach.get("conditions") or [])],
                  "wallet": reward.get("wallet", 0),
                  "wallet_lo": wr[0] if len(wr) == 2 else 0,
                  "wallet_hi": wr[1] if len(wr) == 2 else 0,
                  "random": reward.get("attrs_random") or {},
                  "attrs": {"reward": reward.get("attrs") or {}, "penalty": {}},
                  "items": self._items_prefill(ach)}
        if auto:
            values["auto_level"] = ach.get("auto_level") or ""
            if ach.get("auto_attrs") is not None:
                values["auto_attrs"] = list(ach.get("auto_attrs") or [])
        dlg = FormDialog(self, "编辑成就", self._achv_specs(auto=auto), values)
        if not dlg.result:
            return
        r = dlg.result
        conds = r.get("conditions") or []
        if not conds:
            self.app.toast("至少要保留一条条件")
            return
        if auto:
            self.data.update_achievement(
                ach["id"], name=(r.get("name") or ach["name"]).strip(),
                desc=(r.get("desc") or "").strip(), conditions=conds,
                auto_level=(r.get("auto_level") or ""),
                auto_attrs=list(r.get("auto_attrs") or []))
        else:
            self.data.update_achievement(
                ach["id"], name=(r.get("name") or ach["name"]).strip(),
                desc=(r.get("desc") or "").strip(), conditions=conds,
                reward=self._reward_from(r))
        self.show("achv")

    def del_achv(self, ach):
        if not messagebox.askokcancel("删除成就", "确定删除「%s」？" % ach.get("name", "")):
            return
        self.data.del_achievement(ach["id"])
        self.show("achv")

    def claim_achv(self, ach):
        ok, msg = self.data.claim_achievement(ach["id"])
        if not ok:
            self.app.toast(msg)
            self.show("achv")
            return
        saved = self.data.achievement_by_id(ach["id"]) or {}
        detail = self.data._grant_summary(saved.get("granted") or {})
        label = "达成成就「%s」" % saved.get("name", ach.get("name", ""))
        # 拿到奖励就和小白播报任务一样冒个气泡（自动奖励/手填奖励都播）
        if detail:
            self.app.pet_say(label, detail, hold=4800)
        self.app.toast(msg, sub=detail)
        self.app.pet_event("happy")
        self.show("achv")

    # ------------------------------------------------------------ 便条
    def _tab_notes(self):
        t = self.t
        # 分区面板开着的话，跟着页面一起刷新（别显示过期数据）
        panel = getattr(self, "_section_panel", None)
        if panel is not None:
            try:
                panel.refresh()
            except Exception:
                self._section_panel = None
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._label(bar, "便条", 13, FG, True, bg=BG).pack(side="left")
        multi = bool(getattr(self, "note_multi", False))
        sel = getattr(self, "note_sel", set())
        self._button(bar, "＋ 写一条", self.add_note, "primary").pack(side="right")
        self._button(bar, "完成" if multi else "多选",
                     self.toggle_note_multi,
                     "ghost" if not multi else "primary").pack(side="right",
                                                               padx=t.S(6))
        if multi:
            act = tk.Frame(self.content, bg=BG)
            act.pack(fill="x", pady=(0, t.S(6)))
            self._label(act, "已选 %d 条" % len(sel), 11, ACCENT, True,
                        bg=BG).pack(side="left")
            self._button(act, "全选", self.note_select_all, "ghost").pack(
                side="right")
            self._button(act, "清空", self.note_select_clear, "ghost").pack(
                side="right", padx=t.S(6))
            self._button(act, "移到分区…", self.note_move_selected, "ghost").pack(
                side="right", padx=t.S(6))
            self._button(act, "删除", self.note_delete_selected, "ghost").pack(
                side="right", padx=t.S(6))

        # 分区：全部 / 想法 / 好句 / 知识点 / 自建的… + 一个加号
        # 分区多了会横向溢出，所以放在可横向滚动的条里，右边再挂一个「展开 ▾」
        self._expand_btn = self._button(bar, "展开 ▾", self.open_section_panel,
                                       "ghost")
        self._expand_btn.pack(side="right", padx=(t.S(6), 0))
        sections = self.data.note_sections()
        current = getattr(self, "note_filter", "all")
        all_notes = self.data.list_notes()
        self._notes_chip_bar = HScrollFrame(bar, BG, height=t.S(34))
        self._notes_chip_bar.pack(side="left", fill="x", expand=True,
                                  padx=(t.S(10), t.S(4)))
        chips = self._notes_chip_bar.inner
        self._section_chips = []
        for key, label in [("all", "全部")] + [(s, s) for s in sections]:
            active = key == current
            count = len([n for n in all_notes
                         if key == "all" or n["section"] == key])
            chip = tk.Button(chips, text="%s %d" % (label, count),
                             command=lambda k=key: self.set_note_filter(k),
                             bd=0, relief="flat", bg=NAV if active else CARD,
                             activebackground=NAV,
                             fg=ACCENT if active else TEXT_MID,
                             font=self._font(10, bold=active), cursor="hand2",
                             highlightthickness=0, takefocus=0,
                             padx=t.S(8), pady=t.S(3))
            chip.pack(side="left", padx=(0, t.S(4)))
            self._section_chips.append((key, chip))
            if key != "all":        # 「全部」不能被右键改，也不能拖
                chip.bind("<Button-3>",
                          lambda e, n=key: self.section_menu(e, n))
                chip.bind("<ButtonPress-1>",
                          lambda e, n=key: self._section_drag_start("notes", n, e),
                          add="+")
                chip.bind("<ButtonRelease-1>",
                          lambda e: self._section_drag_end(e), add="+")
        tk.Button(chips, text="＋", command=self.add_note_section, bd=0,
                  relief="flat", bg=CARD, fg=ACCENT, cursor="hand2",
                  highlightthickness=0, takefocus=0,
                  font=self._font(11, True), padx=t.S(8),
                  pady=t.S(1)).pack(side="left")
        self._notes_chip_bar.attach(chips)
        self._notes_chip_bar.canvas.bind(
            "<Configure>", lambda e: self._sync_expand_hint(), add="+")
        self.win.after(30, self._sync_expand_hint)

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        notes = [n for n in all_notes
                 if current == "all" or n["section"] == current]
        if not notes:
            tip = ("还没有便条。想到什么就写一句，概要页会随机抽一条显示"
                   if not all_notes else "这个分区还没有便条，点右上角写一条")
            self._label(scroll.inner, tip, 11, DIM, bg=BG).pack(pady=t.S(20))
        for note in notes:
            chosen = note["file"] in sel
            card = tk.Frame(scroll.inner, bg=CARD, highlightthickness=2 if chosen else 1,
                            highlightbackground=ACCENT if chosen else LINEC)
            card.pack(fill="x", pady=(0, t.S(8)))
            top = tk.Frame(card, bg=CARD)
            top.pack(fill="x", padx=t.S(14), pady=(t.S(10), t.S(2)))
            if multi:
                tk.Label(top, text="☑" if chosen else "☐", bg=CARD,
                         fg=ACCENT if chosen else TEXT_FAINT,
                         font=self._font(13, True), cursor="hand2").pack(
                    side="left", padx=(0, self.t.S(8)))
            stamp = dt.datetime.fromtimestamp(note["mtime"]).strftime("%Y-%m-%d %H:%M")
            self._label(top, stamp, 9, TEXT_FAINT).pack(side="left")
            tk.Label(top, text=note.get("section") or "想法", bg=CARD_SOFT,
                     fg=ACCENT, font=self._font(9, True), padx=t.S(6),
                     pady=t.S(1)).pack(side="left", padx=t.S(8))
            ops = tk.Frame(top, bg=CARD)
            ops.pack(side="right")
            if not multi:
                self._button(ops, "编辑", lambda n=note: self.edit_note(n), "ghost").pack(
                    side="right")
                self._button(ops, "删除", lambda n=note: self.del_note(n), "ghost").pack(
                    side="right", padx=t.S(4))
            if note["text"]:
                body = self._label(card, note["text"], 12, TEXT_MID,
                                   justify="left", anchor="w",
                                   wraplength=max(t.S(300), self.w - t.S(320)))
                body.pack(fill="x", padx=t.S(14), pady=(0, t.S(6)))
            if note.get("images"):
                strip = tk.Frame(card, bg=CARD)
                strip.pack(fill="x", padx=t.S(14), pady=(0, t.S(10)))
                for path in note["images"]:
                    thumb = load_thumb(path, t.S(88))
                    if thumb is None:
                        continue
                    self._imgs.append(thumb)
                    lbl = tk.Label(strip, image=thumb, bg=SOFT2,
                                   cursor="hand2", bd=0)
                    lbl.pack(side="left", padx=(0, t.S(6)))
                    lbl.bind("<Double-Button-1>",
                             lambda e, p=path: ImageViewer(self.app, p))
                    lbl.bind("<Button-3>",
                             lambda e, p=path: self.note_image_menu(e, p))
            if note.get("files"):
                fstrip = tk.Frame(card, bg=CARD)
                fstrip.pack(fill="x", padx=t.S(14), pady=(0, t.S(10)))
                for path in note["files"]:
                    item = tk.Frame(fstrip, bg=SOFT2, highlightthickness=1,
                                    highlightbackground=LINEC)
                    item.pack(side="left", padx=(0, t.S(6)))
                    size = ""
                    try:
                        size = _human_size(os.path.getsize(path))
                    except Exception:
                        pass
                    lbl = tk.Label(item,
                                   text="📎 " + os.path.basename(path)
                                        + ("  " + size if size else ""),
                                   bg=SOFT2, fg=TEXT_MID, cursor="hand2",
                                   font=self._font(9))
                    lbl.pack(padx=t.S(6), pady=t.S(2))
                    lbl.bind("<Button-1>", lambda e, p=path: self.open_note_file(p))
                    lbl.bind("<Button-3>", lambda e, p=path: self.note_file_menu(e, p))
            if multi:
                for w in self._note_card_widgets(card):
                    w.bind("<Button-1>",
                           lambda e, f=note["file"]: self.toggle_note_selected(f))
        scroll.bind_wheel(scroll.inner)

    @staticmethod
    def _note_card_widgets(root):
        """卡片里能被点到的控件（跳过按钮），多选时整张卡片都能点。"""
        out = [root]

        def walk(w):
            for c in w.winfo_children():
                if c.__class__.__name__ in ("Button", "Checkbutton"):
                    continue
                out.append(c)
                walk(c)
        walk(root)
        return out

    def _note_files_visible(self) -> list:
        """当前分区筛选下看得到的便条（多选「全选」用）。"""
        current = getattr(self, "note_filter", "all")
        return [n["file"] for n in self.data.list_notes()
                if current == "all" or n["section"] == current]

    def toggle_note_multi(self):
        self.note_multi = not getattr(self, "note_multi", False)
        if not self.note_multi:
            self.note_sel = set()
        self.show("notes")

    def toggle_note_selected(self, file: str):
        sel = getattr(self, "note_sel", set())
        sel = set(sel)
        if file in sel:
            sel.discard(file)
        else:
            sel.add(file)
        self.note_sel = sel
        self.show("notes")

    def note_select_all(self):
        self.note_sel = set(self._note_files_visible())
        self.show("notes")

    def note_select_clear(self):
        self.note_sel = set()
        self.show("notes")

    def note_move_selected(self):
        sel = sorted(getattr(self, "note_sel", set()))
        if not sel:
            self.app.toast("先勾几条便条")
            return
        section = self._pick_section()
        if not section:
            return
        n = self.data.move_notes(sel, section)
        self.note_sel = set()
        self.show("notes")
        self.app.toast("已把 %d 条便条移到「%s」" % (n, section))

    def note_delete_selected(self):
        sel = sorted(getattr(self, "note_sel", set()))
        if not sel:
            self.app.toast("先勾几条便条")
            return
        if not messagebox.askokcancel(
                "删除便条", "删掉选中的 %d 条便条？删了就找不回来了。" % len(sel)):
            return
        self.data.del_notes(sel)
        self.note_sel = set()
        self.show("notes")
        self.app.toast("已删除 %d 条便条" % len(sel))

    def set_note_filter(self, key: str):
        if getattr(self, "_section_dragged", False):
            self._section_dragged = False
            return
        self.note_filter = key
        self.show("notes")

    # ---------------------------------------------------------- 便条图片
    def note_image_menu(self, event, path: str):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="查看大图",
                         command=lambda: ImageViewer(self.app, path))
        menu.add_command(label="复制图片", command=lambda: self.copy_note_image(path))
        menu.add_command(label="复制图片路径",
                         command=lambda: self.copy_note_path(path))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # ---------------------------------------------------------- 便条附件
    def open_note_file(self, path: str):
        try:
            os.startfile(path)
        except Exception:
            self.app.toast("打不开这个文件")

    def note_file_menu(self, event, path: str):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="打开", command=lambda: self.open_note_file(path))
        menu.add_command(label="打开所在文件夹",
                         command=lambda: self._reveal_file(path))
        menu.add_command(label="复制文件路径",
                         command=lambda: self.copy_note_path(path))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _reveal_file(self, path: str):
        try:
            os.startfile(os.path.dirname(path))
        except Exception:
            self.app.toast("打不开文件夹")

    def copy_note_image(self, path: str):
        if noteimg.copy_png_to_clipboard(path):
            self.app.toast("图片已复制，去别处 Ctrl+V 粘贴")
        else:
            self.app.toast("复制失败了")

    def copy_note_path(self, path: str):
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(path)
            self.app.toast("路径已复制")
        except Exception:
            self.app.toast("复制失败了")

    def add_note_section(self):
        dlg = dialogs.TextDialog(self.app, "新建便条分区",
                                 hint="比如：灵感 / 书摘 / 待研究")
        name = (dlg.value or "").strip()
        if not name:
            return
        if not self.data.add_note_section(name):
            self.app.toast("这个分区已经有了")
            return
        self.note_filter = name
        self.show("notes")

    # ---------------------------------------------------------- 分区展开面板
    def open_section_panel(self):
        """「展开 ▾」：打开可拖动的分区面板（点选 / 新增 / 拖动排序）。"""
        panel = getattr(self, "_section_panel", None)
        if panel is not None:
            try:
                panel.win.lift()
                return
            except Exception:
                self._section_panel = None
        try:
            self._section_panel = NoteSectionPanel(self)
        except Exception:
            self._section_panel = None

    def close_section_panel(self):
        panel, self._section_panel = getattr(self, "_section_panel", None), None
        if panel is not None:
            try:
                panel.close()
            except Exception:
                pass

    def _sync_expand_hint(self):
        """分区多到横向溢出时，把「展开 ▾」改成强调色提醒一下（按钮一直都在）。"""
        try:
            bar = getattr(self, "_notes_chip_bar", None)
            if bar is None:
                return
            total = max(1, bar.inner.winfo_width())
            view = max(1, bar.canvas.winfo_width())
            self._chips_overflow = total > view + 4
            btn = getattr(self, "_expand_btn", None)
            if btn is not None:
                btn.configure(fg=ACCENT if self._chips_overflow else TEXT_MID)
        except Exception:
            pass

    def section_menu(self, event, name: str):
        """分区右键：改名 / 删除（「全部」不给右键）。"""
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="重命名「%s」…" % name,
                         command=lambda: self.rename_section(name))
        menu.add_command(label="删除「%s」" % name,
                         command=lambda: self.del_section(name))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def rename_section(self, name: str):
        dlg = dialogs.TextDialog(self.app, "重命名分区", name,
                                 hint="分区里的便条会一起改名")
        new = (dlg.value or "").strip()
        if not new or new == name:
            return
        if not self.data.rename_note_section(name, new):
            self.app.toast("这个名字已经有了")
            return
        if getattr(self, "note_filter", "all") == name:
            self.note_filter = new
        self.show("notes")

    def del_section(self, name: str):
        if not messagebox.askokcancel(
                "删除分区", "删掉「%s」？里面的便条会移到第一个分区，不会丢。" % name):
            return
        if not self.data.del_note_section(name):
            self.app.toast("至少得留一个分区")
            return
        if getattr(self, "note_filter", "all") == name:
            self.note_filter = "all"
        self.show("notes")

    def _pick_section(self) -> str:
        """选便条分区（模态小窗；以前用 tk_popup，菜单不阻塞所以总返回空）。"""
        picker = SectionPicker(self.app, self.data.note_sections())
        return picker.value

    def add_note(self, force_pick: bool = False):
        section = "all" if force_pick else getattr(self, "note_filter", "all")
        if section == "all":
            section = self._pick_section()
            if not section:
                return
        self.app.pet_event("question")
        note_title = (("Write a note · " + i18n.T(section))
                      if i18n.is_english()
                      else ("写一条便条 · %s" % section))
        dlg = NoteEditor(self, note_title, section=section)
        if not dlg.result:
            self.app.pet_event("rest")
            return
        target = dlg.result.get("section") or section
        self.data.add_note(dlg.result["text"], dlg.result["images"], target,
                           dlg.result.get("files") or [])
        self._mark("new_note")
        self.show("notes")
        self.app.pet_event("realization")

    def edit_note(self, note):
        dlg = NoteEditor(self, "编辑便条", note["text"], note.get("images") or [],
                         note_file=note["file"],
                         section=note.get("section") or "想法",
                         files=note.get("files") or [])
        if not dlg.result:
            return
        for path in list(dlg.removed) + list(getattr(dlg, "removed_files", [])):
            try:
                os.remove(path)
            except Exception:
                pass
        self.data.update_note(note["file"], dlg.result["text"],
                              dlg.result["images"],
                              dlg.result.get("section") or note.get("section"),
                              dlg.result.get("files") or [])
        self._mark("new_note")
        self.show("notes")

    def del_note(self, note):
        if not messagebox.askokcancel("删除便条", "确定删掉这条便条？"):
            return
        self.data.del_note(note["file"])
        self.show("notes")

    # ------------------------------------------------------------ 设置
    def _tab_settings(self):
        t = self.t
        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        box = scroll.inner

        # 语言 / Language（放在页面外观上方）
        self._label(box, "语言 / Language", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(0, t.S(6)))
        lang_card = self._card(box, (0, t.S(12)))
        lrow = tk.Frame(lang_card, bg=CARD)
        lrow.pack(fill="x", padx=t.S(16), pady=t.S(12))
        cur_lang = self.data.system.get("language") or i18n.DEFAULT_LANG
        for code, name in i18n.LANGUAGES:
            on = code == cur_lang
            b = tk.Button(lrow, text=name,
                          command=lambda c=code: self.set_language(c),
                          bg=ACCENT if on else SOFT2,
                          fg="#ffffff" if on else TEXT_MID,
                          activebackground=ACCENT if on else SOFT2,
                          activeforeground="#ffffff" if on else TEXT_MID,
                          bd=0, relief="flat", cursor="hand2",
                          highlightthickness=0, takefocus=0,
                          padx=t.S(16), pady=t.S(4),
                          font=self._font(11, bold=on))
            b.pack(side="left", padx=t.S(4))
        self._label(lrow, "切换后立即生效；已经建好的任务 / 便条保留原文",
                    9, DIM).pack(side="left", padx=t.S(10))

        # AI 助手（系统自动规划分配任务）
        self._label(box, "AI 助手（系统自动规划分配任务）", 13, FG, True,
                    bg=BG).pack(anchor="w", pady=(0, t.S(6)))
        acard = self._card(box, (0, t.S(12)))
        abox = tk.Frame(acard, bg=CARD)
        abox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        ahead = self._label(
            abox,
            "告诉 AI 你的大目标和你的情况，它会按你自设的难度等级生成每日 / 限时 / 特殊 / 无尽任务；"
            "每天启动时还能自动调整任务，由你逐条接受或拒绝。"
            "API Key 只保存在本机 config.json，导出的档案不会带上。",
            9, DIM, justify="left")
        ahead.configure(wraplength=t.S(540))
        ahead.pack(anchor="w", pady=(0, t.S(8)))
        a = self.app.ai_settings()
        self.ai_enabled_var = tk.BooleanVar(value=bool(a.get("enabled")))
        self.ai_auto_var = tk.BooleanVar(value=bool(a.get("auto_start")))
        self.ai_base_var = tk.StringVar(value=str(a.get("base_url") or ""))
        self.ai_model_var = tk.StringVar(value=str(a.get("model") or ""))
        self.ai_key_var = tk.StringVar(value=str(a.get("api_key") or ""))
        cbrow = tk.Frame(abox, bg=CARD)
        cbrow.pack(fill="x", pady=(0, t.S(6)))
        for text, var in (("启用 AI 助手", self.ai_enabled_var),
                          ("开机自启动时自动调整任务", self.ai_auto_var)):
            tk.Checkbutton(cbrow, text=text, variable=var, bg=CARD,
                           activebackground=CARD, fg=TEXT,
                           selectcolor=PANEL, bd=0, highlightthickness=0,
                           takefocus=0, font=self._font(11),
                           cursor="hand2").pack(side="left", padx=(0, t.S(14)))
        for label, var, secret in (("接口地址", self.ai_base_var, False),
                                   ("模型", self.ai_model_var, False),
                                   ("API Key", self.ai_key_var, True)):
            r = tk.Frame(abox, bg=CARD)
            r.pack(fill="x", pady=t.S(3))
            self._cell_label(r, label).pack(side="left")
            entry = tk.Entry(r, textvariable=var, bd=0, relief="flat",
                             bg=CARD_SOFT, fg=TEXT, font=self._font(11),
                             highlightthickness=1, highlightbackground=LINEC,
                             highlightcolor=ACCENT)
            if secret:
                entry.configure(show="•")
            entry.pack(side="left", fill="x", expand=True, ipady=t.S(3))
        abtns = tk.Frame(abox, bg=CARD)
        abtns.pack(fill="x", pady=(t.S(8), 0))
        self._button(abtns, "保存 AI 设置", self.save_ai_cfg, "primary").pack(
            side="right")
        self._button(abtns, "测试连接", self.app.ai_test, "ghost").pack(
            side="right", padx=t.S(6))

        # 页面外观
        self._label(box, "页面外观", 13, FG, True, bg=BG).pack(anchor="w",
                                                                pady=(0, t.S(6)))
        look = self._card(box, (0, t.S(12)))
        lrow = tk.Frame(look, bg=CARD)
        lrow.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self._label(lrow, "背景颜色", 11, TEXT_MID).pack(side="left",
                                                        padx=(0, t.S(12)))
        current = self.data.system.get("page_bg", "white")
        bg_ok = self.data.feature_unlocked("page_bg")
        for key in ("white", "black", "scifi"):
            pal = PALETTES[key]
            b = tk.Button(lrow, text=pal["label"],
                          command=(lambda k=key: self._set_bg(k)) if bg_ok
                          else (lambda: self.app.toast(
                              self.data.feature_locked_text("page_bg"))),
                          bg=pal["bg"], fg=contrast_on(pal["bg"]),
                          activebackground=pal["bg"],
                          activeforeground=contrast_on(pal["bg"]),
                          bd=2, relief="sunken" if key == current else "ridge",
                          cursor="hand2" if bg_ok else "arrow",
                          padx=t.S(14), pady=t.S(3),
                          font=(t.font_family, -t.S(11), "bold"),
                          state="normal" if bg_ok else "disabled")
            b.pack(side="left", padx=t.S(4))
        if bg_ok:
            self._label(lrow, "（浅色 / 深色，整页一起换）", 9, DIM).pack(
                side="left", padx=t.S(10))
        else:
            self._label(lrow, "🔒 " + self.data.feature_locked_text("page_bg"),
                        9, "#b07a2a").pack(side="left", padx=t.S(10))

        # 系统设定
        self._label(box, "系统设定", 13, FG, True, bg=BG).pack(anchor="w",
                                                                   pady=(0, t.S(6)))
        card = self._card(box, (0, t.S(12)))
        form = tk.Frame(card, bg=CARD)
        form.pack(fill="x", padx=t.S(16), pady=t.S(12))

        self.type_var = tk.StringVar(value=self.data.system.get("type", "xiuxian"))
        type_ok = self.data.feature_unlocked("system_type")
        row = tk.Frame(form, bg=CARD)
        row.pack(fill="x", pady=(0, t.S(8)))
        self._cell_label(row, "系统类型").pack(side="left")
        for val, label in (("xiuxian", "修仙"), ("magic", "魔法"),
                           ("modern", "成长"), ("custom", "自定义")):
            rb = tk.Radiobutton(row, text=label, value=val, variable=self.type_var,
                                bg=CARD, activebackground=CARD, bd=0,
                                highlightthickness=0,
                                font=self._font(11),
                                fg=TEXT if type_ok else TEXT_FAINT,
                                selectcolor=PANEL,
                                state="normal" if type_ok else "disabled",
                                command=self.apply_preset)
            rb.pack(side="left", padx=t.S(4))
        if not type_ok:
            self._label(row, "🔒 " + self.data.feature_locked_text("system_type"),
                        9, "#b07a2a", bg=CARD).pack(side="left", padx=t.S(8))

        self.name_var = tk.StringVar(value=self.data.system.get("name", ""))
        self.cur_var = tk.StringVar(value=self.data.system.get("currency", ""))
        self.title_var = tk.StringVar(value=self.data.system.get("user_title", ""))
        self.attr_var = tk.StringVar(value=self.data.system.get("attr_label", ""))
        for label, var in (("系统名称", self.name_var), ("货币名称", self.cur_var),
                           ("用户称呼", self.title_var), ("属性栏名", self.attr_var)):
            r = tk.Frame(form, bg=CARD)
            r.pack(fill="x", pady=t.S(3))
            self._cell_label(r, label).pack(side="left")
            tk.Entry(r, textvariable=var, bd=0, relief="flat", bg=CARD_SOFT,
                     fg=TEXT, font=self._font(11),
                     highlightthickness=1, highlightbackground=LINEC,
                     highlightcolor=ACCENT).pack(side="left", fill="x", expand=True,
                                                 ipady=t.S(3))
        btns = tk.Frame(form, bg=CARD)
        btns.pack(fill="x", pady=(t.S(8), 0))
        self._button(btns, "保存设定", self.save_system, "primary").pack(side="right")

        # 用户
        self._label(box, "本地用户", 13, FG, True, bg=BG).pack(anchor="w",
                                                                   pady=(t.S(6), t.S(6)))
        ucard = self._card(box, (0, t.S(12)))
        ubox = tk.Frame(ucard, bg=CARD)
        ubox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        current = self.users.active() or {"name": "我"}
        self._label(ubox, "当前：%s" % current.get("name", ""), 12, TEXT, True).pack(
            side="left")
        self._label(ubox, "共 %d 个用户" % len(self.users.users()), 10, DIM).pack(
            side="left", padx=t.S(10))
        self._button(ubox, "新建用户", self.new_user, "ghost").pack(side="right")
        self._button(ubox, "切换用户", self.switch_user, "ghost").pack(side="right",
                                                                     padx=t.S(6))

        # 数据 / 迁移
        self._label(box, "数据与迁移", 13, FG, True, bg=BG).pack(anchor="w",
                                                                   pady=(t.S(6), t.S(6)))
        dcard = self._card(box, (0, t.S(12)))
        dbox = tk.Frame(dcard, bg=CARD)
        dbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self._label(dbox, "所有数据都在程序目录的 data\\ 里，",
                    11, TEXT_MID).pack(anchor="w")
        self._label(dbox, "把整个文件夹拷走 = 迁移到另一台电脑，用户和系统都会跟着走。",
                    11, TEXT_MID).pack(anchor="w", pady=(0, t.S(6)))
        self._label(dbox, "目录：" + self.app.data_dir, 9, DIM).pack(anchor="w")
        row2 = tk.Frame(dbox, bg=CARD)
        row2.pack(fill="x", pady=(t.S(8), 0))
        self._button(row2, "打开数据文件夹", self.open_data_dir, "ghost").pack(side="left")
        self._button(row2, "导出当前档案…", self.export_profile, "ghost").pack(
            side="left", padx=t.S(8))
        self._button(row2, "导入档案…", self.import_profile, "ghost").pack(side="left")

        # 每日签到
        self._label(box, "每日签到", 13, FG, True, bg=BG).pack(anchor="w",
                                                             pady=(t.S(6), t.S(6)))
        ckcard = self._card(box, (0, t.S(12)))
        ckbox = tk.Frame(ckcard, bg=CARD)
        ckbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        cinfo = self.data.checkin()
        self._label(ckbox, "累计签到 %d 天 · 连续 %d 天 · %s"
                    % (int(cinfo.get("days", 0) or 0), self.data.checkin_streak(),
                       "今天已签到" if self.data.checkin_done_today()
                       else "今天还没签"), 11, TEXT_MID).pack(anchor="w")
        self._label(ckbox, "签到奖励：" + self._checkin_summary(),
                    10, DIM).pack(anchor="w", pady=(t.S(2), t.S(8)))
        ckrow = tk.Frame(ckbox, bg=CARD)
        ckrow.pack(fill="x")
        self._gate(ckrow, "编辑签到奖励…", "checkin_reward",
                   self.edit_checkin_rewards).pack(side="left")
        self._button(ckrow, "现在签到", self.do_checkin, "primary").pack(
            side="left", padx=t.S(8))

        # 自动分配奖励
        self._label(box, "自动分配奖励", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(t.S(10), t.S(6)))
        arcard = self._card(box, (0, t.S(12)))
        arbox = tk.Frame(arcard, bg=CARD)
        arbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self._label(arbox, "开启后，新建任务 / 成就时不用自己填奖励，"
                           "只要选一个奖励等级，完成后按等级随机发放。",
                    11, TEXT_MID).pack(anchor="w")
        self._label(arbox, "物品：每件按自己的概率独立判定（可以同时中好几个，也"
                           "可以都不中）；属性 / 货币：在自己设的区间里随机取一个数，"
                           "负数就是惩罚。",
                    9, DIM, justify="left", anchor="w",
                    wraplength=max(t.S(320), self.w - t.S(320))).pack(
            anchor="w", pady=(t.S(2), t.S(8)))
        arow = tk.Frame(arbox, bg=CARD)
        arow.pack(fill="x", pady=(0, t.S(8)))
        self._auto_vars = []
        for kind, label in (("task", "任务端开启"), ("achv", "成就端开启")):
            on = self.data.auto_reward_on(kind)
            var = tk.BooleanVar(value=on)
            self._auto_vars.append(var)      # 保住引用，不然勾选状态会丢
            tk.Checkbutton(arow, text=label, variable=var,
                           command=lambda k=kind: self.toggle_auto_reward(k),
                           bg=CARD, fg=TEXT_MID, activebackground=CARD,
                           activeforeground=ACCENT, selectcolor=SOFT2,
                           font=self._font(11), cursor="hand2",
                           highlightthickness=0, bd=0,
                           takefocus=0).pack(side="left", padx=(0, t.S(18)))
        # 等级列表：默认收起，点「展开」才显示全部
        expanded = bool(getattr(self, "_auto_levels_open", False))
        head_row = tk.Frame(arbox, bg=CARD)
        head_row.pack(fill="x", pady=(0, t.S(2)))
        names = " / ".join(lv.get("name", "") for lv in self.data.auto_levels())
        if i18n.is_english():
            head_text = "Reward levels (%d: %s)" % (
                len(self.data.auto_levels()),
                " / ".join(i18n.T(n) for n in
                           [lv.get("name", "") for lv in self.data.auto_levels()]))
        else:
            head_text = "奖励等级（%d 个：%s）" % (
                len(self.data.auto_levels()), names)
        self._label(head_row, head_text, 10, TEXT_MID).pack(side="left")
        self._button(head_row, "收起 ▴" if expanded else "展开 ▾",
                     self.toggle_auto_levels, "ghost").pack(side="right")
        self._auto_levels_box = None
        if expanded:
            self._auto_levels_box = tk.Frame(arbox, bg=CARD)
            self._auto_levels_box.pack(fill="x")
            for lv in self.data.auto_levels():
                self._auto_level_row(self._auto_levels_box, lv)
            self._button(self._auto_levels_box, "＋ 新增等级",
                         self.add_auto_level, "ghost").pack(
                anchor="w", pady=(t.S(6), 0))

        # 计时器
        self._label(box, "计时器", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(t.S(10), t.S(6)))
        tcard = self._card(box, (0, t.S(12)))
        tbox = tk.Frame(tcard, bg=CARD)
        tbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self.timer_label = self._label(tbox, self._timer_text(), 22, TEXT, True)
        self.timer_label.pack(anchor="w")
        setrow = tk.Frame(tbox, bg=CARD)
        setrow.pack(fill="x", pady=(t.S(6), 0))
        self._label(setrow, "设定", 10, DIM).pack(side="left")
        for key, label, hi in (("h", "时", 99), ("m", "分", 59), ("s", "秒", 59)):
            self._label(setrow, label, 10, TEXT_MID).pack(
                side="left", padx=(t.S(10), t.S(3)))
            self._stepper(setrow, self.timer_vars[key], 0, hi, width=2,
                          bg=CARD).pack(side="left")
        btns = tk.Frame(tbox, bg=CARD)
        btns.pack(fill="x", pady=(t.S(8), 0))
        self._button(btns, "开始", self.timer_start, "primary").pack(side="left")
        self._button(btns, "暂停", self.timer_pause, "ghost").pack(
            side="left", padx=t.S(6))
        self._button(btns, "重置", self.timer_reset, "ghost").pack(side="left")
        self._label(btns, "到点会响一声，小白也会被吓一跳", 9, DIM).pack(
            side="left", padx=t.S(12))

        # 记录
        self._label(box, "记录", 13, FG, True, bg=BG).pack(anchor="w",
                                                          pady=(t.S(6), t.S(6)))
        rcard = self._card(box, (0, t.S(12)))
        rbox = tk.Frame(rcard, bg=CARD)
        rbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self._label(rbox, "从注册以来完成的任务、签到、成就都记在这里，按时间由新到老。",
                    11, TEXT_MID).pack(anchor="w")
        self._label(rbox, "共 %d 条记录" % len(self.data.history()),
                    10, DIM).pack(anchor="w", pady=(t.S(2), t.S(8)))
        self._button(rbox, "查看记录", lambda: self.show("records"),
                     "ghost").pack(side="left")

        # 字号（小 / 中 / 大）
        frow = tk.Frame(rcard, bg=CARD)
        frow.pack(fill="x", padx=t.S(16), pady=(0, t.S(12)))
        self._label(frow, "字号", 11, TEXT_MID).pack(side="left",
                                                    padx=(0, t.S(12)))
        cur_size = self.data.system.get("font_size", "medium")
        for key, label, _factor in system.FONT_SIZES:
            active = key == cur_size
            tk.Button(frow, text=label,
                      command=lambda k=key: self.set_font_size(k),
                      bd=0, relief="sunken" if active else "ridge",
                      bg=NAV if active else SOFT2,
                      fg=ACCENT if active else TEXT_MID,
                      activebackground=NAV, activeforeground=ACCENT,
                      font=self._font(10, active), cursor="hand2",
                      highlightthickness=0, takefocus=0,
                      padx=t.S(14), pady=t.S(2)).pack(side="left",
                                                      padx=t.S(4))
        cur_label = dict(
            (k, lb) for k, lb, _f in system.FONT_SIZES).get(cur_size, "小")
        self._label(frow, i18n.T("（当前：%s）" % i18n.T(cur_label)),
                    9, DIM).pack(side="left", padx=t.S(8))

        # 开发者介绍
        self._label(box, "开发者介绍", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(t.S(10), t.S(6)))
        devcard = self._card(box, (0, t.S(12)))
        devbox = tk.Frame(devcard, bg=CARD)
        devbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        devrow = tk.Frame(devbox, bg=CARD)
        devrow.pack(anchor="w")
        self._label(devrow, "热爱生活的西瓜", 11, TEXT, True).pack(
            side="left", padx=0)
        self._label(devrow, "，一颗会敲键盘的西瓜", 11, TEXT_MID).pack(
            side="left", padx=0)

        # 版本号
        self._label(box, "版本号", 13, FG, True, bg=BG).pack(
            anchor="w", pady=(t.S(10), t.S(6)))
        vercard = self._card(box, (0, t.S(12)))
        verbox = tk.Frame(vercard, bg=CARD)
        verbox.pack(fill="x", padx=t.S(16), pady=t.S(12))
        self._label(verbox, APP_VERSION, 12, TEXT_MID, True).pack(side="left")

        scroll.bind_wheel(scroll.inner)

    # ------------------------------------------------------------ 自动分配奖励
    def _auto_level_row(self, parent, lv: dict):
        t = self.t
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", pady=t.S(2))
        self._label(row, lv.get("name", "等级"), 11, TEXT, True).pack(side="left")
        # 先把右边的按钮占好位置，再把摘要塞进剩下的空间 ——
        # 否则名字一长就会把「编辑 / 删除」压在下面（以前就是这样被挡住的）
        self._button(row, "编辑", lambda k=lv.get("key"): self.edit_auto_level(k),
                     "ghost").pack(side="right")
        if len(self.data.auto_levels()) > 1:
            self._button(row, "删除",
                         lambda k=lv.get("key"): self.del_auto_level(k),
                         "ghost").pack(side="right", padx=t.S(6))
        parts = []
        items = lv.get("items") or []
        if items:
            parts.append("物品 " + "、".join(
                "%s×%s(%s%%)" % (i.get("name", ""), int(i.get("qty", 1) or 1),
                                 _fmt_pct(i.get("pct")))
                for i in items[:3]) + ("…" if len(items) > 3 else ""))
        attrs = lv.get("attrs") or []
        if attrs:
            parts.append("属性 " + "、".join(
                "%s %+d~%+d" % (_attr_display(a.get("name", "")),
                                int(a.get("lo", 0) or 0),
                                int(a.get("hi", 0) or 0)) for a in attrs[:3])
                + ("…" if len(attrs) > 3 else ""))
        lo, hi = self.data._range_pair(*(lv.get("wallet") or [0, 0]))
        if lo or hi:
            parts.append("货币 %+d~%+d" % (lo, hi))
        flo, fhi = self.data._range_pair(*(lv.get("wallet_fail") or [0, 0]))
        fail_bits = []
        if flo or fhi:
            fail_bits.append((("%s %+d~%+d" % (self.data.system.get("currency", ""), flo, fhi))
                              if i18n.is_english()
                              else ("货币 %+d~%+d" % (flo, fhi))))
        for a in (lv.get("attrs_fail") or [])[:2]:
            fail_bits.append("%s %+d~%+d" % (_attr_display(a.get("name", "")),
                                             int(a.get("lo", 0) or 0),
                                             int(a.get("hi", 0) or 0)))
        if fail_bits:
            parts.append((("Penalty " + ", ".join(fail_bits))
                          if i18n.is_english()
                          else ("失败 " + "、".join(fail_bits))))
        summary = "  ".join(parts) if parts else (
            "(no rewards yet)" if i18n.is_english() else "（还没设奖励）")
        label = self._label(row, summary, 10, TEXT_MID if parts else DIM)
        label.configure(anchor="w")
        label.pack(side="left", fill="x", expand=True, padx=t.S(10))
        # 等布局算完，再按 label 的**实际宽度**截断成 "…" ——
        # 不然名字一长，文字会一直延伸到按钮底下（按钮就被挡住了）
        try:
            measure = tkfont.Font(font=self._font(10))
            state = {"w": -1}

            def _fit(_event=None, _label=label, _text=summary, _font=measure):
                try:
                    width = _label.winfo_width()
                    if width <= 10 or abs(width - state["w"]) < 4:
                        return
                    state["w"] = width
                    _label.configure(text=_ellipsis(_text, _font,
                                                    max(t.S(40), width - t.S(6))))
                except Exception:
                    pass

            label.bind("<Configure>", _fit)
            self.win.after_idle(_fit)
        except Exception:
            pass

    def toggle_auto_reward(self, kind: str):
        cur = self.data.auto_reward_on(kind)
        self.data.set_auto_reward(kind, not cur)
        self.show("settings")
        self.app.toast("任务端自动奖励已%s" % ("关闭" if cur else "开启")
                       if kind == "task"
                       else "成就端自动奖励已%s" % ("关闭" if cur else "开启"))

    def toggle_auto_levels(self):
        """等级列表的「展开 / 收起」。"""
        self._auto_levels_open = not bool(getattr(self, "_auto_levels_open", False))
        self.show("settings")

    def add_auto_level(self):
        dlg = dialogs.TextDialog(self.app, "新增奖励等级",
                                 hint="比如：地狱 / 传说 / 只有周末")
        name = (dlg.value or "").strip()
        if not name:
            return
        if not self.data.add_auto_level(name):
            self.app.toast("名字不能为空")
            return
        self.show("settings")

    def del_auto_level(self, key: str):
        if not messagebox.askokcancel("删除等级", "删掉这个奖励等级？"):
            return
        if not self.data.del_auto_level(key):
            self.app.toast("至少得留一个等级")
            return
        self.show("settings")

    def edit_auto_level(self, key: str):
        lv = self.data.auto_level(key)
        if not lv:
            return
        dlg = AutoRewardDialog(self, lv)
        if not dlg.result:
            return
        self.data.update_auto_level(key, **dlg.result)
        self.show("settings")
        self.app.toast("等级「%s」已保存" % dlg.result.get("name", lv.get("name")))

    # 计时器
    def set_font_size(self, key: str):
        """设置页改字号：小 / 中 / 大，记在 system.font_size。"""
        if key not in {k for k, _l, _f in system.FONT_SIZES}:
            return
        self.data.system["font_size"] = key
        self.data.save()
        self.show("settings")
        self.app.toast("字号已切换")

    def _timer_text(self) -> str:
        left = max(0, int(round(self.timer_left)))
        h, rem = divmod(left, 3600)
        m, s = divmod(rem, 60)
        return "%02d:%02d:%02d" % (h, m, s)

    def _timer_refresh(self) -> None:
        lbl = getattr(self, "timer_label", None)
        if lbl is None:
            return
        try:
            if lbl.winfo_exists():
                lbl.configure(text=self._timer_text())
        except Exception:
            pass

    def _timer_schedule(self) -> None:
        if self.timer_job is not None:
            return
        self.timer_job = self.win.after(200, self._timer_tick)

    def timer_start(self) -> None:
        if self.timer_running:
            return
        if self.timer_left <= 0.01:
            try:
                total = (int(self.timer_vars["h"].get()) * 3600
                         + int(self.timer_vars["m"].get()) * 60
                         + int(self.timer_vars["s"].get()))
            except Exception:
                total = 0
            if total <= 0:
                self.app.toast("先设个时间吧")
                return
            self.timer_left = float(total)
        self.timer_deadline = time.monotonic() + self.timer_left
        self.timer_running = True
        self._timer_refresh()
        self._timer_schedule()

    def timer_pause(self) -> None:
        if not self.timer_running:
            return
        self.timer_left = max(0.0, self.timer_deadline - time.monotonic())
        self.timer_running = False
        if self.timer_job is not None:
            try:
                self.win.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None
        self._timer_refresh()
        self.app.toast("已暂停，剩 %s" % self._timer_text())

    def timer_reset(self) -> None:
        self.timer_running = False
        self.timer_left = 0.0
        if self.timer_job is not None:
            try:
                self.win.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None
        self._timer_refresh()

    def _timer_tick(self) -> None:
        self.timer_job = None
        if not self.timer_running:
            return
        self.timer_left = self.timer_deadline - time.monotonic()
        if self.timer_left <= 0:
            self.timer_left = 0.0
            self.timer_running = False
            self._timer_refresh()
            self._timer_finish()
            return
        self._timer_refresh()
        self._timer_schedule()

    def _timer_finish(self) -> None:
        self.app.toast("计时结束！")
        self.app.pet_event("surprised")
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

    def _checkin_summary(self) -> str:
        parts = []
        for r in self.data.checkin_rewards():
            qty = int(r.get("qty", 1) or 1)
            pct = float(r.get("pct", 0) or 0)
            name = (r.get("name") or "").strip()
            label = ("%s×%d" % (name, qty)) if name else (
                ("%d %s" % (qty, i18n.T("货币"))) if i18n.is_english()
                else ("%d 货币" % qty))
            parts.append("%s %.0f%%" % (label, pct))
        if not parts:
            return "（没有设置奖励）" if not i18n.is_english() else "(no rewards set)"
        return (", " if i18n.is_english() else "、").join(parts)

    def edit_checkin_rewards(self):
        if not self.data.feature_unlocked("checkin_reward"):
            self.app.toast(self.data.feature_locked_text("checkin_reward"))
            return
        options = [{"id": "", "name": "货币"}] + [
            {"id": s["id"], "name": s["name"]} for s in self.data.shop()]
        specs = [{"key": "rewards", "label": "签到奖励（按概率抽一份）",
                  "type": "drops", "options": options, "allow_currency": True,
                  "hint": "选「货币」就是直接给钱；概率合计要 100%"}]
        values = {"rewards": [dict(r) for r in self.data.checkin_rewards()]}
        dlg = FormDialog(self, "编辑签到奖励", specs, values)
        if not dlg.result:
            return
        self.data.set_checkin_rewards(dlg.result.get("rewards") or [])
        self._mark("checkin")
        self.app.toast("签到奖励已更新")
        self.show("settings")

    # ------------------------------------------------------------ 记录
    def _tab_records(self):
        t = self.t
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, t.S(8)))
        self._button(bar, "← 返回", lambda: self.show("settings"),
                     "ghost").pack(side="left")
        self._label(bar, "记录", 13, FG, True, bg=BG).pack(side="left",
                                                           padx=t.S(12))
        filters = getattr(self, "rec_filters",
                          {"shop": True, "item": True, "task": True})
        all_entries = self.data.history()
        entries = [e for e in all_entries
                   if self._record_visible(e, filters)]
        self._label(bar, "共 %d 条" % len(entries), 10, DIM,
                    bg=BG).pack(side="left")
        self._button(bar, "跳到日期…", self.jump_to_date, "ghost").pack(side="right")
        filt_btn = self._button(bar, "筛选", None, "ghost")
        filt_btn.configure(command=lambda: self.open_record_filter(filt_btn))
        filt_btn.pack(side="right", padx=t.S(6))

        scroll = ScrollFrame(self.content, BG)
        scroll.pack(fill="both", expand=True)
        self._rec_scroll = scroll
        self._rec_days = {}
        if not all_entries:
            self._label(scroll.inner, "还没有记录，完成一个任务就会有", 11, DIM,
                        bg=BG).pack(pady=t.S(20))
            return
        if not entries:
            self._label(scroll.inner, "按当前筛选没有记录（点右上角「筛选」改回来）",
                        11, DIM, bg=BG).pack(pady=t.S(20))
            return
        current_day = None
        for entry in entries:
            stamp = entry.get("t") or ""
            day = stamp[:10]
            if day != current_day:
                current_day = day
                head = tk.Frame(scroll.inner, bg=BG)
                head.pack(fill="x", pady=(t.S(10), t.S(2)))
                self._label(head, day, 12, ACCENT, True, bg=BG).pack(side="left")
                try:
                    wd = "一二三四五六日"[dt.date.fromisoformat(day).weekday()]
                    self._label(head, "周" + wd, 10, DIM, bg=BG).pack(
                        side="left", padx=t.S(8))
                except Exception:
                    pass
                self._rec_days.setdefault(day, head)
            row = tk.Frame(scroll.inner, bg=CARD, highlightthickness=1,
                           highlightbackground=LINEC)
            row.pack(fill="x", pady=(0, t.S(4)))
            inner = tk.Frame(row, bg=CARD)
            inner.pack(fill="x", padx=t.S(12), pady=t.S(6))
            tk.Button(inner, text="删", command=lambda e=entry: self.del_history(e),
                      bd=0, relief="flat", bg=CARD, fg=TEXT_FAINT, cursor="hand2",
                      highlightthickness=0, takefocus=0,
                      font=self._font(10)).pack(side="right")
            self._label(inner, (stamp[11:] or "--:--"), 10, DIM,
                        bg=CARD).pack(side="left")
            # 记录文字要**完整**显示（奖励可能很长），自动换行而不是被右边挤掉
            text = entry.get("text", "")
            wrap = max(t.S(220), self.w - t.S(300))
            lbl = self._label(inner, text, 11, TEXT_MID, bg=CARD,
                              justify="left", anchor="w", wraplength=wrap)
            lbl.pack(side="left", fill="x", expand=True, padx=t.S(10))
        scroll.bind_wheel(scroll.inner)

    def del_history(self, entry):
        self.data.del_history(entry.get("id", ""))
        self.show("records")

    # ---------------------------------------------------------- 记录筛选
    @staticmethod
    def _record_visible(entry, filters) -> bool:
        cat = history_category(entry)
        if cat == "other":
            return True
        return bool(filters.get(cat, True))

    def open_record_filter(self, anchor):
        """跳到日期左边那个「筛选」：点开后在按钮上方弹出小框。"""
        if getattr(self, "_filter_panel", None) is not None:
            self._close_filter_panel()
            return
        t = self.t
        state = dict(getattr(self, "rec_filters",
                             {"shop": True, "item": True, "task": True}))
        win = tk.Toplevel(self.win)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=LINEC)
        box = tk.Frame(win, bg=CARD)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(box, text="筛选记录", bg=CARD, fg=TEXT,
                 font=self._font(11, True)).pack(anchor="w", padx=t.S(12),
                                                 pady=(t.S(8), t.S(4)))
        vars_ = {}
        for key, label, hint in (("shop", "商", "兑换 / 回收"),
                                 ("item", "物", "物品使用"),
                                 ("task", "任", "任务相关")):
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x", padx=t.S(10), pady=t.S(1))
            var = tk.BooleanVar(value=state.get(key, True))
            vars_[key] = var
            cb = tk.Checkbutton(row, text="%s   %s" % (label, hint),
                                variable=var, bg=CARD, activebackground=CARD,
                                activeforeground=TEXT, selectcolor=PANEL,
                                fg=TEXT, bd=0, highlightthickness=0,
                                font=self._font(11), anchor="w",
                                cursor="hand2")
            cb.pack(side="left")
        btns = tk.Frame(box, bg=CARD)
        btns.pack(fill="x", padx=t.S(12), pady=(t.S(6), t.S(8)))
        self._button(btns, "取消", self._close_filter_panel, "ghost").pack(
            side="right")
        self._button(btns, "确定", lambda: self._apply_filter(vars_), "primary").pack(
            side="right", padx=t.S(6))
        win.update_idletasks()
        w = max(t.S(190), win.winfo_reqwidth())
        h = win.winfo_reqheight()
        try:
            x = anchor.winfo_rootx() + anchor.winfo_width() - w
            y = anchor.winfo_rooty() - h - t.S(6)
        except Exception:
            return
        left, top, right, bottom = work_area()
        x = min(max(x, left + t.S(4)), max(left + t.S(4), right - w - t.S(4)))
        y = max(y, top + t.S(4))
        win.geometry("%dx%d+%d+%d" % (w, h, x, y))
        win.bind("<Escape>", lambda e: self._close_filter_panel())
        win.deiconify()
        win.lift()
        self._filter_panel = win

    def _apply_filter(self, vars_):
        self.rec_filters = {k: bool(v.get()) for k, v in vars_.items()}
        self._close_filter_panel()
        self.show("records")

    def _close_filter_panel(self):
        win = getattr(self, "_filter_panel", None)
        self._filter_panel = None
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    def jump_to_date(self):
        picker = CalendarPicker(self.app, dt.date.today().isoformat())
        if not picker.value:
            return
        day = picker.value[:10]
        head = getattr(self, "_rec_days", {}).get(day)
        if head is None:
            self.app.toast("%s 没有记录" % day)
            return
        self._scroll_to(head, day)

    def _scroll_to(self, widget, day: str = ""):
        scroll = getattr(self, "_rec_scroll", None)
        if scroll is None:
            return
        try:
            scroll.canvas.update_idletasks()
            total = max(1, scroll.inner.winfo_height())
            y = widget.winfo_y()
            scroll.canvas.yview_moveto(max(0.0, min(1.0, (y - 8) / total)))
            if day:
                self.app.toast("已跳到 %s" % day)
        except Exception:
            pass

    # ------------------------------------------------------------ 档案
    def export_profile(self):
        from tkinter import filedialog
        user = self.users.active() or {}
        name = "%s-%s.json" % (user.get("name", "user"),
                               dt.date.today().isoformat())
        path = filedialog.asksaveasfilename(
            parent=self.win, title="导出系统档案", defaultextension=".json",
            initialfile=name, filetypes=[("系统档案", "*.json")])
        if not path:
            return
        try:
            self.data.save()
            with open(self.users.file_of(user.get("id", "")), "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            self.app.toast("已导出到 %s" % path)
        except Exception as exc:
            messagebox.showerror("导出失败", str(exc), parent=self.win)

    def import_profile(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            parent=self.win, title="导入系统档案",
            filetypes=[("系统档案", "*.json"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            if not isinstance(payload, dict) or "tasks" not in payload:
                raise ValueError("这不是系统档案")
        except Exception as exc:
            messagebox.showerror("导入失败", str(exc), parent=self.win)
            return
        user = self.users.active()
        if not user:
            return
        if not messagebox.askokcancel(
                "导入档案", "会用文件里的内容覆盖当前用户的数据，确定？", parent=self.win):
            return
        try:
            with open(self.users.file_of(user["id"]), "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except Exception as exc:
            messagebox.showerror("导入失败", str(exc), parent=self.win)
            return
        self.app.reload_user()
        self.reload()
        self.app.toast("档案已导入")

    def apply_preset(self):
        preset = self.type_var.get()
        from .system import PRESETS
        p = PRESETS.get(preset)
        if not p:
            return
        if not messagebox.askokcancel(
                "切换类型", "切换成「%s」只会改变叫法（系统名/货币/称呼），\n"
                            "不会动你的属性、任务和余额。继续？" % p["system_name"]):
            return
        self.data.system["type"] = preset
        self.data.system["name"] = p["system_name"]
        self.data.system["currency"] = p["currency"]
        self.data.system["user_title"] = p["user_title"]
        self.data.system["attr_label"] = p["attr_label"]
        self.data.save()
        self._mark("type")
        self._refresh_header()
        self.show("settings")

    def save_system(self):
        s = self.data.system
        s["name"] = (self.name_var.get() or s["name"]).strip()
        s["currency"] = (self.cur_var.get() or s["currency"]).strip()
        s["user_title"] = (self.title_var.get() or s["user_title"]).strip()
        s["attr_label"] = (self.attr_var.get() or s["attr_label"]).strip()
        s["type"] = self.type_var.get()
        self.data.save()
        self._mark("type")
        self._refresh_header()
        self.app.toast("系统设定已保存")

    def new_user(self):
        dlg = FormDialog(self, "新建本地用户", [
            {"key": "name", "label": "用户名", "type": "text", "default": ""},
        ])
        if not dlg.result:
            return
        name = (dlg.result.get("name") or "").strip()
        if not name:
            return
        user = self.users.register(name, self.data.system.get("type", "xiuxian"))
        self.users.set_active(user["id"])
        self.app.reload_user()
        self.reload()
        self.app.toast("已注册用户「%s」" % name)

    def switch_user(self):
        names = [u["name"] for u in self.users.users()]
        if len(names) <= 1:
            self.app.toast("目前只有一个用户")
            return
        dlg = FormDialog(self, "切换用户", [
            {"key": "name", "label": "用户", "type": "choice",
             "default": (self.users.active() or {}).get("name", names[0]),
             "options": [(n, n) for n in names]},
        ], {"name": (self.users.active() or {}).get("name", names[0])})
        if not dlg.result:
            return
        target = dlg.result.get("name")
        for u in self.users.users():
            if u["name"] == target:
                self.users.set_active(u["id"])
                break
        self.app.reload_user()
        self.reload()

    def open_data_dir(self):
        import os
        try:
            os.startfile(self.app.data_dir)
        except Exception:
            pass
