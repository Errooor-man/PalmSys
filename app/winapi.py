"""Windows 平台相关：DPI、屏幕取色、图标提取、启动程序。

全部走 ctypes，不依赖 pywin32 / Pillow，拷到任何装了 Python 3.10+ 的 Windows
机器上都能直接跑。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
shell32 = ctypes.windll.shell32
ole32 = ctypes.windll.ole32
kernel32 = ctypes.windll.kernel32

SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000
DIB_RGB_COLORS = 0

# ---------------------------------------------------------------- 杂项


def set_dpi_aware() -> None:
    """必须在创建任何窗口之前调用，否则高分屏上界面会发虚。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # SYSTEM_DPI_AWARE
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def scale_factor() -> float:
    """当前显示器缩放比例，100% -> 1.0，150% -> 1.5。"""
    try:
        return ctypes.windll.shcore.GetScaleFactorForDevice(0) / 100.0
    except Exception:
        hdc = user32.GetDC(0)
        dpi = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        user32.ReleaseDC(0, hdc)
        return (dpi or 96) / 96.0


def screen_size() -> tuple[int, int]:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def work_area() -> tuple[int, int, int, int]:
    """去掉任务栏后的可用桌面区域 (left, top, right, bottom)。"""
    rect = wt.RECT()
    if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
        return rect.left, rect.top, rect.right, rect.bottom
    w, h = screen_size()
    return 0, 0, w, h


def cursor_pos() -> tuple[int, int]:
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def left_button_down() -> bool:
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)


def topmost_fix(hwnd: int) -> None:
    """偶尔会被全屏程序顶下去，定时重新置顶。"""
    HWND_TOPMOST = -1
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                        SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


# ---------------------------------------------------------------- 屏幕截取

class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def capture(x: int, y: int, w: int, h: int) -> bytes:
    """截取屏幕物理像素区域，返回 BGRA 字节串（自顶向下）。"""
    hdc_screen = user32.GetDC(0)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    bi = _BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h  # 负数 = 自顶向下
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0  # BI_RGB
    bits = ctypes.c_void_p()
    hbmp = gdi32.CreateDIBSection(hdc_screen, ctypes.byref(bi), DIB_RGB_COLORS,
                                  ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, x, y, SRCCOPY | CAPTUREBLT)
    data = ctypes.string_at(bits, w * h * 4)
    gdi32.SelectObject(hdc_mem, old)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(0, hdc_screen)
    return data


# ---------------------------------------------------------------- 启动程序

def launch(path: str, args: str = "") -> bool:
    """打开一个程序 / 快捷方式 / 文件。"""
    if not path:
        return False
    path = os.path.expandvars(path)
    if args.strip():
        try:
            subprocess.Popen(f'"{path}" {args}', close_fds=True)
            return True
        except Exception:
            pass
    try:
        os.startfile(path)
        return True
    except Exception:
        try:
            subprocess.Popen(f'"{path}"', close_fds=True)
            return True
        except Exception:
            return False


def reveal(path: str) -> None:
    """在资源管理器中定位文件。"""
    if not path:
        return
    if os.path.isdir(path):
        os.startfile(path)
        return
    try:
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    except Exception:
        pass


def run_as_admin(path: str) -> bool:
    try:
        rc = shell32.ShellExecuteW(None, "runas", path, None, None, 1)
        return rc > 32
    except Exception:
        return False


# ---------------------------------------------------------------- 图标提取

class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    import uuid
    u = uuid.UUID(text)
    g = _GUID()
    g.Data1 = u.time_low
    g.Data2 = u.time_mid
    g.Data3 = u.time_hi_version
    for i, b in enumerate(u.bytes[8:]):
        g.Data4[i] = b
    return g


_IID_SHELL_ITEM_IMAGE_FACTORY = _guid("bcc18b79-ba16-442f-80c4-8a59c30c463b")
_SIGDN = 0


# ---------------------------------------------------------------- 快捷方式
# 直接用 COM 写 .lnk（IShellLinkW + IPersistFile），不经过 PowerShell，
# 免去脚本编码、CLIXML 报错那一堆麻烦。

_CLSID_SHELL_LINK = _guid("00021401-0000-0000-c000-000000000046")
_IID_ISHELL_LINK_W = _guid("000214f9-0000-0000-c000-000000000046")
_IID_IPERSIST_FILE = _guid("0000010b-0000-0000-c000-000000000046")


def _vtbl(obj):
    return ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]


def _method(vtbl, index, restype, *argtypes):
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtbl[index])


def create_shortcut(lnk_path: str, target: str, args: str = "",
                    workdir: str = "", desc: str = "",
                    icon: str = "") -> bool:
    """在 lnk_path 处创建指向 target 的快捷方式，成功返回 True。"""
    try:
        ole32.CoInitializeEx(None, 0x2)
    except Exception:
        pass
    link = ctypes.c_void_p()
    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(_CLSID_SHELL_LINK), None, 1,
            ctypes.byref(_IID_ISHELL_LINK_W), ctypes.byref(link))
    except Exception:
        return False
    if hr < 0 or not link:
        return False
    try:
        vt = _vtbl(link)
        set_path = _method(vt, 20, ctypes.c_long, wt.LPCWSTR)
        set_args = _method(vt, 11, ctypes.c_long, wt.LPCWSTR)
        set_wd = _method(vt, 9, ctypes.c_long, wt.LPCWSTR)
        set_desc = _method(vt, 7, ctypes.c_long, wt.LPCWSTR)
        set_icon = _method(vt, 17, ctypes.c_long, wt.LPCWSTR, ctypes.c_int)
        release = _method(vt, 2, ctypes.c_ulong)

        if set_path(link, target) < 0:
            return False
        if args:
            set_args(link, args)
        if workdir:
            set_wd(link, workdir)
        if desc:
            set_desc(link, desc)
        if icon:
            set_icon(link, icon, 0)

        persist = ctypes.c_void_p()
        query = _method(vt, 0, ctypes.c_long, ctypes.POINTER(_GUID),
                        ctypes.POINTER(ctypes.c_void_p))
        hr = query(link, ctypes.byref(_IID_IPERSIST_FILE), ctypes.byref(persist))
        if hr < 0 or not persist:
            return False
        try:
            pvt = _vtbl(persist)
            save = _method(pvt, 6, ctypes.c_long, wt.LPCWSTR, ctypes.c_int)
            prelease = _method(pvt, 2, ctypes.c_ulong)
            hr = save(persist, os.path.abspath(lnk_path), 1)
            prelease(persist)
            return hr >= 0
        finally:
            pass
    except Exception:
        return False
    finally:
        try:
            _method(_vtbl(link), 2, ctypes.c_ulong)(link)
        except Exception:
            pass


def desktop_dir() -> str:
    """桌面目录（优先用户桌面，退而求其次公共桌面）。"""
    buf = ctypes.create_unicode_buffer(260)
    # CSIDL_DESKTOPDIRECTORY = 0x0010
    try:
        if shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and buf.value:
            return buf.value
    except Exception:
        pass
    prof = os.environ.get("USERPROFILE") or ""
    return os.path.join(prof, "Desktop") if prof else os.getcwd()


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BITMAP(ctypes.Structure):
    _fields_ = [
        ("bmType", wt.LONG), ("bmWidth", wt.LONG), ("bmHeight", wt.LONG),
        ("bmWidthBytes", wt.LONG), ("bmPlanes", wt.WORD),
        ("bmBitsPixel", wt.WORD), ("bmBits", ctypes.c_void_p),
    ]


_HRESULT = ctypes.c_long


def _extract_raw(path: str, size: int = 256, flags: int = 0x1 | 0x4):
    """用 IShellItemImageFactory 拿到最好质量的图标位图。

    返回 (w, h, bgra_bytes)：预乘 alpha 的 BGRA。
    """
    ole32.CoInitializeEx(None, 0x2)  # STA，可以重复调用
    factory = ctypes.c_void_p()
    SHCreateItemFromParsingName = shell32.SHCreateItemFromParsingName
    SHCreateItemFromParsingName.argtypes = [wt.LPCWSTR, ctypes.c_void_p,
                                            ctypes.POINTER(_GUID),
                                            ctypes.POINTER(ctypes.c_void_p)]
    SHCreateItemFromParsingName.restype = _HRESULT
    hr = SHCreateItemFromParsingName(path, None,
                                     ctypes.byref(_IID_SHELL_ITEM_IMAGE_FACTORY),
                                     ctypes.byref(factory))
    if hr < 0 or not factory:
        return None
    try:
        vtbl = ctypes.cast(factory, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        GetImage = ctypes.WINFUNCTYPE(_HRESULT, ctypes.c_void_p, _SIZE, ctypes.c_int,
                                      ctypes.POINTER(ctypes.c_void_p))(vtbl[3])
        hbmp = ctypes.c_void_p()
        # 默认 SIIGBF_ICONONLY | SIIGBF_BIGGERSIZEOK；缩略图走别的 flags
        hr = GetImage(factory, _SIZE(size, size), flags, ctypes.byref(hbmp))
        if hr < 0 or not hbmp:
            return None
        try:
            bm = _BITMAP()
            gdi32.GetObjectW(hbmp, ctypes.sizeof(bm), ctypes.byref(bm))
            w, h = bm.bmWidth, bm.bmHeight
            if w <= 0 or h <= 0:
                return None
            hdc = gdi32.CreateCompatibleDC(None)
            old = gdi32.SelectObject(hdc, hbmp)
            bi = _BITMAPINFO()
            bi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            bi.bmiHeader.biWidth = w
            bi.bmiHeader.biHeight = -h
            bi.bmiHeader.biPlanes = 1
            bi.bmiHeader.biBitCount = 32
            bi.bmiHeader.biCompression = 0
            buf = ctypes.create_string_buffer(w * h * 4)
            got = gdi32.GetDIBits(hdc, hbmp, 0, h, buf, ctypes.byref(bi), DIB_RGB_COLORS)
            gdi32.SelectObject(hdc, old)
            gdi32.DeleteDC(hdc)
            if not got:
                return None
            return w, h, buf.raw
        finally:
            gdi32.DeleteObject(hbmp)
    finally:
        vtbl_release = ctypes.cast(factory, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl_release[2])
        Release(factory)


class _ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wt.BOOL), ("xHotspot", wt.DWORD), ("yHotspot", wt.DWORD),
                ("hbmMask", wt.HBITMAP), ("hbmColor", wt.HBITMAP)]


def _dib_bits(hbmp, w: int, h: int):
    """把位图读成自顶向下的 32 位 BGRA。"""
    hdc = gdi32.CreateCompatibleDC(None)
    old = gdi32.SelectObject(hdc, hbmp)
    try:
        bi = _BITMAPINFO()
        bi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bi.bmiHeader.biWidth = w
        bi.bmiHeader.biHeight = -h
        bi.bmiHeader.biPlanes = 1
        bi.bmiHeader.biBitCount = 32
        bi.bmiHeader.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        got = gdi32.GetDIBits(hdc, hbmp, 0, h, buf, ctypes.byref(bi),
                              DIB_RGB_COLORS)
        return buf.raw if got else None
    finally:
        gdi32.SelectObject(hdc, old)
        gdi32.DeleteDC(hdc)


