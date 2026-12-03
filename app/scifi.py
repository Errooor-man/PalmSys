# -*- coding: utf-8 -*-
"""科幻系统风背景：深蓝黑底 + 青色霓虹外框 + 半透明玻璃面板。

全部用 app.raster 里的纯 Python 光栅化画（无第三方库），生成一次 PNG 后
按窗口尺寸缓存（skin._photo 会写到 data/cache）。

配色参考"系统面板"截图：深蓝底、青蓝霓虹描边、蓝玻璃面板、四角科技装饰。
"""
from __future__ import annotations

import math

from . import png
from . import raster

CYAN = (0x35, 0xD0, 0xFF)
CYAN_LIGHT = (0x9F, 0xEA, 0xFF)
WHITE_CYAN = (0xE6, 0xFB, 0xFF)
DEEP = (0x05, 0x0A, 0x14)
DEEP2 = (0x0A, 0x16, 0x28)
GLASS = (0x14, 0x36, 0x5C)
GLASS2 = (0x0A, 0x18, 0x2C)


def _mix(c1, c2, t):
    return raster.mix(c1, c2, max(0.0, min(1.0, t)))


def _put_alpha(buf, w, h, x, y, color, alpha):
    if alpha <= 0 or not (0 <= x < w and 0 <= y < h):
        return
    j = (y * w + x) * 4
    buf[j] = int(buf[j] + (color[0] - buf[j]) * alpha)
    buf[j + 1] = int(buf[j + 1] + (color[1] - buf[j + 1]) * alpha)
    buf[j + 2] = int(buf[j + 2] + (color[2] - buf[j + 2]) * alpha)
    buf[j + 3] = 255


def _blend_row(buf, w, y, xa, xb, color, alpha):
    y = int(y)
    if y < 0 or y * w * 4 >= len(buf):
        return
    ia = max(0, int(math.floor(xa)))
    ib = min(w, int(math.ceil(xb)))
    if ib <= ia:
        return
    base = y * w * 4
    for x in range(ia, ib):
        i = base + x * 4
        buf[i] = int(buf[i] + (color[0] - buf[i]) * alpha)
        buf[i + 1] = int(buf[i + 1] + (color[1] - buf[i + 1]) * alpha)
        buf[i + 2] = int(buf[i + 2] + (color[2] - buf[i + 2]) * alpha)
        buf[i + 3] = 255


def _arc(buf, w, h, cx, cy, radius, color, alpha, quad, samples=48):
    """只画圆角的四分之一（quad: 0 左上 1 右上 2 右下 3 左下）。"""
    base_ang = {0: 180, 1: 270, 2: 0, 3: 90}[quad]
    rr = int(max(2, radius))
    for i in range(samples + 1):
        ang = math.radians(base_ang + 90.0 * i / samples)
        x = int(round(cx + math.cos(ang) * rr))
        y = int(round(cy + math.sin(ang) * rr))
        _put_alpha(buf, w, h, x, y, color, alpha)


def _edge_lines(buf, w, h, box, radius, color, alpha, thick):
    x0, y0, x1, y1 = [int(v) for v in box]
    radius = int(max(2, radius))
    thick = max(1, int(thick))
    for k in range(thick):
        a = alpha * (1 - k / max(1.0, thick))
        for y in (y0 + k, y1 - 1 - k):
            _blend_row(buf, w, y, x0 + radius, x1 - radius, color, a)
        for x in (x0 + k, x1 - 1 - k):
            if 0 <= x < w:
                for y in range(max(0, y0 + radius), min(h, y1 - radius)):
                    _put_alpha(buf, w, h, x, y, color, a)
    for quad, (cx, cy) in enumerate(((x0 + radius, y0 + radius),
                                     (x1 - radius, y0 + radius),
                                     (x1 - radius, y1 - radius),
                                     (x0 + radius, y1 - radius))):
        _arc(buf, w, h, cx, cy, radius, color, alpha, quad)


