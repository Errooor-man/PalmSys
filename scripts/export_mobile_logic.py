# -*- coding: utf-8 -*-
"""把「系统」的业务逻辑层导出成一个独立文件夹，给移动端（Android / iOS）工作台用。

用法（在仓库根目录）：
    python scripts/export_mobile_logic.py

产物（默认 `mobile_logic/`，已写进 .gitignore，不进 git）：
    mobile_logic/
    ├─ README.md              移植指南（数据模型 / API / 平台差异 / 文件格式）
    ├─ selfcheck.py           自检脚本：不依赖界面，跑一遍主要业务
    ├─ defaults.json          中/英两套初始数据（预设 / 任务 / 商店 / 成就 / 便条…）
    ├─ i18n_table.json        中→英翻译表（界面多语言直接用）
    ├─ version.txt            来源版本
    └─ zs_core/               纯逻辑 Python 包（无 UI、无 Windows 依赖）
       ├─ __init__.py
       ├─ system.py           SystemData / UserStore：任务、成就、商店、便条、记录、奖励…
       ├─ store.py            桌面分区配置（手机端可当作「分组」）
       ├─ peak.py             时段计价（高峰/空闲）
       ├─ i18n.py             中英翻译表 + 文本替换规则
       └─ _build_lang.py      构建期默认语言
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
OUT = os.path.join(ROOT, "mobile_logic")
CORE = os.path.join(OUT, "zs_core")
TPL = os.path.join(ROOT, "scripts", "mobile_templates")

LOGIC_FILES = ("system.py", "store.py", "peak.py", "i18n.py", "_build_lang.py")


def read_version() -> str:
    try:
        src = io.open(os.path.join(APP, "manager.py"), encoding="utf-8").read()
        m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', src)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "unknown"


def copy_core() -> None:
    if os.path.isdir(CORE):
        shutil.rmtree(CORE)
    os.makedirs(CORE, exist_ok=True)
    for name in LOGIC_FILES:
        src = os.path.join(APP, name)
        shutil.copy2(src, os.path.join(CORE, name))

    init = '''# -*- coding: utf-8 -*-
"""掌上系统 · 业务逻辑层（从桌面版 app/ 导出，纯标准库）。

导入方式：
    from zs_core import SystemData, UserStore, Store, peak, i18n
