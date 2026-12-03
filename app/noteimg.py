# -*- coding: utf-8 -*-
"""便条里的图片：拖进来的文件、剪贴板里的图，统一转成 PNG 存起来。

用 Tk 能读的只有 PNG / GIF / PPM，而常见的截图是 JPG/BMP，所以这里统一走
Windows 的缩略图接口（`winapi.file_image`）把任意图片转成 PNG，
显示时再交给 Tk 的 PhotoImage。
"""
from __future__ import annotations

import ctypes
import os
import shutil
import uuid
from ctypes import wintypes as wt

from . import png, winapi
from .winapi import kernel32, user32

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff",
              ".webp", ".ico")

CF_DIB = 8


def is_image(path: str) -> bool:
    return bool(path) and str(path).lower().endswith(IMAGE_EXTS)


class _BMPHDR(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16),
                ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32),
                ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32),
                ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]


user32.OpenClipboard.argtypes = [wt.HWND]
user32.OpenClipboard.restype = wt.BOOL
user32.GetClipboardData.argtypes = [wt.UINT]
user32.GetClipboardData.restype = ctypes.c_void_p
user32.CloseClipboard.restype = wt.BOOL
user32.RegisterClipboardFormatW.argtypes = [wt.LPCWSTR]
user32.RegisterClipboardFormatW.restype = wt.UINT
user32.SetClipboardData.argtypes = [wt.UINT, ctypes.c_void_p]
user32.SetClipboardData.restype = ctypes.c_void_p
user32.EmptyClipboard.argtypes = []
user32.EmptyClipboard.restype = wt.BOOL
kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
kernel32.GlobalUnlock.restype = wt.BOOL
kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
kernel32.GlobalSize.restype = ctypes.c_size_t


def save_rgba(dst: str, w: int, h: int, rgba) -> bool:
    try:
        folder = os.path.dirname(dst)
        if folder:
            os.makedirs(folder, exist_ok=True)
        png.write(dst, int(w), int(h), bytearray(rgba))
        return True
    except Exception:
        return False


def import_image(src: str, dst_dir: str, max_side: int = 1400):
    """把 src 转成一张 PNG 放进 dst_dir，返回文件名；失败返回 None。"""
    if not src or not os.path.isfile(src):
        return None
    os.makedirs(dst_dir, exist_ok=True)
    name = uuid.uuid4().hex[:12] + ".png"
    dst = os.path.join(dst_dir, name)
    raw = winapi.file_image(src, max_side)
    if raw and save_rgba(dst, raw[0], raw[1], raw[2]):
        return name
    if src.lower().endswith(".png"):
        try:                    # 兜底：原样拷贝
            shutil.copyfile(src, dst)
            return name
        except Exception:
            return None
    return None


def _open_clipboard(tries: int = 8) -> bool:
    """别的程序经常正占着剪贴板，多试几次。"""
    import time as _time
    for _ in range(max(1, tries)):
        try:
            if user32.OpenClipboard(None):
                return True
        except Exception:
            pass
        _time.sleep(0.03)
    return False


def _clip_bytes(fmt: int):
    handle = user32.GetClipboardData(fmt)
    if not handle:
        return None
    size = int(kernel32.GlobalSize(handle))
    if size <= 0:
        return None
    ptr = kernel32.GlobalLock(handle)
    if not ptr:
        return None
    try:
        return ctypes.string_at(ptr, size)
    finally:
        kernel32.GlobalUnlock(handle)


def clipboard_png_bytes():
    """剪贴板里的 PNG 原始字节（很多程序复制图片就是放这个格式）。"""
    try:
        fmt = user32.RegisterClipboardFormatW("PNG")
    except Exception:
        return None
    if not fmt:
        return None
    if not _open_clipboard():
        return None
    try:
        data = _clip_bytes(fmt)
    except Exception:
        data = None
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass
    if data and data[:8] == b"\x89PNG\r\n\x1a\n":
        return data
    return None