def _glow(buf, w, h, box, radius, color, layers, strength=0.36, step=1.4):
    """平滑光晕：按"到圆角矩形边框的距离"算衰减，不会出现同心圆圈纹。"""
    x0, y0, x1, y1 = [int(v) for v in box]
    r = int(max(2, radius))
    reach = max(6.0, layers * step)
    steps = 32
    lut = [strength * (1 - i / steps) ** 2.2 for i in range(steps + 1)]

    def alpha_at(x, y):
        cx = min(max(x, x0 + r), x1 - r)
        cy = min(max(y, y0 + r), y1 - r)
        d = math.hypot(x - cx, y - cy) - r
        if d >= reach:
            return 0.0
        idx = int(abs(d) / reach * steps)
        return lut[min(steps, max(0, idx))]

    for y in range(0, h):
        near_tb = abs(y - y0) <= reach or abs(y - y1) <= reach
        if not near_tb and not (y0 - reach <= y <= y1 + reach):
            continue
        for x in range(0, w):
            if not (near_tb or abs(x - x0) <= reach or abs(x - x1) <= reach):
                continue
            a = alpha_at(x, y)
            if a > 0:
                _put_alpha(buf, w, h, x, y, color, a)


def _bracket(buf, w, h, x, y, dx, dy, length, color, alpha, thick=3):
    """角上的 L 形装饰；dx/dy 决定臂朝哪边伸。"""
    for k in range(thick):
        a = alpha * (1 - k / (thick * 1.5))
        for i in range(length):
            _put_alpha(buf, w, h, x + dx * i, y + dy * k, color, a)
            _put_alpha(buf, w, h, x + dx * k, y + dy * i, color, a)


def _ticks(buf, w, h, x, y, dx, dy, every, length, count, color, alpha):
    """边框内侧的小刻度。"""
    for i in range(count):
        bx = x + dx * (i * every)
        by = y + dy * (i * every)
        for j in range(length):
            _put_alpha(buf, w, h, bx + (0 if dx else j), by + (j if dx else 0),
                       color, alpha)


def _hexagon(buf, w, h, cx, cy, radius, color, alpha):
    pts = []
    for i in range(6):
        ang = math.radians(60 * i - 30)
        pts.append((cx + math.cos(ang) * radius, cy + math.sin(ang) * radius))
    for i in range(6):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % 6]
        steps = max(8, int(math.hypot(x1 - x0, y1 - y0)))
        for s in range(steps + 1):
            t = s / steps
            _put_alpha(buf, w, h, int(x0 + (x1 - x0) * t),
                       int(y0 + (y1 - y0) * t), color, alpha)


def _diag_strip(buf, w, h, x0, y0, length, thickness, color, alpha):
    """一条 45° 的玻璃反光带（越往中间越亮，边缘淡出）。"""
    for i in range(length):
        edge = min(i, length - i) / max(1.0, length * 0.5)
        for k in range(thickness):
            a = alpha * (1 - k / max(1.0, thickness)) * min(1.0, edge * 2)
            _put_alpha(buf, w, h, x0 + i, y0 + i + k, color, a)


def _vignette(buf, w, h, strength=0.35, band=120):
    for y in range(h):
        dy = min(y, h - 1 - y)
        for x in range(w):
            dx = min(x, w - 1 - x)
            d = min(dx, dy)
            if d >= band:
                break
            a = strength * (1 - d / band) ** 2
            j = (y * w + x) * 4
            buf[j] = int(buf[j] * (1 - a))
            buf[j + 1] = int(buf[j + 1] * (1 - a))
            buf[j + 2] = int(buf[j + 2] * (1 - a))
    # 右侧对称（上面 break 只处理了左半边距离，这里补右半边）
    for y in range(h):
        dy = min(y, h - 1 - y)
        for x in range(w - 1, -1, -1):
            dx = min(x, w - 1 - x)
            d = min(dx, dy)
            if d >= band:
                break
            a = strength * (1 - d / band) ** 2
            j = (y * w + x) * 4
            buf[j] = int(buf[j] * (1 - a))
            buf[j + 1] = int(buf[j + 1] * (1 - a))
            buf[j + 2] = int(buf[j + 2] * (1 - a))