def _extract_raw_hicon(path: str, size: int):
    """兜底取图标：老式 ExtractIconExW + GetIconInfo。

    IShellItemImageFactory 对一部分程序（比如 mspaint、Store 应用）拿不到图，
    这条路能救回来一大半。
    """
    for index in (0, -1):
        large = ctypes.c_void_p()
        small = ctypes.c_void_p()
        try:
            n = shell32.ExtractIconExW(path, index, ctypes.byref(large),
                                       ctypes.byref(small), 1)
        except Exception:
            return None
        hicon = large if large else small
        if not n or not hicon:
            continue
        try:
            info = _ICONINFO()
            if not user32.GetIconInfo(hicon, ctypes.byref(info)):
                continue
            try:
                hbmp = info.hbmColor
                if not hbmp:
                    continue
                bm = _BITMAP()
                gdi32.GetObjectW(hbmp, ctypes.sizeof(bm), ctypes.byref(bm))
                w, h = bm.bmWidth, bm.bmHeight
                if w <= 0 or h <= 0:
                    continue
                data = _dib_bits(hbmp, w, h)
                if not data:
                    continue
                # 有些图标 alpha 全是 0，就把"非纯黑"当成不透明
                if not any(data[i] for i in range(3, len(data), 4)):
                    buf = bytearray(data)
                    for i in range(0, len(buf), 4):
                        buf[i + 3] = 0 if (buf[i] | buf[i + 1] | buf[i + 2]) == 0 else 255
                    data = bytes(buf)
                return w, h, data
            finally:
                if info.hbmColor:
                    gdi32.DeleteObject(info.hbmColor)
                if info.hbmMask:
                    gdi32.DeleteObject(info.hbmMask)
        finally:
            try:
                user32.DestroyIcon(hicon)
            except Exception:
                pass
    return None