def _dib_to_rgba(data: bytes):
    size = len(data)
    if size < 40:
        return None
    head = _BMPHDR.from_buffer_copy(data[:ctypes.sizeof(_BMPHDR)])
    bpp = int(head.biBitCount)
    compression = int(head.biCompression)
    if bpp not in (24, 32):
        return None
    if compression not in (0, 3):        # BI_RGB / BI_BITFIELDS
        return None
    if bpp == 24 and compression != 0:
        return None
    w, h = int(head.biWidth), int(head.biHeight)
    if w <= 0 or h == 0:
        return None
    height = abs(h)
    stride = ((w * bpp + 31) // 32) * 4
    offset = head.biSize if 40 <= head.biSize <= size else 40
    if offset + stride * height > size:
        return None
    out = bytearray(w * height * 4)
    step = bpp // 8
    for row in range(height):
        src_row = row if h < 0 else (height - 1 - row)
        base = offset + src_row * stride
        for x in range(w):
            i = base + x * step
            b, g, r = data[i], data[i + 1], data[i + 2]
            a = data[i + 3] if bpp == 32 else 255
            o = (row * w + x) * 4
            out[o] = r
            out[o + 1] = g
            out[o + 2] = b
            out[o + 3] = a or 255
    return w, height, out


def clipboard_image():
    """剪贴板里的位图 -> (w, h, rgba)；没有图片返回 None。"""
    if not _open_clipboard():
        return None
    try:
        result = None
        for fmt in (17, CF_DIB):          # CF_DIBV5 优先，然后 CF_DIB
            try:
                data = _clip_bytes(fmt)
            except Exception:
                data = None
            if not data:
                continue
            result = _dib_to_rgba(data)
            if result:
                break
        return result
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass


def save_clipboard_png(dst_dir: str, max_side: int = 1400):
    """把剪贴板图片存成 PNG，返回文件名；没有就 None。"""
    os.makedirs(dst_dir, exist_ok=True)
    # 1) 直接就是 PNG 字节，存下来最省事
    raw_png = clipboard_png_bytes()
    if raw_png:
        name = uuid.uuid4().hex[:12] + ".png"
        try:
            with open(os.path.join(dst_dir, name), "wb") as fh:
                fh.write(raw_png)
            return name
        except Exception:
            pass
    # 2) 退回到 DIB 图
    raw = clipboard_image()
    if not raw:
        return None
    w, h, rgba = raw
    # 太大就隔点取样（够看就行，别把内存吃光）
    step = max(1, int(max(w, h) / max_side + 0.999)) if max_side else 1
    if step > 1:
        nw, nh = max(1, w // step), max(1, h // step)
        small = bytearray(nw * nh * 4)
        for y in range(nh):
            for x in range(nw):
                si = ((y * step) * w + x * step) * 4
                oi = (y * nw + x) * 4
                small[oi:oi + 4] = rgba[si:si + 4]
        w, h, rgba = nw, nh, small
    name = uuid.uuid4().hex[:12] + ".png"
    if save_rgba(os.path.join(dst_dir, name), w, h, rgba):
        return name
    return None


# ---------------------------------------------------------------- 复制图片
def decode_png(data: bytes):
    """把 PNG 解成 (w, h, RGBA)；只支持 8 位、非隔行。"""
    import zlib
    if not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    width = height = depth = ctype = interlace = 0
    idat = bytearray()
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width = int.from_bytes(chunk[0:4], "big")
            height = int.from_bytes(chunk[4:8], "big")
            depth = chunk[8]
            ctype = chunk[9]
            interlace = chunk[12]
        elif tag == b"IDAT":
            idat += chunk
        elif tag == b"IEND":
            break
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if not width or not height or depth != 8 or not channels or interlace:
        return None
    try:
        raw = zlib.decompress(bytes(idat))
    except Exception:
        return None
    stride = width * channels
    out = bytearray(width * height * 4)
    prev = bytearray(stride)
    src = 0
    for y in range(height):
        if src >= len(raw):
            break
        ftype = raw[src]
        src += 1
        line = bytearray(raw[src:src + stride])
        src += stride
        if len(line) < stride:
            break
        if ftype == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        base = y * width * 4
        for x in range(width):
            o = base + x * 4
            si = x * channels
            if channels == 4:
                out[o] = line[si]
                out[o + 1] = line[si + 1]
                out[o + 2] = line[si + 2]
                out[o + 3] = line[si + 3]
            elif channels == 3:
                out[o] = line[si]
                out[o + 1] = line[si + 1]
                out[o + 2] = line[si + 2]
                out[o + 3] = 255
            elif channels == 1:
                g = line[si]
                out[o] = out[o + 1] = out[o + 2] = g
                out[o + 3] = 255
            else:                      # 灰度 + alpha
                g = line[si]
                out[o] = out[o + 1] = out[o + 2] = g
                out[o + 3] = line[si + 1]
        prev = line
    return width, height, out


def _dib_24(width: int, height: int, rgba) -> bytes:
    """24 位 DIB（透明度先用白色垫底，粘贴到别的程序里不会有黑边）。"""
    stride = ((width * 24 + 31) // 32) * 4
    header = bytearray(40)
    header[0:4] = (40).to_bytes(4, "little")
    header[4:8] = int(width).to_bytes(4, "little", signed=True)
    header[8:12] = int(height).to_bytes(4, "little", signed=True)
    header[12:14] = (1).to_bytes(2, "little")          # planes
    header[14:16] = (24).to_bytes(2, "little")         # bpp
    header[16:20] = (0).to_bytes(4, "little")          # BI_RGB
    header[20:24] = (stride * height).to_bytes(4, "little")
    body = bytearray(stride * height)
    for y in range(height):
        src_row = height - 1 - y                        # DIB 是自下而上
        dst = y * stride
        base = src_row * width * 4
        for x in range(width):
            i = base + x * 4
            r, g, b, a = rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]
            if a != 255:                                # 与白底混合
                r = (r * a + 255 * (255 - a)) // 255
                g = (g * a + 255 * (255 - a)) // 255
                b = (b * a + 255 * (255 - a)) // 255
            o = dst + x * 3
            body[o] = b
            body[o + 1] = g
            body[o + 2] = r
    return bytes(header) + bytes(body)


kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = ctypes.c_void_p
kernel32.GlobalFree.argtypes = [ctypes.c_void_p]


def copy_png_to_clipboard(path: str) -> bool:
    """把一张 PNG 放进剪贴板：同时给 PNG 和 24 位 DIB，各种程序都认。"""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except Exception:
        return False
    blob_png = data
    blob_dib = None
    try:
        decoded = decode_png(data)
        if decoded:
            w, h, rgba = decoded
            if w > 0 and h > 0:
                blob_dib = _dib_24(w, h, rgba)
    except Exception:
        blob_dib = None
    if not blob_dib and not blob_png:
        return False
    if not _open_clipboard():
        return False
    try:
        user32.EmptyClipboard()
        png_fmt = user32.RegisterClipboardFormatW("PNG")
        items = []
        if png_fmt:
            items.append((png_fmt, blob_png))
        if blob_dib:
            items.append((CF_DIB, blob_dib))
        for fmt, blob in items:
            handle = kernel32.GlobalAlloc(0x0042, len(blob))   # MOVEABLE|ZEROINIT
            if not handle:
                continue
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                kernel32.GlobalFree(handle)
                continue
            ctypes.memmove(ptr, blob, len(blob))
            kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(fmt, handle):
                kernel32.GlobalFree(handle)
        return True
    except Exception:
        return False
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass
