# -*- coding: utf-8 -*-
"""开发用截图：python tools/shot.py <mode> <out.png>

mode: panel:<分区名> | newdlg | colordlg | progress | tip
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from app import dialogs, png, winapi  # noqa: E402
from app.manager import Manager  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "panel:办公"
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "data", "cache", "shot.png")
mgr = Manager()


def grab(x, y, w, h, path, max_w=1100):
    data = winapi.capture(x, y, w, h)
    step = max(1, int(round(w / max_w)))
    ow, oh = w // step, h // step
    buf = bytearray(ow * oh * 4)
    for oy in range(oh):
        for ox in range(ow):
            s = ((oy * step) * w + ox * step) * 4
            o = (oy * ow + ox) * 4
            buf[o] = data[s + 2]
            buf[o + 1] = data[s + 1]
            buf[o + 2] = data[s]
            buf[o + 3] = 255
    png.write(path, ow, oh, buf)
    print("saved", path, ow, oh)


def window_box(win):
    return win.winfo_x(), win.winfo_y(), win.winfo_width(), win.winfo_height()


def run():
    kind, _, arg = mode.partition(":")
    if kind == "panel":
        parts = mgr.store.partitions
        part = next((p for p in parts if p["name"] == arg), parts[0])
        idx = parts.index(part)
        mgr.open_panel(part["id"], mgr.dock.hits[idx + 1]["cx"],
                       mgr.dock.hits[idx + 1]["cy"])
        mgr.root.after(1400, lambda: shot_panel(part["id"]))
    elif kind == "newdlg":
        def go1():
            mgr.root.after(1100, shot_topmost)
            dialogs.TextDialog(mgr, "新建分区", "新分区", "小球上显示名字的第一个字")
        mgr.root.after(900, go1)
    elif kind == "colordlg":
        def go2():
            mgr.root.after(1100, shot_topmost)
            dialogs.ColorDialog(mgr, "选择小球颜色", 2)
        mgr.root.after(900, go2)
    elif kind == "progress":
        def go3():
            dlg = dialogs.ProgressDialog(mgr, "扫描本机软件", "找到 51 个程序，正在提取图标…")
            dlg.update(0.62, "正在处理：Adobe Photoshop 2024")
            mgr.root.after(1000, shot_topmost)
        mgr.root.after(900, go3)


def shot_topmost():
    import tkinter as tk
    wins = [w for w in mgr.root.winfo_children()
            if isinstance(w, tk.Toplevel) and w.winfo_ismapped()]
    if not wins:
        print("no window")
        mgr.root.destroy()
        return
    win = wins[-1]
    x, y, w, h = window_box(win)
    grab(max(0, x - 30), max(0, y - 30), w + 60, h + 60, out)
    mgr.root.after(150, mgr.root.destroy)


def shot_window(dlg):
    x, y, w, h = window_box(dlg.win)
    grab(x - 30, y - 30, w + 60, h + 60, out)
    mgr.root.after(150, mgr.root.destroy)


def shot_panel(pid):
    panel = mgr.panels[pid]
    px, py, pw, ph = window_box(panel.win)
    grab(max(0, px - 30), max(0, py - 30), pw + 150, ph + 60, out)
    mgr.root.after(150, mgr.root.destroy)


mgr.root.after(700, run)
mgr.root.mainloop()
print("done")
