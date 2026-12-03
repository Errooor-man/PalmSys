"""纯标准库 PNG 编码器。

Tk 只能读取图片，不能生成；所有带抗锯齿的圆角、渐变都要我们自己算好后
写成 PNG，再交给 Tk 显示。这里只做最小编码：32 位 RGBA、无滤波。
"""
import struct
import zlib


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def encode(width: int, height: int, rgba: bytearray, level: int = 6) -> bytes:
    """把 RGBA 字节序列编码成 PNG。"""
    if len(rgba) != width * height * 4:
        raise ValueError("RGBA 长度与尺寸不符")
    stride = width * 4
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        raw[y * (stride + 1)] = 0  # filter: none
        raw[y * (stride + 1) + 1: (y + 1) * (stride + 1)] = rgba[y * stride:(y + 1) * stride]
    body = zlib.compress(bytes(raw), level)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", body)
        + _chunk(b"IEND", b"")
    )


def write(path: str, width: int, height: int, rgba: bytearray, level: int = 6) -> str:
    with open(path, "wb") as fh:
        fh.write(encode(width, height, rgba, level))
    return path
