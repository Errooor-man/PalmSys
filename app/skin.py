# -*- coding: utf-8 -*-
"""界面皮肤：小球、面板底、悬停色块。生成一次 -> 存 PNG -> Tk 直接贴图。

所有图片都是"预乘到抠图底色上"的不透明图，窗口再用 -transparentcolor 把
底色抠成透明，于是圆角/圆形边缘自带抗锯齿。
"""
from __future__ import annotations

import hashlib
import os
import tkinter as tk

from . import png, raster, scifi


class Skin:
    def __init__(self, master: tk.Misc, theme, cache_dir: str):
        self.master = master
        self.t = theme
        self.dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self._keep: dict[str, tk.PhotoImage] = {}

    # ------------------------------------------------------------ 内部
    def _photo(self, key: str, builder) -> tk.PhotoImage:
        img = self._keep.get(key)
        if img is not None:
            return img
        h = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        path = os.path.join(self.dir, h + ".png")
        if not os.path.exists(path):
            builder(path)
        img = tk.PhotoImage(master=self.master, file=path)
        self._keep[key] = img
        return img

    # ------------------------------------------------------------ 小球
    def ball(self, index: int, hover: bool = False,
             size: int | None = None) -> tk.PhotoImage:
        t = self.t
        size = int(size or t.ball)
        margin = max(2, size // 8)
        img_size = size + margin * 2
        radius = size / 2 - 1
        if hover:
            radius += max(1.0, size * 0.045)
        c1, c2 = t.ball_colors(index)
        key = f"ball|{img_size}|{radius}|{c1}|{c2}|{hover}"

        def build(path):
            buf = raster.new_buf(img_size, img_size)
            raster.circle(buf, img_size, img_size, img_size / 2, img_size / 2,
                          radius, c1, c2, light=0.28 if not hover else 0.4)
            raster.ring(buf, img_size, img_size, img_size / 2, img_size / 2,
                        radius - 0.6, max(1.0, size / 38), (255, 255, 255), alpha=0.55)
            png.write(path, img_size, img_size, buf)

        return self._photo(key, build)

    # ------------------------------------------------------------ 色板
    def plate(self):
        """面板中间调，用来给"画在面板上"的图当底色。"""
        t = self.t
        return raster.mix(raster.rgb(t.panel_top), raster.rgb(t.panel_bottom), 0.5)

    def swatch(self, index: int, center_y: float, panel_h: int,
               selected: bool = False) -> tk.PhotoImage:
        """颜色选择用的小球：底色直接铺成面板同款渐变，避免抠出方洞。"""
        t = self.t
        size = t.ball
        margin = t.S(10)
        img_size = size + margin * 2
        c1, c2 = t.ball_colors(index)
        top_c = raster.rgb(t.panel_top)
        bot_c = raster.rgb(t.panel_bottom)
        y0 = max(0.0, center_y - img_size / 2)
        y1 = y0 + img_size
        frac0 = y0 / max(1, panel_h - 1)
        frac1 = y1 / max(1, panel_h - 1)
        g_top = raster.mix(top_c, bot_c, min(1.0, frac0))
        g_bot = raster.mix(top_c, bot_c, min(1.0, frac1))
        g_mid = raster.mix(g_top, g_bot, 0.5)
        key = f"swatch|{img_size}|{c1}|{c2}|{g_top}|{g_bot}|{selected}"

        def build(path):
            buf = bytearray(img_size * img_size * 4)
            raster.fill_gradient(buf, img_size, img_size, g_top, g_bot)
            raster.circle(buf, img_size, img_size, img_size / 2, img_size / 2,
                          size / 2 - 1, c1, c2, key=g_mid, light=0.3)
            if selected:
                raster.ring(buf, img_size, img_size, img_size / 2, img_size / 2,
                            size / 2 + t.S(4), t.S(2), (0x6c, 0x5c, 0xe7),
                            key=g_mid, alpha=1.0)
            png.write(path, img_size, img_size, buf)

        return self._photo(key, build)

    # ------------------------------------------------------------ 启动按钮
    def tool_button(self, active: bool = False) -> tk.PhotoImage:
        """屏幕角落里那个"召唤 / 收起"的圆按钮，中间是 2x2 的小方块。"""
        t = self.t
        size = t.S(58)
        margin = t.S(5)
        img_size = size + margin * 2
        c1 = (0x9a, 0x89, 0xff) if active else (0x3c, 0x35, 0x58)
        c2 = (0x5b, 0x46, 0xd6) if active else (0x17, 0x14, 0x24)
        key = f"toolbtn|{img_size}|{c1}|{c2}"

        def build(path):
            buf = raster.new_buf(img_size, img_size)
            raster.circle(buf, img_size, img_size, img_size / 2, img_size / 2,
                          size / 2 - 1, c1, c2, light=0.26)
            raster.ring(buf, img_size, img_size, img_size / 2, img_size / 2,
                        size / 2 - 0.6, 1.3, (255, 255, 255), alpha=0.5)
            sq = t.S(9)
            gap = t.S(4)
            total = sq * 2 + gap
            x0 = (img_size - total) // 2
            y0 = (img_size - total) // 2
            for i in range(2):
                for j in range(2):
                    bx = x0 + i * (sq + gap)
                    by = y0 + j * (sq + gap)
                    raster.round_rect(buf, img_size, img_size,
                                      (bx, by, bx + sq, by + sq), t.S(2),
                                      (255, 255, 255), (232, 228, 248))
            png.write(path, img_size, img_size, buf)

        return self._photo(key, build)

    def drop_tile(self, w: int, h: int, center_y: float, panel_h: int) -> tk.PhotoImage:
        """拖动排序时，高亮"要落下去的那一格"。"""
        t = self.t
        accent = (0x6C, 0x5C, 0xE7)
        top_c = raster.rgb(t.panel_top)
        bot_c = raster.rgb(t.panel_bottom)
        y0 = max(0.0, center_y - h / 2)
        g_top = raster.mix(top_c, bot_c, min(1.0, y0 / max(1, panel_h - 1)))
        g_bot = raster.mix(top_c, bot_c, min(1.0, (y0 + h) / max(1, panel_h - 1)))
        g_mid = raster.mix(g_top, g_bot, 0.5)
        fill = raster.mix(g_mid, accent, 0.12)
        key = f"drop|{w}x{h}|{g_top}|{g_bot}"

        def build(path):
            buf = bytearray(w * h * 4)
            raster.fill_gradient(buf, w, h, g_top, g_bot)
            raster.round_rect(buf, w, h, (3, 3, w - 3, h - 3), t.S(12), fill, fill)
            raster.stroke_round_rect(buf, w, h, (2, 2, w - 2, h - 2), t.S(12),
                                     accent, 2.0)
            png.write(path, w, h, buf)

        return self._photo(key, build)

    # ------------------------------------------------------------ 系统球
    def system_ball(self, size: int | None = None, hover: bool = False):
        """那一颗特别的"系统"小球：金色 + 双环。"""
        t = self.t
        size = int(size or t.ball)
        margin = max(2, size // 8)
        img_size = size + margin * 2
        radius = size / 2 - 1
        if hover:
            radius += max(1.0, size * 0.045)
        c1, c2 = (0xFF, 0xD9, 0x6B), (0xE0, 0x9A, 0x1F)
        key = f"sysball|{img_size}|{radius}|{hover}"

        def build(path):
            buf = raster.new_buf(img_size, img_size)
            raster.circle(buf, img_size, img_size, img_size / 2, img_size / 2,
                          radius, c1, c2, light=0.35)
            raster.ring(buf, img_size, img_size, img_size / 2, img_size / 2,
                        radius - 0.6, max(1.2, size / 26), (255, 255, 255), alpha=0.85)
            raster.ring(buf, img_size, img_size, img_size / 2, img_size / 2,
                        radius - 5, 1.0, (255, 255, 255), alpha=0.45)
            png.write(path, img_size, img_size, buf)

        return self._photo(key, build)

    # ------------------------------------------------------------ 面板
    def flat_panel(self, w: int, h: int, color: str, radius: int | None = None,
                   border: str = "#ffffff",
                   bg: str | None = None) -> tk.PhotoImage:
        """纯色圆角底板（系统页面用，页面里要放 Tk 控件，纯色才不会串色）。

        bg 给了就把圆角外面画成这个颜色（不透明），窗口不会在四个角上打洞。
        """
        t = self.t
        radius = t.S(18) if radius is None else radius
        key = f"flat|{w}x{h}|{color}|{radius}|{border}|{bg or ''}"
        base = raster.rgb(bg) if bg else raster.KEY_RGB

        def build(path):
            buf = raster.new_buf(w, h, key=base)
            c = raster.rgb(color)
            raster.round_rect(buf, w, h, (1, 1, w - 1, h - 1), radius, c, c,
                              key=base)
            if border:
                raster.stroke_round_rect(buf, w, h, (1, 1, w - 1, h - 1), radius,
                                         raster.rgb(border), 1.4, alpha=0.9,
                                         key=base)
            png.write(path, w, h, buf)

        return self._photo(key, build)

    def panel_bg(self, w: int, h: int) -> tk.PhotoImage:
        t = self.t
        key = f"panel|{w}x{h}|{t.panel_radius}"

        def build(path):
            buf = raster.new_buf(w, h)
            raster.round_rect(buf, w, h, (1, 1, w - 1, h - 1), t.panel_radius,
                              raster.rgb(t.panel_top), raster.rgb(t.panel_bottom))
            raster.stroke_round_rect(buf, w, h, (1, 1, w - 1, h - 1), t.panel_radius,
                                     raster.rgb(t.panel_border), 1.2, alpha=0.9)
            png.write(path, w, h, buf)

        return self._photo(key, build)

    def scifi_bg(self, w: int, h: int) -> tk.PhotoImage:
        """科幻系统风页面背景（深色 + 青色霓虹框 + 玻璃面板），按尺寸缓存。"""
        key = f"scifi|{w}x{h}"

        def build(path):
            scifi.save(path, w, h)

        return self._photo(key, build)

    def hover_tile(self, w: int, h: int, pressed: bool = False) -> tk.PhotoImage:
        t = self.t
        base = raster.mix(raster.rgb(t.panel_top), raster.rgb(t.panel_bottom), 0.5)
        color = raster.mix(base, (255, 255, 255), 0.72 if not pressed else 0.4)
        radius = t.S(12)
        key = f"tile|{w}x{h}|{color}|{pressed}"

        def build(path):
            buf = raster.new_buf(w, h)
            raster.round_rect(buf, w, h, (0, 0, w, h), radius, color, color)
            png.write(path, w, h, buf)

        return self._photo(key, build)

    def header_btn(self, size: int, kind: str = "close") -> tk.PhotoImage:
        """标题栏右上角的小圆按钮底（悬停时才用）。"""
        t = self.t
        color = (255, 255, 255) if kind == "close" else (255, 255, 255)
        key = f"hbtn|{size}|{color}"

        def build(path):
            buf = raster.new_buf(size, size)
            raster.circle(buf, size, size, size / 2, size / 2, size / 2 - 1,
                          color, color)
            png.write(path, size, size, buf)

        return self._photo(key, build)
