# -*- coding: utf-8 -*-
"""业务逻辑层自检：不启动任何界面，只跑数据层（可在 Windows / Linux / macOS / CI 上运行）。

    python selfcheck.py
"""
from __future__ import annotations

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from zs_core import i18n, peak, system  # noqa: E402


def main() -> int:
    work = os.path.join(HERE, "_selfcheck_tmp")
    if os.path.isdir(work):
        shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    try:
        i18n.set_language("zh")
        users = system.UserStore(work)
        u = users.register("Tester", "modern")
        users.set_active(u["id"])
        sd = users.load_system(u["id"])

        assert sd.system.get("name") == "成长系统", sd.system
        assert len(sd.tasks()) == 4, len(sd.tasks())
        assert len(sd.shop()) == 6, len(sd.shop())
        assert len(sd.achievements()) == 4, len(sd.achievements())
        assert len(sd.list_notes()) > 0

        wallet0 = sd.wallet
        task = sd.tasks()[0]
        sd.complete(task["id"])
        assert sd.wallet > wallet0, (wallet0, sd.wallet)
        assert sd.history(), "完成一次任务后应有记录"

        # 惩罚 + 结算改判
        t2 = sd.add_task("自检任务", "once", 1, "",
                         reward={"wallet": 5}, penalty={"attrs": {"体质": -2}})
        sd.give_up(t2["id"])
        rows = sd.settlements(10)
        assert rows and rows[0]["kind"] == "failed"
        w_before = sd.wallet
        sd.resettle(rows[0]["id"], "done")
        assert sd.wallet == w_before + 5, (w_before, sd.wallet)

        # 成就
        ach = sd.add_achievement("自检成就", "", [{"kind": "wallet", "need": 1}],
                                 {"wallet": 7, "attrs": {}, "items": []})
        w_before = sd.wallet
        ok, _msg = sd.claim_achievement(ach["id"])
        assert ok and sd.wallet == w_before + 7, (ok, w_before, sd.wallet)

        # 商店 → 物品 → 使用
        bag = [s for s in sd.shop() if "袋" in s["name"]]
        if bag:
            ok, _msg = sd.buy(bag[0]["id"])
            assert ok, "buy failed"
            inv = sd.inventory()
            assert inv
            sd.use_item(inv[0]["id"])

        # 便条
        sd.add_note("自检便条", None, sd.note_sections()[0])
        assert any("自检便条" in n.get("text", "") for n in sd.list_notes())

        # 持久化：重新从磁盘读
        sd2 = users.load_system(u["id"])
        assert sd2.wallet == sd.wallet, (sd2.wallet, sd.wallet)
        assert any(t["name"] == "自检任务" for t in sd2.tasks())

        # 语言切换 + 时段
        i18n.set_language("en")
        assert i18n.T("任务") == "Tasks"
        assert "peak" in peak.label() or "idle" in peak.label(), peak.label()
        i18n.set_language("zh")
        assert i18n.T("任务") == "任务"

        print("OK: 业务逻辑层自检通过（用户/任务/惩罚/改判/成就/商店/便条/持久化/多语言）")
        return 0
    except AssertionError as exc:
        print("FAIL:", exc)
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