"""
from . import i18n, peak, store, system        # noqa: F401
from .system import SystemData, UserStore      # noqa: F401
from .store import Store, default_partitions   # noqa: F401

__all__ = ["SystemData", "UserStore", "Store", "default_partitions",
           "peak", "i18n", "store", "system"]
'''
    io.open(os.path.join(CORE, "__init__.py"), "w", encoding="utf-8").write(init)


def install_templates() -> None:
    """README / selfcheck 的模板放在 scripts/mobile_templates/（进 git），
    这样 mobile_logic/ 被清掉也能一条命令恢复。"""
    version = read_version()
    rd = os.path.join(TPL, "README.md")
    if os.path.exists(rd):
        text = io.open(rd, encoding="utf-8").read().replace("{{VERSION}}", version)
        io.open(os.path.join(OUT, "README.md"), "w", encoding="utf-8").write(text)
    sc = os.path.join(TPL, "selfcheck.py")
    if os.path.exists(sc):
        shutil.copy2(sc, os.path.join(OUT, "selfcheck.py"))


def build_defaults() -> dict:
    """中/英两套初始数据；直接调用导出后的逻辑层生成，保证和桌面版一致。"""
    sys.path.insert(0, OUT)
    import importlib
    from zs_core import i18n, system

    out = {"generated_from_version": read_version(), "languages": {}}
    for lang in ("zh", "en"):
        i18n.set_language(lang)
        lang_data = {}
        for preset in system.PRESETS:
            p = system.PRESETS[preset]
            currency = i18n.T(p["currency"])
            shop = system._default_shop(currency, [n for n, _v in p["attrs"]])
            tasks = system._default_tasks(shop, currency)
            achv = system._default_achievements(tasks, shop, currency)
            lang_data[preset] = {
                "system": {
                    "name": i18n.T(p["system_name"]),
                    "currency": currency,
                    "user_title": i18n.T(p["user_title"]),
                    "attr_label": i18n.T(p["attr_label"]),
                },
                "attributes": [
                    {"name": i18n.T(n), "exp": 0} for n, _v in p["attrs"]
                ],
                "tasks": [
                    {k: t.get(k) for k in ("name", "desc", "kind", "target",
                                           "period", "reward", "penalty")}
                    for t in tasks
                ],
                "shop": [
                    {k: s.get(k) for k in ("name", "desc", "category", "cost",
                                           "effects", "random", "wallet_random",
                                           "timer", "timer_minutes")}
                    for s in shop
                ],
                "achievements": [
                    {k: a.get(k) for k in ("name", "desc", "conditions", "reward")}
                    for a in achv
                ],
            }
        out["languages"][lang] = {
            "presets": lang_data,
            "notes": [{"text": i18n.T(t), "section": i18n.T(s)}
                      for t, s in system._default_notes()],
            "note_sections": [i18n.T(s) for s in system.NOTE_SECTIONS],
            "item_categories": [i18n.T(s) for s in system.ITEM_CATEGORIES],
            "auto_reward_levels": [
                {"key": k, "name": i18n.T(n)}
                for k, n in system.AUTO_REWARD_LEVELS
            ],
            "tutorial": [
                {"key": q["key"], "title": i18n.T(q["title"]),
                 "desc": i18n.T(q["desc"]), "unlock": q["unlock"]}
                for q in system.TUTORIAL_QUESTS
            ],
            "level_tiers": {
                k: [i18n.T(x) for x in tiers]
                for k, tiers in system.LEVEL_TIERS.items()
            },
            "final_achievement": {
                "name": i18n.T(system.FINAL_ACHV_NAME),
                "desc": i18n.T(system.FINAL_ACHV_DESC),
            },
            "finish_text": i18n.T(system.FINISH_TEXT),
            "checkin_default": [
                {"name": "", "qty": 5, "pct": 70, "fixed": False},
                {"name": "", "qty": 15, "pct": 20, "fixed": False},
                {"name": "", "qty": 30, "pct": 10, "fixed": False},
            ],
        }
    i18n.set_language("zh")
    return out


def build_i18n_table() -> dict:
    sys.path.insert(0, OUT)
    from zs_core import i18n
    return {
        "generated_from_version": read_version(),
        "languages": [{"code": c, "name": n} for c, n in i18n.LANGUAGES],
        "zh_to_en": dict(sorted(i18n._EN.items())),
        "note": "zh_to_en 是整句/词条的精确映射；带变量的句子在桌面版用正则规则处理，"
                "移动端可直接把文本送去翻译，拿不到映射时保留原文。",
    }


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    copy_core()

    io.open(os.path.join(OUT, "defaults.json"), "w", encoding="utf-8").write(
        json.dumps(build_defaults(), ensure_ascii=False, indent=1))
    io.open(os.path.join(OUT, "i18n_table.json"), "w", encoding="utf-8").write(
        json.dumps(build_i18n_table(), ensure_ascii=False, indent=1))
    io.open(os.path.join(OUT, "version.txt"), "w", encoding="utf-8").write(
        read_version() + "\n")

    os.makedirs(OUT, exist_ok=True)
    install_templates()

    selfcheck = os.path.join(OUT, "selfcheck.py")
    if not os.path.exists(selfcheck):
        print("提示：未找到 selfcheck.py，不运行自检")
    else:
        rc = subprocess.call([sys.executable, selfcheck], cwd=OUT)
        if rc != 0:
            print("自检失败，返回码", rc)
            return rc

    # 清掉导入时产生的 __pycache__，导出的是一份干净的源码
    for root, dirs, _files in os.walk(OUT):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
            dirs.remove("__pycache__")

    print("导出完成：%s（版本 %s）" % (OUT, read_version()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
