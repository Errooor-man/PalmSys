# -*- coding: utf-8 -*-
"""启动入口：pythonw run.pyw 即可，无控制台窗口。

附带两个小功能：
    python run.pyw --shortcut   在桌面生成一个快捷方式
"""
import base64
import ctypes
import os
import subprocess
import sys
import traceback

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

MUTEX_NAME = "DesktopPartitionManager_SingleInstance_v1"
SHORTCUT_NAME = "掌上系统.lnk"


def _acquire_single_instance() -> bool:
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def _report(message: str) -> None:
    try:
        log = os.path.join(BASE, "data", "error.log")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(message + "\n")
    except Exception:
        pass
    ctypes.windll.user32.MessageBoxW(0, message[:1500], "掌上系统", 0x10)


def _say(message: str, quiet_dir=None, error: bool = False) -> None:
    """测试模式（指定了输出目录）时只打印，不弹窗。"""
    if quiet_dir:
        print(("[ERROR] " if error else "") + message)
        return
    ctypes.windll.user32.MessageBoxW(0, message[:1500], "掌上系统",
                                     0x10 if error else 0x40)


def _ps_quote(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def _clean_ps_error(text: str) -> str:
    """PowerShell 失败时吐的是 CLIXML，把里面的 Error 文本抽出来。"""
    if not text:
        return "未知错误"
    if "<# CLIXML" not in text:
        return text[:600]
    import re
    parts = re.findall(r'<S S="Error">(.*?)</S>', text, re.S)
    clean = "".join(parts).replace("_x000D__x000A_", "\n").replace("_x000D_", "")
    return (clean or text)[:600]


def _ensure_icon() -> str:
    """快捷方式图标：优先用 assets/icon.png（用户给的图），没有才拿桌宠待机帧生成。"""
    ico = os.path.join(BASE, "assets", "icon.ico")
    src = os.path.join(BASE, "assets", "icon.png")
    try:
        with open(ico, "rb") as fh:
            head = fh.read(6)
        ok = (len(head) == 6 and head[0:4] == b"\x00\x00\x01\x00"
              and int.from_bytes(head[4:6], "little") > 0
              and os.path.getsize(ico) > 4096
              and (not os.path.exists(src)
                   or os.path.getmtime(ico) >= os.path.getmtime(src)))
        if ok:
            return ico
    except Exception:
        pass
    try:
        from app.pet import build_icon, build_icon_from_image
        if os.path.exists(src):
            made = build_icon_from_image(src, ico)
            if made:
                return made
        return build_icon(BASE, ico) or ""
    except Exception:
        return ""


def _refresh_icon_cache() -> None:
    """让资源管理器立刻重新读图标缓存，不然新快捷方式可能还显示空白。"""
    try:
        SHCNE_ASSOCCHANGED = 0x08000000
        SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST,
                                             None, None)
    except Exception:
        pass


def create_shortcut() -> int:
    """在桌面建一个 .lnk，指向 pythonw + run.pyw。

    优先用 COM 直接写 .lnk（不走 PowerShell，也就没有脚本编码/CLIXML 的坑）；
    万一被安全软件拦了，再退回 PowerShell 的 WScript.Shell。
    """
    target_dir = os.environ.get("DSH_SHORTCUT_DIR")  # 仅测试用
    python = sys.executable or ""
    pythonw = os.path.join(os.path.dirname(python), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = python
    run_py = os.path.join(BASE, "run.pyw")
    icon = _ensure_icon() or pythonw

    try:
        from app import winapi
        out_dir = target_dir or winapi.desktop_dir()
    except Exception as exc:
        _say("创建快捷方式失败：%s" % exc, target_dir, error=True)
        return 1
    lnk = os.path.join(out_dir, SHORTCUT_NAME)

    ok = False
    try:
        ok = winapi.create_shortcut(lnk, pythonw, '"%s"' % run_py, BASE,
                                    "掌上系统", icon)
    except Exception:
        ok = False
    if ok and os.path.exists(lnk):
        _refresh_icon_cache()
        _say("已在桌面创建快捷方式：\n%s\n\n以后双击它就能启动。" % lnk, target_dir)
        return 0

    # ---- 回退：PowerShell ----
    if target_dir:
        dir_expr = _ps_quote(target_dir)
    else:
        dir_expr = "[Environment]::GetFolderPath('Desktop')"
    lines = [
        "$ErrorActionPreference = 'Stop'",
        "$OutputEncoding = [Text.UTF8Encoding]::new($false)",
        "[Console]::OutputEncoding = $OutputEncoding",
        "$dir = " + dir_expr,
        "$ws = New-Object -ComObject WScript.Shell",
        "$lnk = Join-Path $dir " + _ps_quote(SHORTCUT_NAME),
        "$s = $ws.CreateShortcut($lnk)",
        "$s.TargetPath = " + _ps_quote(pythonw),
        "$s.Arguments = " + _ps_quote('"%s"' % run_py),
        "$s.WorkingDirectory = " + _ps_quote(BASE),
        "$s.Description = " + _ps_quote("掌上系统"),
        "$s.IconLocation = " + _ps_quote(icon + ",0"),
        "$s.Save()",
        "Write-Output $lnk",
    ]
    script = "\r\n".join(lines) + "\r\n"
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-EncodedCommand", encoded],
            capture_output=True, text=True, timeout=30,
            encoding="utf-8", errors="replace")
    except Exception as exc:
        _say("创建快捷方式失败：%s" % exc, target_dir, error=True)
        return 1
    if out.returncode == 0:
        msg_lines = (out.stdout or "").strip().splitlines()
        path = msg_lines[-1] if msg_lines else SHORTCUT_NAME
        _refresh_icon_cache()
        _say("已在桌面创建快捷方式：\n%s\n\n以后双击它就能启动。" % path, target_dir)
        return 0
    detail = _clean_ps_error(out.stderr or out.stdout or "")
    _say("创建快捷方式失败：\n%s\n\n可以直接双击同目录下的「启动.bat」来用。"
         % detail, target_dir, error=True)
    return 1


def main() -> None:
    if "--shortcut" in sys.argv[1:]:
        sys.exit(create_shortcut())
    if not _acquire_single_instance():
        ctypes.windll.user32.MessageBoxW(0, "掌上系统已经在运行了。", "掌上系统", 0x40)
        return
    try:
        from app.manager import Manager
        Manager().run()
    except Exception:
        _report(traceback.format_exc())


if __name__ == "__main__":
    main()
