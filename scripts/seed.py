# -*- coding: utf-8 -*-
"""开发用：不启动界面，直接把扫描结果写进 config.json。"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from app import icons, scanner, winapi  # noqa: E402
from app.store import Store  # noqa: E402

winapi.set_dpi_aware()
icon_size = int(48 * winapi.scale_factor())

cfg = os.path.join(BASE, "data", "config.json")
store = Store(cfg)
store.data["partitions"] = []
store.save()

items = scanner.collect(90)
order = ["办公", "设计", "开发", "影音", "游戏", "工具", "其他"]
groups = {g: [] for g in order}
for it in items:
    groups.setdefault(scanner.classify(it["name"]), []).append(it)

for i, g in enumerate(order):
    recs = groups.get(g, [])
    if not recs:
        continue
    part = store.add_partition(g, color=i % 8)
    for r in recs[:26]:
        icons.ensure_icon(r["path"], icon_size, os.path.join(BASE, "data", "icons"), r["name"])
        part["apps"].append({"name": r["name"], "path": r["path"], "args": ""})
    print("%-4s %d" % (g, len(part["apps"])))
sw, sh = winapi.screen_size()
store.data["dock"] = {"x": sw - int(120 * winapi.scale_factor()), "y": int(240 * winapi.scale_factor())}
store.save()
print("wrote", cfg)
