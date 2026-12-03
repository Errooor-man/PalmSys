# -*- coding: utf-8 -*-
"""配色、字体、尺寸。所有像素值都过一遍 S()，保证高分屏不糊。

改这里就能换主题：把 PANEL_* 换成深色，就是暗色玻璃面板。
"""
from __future__ import annotations

from .raster import KEY

#: 默认小球配色（紫、蓝、橙、绿、黄、粉、青）
PALETTE = [
    ("#8f7dff", "#5b46d6"),
    ("#5ec2ff", "#2b7fe0"),
    ("#ffb35c", "#e8743b"),
    ("#5fe0a8", "#199e6a"),
    ("#ffd76b", "#e0a020"),
    ("#ff8fc4", "#d2488f"),
    ("#5fdede", "#1aa3a3"),
    ("#b48cff", "#7a4dd6"),
]


class Theme:
    def __init__(self, scale: float = 1.0):
        self.scale = scale
        self.key = KEY

        # 面板（浅色玻璃）：白底，跟"浅色"页面统一
        self.panel_top = "#ffffff"
        self.panel_bottom = "#f3f4f7"
        self.panel_border = "#ffffff"
        self.panel_alpha = 0.96
        self.panel_radius = self.S(20)

        # 文字
        self.text = "#2b2545"
        self.text_dim = "#6f6884"
        self.text_inverse = "#ffffff"

        # 悬浮球
        self.ball = self.S(46)
        self.ball_gap = self.S(10)
        self.dock_pad = self.S(8)

        # 面板布局
        self.cols = 5
        self.cell_w = self.S(104)
        self.cell_h = self.S(108)
        self.panel_pad = self.S(16)
        self.header_h = self.S(48)
        self.icon = self.S(48)

        self.font_family = "Microsoft YaHei UI"
        self.f_name = (self.font_family, -self.S(12))
        self.f_title = (self.font_family, -self.S(17), "bold")
        self.f_glyph = (self.font_family, -self.S(19), "bold")
        self.f_small = (self.font_family, -self.S(10))

    def S(self, v: float) -> int:
        return max(1, int(round(v * self.scale)))

    def ball_colors(self, index: int):
        c1, c2 = PALETTE[index % len(PALETTE)]
        from .raster import rgb
        return rgb(c1), rgb(c2)