def file_image(path: str, size: int = 1400):
    """取任意文件的预览图（图片、PDF、视频都行），返回 (w, h, rgba 直通 alpha)。

    走 IShellItemImageFactory 的缩略图模式，所以 JPG/BMP 之类 Tk 读不了的格式
    也能拿到像素。
    """
    raw = _extract_raw(path, size, flags=0x1 | 0x8 | 0x100)
    if not raw:
        return None
    w, h, data = raw
    out = bytearray(w * h * 4)
    for i in range(0, len(out), 4):
        b, g, r, a = data[i], data[i + 1], data[i + 2], data[i + 3]
        if a == 0:
            a = 255
        elif a != 255:            # 预乘 -> 直通
            r = min(255, r * 255 // a)
            g = min(255, g * 255 // a)
            b = min(255, b * 255 // a)
        out[i] = r
        out[i + 1] = g
        out[i + 2] = b
        out[i + 3] = a
    return w, h, out


def extract_icon(path: str, target: int = 96) -> bytearray | None:
    raw = _extract_raw(path, 256)
    if not raw:
        raw = _extract_raw_hicon(path, target)
    if not raw:
        return None
    w, h, data = raw
    out = bytearray(target * target * 4)
    x_step = w / target
    y_step = h / target
    for ty in range(target):
        y0 = int(ty * y_step)
        y1 = max(y0 + 1, int((ty + 1) * y_step))
        for tx in range(target):
            x0 = int(tx * x_step)
            x1 = max(x0 + 1, int((tx + 1) * x_step))
            r = g = b = a = 0
            n = 0
            for sy in range(y0, min(y1, h)):
                base = (sy * w + x0) * 4
                for sx in range(x0, min(x1, w)):
                    i = base + (sx - x0) * 4
                    b += data[i]
                    g += data[i + 1]
                    r += data[i + 2]
                    a += data[i + 3]
                    n += 1
            if not n:
                continue
            r //= n
            g //= n
            b //= n
            a //= n
            if a:  # 预乘 alpha -> 直通 alpha
                r = min(255, r * 255 // a)
                g = min(255, g * 255 // a)
                b = min(255, b * 255 // a)
            o = (ty * target + tx) * 4
            out[o] = r
            out[o + 1] = g
            out[o + 2] = b
            out[o + 3] = a
    return out


# ---------------------------------------------------------------- 桌面图标

WM_COMMAND = 0x0111
HWND_BROADCAST = 0xFFFF
WM_DROPFILES = 0x0233
SW_HIDE = 0
SW_SHOW = 5

user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowExW.restype = wt.HWND
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.GetParent.argtypes = [wt.HWND]
user32.GetParent.restype = wt.HWND
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.ShowWindow.restype = wt.BOOL


def _defview() -> int | None:
    """找到桌面图标容器 SHELLDLL_DefView（Wallpaper Engine 之类会把它挪到 WorkerW 下）。"""
    progman = user32.FindWindowW("Progman", None)
    if progman:
        dv = user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
        if dv:
            return dv
    hwnd = None
    while True:
        hwnd = user32.FindWindowExW(None, hwnd, "WorkerW", None)
        if not hwnd:
            return None
        dv = user32.FindWindowExW(hwnd, None, "SHELLDLL_DefView", None)
        if dv:
            return dv


def desktop_listview() -> int | None:
    dv = _defview()
    if not dv:
        return None
    return user32.FindWindowExW(dv, None, "SysListView32", None) or None


SSF_HIDEICONS = 0x00004000
_SHELLSTATE_HIDE = 0x00001000      # SHELLSTATE 里 fHideIcons 是第 12 位
_ADVANCED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"


def _shell_state_flags():
    """读 SHELLSTATE 的前 32 位（fHideIcons 在里面）。读不到返回 None。"""
    try:
        buf = ctypes.create_string_buffer(160)
        shell32.SHGetSetSettings(ctypes.byref(buf), SSF_HIDEICONS, False)
        return ctypes.c_uint.from_buffer(buf).value
    except Exception:
        return None


def _set_shell_hide_icons(hide: bool) -> bool:
    """用系统自己的接口改「显示桌面图标」（会一并写 HKCU 并通知资源管理器）。"""
    try:
        buf = ctypes.create_string_buffer(160)
        shell32.SHGetSetSettings(ctypes.byref(buf), SSF_HIDEICONS, False)
        cell = ctypes.c_uint.from_buffer(buf)
        if hide:
            cell.value |= _SHELLSTATE_HIDE
        else:
            cell.value &= ~_SHELLSTATE_HIDE
        shell32.SHGetSetSettings(ctypes.byref(buf), SSF_HIDEICONS, True)
        flags = _shell_state_flags()
        if flags is not None and bool(flags & _SHELLSTATE_HIDE) == hide:
            return True
    except Exception:
        pass
    # 接口不生效时，直接写注册表（"查看 → 显示桌面图标"存的就是这个值）
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ADVANCED_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "HideIcons", 0, winreg.REG_DWORD,
                              1 if hide else 0)
        _refresh_desktop()
        flags = _shell_state_flags()
        return flags is not None and bool(flags & _SHELLSTATE_HIDE) == hide
    except Exception:
        return False


def _desktop_dirs() -> list:
    """桌面文件夹（当前用户 + 公共）。"""
    out = []
    profile = os.environ.get("USERPROFILE") or ""
    public = os.environ.get("PUBLIC") or r"C:\Users\Public"
    for cand in (os.path.join(profile, "Desktop") if profile else "",
                 os.path.join(public, "Desktop")):
        if cand and os.path.isdir(cand):
            out.append(cand)
    return out


def _refresh_desktop() -> None:
    """让资源管理器重绘桌面。

    只对桌面文件夹发一次 `SHCNE_UPDATEDIR`（不到 1ms），**不要**用
    `SHCNE_ASSOCCHANGED`（资源管理器会重新读一遍文件关联，动辄几秒、期间整机转圈），
    更不能广播 `WM_SETTINGCHANGE`（实测一次 3.8 秒）。
    """
    try:
        for folder in _desktop_dirs():
            shell32.SHChangeNotify(0x00001000, 0x0005,      # SHCNE_UPDATEDIR|SHCNF_PATHW
                                   ctypes.c_wchar_p(folder), None)
    except Exception:
        pass


def _force_listview(visible: bool) -> None:
    """把图标窗口的可见性和系统设置对齐。

    有些 Windows 版本改完「显示桌面图标」的设置后，资源管理器并不会马上重绘，
    桌面看上去没变化（整理模式点了没反应）。这里补一刀 ShowWindow，
    只为让画面和设置一致；设置本身是持久的，所以还原也一定还原得回来。
    """
    lv = desktop_listview()
    if not lv:
        return
    try:
        if bool(user32.IsWindowVisible(lv)) != visible:
            user32.ShowWindow(lv, SW_SHOW if visible else SW_HIDE)
    except Exception:
        pass


def desktop_icons_visible() -> bool:
    """桌面图标现在是不是显示着（优先看系统的 SHELLSTATE）。"""
    flags = _shell_state_flags()
    if flags is not None:
        return not bool(flags & _SHELLSTATE_HIDE)
    lv = desktop_listview()
    return bool(lv and user32.IsWindowVisible(lv))


def set_desktop_icons(visible: bool) -> bool:
    """显示/隐藏桌面图标。

    两步走：
    1. 改系统设置（SHGetSetSettings，等价于右键「查看 → 显示桌面图标」；
       不行就写注册表 HideIcons），这样状态持久、也一定还原得回来；
    2. 再核对一下图标窗口的可见性，不一致就 ShowWindow 补一刀 ——
       有些系统改完设置不立刻重绘，桌面看着没反应（"整理时桌面没清空"）。
    """
    hide = not visible
    flags = _shell_state_flags()
    if flags is None or bool(flags & _SHELLSTATE_HIDE) != hide:
        _set_shell_hide_icons(hide)
    _force_listview(visible)
    return desktop_icons_visible() == visible or _listview_shows(visible)


def _listview_shows(visible: bool) -> bool:
    lv = desktop_listview()
    return bool(lv and bool(user32.IsWindowVisible(lv)) == visible)


def reset_cursor() -> None:
    """把本进程的光标恢复成普通箭头（防止某个窗口留下 busy 光标）。"""
    try:
        user32.SetCursor(user32.LoadCursorW(None, ctypes.c_void_p(32512)))
    except Exception:
        pass


# ---------------------------------------------------------------- 任务栏

ABM_GETSTATE = 0x00000004
ABM_SETSTATE = 0x0000000A
ABS_AUTOHIDE = 0x00000001
ABS_ALWAYSONTOP = 0x00000002


class _APPBARDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("hWnd", wt.HWND),
        ("uCallbackMessage", wt.UINT),
        ("uEdge", wt.UINT),
        ("rc", wt.RECT),
        ("lParam", wt.LPARAM),
    ]


shell32.SHAppBarMessage.argtypes = [wt.DWORD, ctypes.POINTER(_APPBARDATA)]
shell32.SHAppBarMessage.restype = ctypes.c_size_t


def _taskbar_windows() -> list:
    """主任务栏 + 副屏任务栏。"""
    out = []
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    if hwnd:
        out.append(hwnd)
    hwnd = None
    while True:
        hwnd = user32.FindWindowExW(None, hwnd, "Shell_SecondaryTrayWnd", None)
        if not hwnd:
            break
        out.append(hwnd)
    return out


def taskbar_autohide() -> bool:
    """任务栏当前是否自动隐藏（ABM_GETSTATE 直接问 shell）。"""
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    if not hwnd:
        return False
    abd = _APPBARDATA()
    abd.cbSize = ctypes.sizeof(_APPBARDATA)
    abd.hWnd = hwnd
    try:
        state = shell32.SHAppBarMessage(ABM_GETSTATE, ctypes.byref(abd))
    except Exception:
        return False
    return bool(state & ABS_AUTOHIDE)


def set_taskbar_autohide(enabled: bool) -> bool:
    """开/关任务栏自动隐藏，等价于 设置 → 个性化 → 任务栏 → 自动隐藏任务栏。"""
    state = ABS_AUTOHIDE if enabled else ABS_ALWAYSONTOP
    for hwnd in _taskbar_windows():
        abd = _APPBARDATA()
        abd.cbSize = ctypes.sizeof(_APPBARDATA)
        abd.hWnd = hwnd
        abd.lParam = state
        try:
            shell32.SHAppBarMessage(ABM_SETSTATE, ctypes.byref(abd))
        except Exception:
            pass
    return taskbar_autohide() == enabled


# ---------------------------------------------------------------- 拖放

_LRESULT = ctypes.c_ssize_t
_WNDPROC = ctypes.WINFUNCTYPE(_LRESULT, wt.HWND, ctypes.c_uint,
                              ctypes.c_size_t, ctypes.c_ssize_t)

if ctypes.sizeof(ctypes.c_void_p) == 8:
    _set_wndproc = user32.SetWindowLongPtrW
    _get_wndproc = user32.GetWindowLongPtrW
else:  # pragma: no cover - 32 位 Python
    _set_wndproc = user32.SetWindowLongW
    _get_wndproc = user32.GetWindowLongW

_set_wndproc.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_void_p]
_set_wndproc.restype = ctypes.c_void_p
_get_wndproc.argtypes = [wt.HWND, ctypes.c_int]
_get_wndproc.restype = ctypes.c_void_p
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wt.HWND, ctypes.c_uint,
                                   ctypes.c_size_t, ctypes.c_ssize_t]
user32.CallWindowProcW.restype = _LRESULT
shell32.DragAcceptFiles.argtypes = [wt.HWND, wt.BOOL]
shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wt.UINT, wt.LPWSTR, wt.UINT]
shell32.DragQueryFileW.restype = wt.UINT
shell32.DragQueryPoint.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.POINT)]
shell32.DragQueryPoint.restype = wt.BOOL
shell32.DragFinish.argtypes = [ctypes.c_void_p]

