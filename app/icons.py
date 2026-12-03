# -*- coding: utf-8 -*-
"""图标缓存：从 exe / 快捷方式里抽图标，转成固定尺寸 PNG 缓存下来。

抽不到就生成一个"字母色块"兜底（字母由界面用 Tk 文字画上去，这里只画块）。
"""
from __future__ import annotations

import hashlib
import os

from . import png, raster, winapi


CACHE_VERSION = "v2"      # 改提取逻辑时 +1，让旧缓存自动失效


def _hash(path: str, size: int) -> str:
    raw = "{0}|{1}|{2}".format(path.lower(), size, CACHE_VERSION)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def cache_path(cache_dir: str, path: str, size: int) -> str:
    return os.path.join(cache_dir, _hash(path, size) + ".png")


def _fallback(size: int, text: str):
    """兜底色块：从文字哈希取一个稳定的颜色，画圆角方块 + 上浅下深。"""
    h = int(hashlib.md5((text or "?").encode("utf-8")).hexdigest()[:6], 16)
    c1 = (120 + h % 90, 110 + (h >> 8) % 90, 200 + (h >> 16) % 55)
    c2 = (int(c1[0] * 0.72), int(c1[1] * 0.72), int(c1[2] * 0.78))
    buf = raster.new_buf(size, size)
    pad = max(1, size // 16)
    raster.round_rect(buf, size, size, (pad, pad, size - pad, size - pad),
                      max(4, size // 4), c1, c2)
    return buf


def ensure_icon(path: str, size: int, cache_dir: str, label: str = "") -> str:
    """返回 PNG 路径；不存在则现抽一次并缓存。"""
    if not path:
        return ""
    out = cache_path(cache_dir, path, size)
    if os.path.exists(out):
        return out
    os.makedirs(cache_dir, exist_ok=True)
    mark = out + ".fb"
    rgba = None
    if os.path.exists(path):
        try:
            rgba = winapi.extract_icon(path, size)
        except Exception:
            rgba = None
    fallback = rgba is None
    if fallback:
        rgba = _fallback(size, label or os.path.basename(path))
    try:
        png.write(out, size, size, rgba)
    except Exception:
        return ""
    try:
        if fallback:
            with open(mark, "w", encoding="utf-8") as fh:
                fh.write("1")
        elif os.path.exists(mark):
            os.remove(mark)
    except Exception:
        pass
    return out


def is_fallback(path: str, cache_dir: str, size: int) -> bool:
    """是不是"字母色块"兜底图（界面上要再画一个字母）。"""
    return os.path.exists(cache_path(cache_dir, path, size) + ".fb")
