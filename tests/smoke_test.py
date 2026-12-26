# -*- coding: utf-8 -*-
"""冒烟测试：不开真实数据，在临时目录里把十一个标签页、三套配色、三档字号都跑一遍。

用法（在仓库根目录）：
    python tests/smoke_test.py

需要 Windows 桌面环境（程序本体是 tkinter 做的）。
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _prepare(base: str) -> None:
    """把 app/ assets/ run.pyw 拷到临时目录，避免动到真实的 data/。"""
    shutil.copytree(os.path.join(ROOT, "app"), os.path.join(base, "app"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    assets = os.path.join(ROOT, "assets")
    if os.path.isdir(assets):
        shutil.copytree(assets, os.path.join(base, "assets"))
    shutil.copy2(os.path.join(ROOT, "run.pyw"), os.path.join(base, "run.pyw"))


def main() -> int:
    # 工作目录放在测试目录下（临时目录有时会被安全软件/沙箱拦）。
    # 注意别用 tempfile.mkdtemp：它建出来的目录权限是 0700，
    # 某些受限环境下子进程反而写不进去，这里用普通 makedirs 继承父目录权限。
    work = os.path.join(ROOT, "tests", ".work")
    os.makedirs(work, exist_ok=True)
    base = os.path.join(work, "zs_smoke_%d" % os.getpid())
    if os.path.isdir(base):
        shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    print("临时目录:", base)
    _prepare(base)
    sys.path.insert(0, base)

    import app.dialogs as dialogs

    class _AutoText:
        def __init__(self, *a, **kw):
            self.value = "冒烟"

    dialogs.TextDialog = _AutoText

    import app.system_ui as ui
    from app.manager import Manager

    m = Manager()
    m.tip.hide()
    m._first_run_setup = lambda: None

    def pump(n=8, dt=0.03):
        for _ in range(n):
            m.root.update()
            time.sleep(dt)

    pump(20)
    sd = m.sysdata
    if sd is None:
        print("!! 没有用户档案（需要先注册一次），跳过页面测试")
        m.quit()
        shutil.rmtree(base, ignore_errors=True)
        return 1
    sd.data.setdefault("tutorial", {})["stage"] = 9
    sd.set_auto_reward("task", True)
    sd.set_auto_reward("achv", True)
    sd.save()

    m.open_system()
    pump(12)
    page = m.system_page
    tabs = ("overview", "tasks", "goals", "attrs", "shop", "items",
            "achv", "notes", "guide", "settings", "records")
    ok = 0
    for size in ("small", "medium", "large"):
        page.set_font_size(size)
        pump(2)
        for palette in ("white", "black", "scifi"):
            ui.apply_palette(palette)
            for tab in tabs:
                page.show(tab)
                pump(1)
                ok += 1
    ui.apply_palette("white")
    page.set_font_size("medium")
    pump(2)
    page.close()
    pump(2)
    m.quit()
    shutil.rmtree(base, ignore_errors=True)
    print("OK：%d 次页面渲染没有异常" % ok)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
