import os, sys, time, ctypes
# 不要写死开发者机器上的路径：从本文件位置推出仓库根目录
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
ctypes.windll.user32.SetCursorPos(2200, 1400)
from app import png, winapi
from app.manager import Manager

DOCS = os.path.join(BASE, "docs")
mgr = Manager()
mgr.tip.hide()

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
    print("saved", os.path.basename(path), ow, oh, flush=True)

def shot_panel(pid, name, tight=False):
    panel = mgr.panels[pid]
    px, py = panel.win.winfo_x(), panel.win.winfo_y()
    pw, ph = panel.win.winfo_width(), panel.win.winfo_height()
    if tight:
        grab(max(0, px - 30), max(0, py - 30), pw + 170, ph + 60,
             os.path.join(DOCS, name))
        return
    dx = mgr.dock.win.winfo_x()
    btn = mgr.button.win
    bx, by = btn.winfo_x(), btn.winfo_y()
    x = min(px, dx, bx) - 36
    y = min(py, by) - 36
    w = max(px + pw, dx + mgr.dock.win.winfo_width(), bx + btn.winfo_width()) - x + 36
    h = max(py + ph, by + btn.winfo_height()) - y + 36
    grab(max(0, x), max(0, y), w, h, os.path.join(DOCS, name))

def step1():
    parts = mgr.store.partitions
    part = next((p for p in parts if p["name"] == "办公"), parts[0])
    idx = parts.index(part)
    mgr.open_panel(part["id"], mgr.dock.hits[idx + 1]["cx"], mgr.dock.hits[idx + 1]["cy"])
    mgr.root.after(1400, lambda: shot_panel(part["id"], "preview.png"))
    mgr.root.after(1600, step2)

def step2():
    part = mgr.store.add_partition("空分区示例", 5)
    mgr.dock.rebuild()
    mgr.root.update()
    idx = [p["id"] for p in mgr.store.partitions].index(part["id"])
    mgr.open_panel(part["id"], mgr.dock.hits[idx + 1]["cx"], mgr.dock.hits[idx + 1]["cy"])
    mgr.root.after(1200, lambda: step3(part))

def step3(part):
    shot_panel(part["id"], "empty.png", tight=True)
    mgr.root.after(200, lambda: step4(part))

def step4(part):
    try:
        mgr.panels.pop(part["id"]).win.destroy()
    except Exception:
        pass
    mgr.store.remove_partition(part["id"])
    mgr.dock.rebuild()
    mgr.root.after(200, mgr.root.destroy)

mgr.root.after(1000, step1)
mgr.root.mainloop()
print("done")
