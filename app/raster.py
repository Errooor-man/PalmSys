"""纯 Python 光栅化：圆角矩形、圆形、渐变，全部按"预乘到抠图底色"的方式生成。

为什么这么做：Tk 没有抗锯齿，Canvas 画圆角会锯齿。所以界面里所有圆角/圆形
都是这里算好抗锯齿、生成 PNG，再让 Canvas 原样贴图。

窗口用 -transparentcolor 抠洞，抠图色 KEY 是不透明的；图形边缘按覆盖率混到
KEY 上，于是半透明边缘在屏幕上表现为"淡淡的深色描边"，看起来像玻璃边。
"""
from __future__ import annotations

import math

KEY = "#0b0a12"
KEY_RGB = (0x0B, 0x0A, 0x12)


def rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix(c1, c2, t: float):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def new_buf(w: int, h: int, key=KEY_RGB) -> bytearray:
    return bytearray(bytes((key[0], key[1], key[2], 255)) * (w * h))


def _put(buf: bytearray, w: int, x: int, y: int, color, cov: float, key) -> None:
    if cov <= 0:
        return
    if cov >= 1:
        c = color
    else:
        c = (
            int(color[0] * cov + key[0] * (1 - cov)),
            int(color[1] * cov + key[1] * (1 - cov)),
            int(color[2] * cov + key[2] * (1 - cov)),
        )
    i = (y * w + x) * 4
    buf[i] = c[0]
    buf[i + 1] = c[1]
    buf[i + 2] = c[2]
    buf[i + 3] = 255


def _row_span(buf: bytearray, w: int, y: int, xa: float, xb: float, color, key,
              alpha: float = 1.0) -> None:
    if xb <= xa:
        return
    ia, ib = int(math.floor(xa)), int(math.ceil(xb))
    ia = max(0, ia)
    ib = min(w, ib)
    if ia >= ib:
        return
    base = y * w * 4
    # 中间整像素直接整块填充，速度快很多
    full_a = max(ia, int(math.ceil(xa)))
    full_b = min(ib, int(math.floor(xb)))
    if full_b > full_a:
        pixel = bytes((color[0], color[1], color[2], 255))
        if alpha >= 1.0:
            buf[base + full_a * 4:base + full_b * 4] = pixel * (full_b - full_a)
        else:
            for x in range(full_a, full_b):
                _put(buf, w, x, y, color, alpha, key)
    # 两端边缘按覆盖率混合
    left_cov = min(full_a, math.ceil(xa)) - xa
    if 0 < left_cov < 1:
        _put(buf, w, ia, y, color, left_cov * alpha, key)
    right_cov = xb - max(full_b, math.floor(xb))
    if 0 < right_cov < 1 and full_b < w:
        _put(buf, w, full_b, y, color, right_cov * alpha, key)


def round_rect(buf: bytearray, w: int, h: int, box, radius: int,
               color_top, color_bottom, key=KEY_RGB, alpha: float = 1.0) -> None:
    x0, y0, x1, y1 = box
    r = max(0, min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
    for y in range(max(0, y0), min(h, y1)):
        t = (y - y0) / max(1, y1 - y0 - 1)
        color = mix(color_top, color_bottom, t)
        if y < y0 + r:
            dy = (y0 + r) - (y + 0.5)
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            xa, xb = x0 + r - dx, x1 - r + dx
        elif y >= y1 - r:
            dy = (y + 0.5) - (y1 - r)
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            xa, xb = x0 + r - dx, x1 - r + dx
        else:
            xa, xb = float(x0), float(x1)
        _row_span(buf, w, y, xa, xb, color, key, alpha)


def stroke_round_rect(buf: bytearray, w: int, h: int, box, radius: int, color,
                      thickness: float = 1.0, key=KEY_RGB, alpha: float = 1.0) -> None:
    """只画描边：用外观覆盖率减去内缩后的覆盖率。"""
    x0, y0, x1, y1 = box
    r = max(0, min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
    pad = 0.5
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            cx, cy = x + 0.5, y + 0.5
            cov_out = _rrect_cov(cx, cy, x0 - pad, y0 - pad, x1 + pad, y1 + pad, r + pad)
            cov_in = _rrect_cov(cx, cy, x0 + thickness - pad, y0 + thickness - pad,
                                x1 - thickness + pad, y1 - thickness + pad,
                                max(0, r - thickness + pad))
            cov = max(0.0, cov_out - cov_in)
            if cov > 0:
                _put(buf, w, x, y, color, cov * alpha, key)


def _rrect_cov(x: float, y: float, x0: float, y0: float, x1: float, y1: float,
               r: float) -> float:
    """点 (x,y) 在圆角矩形内的覆盖率（1 = 完全在内）。"""
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    d = math.hypot(x - cx, y - cy)
    return 1.0 if d <= r - 0.5 else (0.0 if d >= r + 0.5 else (r + 0.5 - d))


def fill_gradient(buf: bytearray, w: int, h: int, color_top, color_bottom) -> None:
    """整块竖向渐变填充（用于让贴在面板上的小图与面板底色严丝合缝）。"""
    for y in range(h):
        c = mix(color_top, color_bottom, y / max(1, h - 1))
        buf[y * w * 4:(y + 1) * w * 4] = bytes((c[0], c[1], c[2], 255)) * w


def circle(buf: bytearray, w: int, h: int, cx: float, cy: float, radius: float,
           color_top, color_bottom, key=KEY_RGB, light=0.0) -> None:
    """径向渐变的小球。light>0 时在左上角加一点高光。"""
    r = radius
    y0, y1 = int(cy - r - 1), int(cy + r + 2)
    x0, x1 = int(cx - r - 1), int(cx + r + 2)
    hl = (cx - r * 0.35, cy - r * 0.4)
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            cov = 1.0 if d <= r - 0.5 else (0.0 if d >= r + 0.5 else (r + 0.5 - d))
            if cov <= 0:
                continue
            t = min(1.0, d / max(1e-6, r))
            color = mix(color_top, color_bottom, t * t)
            if light > 0:
                hd = math.hypot(x + 0.5 - hl[0], y + 0.5 - hl[1])
                if hd < r * 1.1:
                    color = mix(color, (255, 255, 255), light * (1 - hd / (r * 1.1)) ** 3)
            _put(buf, w, x, y, color, cov, key)


def ring(buf: bytearray, w: int, h: int, cx: float, cy: float, radius: float,
         thickness: float, color, key=KEY_RGB, alpha: float = 1.0) -> None:
    for y in range(max(0, int(cy - radius - 1)), min(h, int(cy + radius + 2))):
        for x in range(max(0, int(cx - radius - 1)), min(w, int(cx + radius + 2))):
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            cov = max(0.0, min(1.0, radius + 0.5 - d)) * max(0.0, min(1.0, d - (radius - thickness) + 0.5))
            if cov > 0:
                _put(buf, w, x, y, color, cov * alpha, key)