# 自己写窗口过程时会用到：不声明签名的话，lparam 这种指针大小的整数会溢出
user32.DefWindowProcW.argtypes = [wt.HWND, ctypes.c_uint, ctypes.c_size_t,
                                  ctypes.c_ssize_t]
user32.DefWindowProcW.restype = _LRESULT
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.restype = wt.BOOL
user32.SetFocus.argtypes = [wt.HWND]
user32.SetFocus.restype = wt.HWND
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.BringWindowToTop.restype = wt.BOOL
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD

GWLP_WNDPROC = -4


class DropCatcher:
    """给任意 Tk 顶层窗口接上「从资源管理器拖文件进来」。

    Tk 本身不处理 WM_DROPFILES，这里替换窗口过程：收到消息就取出文件列表，
    其余消息原样转给原来的处理函数。
    """

    def __init__(self, tk_window=None, callback=None, hwnd: int = 0):
        self.callback = callback
        self.hwnd = int(hwnd or 0)
        if not self.hwnd:
            try:
                self.hwnd = int(tk_window.wm_frame(), 16)
            except Exception:
                try:
                    self.hwnd = tk_window.winfo_id()
                except Exception:
                    self.hwnd = 0
        self._proc = _WNDPROC(self._dispatch)
        self._old = None
        if self.hwnd:
            self._old = _set_wndproc(self.hwnd, GWLP_WNDPROC,
                                     ctypes.cast(self._proc, ctypes.c_void_p))
            shell32.DragAcceptFiles(self.hwnd, True)

    def _dispatch(self, hwnd, msg, wparam, lparam):
        if msg == WM_DROPFILES and self.callback:
            try:
                count = shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                paths = []
                for i in range(count):
                    n = shell32.DragQueryFileW(wparam, i, None, 0)
                    buf = ctypes.create_unicode_buffer(n + 1)
                    shell32.DragQueryFileW(wparam, i, buf, n + 1)
                    if buf.value:
                        paths.append(buf.value)
                pt = wt.POINT()
                shell32.DragQueryPoint(wparam, ctypes.byref(pt))
                shell32.DragFinish(wparam)
                self.callback(paths, (pt.x, pt.y))
                return 0
            except Exception:
                pass
        if self._old:
            return user32.CallWindowProcW(self._old, hwnd, msg, wparam, lparam)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def detach(self):
        if self.hwnd and self._old:
            _set_wndproc(self.hwnd, GWLP_WNDPROC, self._old)
            self._old = None


# ---------------------------------------------------------------- 说明
# 之前为了「触摸板双指滑动」加过一堆东西（WM_MOUSEWHEEL 拦截、WM_GESTURE 手势、
# ClickActivator 激活窗口、WheelHook.exe 全局钩子、诊断日志）——实测这台机器上
# 触摸板压根不往应用窗口发任何滚动消息，全部放弃、已删除。
# 现在滚动只靠：右侧拖动条 + 鼠标滚轮（Tk 的 <MouseWheel>）+ 键盘方向键。
