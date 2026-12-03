# -*- coding: utf-8 -*-
"""方脸桌宠：把素材包的 spritesheet 切成帧、最近邻放大，按 manifest 的帧时长播放。

只管「现在该显示哪一帧」，真正画到哪张画布上由调用方在 on_frame 回调里做。
"""
from __future__ import annotations

import base64
import json
import os
import tkinter as tk

from . import noteimg, png

CELL = 32


def drag_anim(dx: float, dy: float) -> str:
    """拖动方向 -> 动画名（横向位移更大就看左右，否则看上下）。"""
    if abs(dx) >= abs(dy):
        return "dragRight" if dx > 0 else "dragLeft"
    return "dragDown" if dy > 0 else "dragUp"


def _scale_frame(w: int, h: int, rgba, cell: int, index: int, px: int) -> bytearray:
    """把精灵表里第 index 帧（cell×cell）最近邻缩放成 px×px。"""
    buf = bytearray()
    for y in range(px):
        sy = min(h - 1, int(y * cell / px))
        base = sy * w * 4
        for x in range(px):
            sx = min(w - 1, index * cell + int(x * cell / px))
            o = base + sx * 4
            buf += rgba[o:o + 4]
    return buf


def _dib_entry(px: int, rgba) -> bytes:
    """ICO 里的 BMP 条目（32 位 BGRA + AND 掩码）。

    Windows 的图标缓存只认 BMP 格式的小尺寸条目，PNG 压缩的只有 256 才吃，
    小尺寸用 PNG 会出现"快捷方式没图标"。
    """
    hdr = bytearray()
    hdr += (40).to_bytes(4, "little")          # biSize
    hdr += px.to_bytes(4, "little")            # biWidth
    hdr += (px * 2).to_bytes(4, "little")      # biHeight（含掩码，所以翻倍）
    hdr += (1).to_bytes(2, "little")           # biPlanes
    hdr += (32).to_bytes(2, "little")          # biBitCount
    hdr += (0).to_bytes(4, "little")           # BI_RGB
    hdr += (px * px * 4).to_bytes(4, "little")  # biSizeImage
    hdr += (0).to_bytes(16, "little")          # 其余四个字段
    pix = bytearray()
    for y in range(px - 1, -1, -1):            # 自下而上
        row = y * px * 4
        for x in range(px):
            o = row + x * 4
            pix += bytes((rgba[o + 2], rgba[o + 1], rgba[o], rgba[o + 3]))
    row_bytes = ((px + 31) // 32) * 4
    mask = bytes(row_bytes * px)               # 全 0：靠 alpha 通道
    return bytes(hdr + pix + mask)


def _key_background(w: int, h: int, rgba, tol: int = 40):
    """把四周的纯色底（截图那种浅蓝）去掉，留透明的像素小人。"""
    if not rgba:
        return rgba
    # 取三个角的中位色当底色
    corners = []
    for (cx, cy) in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        o = (cy * w + cx) * 4
        corners.append((rgba[o], rgba[o + 1], rgba[o + 2]))
    corners.sort(key=lambda c: c[0] + c[1] + c[2])
    bg = corners[len(corners) // 2]
    out = bytearray(rgba)
    for i in range(0, len(out), 4):
        d = max(abs(out[i] - bg[0]), abs(out[i + 1] - bg[1]),
                abs(out[i + 2] - bg[2]))
        if d <= tol:
            out[i + 3] = 0
        elif d < tol + 26:            # 抗锯齿过渡带
            out[i + 3] = min(out[i + 3], int(255 * (d - tol) / 26))
    return out


def _fit_square(w: int, h: int, rgba, px: int, pad: float = 0.04):
    """等比放进 px×px，居中，四周留一点空。"""
    scale = (1.0 - pad * 2) * px / max(w, h)
    tw, th = max(1, int(w * scale)), max(1, int(h * scale))
    ox, oy = (px - tw) // 2, (px - th) // 2
    out = bytearray(px * px * 4)
    for y in range(th):
        sy = min(h - 1, int(y / scale))
        for x in range(tw):
            sx = min(w - 1, int(x / scale))
            so = (sy * w + sx) * 4
            do = ((oy + y) * px + ox + x) * 4
            out[do:do + 4] = rgba[so:so + 4]
    return out


def build_icon_from_image(src_path: str, out_path: str,
                          sizes=(16, 24, 32, 48, 64, 128, 256)) -> str:
    """用一张现成的 PNG 做 .ico（去掉纯色底、等比放进正方形）。"""
    try:
        with open(src_path, "rb") as fh:
            got = noteimg.decode_png(fh.read())
    except Exception:
        return ""
    if not got:
        return ""
    w, h, rgba = got
    rgba = _key_background(w, h, rgba)
    entries = []
    for px in sizes:
        if px <= 0:
            continue
        square = _fit_square(w, h, rgba, px)
        entries.append((px, _dib_entry(px, square)))
    return _write_ico(out_path, entries)


def _write_ico(out_path: str, entries) -> str:
    head = bytearray()
    head += (0).to_bytes(2, "little") + (1).to_bytes(2, "little")
    head += len(entries).to_bytes(2, "little")
    offset = 6 + 16 * len(entries)
    body = bytearray()
    for px, data in entries:
        b = 0 if px >= 256 else px
        head += bytes((b, b, 0, 0))
        head += (1).to_bytes(2, "little") + (32).to_bytes(2, "little")
        head += len(data).to_bytes(4, "little")
        head += offset.to_bytes(4, "little")
        body += data
        offset += len(data)
    try:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as fh:
            fh.write(bytes(head + body))
    except Exception:
        return ""
    return out_path


def build_icon(base_dir: str, out_path: str,
               sizes=(16, 24, 32, 48, 64, 128, 256), anim: str = "idle") -> str:
    """拿待机动画第一帧生成 .ico（多尺寸 BMP 条目），给桌面快捷方式用。"""
    path = os.path.join(base_dir, "assets", "pet", "spritesheets", anim + ".png")
    try:
        with open(path, "rb") as fh:
            got = noteimg.decode_png(fh.read())
    except Exception:
        return ""
    if not got:
        return ""
    w, h, rgba = got
    cell = h                     # 精灵表是横向排列的方格，格子边长 = 图高
    entries = []
    for px in sizes:
        if px <= 0:
            continue
        entries.append((px, _dib_entry(px, _scale_frame(w, h, rgba, cell, 0, px))))
    return _write_ico(out_path, entries)


class Pet:
    """动画播放器（纯显示，不含交互）。"""

    def __init__(self, master, base_dir: str, on_frame):
        self.master = master
        self.on_frame = on_frame
        self.dir = os.path.join(base_dir, "assets", "pet")
        self.anims = {}
        self.cache = {}
        self.anim = None
        self.idx = 0
        self.job = None
        self.loop = False
        self.next_anim = None
        self.on_done = None
        self.reverse = False
        self.docked = False
        self.px = 0
        self.cell = CELL
        self.playing = False
        self.ok = self._load()

    # ---------------------------------------------------------- 资源
    def _load(self) -> bool:
        try:
            with open(os.path.join(self.dir, "manifest.json"),
                      "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.anims = data.get("animations") or {}
            canvas = data.get("canvas") or {}
            self.cell = int(canvas.get("width") or CELL)
            return bool(self.anims)
        except Exception:
            return False

    def _sheet(self, anim: str):
        try:
            with open(os.path.join(self.dir, "spritesheets", anim + ".png"),
                      "rb") as fh:
                return noteimg.decode_png(fh.read())
        except Exception:
            return None

    def frames(self, anim: str, px: int) -> list:
        """某动画在 px 像素下的所有帧（缓存的 PhotoImage 列表）。"""
        key = (anim, px)
        if key in self.cache:
            return self.cache[key]
        meta = self.anims.get(anim) or {}
        count = max(1, int(meta.get("frameCount", 1) or 1))
        out = []
        sheet = self._sheet(anim)
        if sheet and px > 0:
            w, h, rgba = sheet
            cell = self.cell
            for i in range(count):
                buf = bytearray()
                for y in range(px):
                    sy = min(h - 1, int(y * cell / px))
                    base = sy * w * 4
                    for x in range(px):
                        sx = min(w - 1, i * cell + int(x * cell / px))
                        o = base + sx * 4
                        buf += rgba[o:o + 4]
                out.append(tk.PhotoImage(
                    data=base64.b64encode(png.encode(px, px, buf, 6))))
        self.cache[key] = out
        return out

    def image(self, px: int | None = None):
        px = px or self.px
        if not self.ok or not self.anim or px <= 0:
            return None
        imgs = self.frames(self.anim, px)
        if not imgs:
            return None
        return imgs[max(0, min(len(imgs) - 1, self.idx))]

    def count(self, anim: str) -> int:
        return max(1, int((self.anims.get(anim) or {}).get("frameCount", 1) or 1))

    def duration(self, anim: str, idx: int) -> int:
        meta = self.anims.get(anim) or {}
        durs = meta.get("durationsMs") or []
        if 0 <= idx < len(durs):
            return max(30, int(durs[idx]))
        try:
            return max(30, int(1000 / float(meta.get("fps") or 10)))
        except Exception:
            return 100

    # ---------------------------------------------------------- 播放
    def play(self, anim: str, loop=None, next_anim=-1, on_done=None,
             reverse: bool = False, force: bool = False) -> bool:
        if not self.ok or anim not in self.anims:
            return False
        if self.docked and not force:
            return False
        self._cancel()
        self.anim = anim
        self.reverse = bool(reverse)
        self.idx = (self.count(anim) - 1) if self.reverse else 0
        meta = self.anims.get(anim) or {}
        self.loop = bool(meta.get("loop")) if loop is None else bool(loop)
        if next_anim == -1:
            self.next_anim = meta.get("next")
        else:
            self.next_anim = next_anim
        self.on_done = on_done
        self.playing = True
        self._emit()
        self._schedule()
        return True

    def rest(self, anim: str = "idle") -> None:
        """停成静态：显示 idle 第一帧，不再跑定时器。"""
        self._cancel()
        self.playing = False
        if not self.ok or anim not in self.anims:
            return
        self.anim = anim
        self.idx = 0
        self.loop = False
        self.next_anim = None
        self.on_done = None
        self._emit()

    def stop(self) -> None:
        self._cancel()
        self.playing = False
        self.anim = None

    def _emit(self) -> None:
        try:
            self.on_frame()
        except Exception:
            pass

    def _schedule(self) -> None:
        if not self.anim:
            return
        self.job = self.master.after(self.duration(self.anim, self.idx),
                                     self._advance)

    def _advance(self) -> None:
        self.job = None
        if not self.anim:
            return
        n = self.count(self.anim)
        self.idx += -1 if self.reverse else 1
        ended = (self.idx < 0) if self.reverse else (self.idx >= n)
        if ended:
            if self.loop:
                self.idx = (n - 1) if self.reverse else 0
            elif self.next_anim and self.next_anim in self.anims:
                nxt = self.next_anim
                self.play(nxt)
                return
            else:
                self.idx = 0 if self.reverse else (n - 1)
                self.playing = False
                self._emit()
                done, self.on_done = self.on_done, None
                if done:
                    try:
                        done()
                    except Exception:
                        pass
                return
        self._emit()
        self._schedule()

    def _cancel(self) -> None:
        if self.job is not None:
            try:
                self.master.after_cancel(self.job)
            except Exception:
                pass
            self.job = None