def render(w: int, h: int) -> bytearray:
    """画一张 w×h 的科幻背景（RGBA，不透明）。"""
    buf = raster.new_buf(w, h, key=DEEP)
    s = max(0.6, min(2.6, w / 1500.0))

    # 1) 底色：竖向渐变 + 上半部偏冷
    raster.fill_gradient(buf, w, h, DEEP, DEEP2)
    top = int(h * 0.6)
    for y in range(top):
        t = y / max(1, top)
        c = _mix(DEEP, (0x07, 0x14, 0x24), t)
        buf[y * w * 4:(y + 1) * w * 4] = bytes((c[0], c[1], c[2], 255)) * w

    pad = int(14 * s)
    radius = int(26 * s)
    outer = (pad, pad, w - pad, h - pad)

    # 2) 玻璃面板：外框和面板之间留一圈暗缝，面板本身"半透明混色"
    gpad = int(13 * s)
    glass = (outer[0] + gpad, outer[1] + gpad, outer[2] - gpad, outer[3] - gpad)
    gtop = _mix(_mix(DEEP, (0x07, 0x14, 0x24), 0.5), GLASS, 0.40)
    gbot = _mix(DEEP2, GLASS2, 0.55)
    raster.round_rect(buf, w, h, glass, int(radius * 0.65), gtop, gbot, key=DEEP)

    # 3) 玻璃内高光：顶部亮带 + 左上斜反光
    band = max(8, int(40 * s))
    for i in range(band):
        y = glass[1] + i
        a = 0.09 * (1 - i / band) ** 2
        _blend_row(buf, w, y, glass[0] + radius, glass[2] - radius,
                   CYAN_LIGHT, a)
    _diag_strip(buf, w, h, glass[0] + int(50 * s), glass[1] + int(6 * s),
                int(min(w, h) * 0.45), max(8, int(44 * s)), CYAN_LIGHT, 0.045)
    _diag_strip(buf, w, h, glass[0] + int(150 * s), glass[1] + int(6 * s),
                int(min(w, h) * 0.28), max(3, int(12 * s)), WHITE_CYAN, 0.045)

    # 4) 外框：柔光 + 细亮线（霓虹感）
    _glow(buf, w, h, outer, radius, CYAN, layers=max(22, int(26 * s)),
          strength=0.38, step=max(1.2, 2.0 * s))
    _edge_lines(buf, w, h, outer, radius, CYAN, 0.55, thick=max(3, int(4 * s)))
    mid = (outer[0] + int(5 * s), outer[1] + int(5 * s),
           outer[2] - int(5 * s), outer[3] - int(5 * s))
    _edge_lines(buf, w, h, mid, radius - int(4 * s), CYAN_LIGHT, 0.90,
                thick=max(1, int(1.6 * s)))
    # 面板外沿一条极细的亮边（玻璃的反光边）
    _edge_lines(buf, w, h, glass, int(radius * 0.65), WHITE_CYAN, 0.55,
                thick=1)

    # 5) 四角 L 形装饰 + 刻度（小窗口/弹窗不放，免得压住内容）
    decor = min(w, h) >= 320
    if decor:
        blen = int(64 * s)
        thick = max(2, int(3 * s))
        off = glass[0] + int(22 * s)
        for (bx, by, dx, dy) in ((off, off, 1, 1),
                                 (w - off, off, -1, 1),
                                 (off, h - off, 1, -1),
                                 (w - off, h - off, -1, -1)):
            _bracket(buf, w, h, bx, by, dx, dy, blen, CYAN_LIGHT, 0.55, thick)
        _ticks(buf, w, h, pad + blen + int(40 * s), pad + int(3 * s), 1, 0,
               every=max(7, int(11 * s)), length=max(3, int(5 * s)), count=14,
               color=CYAN_LIGHT, alpha=0.35)
        _ticks(buf, w, h, pad + int(3 * s), pad + blen + int(40 * s), 0, 1,
               every=max(7, int(11 * s)), length=max(3, int(5 * s)), count=10,
               color=CYAN_LIGHT, alpha=0.28)

        # 6) 右下角淡淡六边形（雷达感）
        _hexagon(buf, w, h, int(w * 0.82), int(h * 0.78),
                 int(min(w, h) * 0.14), CYAN, 0.16)
        _hexagon(buf, w, h, int(w * 0.82), int(h * 0.78),
                 int(min(w, h) * 0.09), CYAN_LIGHT, 0.12)

    # 7) 边缘压暗（很轻，别把霓虹吃掉）
    _vignette(buf, w, h, strength=0.14, band=max(40, int(70 * s)))
    return buf


def save(path: str, w: int, h: int) -> None:
    png.write(path, w, h, render(w, h))
