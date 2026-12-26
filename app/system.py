# -*- coding: utf-8 -*-
""""系统"的数据层：本地用户 + 属性 + 任务 + 奖励 + 商店。

数据全部放在 data/ 下，整个文件夹拷走就能"迁移"到另一台机器：

    data/users.json          用户索引（当前是谁）
    data/users/<uid>.json    某个用户的系统档案（属性/任务/商店/日志）

任务三种：
    daily  每日任务，跨天自动清零
    timed  限时任务，过了 due 时间没完成就按 penalty 扣属性（只扣一次）
    once   普通/一次任务，做完拉倒
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import random
import shutil
import time
import uuid

from . import i18n


def _t(text):
    """界面语言翻译（中文原样返回）。"""
    return i18n.T(text)


def _bag_name(size: str, currency: str) -> str:
    """货币袋名字：中文「小金币袋」，英文 "Small Coins bag"。"""
    if i18n.is_english():
        return ("Small %s bag" if size == "小" else "Big %s bag") % currency
    return "%s%s袋" % (size, currency)


# ------------------------------------------------------------------ 预设
# 只影响"叫法"：系统名、货币名、对用户的称呼、属性栏叫什么、以及新建用户时的默认属性
PRESETS = {
    "xiuxian": {
        "system_name": "修仙系统",
        "currency": "灵石",
        "user_title": "道友",
        "attr_label": "道行",
        "attrs": [("体质", 10), ("精神", 10), ("悟性", 10), ("气运", 5)],
        "desc": "灵气复苏，以灵石计价",
    },
    "magic": {
        "system_name": "魔法系统",
        "currency": "魔力结晶",
        "user_title": "法师",
        "attr_label": "魔纹",
        "attrs": [("体质", 10), ("精神", 12), ("感知", 10), ("魔力", 8)],
        "desc": "以魔力结晶计价",
    },
    "modern": {
        "system_name": "成长系统",
        "currency": "金币",
        "user_title": "宿主",
        "attr_label": "属性",
        "attrs": [("体质", 10), ("学识", 10), ("精神", 10),
                  ("社交", 10), ("魅力", 10), ("快乐", 10)],
        "desc": "现代都市成长流",
    },
    "custom": {
        "system_name": "我的系统",
        "currency": "系统币",
        "user_title": "宿主",
        "attr_label": "属性",
        "attrs": [("体质", 10), ("精神", 10)],
        "desc": "名字、货币都自己定",
    },
}


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def _today() -> str:
    return dt.date.today().isoformat()


def _uid(prefix: str = "") -> str:
    return prefix + uuid.uuid4().hex[:8]


# ------------------------------------------------------------------ 等级
# 属性现在是"经验 + 等级"：1 层升 2 层要 10 点，2 层升 3 层要 100 点，之后每层 ×10
LEVEL_BASE = 10


def level_need(level: int) -> int:
    return LEVEL_BASE ** int(level)


def level_info(exp: int) -> tuple:
    """累计经验 -> (等级, 当前层已用经验, 升下一层还需要多少)。"""
    remain = max(0, int(exp))
    level = 1
    while remain >= level_need(level):
        remain -= level_need(level)
        level += 1
    return level, remain, level_need(level)


def exp_to_reach(level: int) -> int:
    """升到第 level 层需要的累计经验。"""
    total = 0
    for lv in range(1, max(1, int(level))):
        total += level_need(lv)
    return total



def _day_deadline(hour: int, minute: int) -> str:
    """今天（已经过点就明天）的某个时刻，格式跟任务的 due 一致。"""
    now = dt.datetime.now()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += dt.timedelta(days=1)
    return target.strftime("%Y-%m-%d %H:%M")


def _default_tasks(shop: list | None = None, currency: str = "金币") -> list:
    """初始任务。shop 传进来就能把奖励物品写成完整条目（带效果）。"""
    bag = None
    for s in (shop or []):
        name = s.get("name") or ""
        if name == _bag_name("小", currency):
            bag = s
            break
    reward_items = []
    if bag:
        reward_items.append({
            "name": bag["name"], "qty": 1,
            "effects": bag.get("effects") or {},
            "random": bag.get("random") or {},
            "wallet": bag.get("wallet", 0),
            "wallet_random": bag.get("wallet_random") or [],
            "drops": bag.get("drops") or [],
            "timer": bag.get("timer") or False,
            "timer_minutes": bag.get("timer_minutes", 25),
            "category": bag.get("category", ""),
            "cost": bag.get("cost", 0)})
    return [
        {"id": _uid("t"), "name": _t("背 10 个单词"), "desc": _t("每天十个，积少成多"),
         "kind": "daily", "target": 1, "progress": 0, "done": False,
         "reward": {"wallet": 2, "attrs": {_t("学识"): 1}}, "penalty": {},
         "due": "", "reset": _today(), "created": _now()},
        {"id": _uid("t"), "name": _t("力量训练"),
         "desc": _t("俯卧撑/深蹲，做到力竭为止"),
         "kind": "daily", "target": 1, "progress": 0, "done": False,
         "reward": {"wallet": 3, "attrs": {_t("体质"): 1}}, "penalty": {},
         "due": "", "reset": _today(), "created": _now()},
        {"id": _uid("t"), "name": _t("专注45分钟"),
         "desc": _t("专注学45分钟或做45分钟工作"),
         "kind": "endless", "target": 1, "progress": 0, "done": False,
         "reward": {"wallet": 5, "attrs": {_t("学识"): 2},
                    "items": reward_items},
         "penalty": {}, "due": "", "reset": _today(), "created": _now()},
        {"id": _uid("t"), "name": _t("规律作息"),
         "desc": _t("早睡早起身体好"),
         "kind": "daily", "target": 1, "progress": 0, "done": False,
         "period": 1, "reset": _today(),
         "reward": {"wallet": 2,
                    "attrs": {_t("体质"): 1, _t("魅力"): 1, _t("快乐"): 1}},
         "penalty": {"attrs": {_t("体质"): -2}},
         "due": _day_deadline(23, 59), "created": _now()},
    ]


#: 便条分区（初始就这四个，用户可以自己加）
NOTE_SECTIONS = ("想法", "好句", "知识点", "系统小知识")

#: 旧版英文安装把默认分区名存成了英文，这里映射回中文常量（显示时再翻译）
_SECTION_ALIASES = {
    "Ideas": "想法",
    "Quotes": "好句",
    "Knowledge": "知识点",
    "System tips": "系统小知识",
}


def _canon_section(name: str) -> str:
    text = str(name or "").strip()
    return _SECTION_ALIASES.get(text, text)

#: 货币可以是负数（欠债），最低到 -100
WALLET_MIN = -100

#: 页面字号：小（默认）/ 中 / 大，倍数用在 SystemPage._font() 上
FONT_SIZES = (("small", "小", 1.0), ("medium", "中", 1.15), ("large", "大", 1.32))


def font_scale(key: str) -> float:
    for k, _label, factor in FONT_SIZES:
        if k == key:
            return factor
    return 1.0


#: 自动分配奖励的初始等级（可自己加）
AUTO_REWARD_LEVELS = (("easy", "简单"), ("advance", "进阶"),
                      ("hard", "困难"), ("extreme", "极难"))


def _default_auto_reward() -> dict:
    return {"task": False, "achv": False,
            "levels": [{"key": k, "name": n, "items": [],
                        "attrs": [], "wallet": [0, 0],
                        "attrs_fail": [], "wallet_fail": [0, 0]}
                       for k, n in AUTO_REWARD_LEVELS]}

#: 属性层级的叫法：不同系统设定不一样（层数只到 6，再高就一直是最后一级）
LEVEL_TIERS = {
    "xiuxian": ("凡阶", "黄阶", "玄阶", "地阶", "天阶", "神阶"),
    "magic": ("见习", "初等", "高等", "魔导", "通玄", "神诣"),
    "modern": ("普通", "精良", "卓越", "史诗", "传奇", "不朽"),
}


def level_label(preset: str, level) -> str:
    """按系统设定给出层级叫法；自定义系统仍用「N层」。"""
    tiers = LEVEL_TIERS.get(preset or "")
    if not tiers:
        return "%d 层" % max(1, int(level or 1))
    lv = max(1, int(level or 1))
    return tiers[min(lv, len(tiers)) - 1]

#: 物品分类（初始就这四个，新建商品时在下拉里选）
ITEM_CATEGORIES = ("美食", "休闲", "购物", "特殊")

#: 旧英文安装把默认分类存成了英文，这里映射回中文（显示时再翻译）
_CATEGORY_ALIASES = {
    "Food": "美食",
    "Leisure": "休闲",
    "Shopping": "购物",
    "Special": "特殊",
}


def _canon_category(name: str) -> str:
    text = str(name or "").strip()
    return _CATEGORY_ALIASES.get(text, text)


def _default_shop(currency: str = "金币", attrs=()) -> list:
    """初始商品。attrs 是当前预设的属性名，没的属性就不加效果。"""
    known = {a for a in attrs} if attrs else None

    def keep(pairs):
        if known is None:
            return dict(pairs)
        return {k: v for k, v in pairs.items() if k in known}

    def item(name, cost, desc, category, effects=None, random=None,
             wallet_random=None, timer=False, minutes=25):
        return {"id": _uid("s"), "name": name, "cost": cost, "desc": desc,
                "category": category,
                "effects": keep(effects or {}),
                "random": keep(random or {}),
                "wallet": 0, "wallet_random": list(wallet_random or []),
                "timer": bool(timer), "timer_minutes": minutes,
                "drops": []}

    def bag_desc(size, cur):
        if i18n.is_english():
            return ("A little %s in a pouch — someone dropped it." % cur
                    if size == "小" else "A bulging bag of %s." % cur)
        return ("装着一点%s，不知道是哪个倒霉蛋掉的" % cur
                if size == "小" else "鼓鼓囊囊的一大袋%s" % cur)

    return [
        item(_t("一杯奶茶"), 10, _t("热量换热量"), "美食",
             effects={_t("快乐"): 3, _t("体质"): -2}),
        item(_t("小炸鸡"), 10, "美味Ψ(￣∀￣)Ψ", "美食",
             effects={_t("快乐"): 2, _t("体质"): -1, _t("魅力"): -1}),
        item(_t("刷10分钟手机"), 10, _t("小手机真好玩"), "休闲",
             random={_t("快乐"): [0, 2]}, timer=True, minutes=10),
        item(_t("KTV唱歌"), 30, _t("来场酣畅淋漓的K歌吧！"), "休闲",
             random={_t("快乐"): [1, 5]}),
        item(_bag_name("小", currency), 5,
             bag_desc("小", currency), "特殊",
             random={_t("快乐"): [0, 2]}, wallet_random=[0, 9]),
        item(_bag_name("大", currency), 50,
             bag_desc("大", currency), "特殊",
             random={_t("快乐"): [2, 6]}, wallet_random=[0, 90]),
    ]


def _reward_item(shop: list | None, name: str, qty: int = 1) -> dict:
    """按名字把商品做成奖励物品条目（带效果）。"""
    for s in (shop or []):
        if s.get("name") == name:
            return {"name": name, "qty": qty,
                    "effects": s.get("effects") or {},
                    "random": s.get("random") or {},
                    "wallet": s.get("wallet", 0),
                    "wallet_random": s.get("wallet_random") or [],
                    "drops": s.get("drops") or [],
                    "timer": s.get("timer") or False,
                    "timer_minutes": s.get("timer_minutes", 25),
                    "category": s.get("category", ""),
                    "cost": s.get("cost", 0)}
    return {"name": name, "qty": qty}


def _default_achievements(tasks: list, shop: list | None = None,
                          currency: str = "金币") -> list:
    """新手自带的成就：背单词大王 + 三个赌/玩相关的。"""
    task = None
    for t in tasks:
        name = t.get("name", "")
        if "单词" in name or "words" in name.lower():
            task = t
            break
    out = []
    if task is not None:
        out.append({
            "id": _uid("h"), "name": _t("背单词大王"), "desc": _t("把背单词坚持成习惯"),
            "conditions": [{"kind": "task", "task_id": task["id"], "need": 30}],
            "reward": {"wallet": 0, "attrs": {},
                       "wallet_random": [10, 50],
                       "attrs_random": {_t("学识"): [5, 30]},
                       "items": []},
            "claimed": False, "claimed_at": "",
        })
    small_bag = _bag_name("小", currency)
    big_bag = _bag_name("大", currency)
    out.append({
        "id": _uid("h"), "name": _t("小赌怡情"), "desc": "",
        "conditions": [{"kind": "item", "item_name": small_bag, "need": 100}],
        "reward": {"wallet": 10, "attrs": {_t("快乐"): 10},
                   "wallet_random": [0, 10], "attrs_random": {},
                   "items": [_reward_item(shop, big_bag, 1)]},
        "claimed": False, "claimed_at": "",
    })
    out.append({
        "id": _uid("h"), "name": _t("大赌伤身"), "desc": _t("玩会手机冷静一下吧"),
        "conditions": [{"kind": "item", "item_name": big_bag, "need": 30}],
        "reward": {"wallet": 20, "attrs": {},
                   "wallet_random": [0, 20], "attrs_random": {},
                   "items": [_reward_item(shop, _t("刷10分钟手机"), 3)]},
        "claimed": False, "claimed_at": "",
    })
    out.append({
        "id": _uid("h"), "name": _t("开心就好"), "desc": _t("玩的时候认真玩"),
        "conditions": [
            {"kind": "item", "item_name": _t("小炸鸡"), "need": 10},
            {"kind": "item", "item_name": _t("一杯奶茶"), "need": 10},
            {"kind": "item", "item_name": _t("刷10分钟手机"), "need": 20},
            {"kind": "attr", "attr_name": _t("快乐"), "need": 4},
        ],
        "reward": {"wallet": 7, "attrs": {},
                   "wallet_random": [],
                   "attrs_random": {_t("快乐"): [3, 7]},
                   "items": [_reward_item(shop, _t("刷10分钟手机"), 3),
                             _reward_item(shop, small_bag, 5)]},
        "claimed": False, "claimed_at": "",
    })
    return out


def _default_notes() -> list:
    """新用户的初始便条：[(正文, 分区), …]。"""
    return [
        (_t("少年有梦，不应止于心动，更应付之行动"), "好句"),
        (_t("既然选择了远方，便只顾风雨兼程"), "好句"),
        (_t("好景难遇，如你一般"), "好句"),
        (_t("种一棵树最好的时间是十年前，其次是现在"), "好句"),
        (_t("日日行，不怕千万里"), "好句"),
        (_t("再勇敢一点"), "好句"),
        (_t("一以贯之的努力，不得懈怠的人生"), "好句"),
        (_t("可以在设置中的记录中查看所有做过的事情"), "系统小知识"),
        (_t("可以在设置中修改你的系统设定哦"), "系统小知识"),
        (_t("右键小白可以开启开机自动启动哦"), "系统小知识"),
        (_t("可以在便条中新增多个分区，如：a的知识点、b的知识点、菜谱等"),
         "系统小知识"),
        (_t("可用键盘方向键的上下来滑动滚轮哦"), "系统小知识"),
        (_t("双击小白同样可以召唤系统页面哦"), "系统小知识"),
        (_t("可在设置开启系统自动分配奖励功能，省时又能体验随机的乐趣"),
         "系统小知识"),
        (_t("你可以根据自己的情况对初始任务进行编辑或添加新任务。"
            "其实，你才是自己的系统"), "系统小知识"),
    ]


def _default_note() -> str:
    """（兼容旧调用）第一条便条的正文。"""
    return _default_notes()[0][0]


# ------------------------------------------------------------------ 新手任务
# unlock: 完成到这一条时（它被解锁/出现时）开放的功能
TUTORIAL_QUESTS = [
    {"key": "organize", "title": "整理一次桌面",
     "desc": "系统的自动分类不准确时，就自己将零散的软件归类分类吧",
     "unlock": None},
    {"key": "type", "title": "修改一次系统设定",
     "desc": "每个人都有自己憧憬的系统，去设置处设定独属于你的系统吧",
     "unlock": "system_type"},
    {"key": "bg", "title": "更换一次背景",
     "desc": "高级的体验往往是简洁的",
     "unlock": "page_bg"},
    {"key": "new_attr", "title": "新增或编辑一个属性",
     "desc": "创建一个独特的属性然后提升它吧",
     "unlock": "add_attr"},
    {"key": "new_task", "title": "新增或编辑一个任务",
     "desc": "把一个个大目标化解为小任务完成了吧",
     "unlock": "add_task"},
    {"key": "new_shop", "title": "新增或编辑一个物品",
     "desc": "有了货币总得有可以兑换的东西吧，不过记得价格要合理呀，"
             "不然本系统就罢工啦",
     "unlock": "add_shop"},
    {"key": "new_achv", "title": "新增或编辑一个成就",
     "desc": "完成一个个或古怪或困难或有趣的成就，回头看，正是这些经历构成了你！",
     "unlock": "add_achievement"},
    {"key": "new_note", "title": "新增或编辑一个便条",
     "desc": "记下你转瞬而逝的奇思妙想、或某一句激励你很久的话，"
             "也可以是最近新收获的小知识点（win+shift+s可快速截图）",
     "unlock": None},
    {"key": "checkin", "title": "修改一次签到奖品",
     "desc": "每日签到能抽到什么，也可以由你说了算",
     "unlock": "checkin_reward"},
]

#: 功能 -> 哪个新手任务解锁它（任务 key）
FEATURE_UNLOCK = {q["unlock"]: q["key"] for q in TUTORIAL_QUESTS if q["unlock"]}

FEATURE_NAMES = {
    "system_type": "更换系统设定",
    "page_bg": "更换背景",
    "add_attr": "新增属性",
    "add_task": "新增任务",
    "add_shop": "新增物品",
    "add_achievement": "新增成就",
    "checkin_reward": "修改签到奖品",
}

FINAL_ACHV_NAME = "初出茅庐"
FINAL_ACHV_DESC = "一代大侠初出茅庐"
FINISH_TEXT = "恭喜宿主探索完本系统的所有功能^(*￣(oo)￣)^，接下来的旅途我会与你一起向前的！"


def _fix_drops(drops: list) -> None:
    """掉落表统一成 {name, qty, pct(百分比), fixed}；老数据的 weight 会自动折算。"""
    if not drops:
        return
    if any("weight" in d for d in drops):
        total = sum(max(0.01, float(d.get("weight", 1) or 1)) for d in drops)
        for d in drops:
            w = max(0.01, float(d.get("weight", 1) or 1))
            if "pct" not in d:
                d["pct"] = round(100.0 * w / total, 1)
            d.pop("weight", None)
    for d in drops:
        d.setdefault("pct", 0.0)
        d.setdefault("fixed", False)
        d.setdefault("qty", 1)
        d.setdefault("name", "")


class SystemData:
    """一个用户的全部系统数据。"""

    def __init__(self, path: str, preset: str = "xiuxian", user_name: str = ""):
        self.path = path
        fresh = not os.path.exists(path)
        self.data = self._blank(preset, user_name)
        self.load()
        if fresh:
            try:
                for text, section in _default_notes():
                    self.add_note(text, None, section)
            except Exception:
                pass

    # ------------------------------------------------------------ 基础
    def _blank(self, preset: str, user_name: str) -> dict:
        p = dict(PRESETS.get(preset, PRESETS["xiuxian"]))
        # 英文版：预设的系统名/货币/称呼/属性栏名和属性名都换成英文
        p["system_name"] = _t(p["system_name"])
        p["currency"] = _t(p["currency"])
        p["user_title"] = _t(p["user_title"])
        p["attr_label"] = _t(p["attr_label"])
        p["attrs"] = [(_t(n), v) for n, v in p["attrs"]]
        shop = _default_shop(p["currency"], [n for n, _v in p["attrs"]])
        tasks = _default_tasks(shop, p["currency"])
        return {
            "version": 1,
            "system": {
                "type": preset,
                "name": p["system_name"],
                "currency": p["currency"],
                "user_title": p["user_title"],
                "attr_label": p["attr_label"],
                "page_bg": "white",
                "font_size": "medium",
                "language": i18n.language(),
            },
            "user": {"name": user_name or _t("我"), "created": _today()},
            "wallet": 20,
            "attributes": [{"id": _uid("a"), "name": n, "exp": 0, "desc": ""}
                           for n, v in p["attrs"]],
            "tasks": tasks,
            "shop": shop,
            "inventory": [],
            "achievements": _default_achievements(tasks, shop, p["currency"]),
            # 第一条新手任务（整理桌面）默认算已完成
            "tutorial": {"stage": 0, "flags": {"organize": True}},
            "log": [],
            "history": [],
            "checkin": {"last": "", "days": 0, "streak": 0,
                        "rewards": [{"name": "", "qty": 5, "pct": 70,
                                     "fixed": False},
                                    {"name": "", "qty": 15, "pct": 20,
                                     "fixed": False},
                                    {"name": "", "qty": 30, "pct": 10,
                                     "fixed": False}]},
            "stats": {"completed": 0, "spent": 0},
            "goals": [],
            "ai": {"pending": [], "last_adjust": ""},
        }

    def load(self) -> None:
        if not os.path.exists(self.path):
            self.save()
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or "tasks" not in data:
                raise ValueError("bad user file")
            self.data = data
        except Exception:
            try:
                os.replace(self.path, self.path + ".broken-%d" % int(time.time()))
            except Exception:
                pass
            return
        self._normalize()
        self.refresh_daily()
        self.check_expired()

    def _normalize(self) -> None:
        d = self.data
        d.setdefault("system", {})
        sd = d["system"]
        sd.setdefault("type", "xiuxian")
        p = PRESETS.get(sd["type"], PRESETS["xiuxian"])
        sd.setdefault("name", p["system_name"])
        sd.setdefault("currency", p["currency"])
        sd.setdefault("user_title", p["user_title"])
        sd.setdefault("attr_label", p["attr_label"])
        sd.setdefault("page_bg", "white")
        sd.setdefault("font_size", "medium")
        # 背景默认是白色：老档案如果还停在旧的黑色默认，换回白色（只做一次）
        if not d.get("bg_default_white"):
            if (sd.get("page_bg") or "").strip() == "black":
                sd["page_bg"] = "white"
            d["bg_default_white"] = True
        # 「浅紫」背景已经删掉；现在允许 white（浅色）/ black（深色）/ scifi（科幻）
        if not d.get("page_bg_v2"):
            if (sd.get("page_bg") or "").strip() not in ("white", "black", "scifi"):
                sd["page_bg"] = "white"
            d["page_bg_v2"] = True
        # 老档案：把历史里重复的"某任务没完成"动态从 overview 的最近动态里清掉
        # （「记录」页保留一条不少；这里只是把刷屏的重复动态删掉，只做一次）
        if not d.get("log_dedupe_v2"):
            log = list(d.get("log") or [])
            kept, seen = [], set()
            for entry in log:
                text = str(entry.get("text") or "")
                if "没完成" in text and entry.get("task"):
                    key = (entry.get("task"), text)
                    if key in seen:
                        continue
                    seen.add(key)
                kept.append(entry)
            d["log"] = kept
            d["log_dedupe_v2"] = True
        # 老档案：补上「系统小知识」分区，并把「少年有梦」挪到好句（各做一次）
        if not d.get("note_defaults_v2"):
            secs = self.note_sections()
            if "系统小知识" not in secs:
                secs.append("系统小知识")
                d["note_sections"] = secs
            for note in self.list_notes():
                if (note.get("text") or "").startswith("少年有梦") \
                        and note.get("section") != "好句":
                    self._write_section(note["file"], "好句")
            d["note_defaults_v2"] = True
        # 老档案：系统小知识里缺哪条自带提示就补哪条（每次加新提示就把版本号 +1）
        if not d.get("note_system_tips_v4"):
            tips = [(text, sec) for text, sec in _default_notes()
                    if sec == "系统小知识"]
            have = {n["text"] for n in self.list_notes()
                    if n["section"] == "系统小知识"}
            for text, sec in tips:
                if text not in have:
                    self.add_note(text, None, sec)
            d["note_system_tips_v4"] = True
        # 商店分类：旧的「游戏」统一改名成「购物」（只做一次）
        if not d.get("shop_cat_v2"):
            try:
                secs = self.shop_categories()
                if "游戏" in secs and "购物" not in secs:
                    self.rename_shop_section("游戏", "购物")
            except Exception:
                pass
            d["shop_cat_v2"] = True
        d.setdefault("user", {"name": "我"})
        d.setdefault("wallet", 0)
        d.setdefault("attributes", [])
        d.setdefault("tasks", [])
        d.setdefault("shop", [])
        d.setdefault("inventory", [])
        d.setdefault("usage", {})
        d.setdefault("achievements", [])
        tut = d.setdefault("tutorial", {"stage": 0, "flags": {"organize": True}})
        tut.setdefault("stage", 0)
        tut.setdefault("flags", {})
        # 第一条新手任务（整理桌面）默认算已完成：老档案没标记的补上
        if not tut["flags"].get("organize") and not tut["flags"].get("__organize_default"):
            tut["flags"]["organize"] = True
            tut["flags"]["__organize_default"] = True
        # 老的"整理一次桌面"任务并进新手任务了，没动过的就清掉
        d["tasks"] = [t for t in d["tasks"]
                      if not (t.get("name") == "整理一次桌面"
                              and not t.get("done") and not t.get("progress")
                              and not t.get("completions"))]
        d.setdefault("log", [])
        d.setdefault("history", [])
        d.setdefault("note_sections", [])
        d.setdefault("shop_sections", [])
        cinfo = d.setdefault("checkin", {})
        cinfo.setdefault("last", "")
        cinfo.setdefault("days", 0)
        cinfo.setdefault("streak", 0)
        if "rewards" not in cinfo:
            cinfo["rewards"] = [{"name": "", "qty": 5, "pct": 70, "fixed": False},
                                {"name": "", "qty": 15, "pct": 20, "fixed": False},
                                {"name": "", "qty": 30, "pct": 10, "fixed": False}]
        _fix_drops(cinfo["rewards"])
        d.setdefault("stats", {"completed": 0, "spent": 0})
        d.setdefault("goals", [])
        for g in d["goals"]:
            g.setdefault("id", _uid("g"))
            g.setdefault("title", "大目标")
            g.setdefault("profile", "")
            g.setdefault("deadline", "")
            g.setdefault("created", _now())
            g.setdefault("status", "active")
            g.setdefault("summary", "")
            g.setdefault("milestones", [])
            g.setdefault("last_adjust", "")
        ai_st = d.setdefault("ai", {})
        ai_st.setdefault("pending", [])
        ai_st.setdefault("last_adjust", "")
        for t in d["tasks"]:
            t.setdefault("reward", {"wallet": 0, "attrs": {}})
            t.setdefault("penalty", {})
            t.setdefault("due", "")
            t.setdefault("reset", "")
            t.setdefault("progress", 0)
            t.setdefault("done", False)
            t.setdefault("desc", "")
            t.setdefault("period", 1)
            t.setdefault("completions", 0)
            t.setdefault("goal_id", "")
            t.setdefault("source", "")
            t.setdefault("mode", "manual")          # manual 自判断 / timer 计时型
            t.setdefault("timer_minutes", 25)
            t.setdefault("timer_start", 0)
            if not isinstance(t.get("reward"), dict):
                t["reward"] = {"wallet": 0, "attrs": {}}
            t["reward"].setdefault("wallet", 0)
            t["reward"].setdefault("attrs", {})
            if not isinstance(t.get("penalty"), dict):
                t["penalty"] = {}
            t["penalty"].setdefault("attrs", {})
        for a in d["attributes"]:
            a.setdefault("desc", "")
            if "exp" not in a:                      # 老档案：value 当经验用
                a["exp"] = int(a.get("value", 0) or 0)
            a.pop("value", None)
            a["exp"] = max(0, int(a["exp"]))
        for item in d["log"]:
            item.setdefault("id", _uid("l"))
            item.setdefault("task", "")
        for s in d["shop"]:
            s.setdefault("effects", {})
            s.setdefault("random", {})
            s.setdefault("wallet", 0)
            s.setdefault("wallet_random", [])
            s.setdefault("drops", [])
            _fix_drops(s["drops"])
            s.setdefault("timer", False)
            s.setdefault("timer_minutes", 25)
            s.setdefault("category", "")
            s.setdefault("desc", "")
        for it in d["inventory"]:
            it.setdefault("effects", {})
            it.setdefault("random", {})
            it.setdefault("wallet", 0)
            it.setdefault("wallet_random", [])
            it.setdefault("drops", [])
            _fix_drops(it["drops"])
            it.setdefault("timer", False)
            it.setdefault("timer_minutes", 25)
            it.setdefault("timer_start", 0)
            it.setdefault("category", "")
            it.setdefault("qty", 1)
            it.setdefault("desc", "")
            it.setdefault("id", _uid("i"))
        for a in d["achievements"]:
            a.setdefault("id", _uid("h"))
            a.setdefault("desc", "")
            a.setdefault("claimed", False)
            a.setdefault("claimed_at", "")
            if "conditions" not in a:      # 老档案：单个条件
                a["conditions"] = [{
                    "kind": a.pop("kind", "task"),
                    "task_id": a.pop("task_id", ""),
                    "attr_name": a.pop("attr_name", ""),
                    "need": a.pop("need", 1),
                }]
            for cond in a["conditions"]:
                cond.setdefault("kind", "task")
                cond.setdefault("need", 1)
                cond.setdefault("task_id", "")
                cond.setdefault("attr_name", "")
                cond.setdefault("item_name", "")
            a.setdefault("reward", {"wallet": 0, "attrs": {}, "items": []})

        # 老档案补丁：新手任务全做完的，成就条件补成「完成所有新手任务」
        final = next((a for a in d["achievements"]
                      if a.get("name") == FINAL_ACHV_NAME), None)
        if final is not None and not final.get("conditions"):
            final["conditions"] = [{"kind": "tutorial",
                                    "need": len(TUTORIAL_QUESTS)}]

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ------------------------------------------------------------ 几个快捷属性
    @property
    def system(self) -> dict:
        return self.data["system"]

    @property
    def wallet(self) -> int:
        return int(self.data.get("wallet", 0))

    # ------------------------------------------------------------ 自动分配奖励
    def auto_reward(self) -> dict:
        """自动分配奖励的设定（任务端 / 成就端 + 各等级的具体奖励）。"""
        d = self.data.setdefault("auto_reward", _default_auto_reward())
        d.setdefault("task", False)
        d.setdefault("achv", False)
        levels = d.setdefault("levels", [])
        have = {lv.get("key") for lv in levels}
        for key, name in AUTO_REWARD_LEVELS:
            if key not in have:
                levels.append({"key": key, "name": name, "items": [],
                               "attrs": [], "wallet": [0, 0]})
        for lv in levels:
            lv.setdefault("key", _uid("lv"))
            lv.setdefault("name", "等级")
            lv.setdefault("items", [])
            lv.setdefault("attrs", [])
            lv.setdefault("wallet", [0, 0])
            lv.setdefault("attrs_fail", [])
            lv.setdefault("wallet_fail", [0, 0])
        return d

    def auto_reward_on(self, kind: str) -> bool:
        """kind: "task" / "achv"。"""
        return bool(self.auto_reward().get(kind))

    def set_auto_reward(self, kind: str, value: bool) -> None:
        if kind not in ("task", "achv"):
            return
        self.auto_reward()[kind] = bool(value)
        self.save()

    def auto_levels(self) -> list:
        return self.auto_reward().get("levels") or []

    def auto_level(self, key: str):
        for lv in self.auto_levels():
            if lv.get("key") == key:
                return lv
        return None

    def auto_level_options(self) -> list:
        return [(lv.get("key", ""), lv.get("name", ""))
                for lv in self.auto_levels()]

    def auto_level_name(self, key: str) -> str:
        lv = self.auto_level(key) or {}
        return lv.get("name") or ""

    def add_auto_level(self, name: str) -> dict:
        name = (name or "").strip()
        if not name:
            return {}
        lv = {"key": _uid("lv"), "name": name, "items": [], "attrs": [],
              "wallet": [0, 0]}
        self.auto_reward()["levels"].append(lv)
        self.save()
        return lv

    def del_auto_level(self, key: str) -> bool:
        levels = self.auto_levels()
        if len(levels) <= 1:
            return False
        keep = [lv for lv in levels if lv.get("key") != key]
        if len(keep) == len(levels):
            return False
        self.auto_reward()["levels"] = keep
        self.save()
        return True

    def update_auto_level(self, key: str, **fields) -> bool:
        lv = self.auto_level(key)
        if not lv:
            return False
        for k, v in fields.items():
            if k == "key":
                continue
            lv[k] = v
        self.save()
        return True

    @staticmethod
    def _range_pair(lo, hi) -> tuple:
        try:
            lo, hi = int(lo or 0), int(hi or 0)
        except Exception:
            lo = hi = 0
        if hi < lo:
            lo, hi = hi, lo
        return lo, hi

    def roll_auto_reward(self, key: str, fail: bool = False,
                         only: list | None = None) -> dict:
        """按等级摇一次：物品各自独立概率，属性/货币在区间里取随机数。

        fail=True 时用「失败」那一组区间（只扣属性和货币，不发物品）。
        only 给了属性白名单：只有名单里的属性才会被加/扣（None = 全部）。
        """
        lv = self.auto_level(key) or {}
        reward = {"wallet": 0, "attrs": {}, "items": []}
        wallet_range = lv.get("wallet_fail" if fail else "wallet") or [0, 0]
        attr_rows = lv.get("attrs_fail" if fail else "attrs") or []
        lo, hi = self._range_pair(*wallet_range)
        if lo or hi:
            reward["wallet"] = random.randint(lo, hi)
        allowed = None if only is None else {str(n) for n in only}
        # 名字写 "*" 的属性行 = 作用于「任务/成就上勾选的那些属性」，
        # 每个属性各自在区间里摇一个数（不给 only 时就作用于全部属性）
        all_attrs = [a["name"] for a in self.attributes()]
        for row in attr_rows:
            name = (row.get("name") or "").strip()
            if not name:
                continue
            lo, hi = self._range_pair(row.get("lo"), row.get("hi"))
            if lo == 0 and hi == 0:
                continue
            if name == "*":
                targets = (list(allowed) if allowed is not None
                           else list(all_attrs))
            else:
                if allowed is not None and name not in allowed:
                    continue
                targets = [name]
            for target in targets:
                delta = random.randint(lo, hi)
                if delta:
                    reward["attrs"][target] = (reward["attrs"].get(target, 0)
                                              + delta)
        if fail:
            return reward
        for row in lv.get("items") or []:
            name = (row.get("name") or "").strip()
            if not name:
                continue
            try:
                pct = float(row.get("pct", 0) or 0)
            except Exception:
                pct = 0.0
            if pct <= 0:
                continue
            if random.random() * 100.0 < pct:
                qty = max(1, int(row.get("qty", 1) or 1))
                reward["items"].append({"name": name, "qty": qty})
        return reward

    def task_reward(self, task: dict) -> dict:
        """任务这次该发什么：开了自动分配就按等级摇，否则用任务里存的。"""
        if self.auto_reward_on("task") and task.get("auto_level"):
            return self.roll_auto_reward(task["auto_level"],
                                         only=task.get("auto_attrs"))
        return task.get("reward") or {}

    def achievement_reward(self, ach: dict) -> dict:
        if self.auto_reward_on("achv") and ach.get("auto_level"):
            return self.roll_auto_reward(ach["auto_level"],
                                         only=ach.get("auto_attrs"))
        return ach.get("reward") or {}

    def _add_wallet(self, amount: int) -> int:
        """改货币：可以是负数（欠债），最低 -100。返回实际变化量。"""
        try:
            amount = int(amount or 0)
        except Exception:
            return 0
        before = self.wallet
        self.data["wallet"] = max(WALLET_MIN, before + amount)
        return self.wallet - before

    def spend(self, amount: int) -> bool:
        """花钱：最多花到 -100（欠债），再低就不够了。"""
        if self.wallet - amount < WALLET_MIN:
            return False
        self._add_wallet(-amount)
        self.data["stats"]["spent"] = self.data["stats"].get("spent", 0) + amount
        self.save()
        return True

    def earn(self, amount: int) -> None:
        self._add_wallet(amount)
        self.save()

    def log(self, text: str, task: str = "") -> str:
        entry = {"id": _uid("l"), "t": _now(), "text": text, "task": task}
        self.data["log"].insert(0, entry)
        del self.data["log"][120:]
        self.save()
        return entry["id"]

    # ------------------------------------------------------------ 历史记录
    def log_history(self, text: str, task: str = "") -> str:
        """永久流水（不截断）：记录页用它，按时间由新到老。"""
        entry = {"id": _uid("y"), "t": _now(), "text": text, "task": task}
        self.data.setdefault("history", []).insert(0, entry)
        self.save()
        return entry["id"]

    def history(self) -> list:
        return self.data.setdefault("history", [])

    def del_history(self, hid: str) -> None:
        self.data["history"] = [x for x in self.history()
                                if x.get("id") != hid]
        self.save()

    def drop_history(self, task: str) -> None:
        """撤销完成时，把这条任务最近的一条历史记录也删掉。"""
        hist = self.history()
        for i, entry in enumerate(hist):
            if entry.get("task") == task:
                hist.pop(i)
                return

    # ------------------------------------------------------------ 每日签到
    def checkin(self) -> dict:
        c = self.data.setdefault("checkin", {})
        c.setdefault("last", "")
        c.setdefault("days", 0)
        c.setdefault("streak", 0)
        c.setdefault("rewards", [])
        return c

    def checkin_rewards(self) -> list:
        return self.checkin()["rewards"]

    def set_checkin_rewards(self, rewards: list) -> None:
        self.checkin()["rewards"] = [dict(r) for r in rewards]
        self.save()

    def checkin_unlocked(self) -> bool:
        """签到要等新手任务里「签到」那一条做完才开放。"""
        target = None
        for i, q in enumerate(TUTORIAL_QUESTS):
            if q.get("key") == "checkin":
                target = i
                break
        if target is None:
            return True
        return self.tutorial_index() > target

    def checkin_done_today(self) -> bool:
        return self.checkin().get("last") == _today()

    def checkin_streak(self) -> int:
        return int(self.checkin().get("streak", 0) or 0)

    def grant_named_item(self, name: str, qty: int = 1) -> bool:
        """按商店里的同名物品原样发一份：效果、随机、掉落、计时都跟着走。"""
        name = (name or "").strip()
        if not name or qty <= 0:
            return False
        s = next((x for x in self.data["shop"] if x.get("name") == name), None)
        if s:
            self.add_inventory(s["name"], qty, s.get("effects") or {},
                               s.get("desc", ""), s.get("random") or {},
                               s.get("wallet", 0),
                               s.get("wallet_random") or [],
                               s.get("drops") or [],
                               s.get("timer") or False,
                               s.get("timer_minutes", 25),
                               s.get("category", ""),
                               s.get("cost", 0))
        else:
            self.add_inventory(name, qty)
        return True

    def do_checkin(self) -> tuple[bool, str]:
        """签到：按奖励表的概率抽一份（name 为空表示给货币）。"""
        if not self.checkin_unlocked():
            return False, "完成新手任务里「签到」那一条后才会解锁签到"
        c = self.checkin()
        if c.get("last") == _today():
            return False, "今天已经签过了，明天再来"
        rewards = [r for r in (c.get("rewards") or [])
                   if float(r.get("pct", 0) or 0) > 0]
        gained = "什么都没有"
        if rewards:
            weights = [max(0.01, float(r.get("pct", 0) or 0)) for r in rewards]
            pick = random.choices(rewards, weights=weights, k=1)[0]
            qty = max(1, int(pick.get("qty", 1) or 1))
            name = (pick.get("name") or "").strip()
            currency = self.data.get("system", {}).get("currency", "币")
            if name:
                self.grant_named_item(name, qty)
                gained = "「%s」×%d" % (name, qty)
            else:
                self._add_wallet(qty)
                gained = "%d %s" % (qty, currency)
        yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        if c.get("last") == yesterday:
            c["streak"] = int(c.get("streak", 0) or 0) + 1
        else:
            c["streak"] = 1
        c["last"] = _today()
        c["days"] = int(c.get("days", 0) or 0) + 1
        self.log("每日签到，获得 %s" % gained)
        self.log_history("签到：获得 %s" % gained)
        self.save()
        return True, gained

    def del_log(self, lid: str) -> None:
        self.data["log"] = [x for x in self.data["log"] if x.get("id") != lid]
        self.save()

    def clear_log(self) -> None:
        self.data["log"] = []
        self.save()

    # ------------------------------------------------------------ 属性（经验/等级）
    def attributes(self) -> list:
        return self.data["attributes"]

    def attr_by_name(self, name: str):
        for a in self.data["attributes"]:
            if a["name"] == name:
                return a
        return None

    def attr_view(self, attr: dict) -> dict:
        level, cur, need = level_info(int(attr.get("exp", 0)))
        return {"level": level, "exp": cur, "need": need,
                "total": int(attr.get("exp", 0))}

    def add_attribute(self, name: str, exp: int = 0, desc: str = "") -> bool:
        if not name or self.attr_by_name(name):
            return False
        self.data["attributes"].append(
            {"id": _uid("a"), "name": name, "exp": max(0, int(exp)), "desc": desc})
        self.save()
        return True

    def del_attribute(self, aid: str) -> None:
        self.data["attributes"] = [a for a in self.data["attributes"] if a["id"] != aid]
        self.save()

    def set_attribute(self, aid: str, exp: int, name: str | None = None,
                      desc: str | None = None) -> None:
        old_name = None
        for a in self.data["attributes"]:
            if a["id"] == aid:
                old_name = a.get("name")
                a["exp"] = max(0, int(exp))
                if name is not None and name:
                    a["name"] = name
                if desc is not None:
                    a["desc"] = desc
                break
        self.save()
        # 改了名字：任务/商店/背包/成就里引用旧名字的地方同步改掉
        if old_name and name and old_name != name.strip():
            self.rename_attribute(old_name, name.strip())

    def rename_attribute(self, old: str, new: str) -> int:
        """属性改名：任务奖励/惩罚、商店效果与随机区间、背包效果、成就条件里的旧名字一起改。

        返回改了多少处，方便给个提示。
        """
        old = (old or "").strip()
        new = (new or "").strip()
        if not old or not new or old == new:
            return 0
        changed = 0

        def swap(mapping) -> None:
            nonlocal changed
            if not isinstance(mapping, dict) or old not in mapping:
                return
            value = mapping.pop(old)
            if new in mapping:
                # 目标属性本来就有这一项：数值就相加，其它（区间）保留新的
                try:
                    if (isinstance(value, (int, float))
                            and isinstance(mapping[new], (int, float))):
                        mapping[new] = mapping[new] + value
                except Exception:
                    pass
            else:
                mapping[new] = value
            changed += 1

        for t in self.data.get("tasks", []):
            attrs = (t.get("reward") or {}).get("attrs") or {}
            swap(attrs.get("reward"))
            swap(attrs.get("penalty"))
        for s in self.data.get("shop", []):
            swap(s.get("effects"))
            swap(s.get("random"))
        for it in self.data.get("inventory", []):
            swap(it.get("effects"))
            swap(it.get("random"))
        for a in self.data.get("achievements", []):
            for cond in a.get("conditions") or []:
                if str(cond.get("kind")) == "attr" and \
                        str(cond.get("attr_name")) == old:
                    cond["attr_name"] = new
                    changed += 1
        if changed:
            self.save()
        return changed

    def bump_attribute(self, name: str, delta: int) -> None:
        """delta 是经验，可正可负；升层时写一条记录。"""
        a = self.attr_by_name(name)
        if a is None:
            if delta <= 0:
                return
            self.data["attributes"].append(
                {"id": _uid("a"), "name": name, "exp": int(delta),
                 "desc": "任务奖励自动创建"})
            self.save()
            return
        before = self.attr_view(a)["level"]
        a["exp"] = max(0, int(a.get("exp", 0)) + int(delta))
        after = self.attr_view(a)["level"]
        if after > before:
            self.log("属性「%s」升到第 %d 层" % (name, after))
            self.log_history("属性「%s」从第 %d 层升级为第 %d 层"
                             % (name, before, after))
        self.save()

    # ------------------------------------------------------------ 任务
    def tasks(self) -> list:
        return self.data["tasks"]

    def task_by_id(self, tid: str):
        for t in self.data["tasks"]:
            if t["id"] == tid:
                return t
        return None

    def add_task(self, name: str, kind: str = "daily", target: int = 1,
                 desc: str = "", reward: dict | None = None,
                 penalty: dict | None = None, due: str = "",
                 period: int = 1, mode: str = "manual",
                 timer_minutes: int = 25,
                 auto_level: str = "",
                 auto_attrs: list | None = None) -> dict:
        task = {
            "id": _uid("t"), "name": name, "desc": desc, "kind": kind,
            "target": max(1, int(target)), "progress": 0, "done": False,
            "reward": reward or {"wallet": 1, "attrs": {}},
            "penalty": penalty or {},
            "due": due, "period": max(1, int(period)),
            "mode": "timer" if mode == "timer" else "manual",
            "timer_minutes": max(1, int(timer_minutes or 25)),
            "timer_start": 0,
            "reset": _today() if kind == "daily" else "",
            "created": _now(),
        }
        if auto_level:
            task["auto_level"] = auto_level
        if auto_attrs is not None:
            task["auto_attrs"] = list(auto_attrs)
        self.data["tasks"].append(task)
        self.save()
        return task

    def update_task(self, tid: str, **fields) -> None:
        t = self.task_by_id(tid)
        if not t:
            return
        for k, v in fields.items():
            if k in ("id",):
                continue
            t[k] = v
        self.save()

    def del_task(self, tid: str) -> None:
        self.data["tasks"] = [t for t in self.data["tasks"] if t["id"] != tid]
        self.save()

    def _grant(self, reward: dict, count: bool = True) -> dict:
        """按奖励结算：货币 + 属性经验 + 物品（都支持随机区间）。"""
        amount = int(reward.get("wallet", 0) or 0)
        wr = reward.get("wallet_random") or []
        if len(wr) == 2:
            try:
                lo, hi = int(wr[0]), int(wr[1])
            except Exception:
                lo = hi = 0
            if hi < lo:
                lo, hi = hi, lo
            if hi > 0:
                amount += random.randint(max(0, lo), max(0, hi))
        if amount:
            self._add_wallet(amount)
        given = {}
        for name, delta in (reward.get("attrs") or {}).items():
            try:
                delta = int(delta)
            except Exception:
                continue
            if delta:
                given[name] = given.get(name, 0) + delta
        for name, rng in (reward.get("attrs_random") or {}).items():
            try:
                lo, hi = int(rng[0]), int(rng[1])
            except Exception:
                continue
            if hi < lo:
                lo, hi = hi, lo
            if hi > 0:
                value = random.randint(max(0, lo), max(0, hi))
                if value:
                    given[name] = given.get(name, 0) + value
        for name, delta in given.items():
            self.bump_attribute(name, delta)
        got_items = []
        # 奖励物品按「商店里现在的那件」结算：改了商店里的效果 / 计时，
        # 任务、成就、签到发出去的同名物品也跟着变（别用创建时的旧快照）。
        shop_now = {}
        for s in self.data.get("shop", []):
            key = (s.get("name") or "").strip()
            if key:
                shop_now[key] = s
        for it in (reward.get("items") or []):
            name = (it.get("name") or "").strip()
            qty = max(0, int(it.get("qty", 0) or 0))
            if not name or not qty:
                continue
            src = shop_now.get(name) or {}
            self.add_inventory(
                name, qty,
                src.get("effects") or it.get("effects") or {},
                src.get("desc") or it.get("desc", ""),
                src.get("random") or it.get("random") or {},
                src.get("wallet", it.get("wallet", 0)),
                src.get("wallet_random") or it.get("wallet_random") or [],
                src.get("drops") or it.get("drops") or [],
                src.get("timer") or it.get("timer") or False,
                src.get("timer_minutes", it.get("timer_minutes", 25)),
                src.get("category") or it.get("category", ""),
                src.get("cost", it.get("cost", 0)))
            got_items.append({"name": name, "qty": qty})
        self.data["stats"]["completed"] = (self.data["stats"].get("completed", 0)
                                           + (1 if count else 0))
        self.save()
        return {"wallet": amount, "attrs": given, "items": got_items}

    def _grant_summary(self, granted: dict) -> str:
        """把一次发放写成一行：+2 金币、学识+1 经验、一杯奶茶×1（英文版同理）"""
        parts = []
        wallet = int((granted or {}).get("wallet", 0) or 0)
        if wallet:
            currency = self.data.get("system", {}).get("currency", "币")
            parts.append("+%d %s" % (wallet, currency))
        exp_word = "exp" if i18n.is_english() else "经验"
        for name, delta in ((granted or {}).get("attrs") or {}).items():
            try:
                delta = int(delta)
            except Exception:
                continue
            if delta:
                parts.append("%s%+d %s" % (name, delta, exp_word))
        for it in (granted or {}).get("items") or []:
            parts.append("%s×%d" % (it.get("name", _t("物品")),
                                    int(it.get("qty", 1) or 1)))
        return (", " if i18n.is_english() else "、").join(parts)

    def complete(self, tid: str) -> bool:
        """把任务推进一步；达到目标就结算奖励。返回是否刚刚完成。"""
        t = self.task_by_id(tid)
        if not t or t["done"]:
            return False
        if t.get("kind") == "endless":
            # 无尽任务：点一次算一次，奖励也每次都发
            t["progress"] = int(t.get("progress", 0)) + 1
            t["completions"] = int(t.get("completions", 0)) + 1
            granted = self._grant(self.task_reward(t))
            lid = self.log("完成任务「%s」" % t["name"], task=tid)
            detail = self._grant_summary(granted)
            self.log_history("完成任务「%s」%s"
                             % (t["name"], ("：" + detail) if detail else ""),
                             task=tid)
            record = {"wallet": granted["wallet"],
                      "attrs": granted["attrs"],
                      "items": granted.get("items") or [],
                      "log_id": lid}
            # 每次发放都记一笔，撤销时可以一直退到 0 次
            t.setdefault("grants", []).append(record)
            t["last_grant"] = record
            self._add_settlement(t, "done", granted=record, log_id=lid)
            self.save()
            return True
        t["progress"] = int(t.get("progress", 0)) + 1
        if t["progress"] >= int(t.get("target", 1)):
            t["done"] = True
            t["progress"] = int(t["target"])
            t["completions"] = int(t.get("completions", 0)) + 1
            granted = self._grant(self.task_reward(t))
            lid = self.log("完成任务「%s」" % t["name"], task=tid)
            detail = self._grant_summary(granted)
            self.log_history("完成任务「%s」%s"
                             % (t["name"], ("：" + detail) if detail else ""),
                             task=tid)
            t["last_grant"] = {"wallet": granted["wallet"],
                               "attrs": granted["attrs"],
                               "items": granted.get("items") or [],
                               "log_id": lid}
            self._add_settlement(t, "done", granted=t["last_grant"], log_id=lid)
            self.save()
            return True
        self.save()
        return False

    def _revert_grant(self, t: dict, grant: dict) -> None:
        """把一次发放退回去（货币、经验、物品、动态）。"""
        wallet = int(grant.get("wallet", 0) or 0)
        if wallet:
            self._add_wallet(-wallet)
        for name, delta in (grant.get("attrs") or {}).items():
            self.bump_attribute(name, -int(delta))
        for it in (grant.get("items") or []):
            self.add_inventory(it.get("name", ""), -int(it.get("qty", 0)))
        lid = grant.get("log_id")
        if lid:
            self.data["log"] = [x for x in self.data["log"]
                                if x.get("id") != lid]
        self.data["stats"]["completed"] = max(
            0, self.data["stats"].get("completed", 0) - 1)

    def undo(self, tid: str) -> bool:
        """撤销：退回奖励（货币/经验/物品）并删掉那次完成留下的动态。"""
        t = self.task_by_id(tid)
        if not t:
            return False
        if t.get("kind") == "endless":
            if int(t.get("progress", 0)) <= 0:
                return False
            grants = t.get("grants") or []
            grant = None
            if grants:
                grant = grants.pop()
            elif t.get("last_grant"):
                grant = t.pop("last_grant", None)
            else:
                # 老数据没有发放记录：按当前奖励估一笔，至少把次数和钱退回去
                reward = t.get("reward") or {}
                grant = {"wallet": int(reward.get("wallet", 0) or 0),
                         "attrs": reward.get("attrs") or {},
                         "items": reward.get("items") or [],
                         "log_id": ""}
            if grant:
                self._revert_grant(t, grant)
            t["last_grant"] = grants[-1] if grants else None
            if not grants:
                t.pop("last_grant", None)
            t["progress"] = max(0, int(t.get("progress", 0)) - 1)
            t["completions"] = max(0, int(t.get("completions", 0)) - 1)
            self.drop_history(tid)
            self.save()
            return True
        if t.get("done"):
            grant = t.pop("last_grant", None)
            if grant:
                self._revert_grant(t, grant)
            self.drop_history(tid)
            t["done"] = False
            t.pop("failed", None)
            t["completions"] = max(0, int(t.get("completions", 0)) - 1)
            t["progress"] = max(0, int(t["target"]) - 1)
            self.save()
            return True
        t["progress"] = max(0, int(t.get("progress", 0)) - 1)
        self.save()
        return False

    def give_up(self, tid: str) -> str:
        """主动放弃/判定失败：按 penalty 扣属性经验（记录里写明扣了什么）。"""
        t = self.task_by_id(tid)
        if not t or t["done"]:
            return ""
        applied = self._apply_penalty(t)
        t["done"] = True
        t["failed"] = True
        detail = self._penalty_text(t, applied)
        tail = ("：" + detail) if detail else ""
        self.log("任务「%s」失败了%s" % (t["name"], tail), task=tid)
        self.log_history("任务「%s」失败了%s" % (t["name"], tail), task=tid)
        self._add_settlement(t, "failed", penalty=applied)
        self.save()
        return "任务失败" + ("，已扣：" + detail if detail else "")

    def _attr_exp(self, name: str) -> int:
        a = self.attr_by_name(name)
        return int(a.get("exp", 0)) if a else 0

    def _apply_penalty(self, task: dict) -> dict:
        """扣一次惩罚，返回**实际扣掉**的东西（经验有下限 0，所以记实际变化）。"""
        # 开了自动分配奖励：失败按等级里的「失败区间」随机扣
        if self.auto_reward_on("task") and task.get("auto_level"):
            rolled = self.roll_auto_reward(task["auto_level"], fail=True,
                                           only=task.get("auto_attrs"))
            applied = {"wallet": 0, "attrs": {}}
            want = int(rolled.get("wallet", 0) or 0)
            if want:
                applied["wallet"] = self._add_wallet(want)
            for name, delta in (rolled.get("attrs") or {}).items():
                before = self._attr_exp(name)
                self.bump_attribute(name, delta)
                actual = self._attr_exp(name) - before
                if actual:
                    applied["attrs"][name] = actual
            task["last_penalty"] = applied
            self.save()
            return applied
        applied = {"wallet": 0, "attrs": {}}
        for name, delta in (task.get("penalty") or {}).get("attrs", {}).items():
            try:
                delta = int(delta)
            except Exception:
                continue
            if delta:
                before = self._attr_exp(name)
                self.bump_attribute(name, delta)   # delta 本身是负数
                actual = self._attr_exp(name) - before
                if actual:
                    applied["attrs"][name] = applied["attrs"].get(name, 0) + actual
        task["last_penalty"] = applied
        self.save()
        return applied

    def _penalty_summary(self, penalty: dict) -> str:
        """把一次惩罚写成一行：精神-2 经验、-3 灵石。"""
        parts = []
        exp_word = "exp" if i18n.is_english() else "经验"
        for name, delta in (penalty or {}).get("attrs", {}).items():
            try:
                delta = int(delta)
            except Exception:
                continue
            if delta:
                parts.append("%s%+d %s" % (name, delta, exp_word))
        wallet = int((penalty or {}).get("wallet", 0) or 0)
        if wallet:
            currency = self.data.get("system", {}).get("currency", "币")
            parts.insert(0, "%+d %s" % (wallet, currency))
        return (", " if i18n.is_english() else "、").join(parts)

    def _penalty_text(self, task: dict, applied: dict) -> str:
        """惩罚的一行说明；经验已经到底没扣动时给一句提示，别让记录看起来像没生效。"""
        detail = self._penalty_summary(applied)
        if detail:
            return detail
        nominal = (task.get("penalty") or {}).get("attrs") or {}
        try:
            wanted = any(int(v or 0) for v in nominal.values())
        except Exception:
            wanted = False
        if wanted or task.get("auto_level"):
            return "经验已经到底，这次没扣动"
        return ""

    # ------------------------------------------------------------ 最近结算
    def settlements(self, n: int = 10) -> list:
        """最近几次任务结算（新的在前）：完成或失败都算。"""
        rows = [e for e in (self.data.get("settlements") or [])
                if not e.get("reverted")]
        return list(reversed(rows))[:max(1, int(n))]

    def _add_settlement(self, task: dict, kind: str, granted: dict | None = None,
                        penalty: dict | None = None, log_id: str = "") -> dict:
        entries = self.data.setdefault("settlements", [])
        entry = {"id": _uid("s"), "task": task.get("id", ""),
                 "name": task.get("name", ""), "at": _now(), "kind": kind,
                 "granted": granted or {}, "penalty": penalty or {},
                 "log_id": log_id, "reverted": False}
        entries.append(entry)
        if len(entries) > 60:                 # 留一点历史，不要无限涨
            del entries[:len(entries) - 60]
        self.save()
        return entry

    def _settlement_by_id(self, sid: str):
        for e in self.data.get("settlements") or []:
            if e.get("id") == sid:
                return e
        return None

    def _revert_penalty(self, penalty: dict) -> None:
        """把扣过的惩罚还回去（惩罚是负数，取反即可）。"""
        wallet = int((penalty or {}).get("wallet", 0) or 0)
        if wallet:
            self._add_wallet(-wallet)
        for name, delta in ((penalty or {}).get("attrs") or {}).items():
            self.bump_attribute(name, -int(delta))

    def resettle(self, sid: str, mode: str) -> str:
        """改一次最近的结算。

        mode:
            "undo"   只撤销（奖励退回 / 惩罚还回），任务回到未完成
            "done"   改成「完成」：先撤回原效果，再按完成发奖励
            "failed" 改成「未完成」：先撤回原效果，再扣惩罚
        返回一句给人看的结果，空字符串表示没做成。
        """
        entry = self._settlement_by_id(sid)
        if entry is None or entry.get("reverted"):
            return ""
        task = self.task_by_id(entry.get("task", ""))
        was = entry.get("kind", "done")
        # 1) 撤掉原来那次的账
        if was == "done":
            self._revert_grant(task or {}, entry.get("granted") or {})
        else:
            self._revert_penalty(entry.get("penalty") or {})

        if mode == "undo" or task is None:
            if task is not None:
                task["done"] = False
                task.pop("failed", None)
                if was == "done":
                    task["completions"] = max(0, int(task.get("completions", 0)) - 1)
            entry["reverted"] = True
            self.log("撤销了「%s」的一次结算" % entry.get("name", ""))
            self.save()
            return "已撤销：%s" % entry.get("name", "")

        if mode == "done":
            task["done"] = True
            task.pop("failed", None)
            task["progress"] = max(1, int(task.get("target", 1) or 1))
            task["completions"] = int(task.get("completions", 0)) + 1
            granted = self._grant(self.task_reward(task))
            detail = self._grant_summary(granted)
            lid = self.log("任务「%s」补记为完成%s"
                           % (task.get("name", ""),
                              ("：" + detail) if detail else ""), task=task["id"])
            self.log_history("任务「%s」补记为完成%s"
                             % (task.get("name", ""),
                                ("：" + detail) if detail else ""), task=task["id"])
            entry.update({"kind": "done", "granted": granted, "penalty": {},
                          "log_id": lid, "reverted": False, "at": _now()})
            self.save()
            return "已改为完成：%s" % (detail or "没有奖励")

        # mode == "failed"
        task["done"] = True
        task["failed"] = True
        applied = self._apply_penalty(task)
        detail = self._penalty_text(task, applied)
        self.log("任务「%s」改记为未完成%s"
                 % (task.get("name", ""), ("：" + detail) if detail else ""),
                 task=task["id"])
        self.log_history("任务「%s」改记为未完成%s"
                         % (task.get("name", ""), ("：" + detail) if detail else ""),
                         task=task["id"])
        entry.update({"kind": "failed", "granted": {}, "penalty": applied,
                      "reverted": False, "at": _now()})
        self.save()
        return "已改为未完成：%s" % (detail or "没有惩罚")

    # ------------------------------------------------------------ 每日 / 限时
    def refresh_daily(self) -> int:
        """没有设置截止时间的每日任务：按自然日清零。"""
        today = _today()
        n = 0
        for t in self.data["tasks"]:
            if (t.get("kind") == "daily" and not t.get("due")
                    and t.get("reset") != today):
                t["reset"] = today
                t["progress"] = 0
                t["done"] = False
                t.pop("failed", None)
                n += 1
        if n:
            self.save()
        return n

    def check_cycles(self) -> int:
        """有截止时间的每日任务：到点就开新一轮，上一轮没做完的先扣经验。"""
        now = dt.datetime.now()
        changed = 0
        for t in self.data["tasks"]:
            if t.get("kind") != "daily" or not t.get("due"):
                continue
            period = max(1, int(t.get("period", 1) or 1))
            try:
                due = dt.datetime.strptime(t["due"], "%Y-%m-%d %H:%M")
            except Exception:
                continue
            guard = 0
            while now >= due and guard < 30:
                guard += 1
                if not t.get("done"):
                    applied = self._apply_penalty(t)
                    detail = self._penalty_text(t, applied)
                    tail = ("：" + detail) if detail else ""
                    # 每一轮没完成都单独写进「记录」（带上是哪一天），
                    # 概览的「最近完成」只显示真正完成的，不会因此刷屏
                    day = due.strftime("%m-%d")
                    self.log("「%s」%s 这一轮没完成，扣%s"
                             % (t["name"], day, detail or "惩罚"), task=t["id"])
                    self.log_history("「%s」%s 这一轮没完成，扣%s"
                                     % (t["name"], day, detail or "惩罚"),
                                     task=t["id"])
                    self._add_settlement(t, "failed", penalty=applied)
                t["progress"] = 0
                t["done"] = False
                t.pop("failed", None)
                t.pop("last_grant", None)
                due = due + dt.timedelta(days=period)
                t["due"] = due.strftime("%Y-%m-%d %H:%M")
                changed += 1
        if changed:
            self.save()
        return changed

    def check_expired(self) -> int:
        """限时任务到点：没做完的扣一次属性，然后把这条任务从列表里删掉（记录留着）。"""
        now = dt.datetime.now()
        n = 0
        keep = []
        for t in self.data["tasks"]:
            if t.get("kind") != "timed" or not t.get("due"):
                keep.append(t)
                continue
            try:
                due = dt.datetime.strptime(t["due"], "%Y-%m-%d %H:%M")
            except Exception:
                keep.append(t)
                continue
            if now <= due:
                keep.append(t)
                continue
            if not t.get("done"):
                applied = self._apply_penalty(t)
                detail = self._penalty_text(t, applied)
                tail = ("：" + detail) if detail else ""
                self.log("限时任务「%s」已过期%s" % (t["name"], tail))
                self.log_history("限时任务「%s」过期未完成，已扣%s"
                                 % (t["name"], detail or "惩罚"))
                self._add_settlement(t, "failed", penalty=applied)
            else:
                self.log_history("限时任务「%s」已到期，移出任务列表" % t["name"])
            n += 1
        if n:
            self.data["tasks"] = keep
            self.save()
        return n

    # ------------------------------------------------------------ 商店
    def shop(self) -> list:
        return self.data["shop"]

    def add_shop_item(self, name: str, cost: int, desc: str = "",
                      effects: dict | None = None,
                      random_range: dict | None = None,
                      wallet: int = 0,
                      wallet_random: list | None = None,
                      drops: list | None = None,
                      use_timer: bool = False,
                      timer_minutes: int = 25,
                      category: str = "") -> None:
        self.data["shop"].append({"id": _uid("s"), "name": name,
                                  "cost": max(0, int(cost)), "desc": desc,
                                  "category": category or "",
                                  "effects": effects or {},
                                  "random": random_range or {},
                                  "wallet": max(0, int(wallet or 0)),
                                  "wallet_random": list(wallet_random or []),
                                  "drops": [dict(d) for d in (drops or [])],
                                  "timer": bool(use_timer),
                                  "timer_minutes": max(1, int(timer_minutes or 25))})
        self.save()

    def update_shop_item(self, sid: str, name=None, cost=None, desc=None,
                         effects=None, random_range=None, wallet=None,
                         wallet_random=None, drops=None, use_timer=None,
                         timer_minutes=None, category=None) -> None:
        for s in self.data["shop"]:
            if s["id"] == sid:
                if name:
                    s["name"] = name
                if cost is not None:
                    s["cost"] = max(0, int(cost))
                if desc is not None:
                    s["desc"] = desc
                if effects is not None:
                    s["effects"] = effects
                if random_range is not None:
                    s["random"] = random_range
                if wallet is not None:
                    s["wallet"] = max(0, int(wallet))
                if wallet_random is not None:
                    s["wallet_random"] = list(wallet_random)
                if drops is not None:
                    s["drops"] = [dict(d) for d in drops]
                if use_timer is not None:
                    s["timer"] = bool(use_timer)
                if timer_minutes is not None:
                    s["timer_minutes"] = max(1, int(timer_minutes))
                if category is not None:
                    s["category"] = category
                self._sync_inventory_item(s)
                break
        self.save()

    def _sync_inventory_item(self, s: dict) -> None:
        """商店里的物品改过之后，背包里同名物品也跟着更新（保留数量和计时进度）。"""
        name = (s.get("name") or "").strip()
        if not name:
            return
        for it in self.data.get("inventory", []):
            if (it.get("name") or "") != name:
                continue
            it["effects"] = dict(s.get("effects") or {})
            it["random"] = dict(s.get("random") or {})
            it["wallet"] = max(0, int(s.get("wallet", 0) or 0))
            it["wallet_random"] = list(s.get("wallet_random") or [])
            it["drops"] = [dict(d) for d in (s.get("drops") or [])]
            it["timer"] = bool(s.get("timer"))
            it["timer_minutes"] = max(1, int(s.get("timer_minutes", 25) or 25))
            it["category"] = s.get("category", "") or ""
            it["desc"] = s.get("desc", "") or ""
            it["cost"] = max(0, int(s.get("cost", 0) or 0))

    def del_shop_item(self, sid: str) -> None:
        self.data["shop"] = [s for s in self.data["shop"] if s["id"] != sid]
        self.save()

    def shop_categories(self) -> list:
        """商品分类：存在档案里，第一次用的时候给内置的四个。"""
        cur = self.data.get("shop_sections")
        if not isinstance(cur, list) or not cur:
            cur = list(ITEM_CATEGORIES)
            self.data["shop_sections"] = cur
        out = []
        for name in cur:
            text = _canon_category(name)
            if text and text not in out:
                out.append(text)
        return out

    def add_shop_section(self, name: str) -> bool:
        name = (name or "").strip()
        if not name or name in self.shop_categories():
            return False
        sections = self.shop_categories()
        sections.append(name)
        self.data["shop_sections"] = sections
        self.save()
        return True

    def rename_shop_section(self, old: str, new: str) -> bool:
        old = (old or "").strip()
        new = (new or "").strip()
        if not old or not new or old == new:
            return False
        sections = self.shop_categories()
        if old not in sections or new in sections:
            return False
        sections[sections.index(old)] = new
        self.data["shop_sections"] = sections
        for s in self.data["shop"]:
            if (s.get("category") or "") == old:
                s["category"] = new
        self.save()
        return True

    def del_shop_section(self, name: str) -> bool:
        name = (name or "").strip()
        sections = self.shop_categories()
        if name not in sections or len(sections) <= 1:
            return False
        sections.remove(name)
        self.data["shop_sections"] = sections
        for s in self.data["shop"]:
            if (s.get("category") or "") == name:
                s["category"] = sections[0]
        self.save()
        return True

    def shop_by_id(self, sid: str):
        for s in self.data["shop"]:
            if s["id"] == sid:
                return s
        return None

    def buy(self, sid: str) -> tuple[bool, str]:
        s = self.shop_by_id(sid)
        if not s:
            return False, "没有这个商品"
        cost = int(s.get("cost", 0))
        if self.wallet - cost < WALLET_MIN:
            return False, "余额不足：最多只能透支到 %d，还差 %d" % (
                WALLET_MIN, cost + WALLET_MIN - self.wallet)
        self._add_wallet(-cost)
        self.data["stats"]["spent"] = self.data["stats"].get("spent", 0) + cost
        self.add_inventory(s["name"], 1, s.get("effects") or {}, s.get("desc", ""),
                           s.get("random") or {}, s.get("wallet", 0),
                           s.get("wallet_random") or [], s.get("drops") or [],
                           s.get("timer") or False, s.get("timer_minutes", 25),
                           s.get("category", ""), cost)
        self.log("兑换「%s」，花费 %d" % (s["name"], cost))
        self.log_history("兑换「%s」，花费 %d" % (s["name"], cost))
        self.save()
        if i18n.is_english():
            return True, "Redeemed «%s» — added to your items." % s["name"]
        return True, "已兑换「%s」，放进物品栏了" % s["name"]

    # ------------------------------------------------------------ 物品栏
    def inventory(self) -> list:
        return self.data["inventory"]

    def inventory_by_id(self, iid: str):
        for it in self.data["inventory"]:
            if it["id"] == iid:
                return it
        return None

    def add_inventory(self, name: str, qty: int = 1, effects: dict | None = None,
                      desc: str = "", random_range: dict | None = None,
                      wallet: int = 0,
                      wallet_random: list | None = None,
                      drops: list | None = None,
                      use_timer: bool = False,
                      timer_minutes: int = 25,
                      category: str = "",
                      cost: int = 0) -> None:
        """加物品，同名的合并；qty 为负就当扣掉。"""
        name = (name or "").strip()
        if not name or not qty:
            return
        for it in list(self.data["inventory"]):
            if it["name"] == name:
                it["qty"] = int(it.get("qty", 0)) + int(qty)
                if qty > 0 and effects:
                    it["effects"] = effects
                if qty > 0 and random_range:
                    it["random"] = random_range
                if qty > 0 and wallet:
                    it["wallet"] = max(0, int(wallet))
                if qty > 0 and wallet_random:
                    it["wallet_random"] = list(wallet_random)
                if qty > 0 and drops:
                    it["drops"] = [dict(d) for d in drops]
                if qty > 0 and use_timer:
                    it["timer"] = True
                    it["timer_minutes"] = max(1, int(timer_minutes or 25))
                if qty > 0 and category:
                    it["category"] = category
                if qty > 0 and cost:
                    it["cost"] = max(0, int(cost))
                if it["qty"] <= 0:
                    self.data["inventory"].remove(it)
                self.save()
                return
        if qty > 0:
            self.data["inventory"].append(
                {"id": _uid("i"), "name": name, "qty": int(qty),
                 "effects": effects or {}, "random": random_range or {},
                 "wallet": max(0, int(wallet or 0)),
                 "wallet_random": list(wallet_random or []),
                 "drops": [dict(d) for d in (drops or [])],
                 "timer": bool(use_timer),
                 "timer_minutes": max(1, int(timer_minutes or 25)),
                 "timer_start": 0,
                 "category": category or "",
                 "cost": max(0, int(cost or 0)),
                 "desc": desc or ""})
            self.save()

    def item_cost(self, item: dict) -> int:
        """这个物品按商店售价算多少钱（找不到商店同款就用记录里的）。"""
        if item.get("cost"):
            return max(0, int(item.get("cost") or 0))
        name = (item.get("name") or "").strip()
        for s in self.data["shop"]:
            if s.get("name") == name:
                return max(0, int(s.get("cost", 0) or 0))
        return 0

    def recycle_price(self, item: dict) -> int:
        """回收价：商店售价的七折，不足 1 按 1 算。"""
        cost = self.item_cost(item)
        if cost <= 0:
            return 1
        return max(1, int(math.ceil(cost * 0.7 - 1e-9)))

    def recycle_item(self, iid: str, qty: int = 1) -> tuple[bool, str]:
        it = self.inventory_by_id(iid)
        if not it:
            return False, "没有这个物品"
        have = int(it.get("qty", 0))
        if have <= 0:
            return False, "已经用完了"
        if float(it.get("timer_start", 0) or 0) > 0:
            return False, "这个物品还在计时，先结算再回收"
        amount = min(max(1, int(qty)), have)
        gained = self.recycle_price(it) * amount
        it["qty"] = have - amount
        removed = it["qty"] <= 0
        if removed:
            self.data["inventory"].remove(it)
        self._add_wallet(gained)
        currency = self.data.get("system", {}).get("currency", "币")
        self.log("回收「%s」×%d，得到 %d %s" % (it["name"], amount, gained, currency))
        self.log_history("回收「%s」×%d，得到 %d %s"
                         % (it["name"], amount, gained, currency))
        self.save()
        return True, "回收「%s」×%d，得到 %d %s" % (it["name"], amount, gained,
                                                    currency)

    def use_item(self, iid: str) -> tuple[bool, str]:
        it = self.inventory_by_id(iid)
        if not it:
            return False, "没有这个物品"
        if int(it.get("qty", 0)) <= 0:
            return False, "已经用完了"
        if float(it.get("timer_start", 0) or 0) > 0:
            return False, "这个物品还在计时"
        effects = it.get("effects") or {}
        parts = []
        fixed_wallet = max(0, int(it.get("wallet", 0) or 0))
        if fixed_wallet:
            self._add_wallet(fixed_wallet)
            parts.append("%+d %s" % (fixed_wallet,
                                     self.data.get("system", {}).get("currency", "币")))
        wr = it.get("wallet_random") or []
        if len(wr) == 2:
            try:
                lo, hi = int(wr[0]), int(wr[1])
            except Exception:
                lo = hi = 0
            if hi < lo:
                lo, hi = hi, lo
            if hi > 0:
                amount = random.randint(max(0, lo), max(0, hi))
                if amount:
                    self._add_wallet(amount)
                    if i18n.is_english():
                        parts.append("%+d %s (random %d~%d)" % (
                            amount,
                            self.data.get("system", {}).get("currency", "Coins"),
                            lo, hi))
                    else:
                        parts.append("%+d %s（随机 %d~%d）" % (
                            amount,
                            self.data.get("system", {}).get("currency", "币"),
                            lo, hi))
        for name, delta in effects.items():
            try:
                delta = int(delta)
            except Exception:
                continue
            if delta:
                self.bump_attribute(name, delta)
                parts.append(("%s%+d exp" if i18n.is_english()
                              else "%s%+d 经验") % (name, delta))
        # 随机掉落：按概率抽一件
        drops = it.get("drops") or []
        if drops:
            weights = [max(0.01, float(d.get("pct", 0) or 0)) for d in drops]
            if sum(weights) > 0:
                pick = random.choices(drops, weights=weights, k=1)[0]
                drop_name = (pick.get("name") or "").strip()
                drop_qty = max(1, int(pick.get("qty", 1) or 1))
                if drop_name:
                    self.add_inventory(drop_name, drop_qty)
                    parts.append(("Got «%s»×%d" if i18n.is_english()
                                  else "获得了「%s」×%d") % (drop_name, drop_qty))
        # 随机物品：每次用的时候在上下限之间摇一个数
        for name, rng in (it.get("random") or {}).items():
            try:
                lo, hi = int(rng[0]), int(rng[1])
            except Exception:
                continue
            if hi < lo:
                lo, hi = hi, lo
            if hi <= 0 and lo <= 0:
                continue
            value = random.randint(max(0, lo), max(0, hi))
            if value:
                self.bump_attribute(name, value)
                parts.append(("%s%+d exp (random %d~%d)" if i18n.is_english()
                              else "%s%+d 经验（随机 %d~%d）")
                             % (name, value, lo, hi))
        it["qty"] = int(it["qty"]) - 1
        if it["qty"] <= 0:
            self.data["inventory"].remove(it)
        usage = self.data.setdefault("usage", {})
        usage[it["name"]] = int(usage.get(it["name"], 0)) + 1
        self.log("使用「%s」" % it["name"])
        self.log_history("使用「%s」%s" % (
            it["name"], ("：" + "、".join(parts)) if parts else ""))
        self.save()
        if i18n.is_english():
            return True, "Used «%s»%s" % (
                it["name"], (": " + ", ".join(parts)) if parts else "")
        return True, "已使用「%s」%s" % (it["name"],
                                        ("：" + "、".join(parts)) if parts else "")

    def del_inventory(self, iid: str) -> None:
        self.data["inventory"] = [it for it in self.data["inventory"]
                                  if it["id"] != iid]
        self.save()


    # ------------------------------------------------------------ 成就
    def achievements(self) -> list:
        return self.data["achievements"]

    def achievement_by_id(self, aid: str):
        for a in self.data["achievements"]:
            if a["id"] == aid:
                return a
        return None

    def add_achievement(self, name: str, desc: str = "",
                        conditions: list | None = None,
                        reward: dict | None = None,
                        auto_level: str = "",
                        auto_attrs: list | None = None) -> dict:
        ach = {"id": _uid("h"), "name": name, "desc": desc,
               "conditions": [dict(c) for c in (conditions or [])],
               "reward": reward or {"wallet": 0, "attrs": {}, "items": []},
               "claimed": False, "claimed_at": ""}
        if auto_level:
            ach["auto_level"] = auto_level
        if auto_attrs is not None:
            ach["auto_attrs"] = list(auto_attrs)
        self.data["achievements"].append(ach)
        self.save()
        return ach

    def update_achievement(self, aid: str, **fields) -> None:
        ach = self.achievement_by_id(aid)
        if not ach:
            return
        for k, v in fields.items():
            if k in ("id",):
                continue
            ach[k] = v
        self.save()

    def del_achievement(self, aid: str) -> None:
        self.data["achievements"] = [a for a in self.data["achievements"]
                                     if a["id"] != aid]
        self.save()

    def condition_progress(self, cond: dict) -> tuple:
        """单条条件：(当前值, 目标值, 是否满足)。"""
        kind = cond.get("kind", "task")
        need = max(1, int(cond.get("need", 1) or 1))
        if kind == "task":
            task = self.task_by_id(cond.get("task_id", ""))
            if not task:
                return 0, need, False
            cur = int(task.get("completions", 0))
        elif kind == "attr":
            attr = self.attr_by_name(cond.get("attr_name", ""))
            if not attr:
                return 0, need, False
            cur = self.attr_view(attr)["level"]
        elif kind == "item":
            name = cond.get("item_name", "")
            cur = int(self.data.get("usage", {}).get(name, 0))
            return cur, need, cur >= need
        elif kind == "tutorial":
            cur = self.tutorial_index()
            return cur, need, cur >= need
        elif kind == "wallet":
            # 货币数：负数按 0 算（欠债不算"攒够钱"）
            cur = max(0, self.wallet)
            return cur, need, cur >= need
        elif kind == "today":
            cur = sum(1 for t in self.tasks() if t.get("done"))
            return cur, need, cur >= need
        else:  # total = 累计完成数
            cur = int(self.data["stats"].get("completed", 0))
        return cur, need, cur >= need

    def achievement_progress(self, ach: dict) -> list:
        """每条条件一项：[{cond, cur, need, ok}]，全部 ok 才算达成。"""
        out = []
        for cond in ach.get("conditions") or []:
            cur, need, ok = self.condition_progress(cond)
            out.append({"cond": cond, "cur": cur, "need": need, "ok": ok})
        return out

    def achievement_met(self, ach: dict) -> bool:
        # 已经确认/领取过的成就，本身就是已达成（老档案里条件可能被改过）
        if ach.get("claimed"):
            return True
        rows = ach.get("conditions") or []
        if not rows:
            return False
        return all(r["ok"] for r in self.achievement_progress(ach))

    def claim_achievement(self, aid: str) -> tuple[bool, str]:
        ach = self.achievement_by_id(aid)
        if not ach:
            return False, "没有这个成就"
        if ach.get("claimed"):
            return False, "已经达成过了"
        if not self.achievement_met(ach):
            done = sum(1 for r in self.achievement_progress(ach) if r["ok"])
            return False, "还没达成（条件满足 %d/%d）" % (done, len(ach["conditions"]))
        ach["claimed"] = True
        ach["claimed_at"] = _now()
        granted = self._grant(self.achievement_reward(ach), count=False)
        ach["granted"] = granted
        # 记录里带上这次实际拿到的奖励（以前只写"达成成就「XX」"，回看不到给了什么）
        detail = self._grant_summary(granted)
        tail = ("：" + detail) if detail else ""
        self.log("达成成就「%s」%s" % (ach["name"], tail))
        self.log_history("达成成就「%s」%s" % (ach["name"], tail))
        self.save()
        return True, "成就达成：「%s」" % ach["name"]

    def move(self, collection: str, item_id: str, new_index: int) -> bool:
        """把某个列表里的条目挪到新位置（任务/商店/物品/属性/成就通用）。"""
        seq = self.data.get(collection)
        if not isinstance(seq, list):
            return False
        idx = None
        for i, item in enumerate(seq):
            if item.get("id") == item_id:
                idx = i
                break
        if idx is None:
            return False
        target = max(0, min(len(seq) - 1, int(new_index)))
        if target == idx:
            return False
        entry = seq.pop(idx)
        seq.insert(target, entry)
        self.save()
        return True

    # ------------------------------------------------------------ 新手任务
    def tutorial(self) -> dict:
        tut = self.data.setdefault("tutorial", {"stage": 0, "flags": {}})
        tut.setdefault("stage", 0)
        tut.setdefault("flags", {})
        return tut

    def tutorial_index(self) -> int:
        """当前进行到第几条（0 起；全做完等于总数）。"""
        return max(0, min(len(TUTORIAL_QUESTS), int(self.tutorial().get("stage", 0))))

    def tutorial_current(self):
        i = self.tutorial_index()
        return TUTORIAL_QUESTS[i] if i < len(TUTORIAL_QUESTS) else None

    def tutorial_flags(self) -> dict:
        return self.tutorial().setdefault("flags", {})

    def tutorial_done(self, key: str) -> bool:
        return bool(self.tutorial_flags().get(key))

    def feature_unlocked(self, feature: str) -> bool:
        """某个功能是否已经随新手任务解锁。"""
        key = FEATURE_UNLOCK.get(feature)
        if not key:
            return True
        stage = self.tutorial_index()
        for i, q in enumerate(TUTORIAL_QUESTS):
            if q["key"] == key:
                return stage >= i
        return True

    def feature_locked_text(self, feature: str) -> str:
        key = FEATURE_UNLOCK.get(feature)
        for i, q in enumerate(TUTORIAL_QUESTS):
            if q["key"] == key:
                if i18n.is_english():
                    return "Finish tutorial «%s» to unlock" % _t(q["title"])
                return "完成新手任务「%s」后解锁" % q["title"]
        return _t("还没有解锁")

    def mark_tutorial(self, key: str) -> bool:
        """记录"做了这件事"，只对当前进行中的那条生效。"""
        cur = self.tutorial_current()
        if not cur or cur["key"] != key:
            return False
        if self.tutorial_done(key):
            return False
        self.tutorial_flags()[key] = True
        self.save()
        return True

    def tutorial_ready(self) -> bool:
        cur = self.tutorial_current()
        return bool(cur and self.tutorial_done(cur["key"]))

    def tutorial_skip(self) -> bool:
        """「我是老手，直接跳过」：一次性把新手任务全部标记完成（不发终章成就）。"""
        tut = self.tutorial()
        if int(tut.get("stage", 0)) >= len(TUTORIAL_QUESTS):
            return False
        tut["stage"] = len(TUTORIAL_QUESTS)
        flags = tut.setdefault("flags", {})
        for q in TUTORIAL_QUESTS:
            flags[q["key"]] = True
        flags["__organize_default"] = True
        flags["__skipped"] = True
        self.save()
        return True

    def tutorial_skipped(self) -> bool:
        return bool(self.tutorial_flags().get("__skipped"))

    def tutorial_finish(self) -> str:
        """点「完成」：推进到下一条；最后一条给成就并返回 complete。"""
        cur = self.tutorial_current()
        if not cur or not self.tutorial_done(cur["key"]):
            return ""
        tut = self.tutorial()
        tut["stage"] = int(tut.get("stage", 0)) + 1
        self.save()
        if self.tutorial_current() is not None:
            return "next"
        if any(a.get("name") == FINAL_ACHV_NAME
               for a in self.data["achievements"]):
            self.save()          # 以前发过就不再重复发
            return "complete"
        self.data["achievements"].append({
            "id": _uid("h"), "name": FINAL_ACHV_NAME, "desc": FINAL_ACHV_DESC,
            "conditions": [{"kind": "tutorial",
                            "need": len(TUTORIAL_QUESTS)}],
            "reward": {"wallet": 0, "attrs": {}, "items": []},
            "claimed": True, "claimed_at": _now(),
        })
        self.log("达成成就「%s」" % FINAL_ACHV_NAME)
        self.log_history("达成成就「%s」" % FINAL_ACHV_NAME)
        self.save()
        return "complete"

    # ------------------------------------------------------------ 计时型任务
    def task_countdown(self, task: dict):
        """离这一轮到点还有多少秒；没有倒计时的（特殊/无尽）返回 None。"""
        kind = task.get("kind")
        now = dt.datetime.now()
        due = (task.get("due") or "").strip()
        if due and kind in ("daily", "timed"):
            try:
                moment = dt.datetime.strptime(due, "%Y-%m-%d %H:%M")
            except Exception:
                moment = None
            if moment is not None:
                return int((moment - now).total_seconds())
        if kind == "daily":        # 没设截止时间：按自然日，到零点算
            tomorrow = (now + dt.timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0)
            return int((tomorrow - now).total_seconds())
        return None

    def timer_state(self, task: dict) -> str:
        """idle 没开始 / running 计时中 / finished 到点了等结算。"""
        start = float(task.get("timer_start", 0) or 0)
        if start <= 0:
            return "idle"
        total = max(1, int(task.get("timer_minutes", 25) or 25)) * 60
        return "finished" if time.time() >= start + total else "running"

    def timer_remaining(self, task: dict) -> int:
        start = float(task.get("timer_start", 0) or 0)
        total = max(1, int(task.get("timer_minutes", 25) or 25)) * 60
        if start <= 0:
            return total
        return max(0, int(round(start + total - time.time())))

    def start_task_timer(self, tid: str) -> bool:
        t = self.task_by_id(tid)
        if not t or t.get("done"):
            return False
        t["timer_start"] = time.time()
        self.save()
        return True

    def cancel_task_timer(self, tid: str) -> None:
        t = self.task_by_id(tid)
        if not t:
            return
        t["timer_start"] = 0
        self.save()

    def settle_task_timer(self, tid: str, grant: bool) -> bool:
        t = self.task_by_id(tid)
        if not t:
            return False
        t["timer_start"] = 0
        self.save()
        if not grant:
            self.log("「%s」计时结束，没有结算" % t["name"], task=tid)
            return False
        return self.complete(tid)

    # ------------------------------------------------------------ 计时型物品
    def start_item_timer(self, iid: str) -> bool:
        it = self.inventory_by_id(iid)
        if not it or int(it.get("qty", 0)) <= 0:
            return False
        it["timer_start"] = time.time()
        self.save()
        return True

    def cancel_item_timer(self, iid: str) -> None:
        it = self.inventory_by_id(iid)
        if not it:
            return
        it["timer_start"] = 0
        self.save()

    def settle_item_timer(self, iid: str, grant: bool) -> str:
        """结算计时物品：返回这次拿到的效果说明（没结算返回空串）。"""
        it = self.inventory_by_id(iid)
        if not it:
            return ""
        it["timer_start"] = 0
        self.save()
        if not grant:
            self.log("「%s」计时结束，没有结算" % it["name"])
            return ""
        ok, msg = self.use_item(iid)
        return msg if ok else ""

    # ------------------------------------------------------------ 便条
    def notes_dir(self) -> str:
        """便条就存在用户档案旁边的 notes 文件夹里，一个想法一个 .txt。"""
        base = os.path.splitext(self.path)[0]
        return os.path.join(base, "notes")

    def note_images_dir(self, file: str) -> str:
        stem = os.path.splitext(os.path.basename(file))[0]
        return os.path.join(self.notes_dir(), "_img", stem)

    def note_files_dir(self, file: str) -> str:
        """便条的附件（pdf / docx / zip …）存在 _file/<便条名>/ 下。"""
        stem = os.path.splitext(os.path.basename(file))[0]
        return os.path.join(self.notes_dir(), "_file", stem)

    def note_temp_dir(self) -> str:
        return os.path.join(self.notes_dir(), "_tmp")

    def _note_meta_path(self, file: str) -> str:
        return os.path.splitext(file)[0] + ".json"

    def _read_note_meta(self, file: str) -> dict:
        try:
            with open(self._note_meta_path(file), "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def note_images(self, file: str) -> list:
        names = self._read_note_meta(file).get("images") or []
        folder = self.note_images_dir(file)
        out = []
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                out.append(path)
        return out

    def note_files(self, file: str) -> list:
        names = self._read_note_meta(file).get("files") or []
        folder = self.note_files_dir(file)
        out = []
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                out.append(path)
        return out

    def note_section(self, file: str) -> str:
        """这条便条属于哪个分区，老便条默认算「想法」。"""
        name = _canon_section(self._read_note_meta(file).get("section"))
        return name or NOTE_SECTIONS[0]

    def note_sections(self) -> list:
        """所有分区：存在档案里，第一次用的时候给内置的四个。"""
        cur = self.data.get("note_sections")
        if not isinstance(cur, list) or not cur:
            cur = list(NOTE_SECTIONS)
            self.data["note_sections"] = cur
        out = []
        for name in cur:
            text = _canon_section(name)
            if text and text not in out:
                out.append(text)
        return out

    def add_note_section(self, name: str) -> bool:
        name = (name or "").strip()
        if not name or name in self.note_sections():
            return False
        sections = self.note_sections()
        sections.append(name)
        self.data["note_sections"] = sections
        self.save()
        return True

    def move_section(self, kind: str, name: str, before: str) -> bool:
        """把分区拖到另一个分区的位置（kind: "shop" / "notes"）。"""
        name = (name or "").strip()
        before = (before or "").strip()
        if not name or not before or name == before:
            return False
        if kind == "notes":
            seq = self.note_sections()
            key = "note_sections"
        else:
            seq = self.shop_categories()
            key = "shop_sections"
        if name not in seq or before not in seq:
            return False
        seq.remove(name)
        seq.insert(seq.index(before), name)
        self.data[key] = seq
        self.save()
        return True

    def _write_section(self, file: str, section: str) -> None:
        meta = self._read_note_meta(file)
        meta["section"] = section
        meta.setdefault("images", [])
        try:
            with open(self._note_meta_path(file), "w", encoding="utf-8") as fh:
                json.dump(meta, fh, ensure_ascii=False)
        except Exception:
            pass

    def move_notes(self, files, section: str) -> int:
        """批量改分区：把列出来的便条都挪到 section。"""
        section = (section or "").strip()
        if not section or section not in self.note_sections():
            return 0
        n = 0
        for file in files or []:
            try:
                if not os.path.exists(os.path.join(self.notes_dir(), file)):
                    continue
            except Exception:
                continue
            self._write_section(file, section)
            n += 1
        return n

    def del_notes(self, files) -> int:
        """批量删便条（连同图片目录）。"""
        n = 0
        for file in files or []:
            self.del_note(file)
            n += 1
        return n

    def rename_note_section(self, old: str, new: str) -> bool:
        old = (old or "").strip()
        new = (new or "").strip()
        if not old or not new or old == new:
            return False
        sections = self.note_sections()
        if old not in sections or new in sections:
            return False
        sections[sections.index(old)] = new
        self.data["note_sections"] = sections
        for note in self.list_notes():
            if self.note_section(note["file"]) == old:
                self._write_section(note["file"], new)
        self.save()
        return True

    def del_note_section(self, name: str) -> bool:
        name = (name or "").strip()
        sections = self.note_sections()
        if name not in sections or len(sections) <= 1:
            return False
        sections.remove(name)
        self.data["note_sections"] = sections
        fallback = sections[0]
        for note in self.list_notes():
            if self.note_section(note["file"]) == name:
                self._write_section(note["file"], fallback)
        self.save()
        return True

    def list_notes(self, section: str | None = None) -> list:
        d = self.notes_dir()
        out = []
        if os.path.isdir(d):
            for fn in os.listdir(d):
                if not fn.lower().endswith(".txt"):
                    continue
                p = os.path.join(d, fn)
                try:
                    with open(p, "r", encoding="utf-8") as fh:
                        text = fh.read().strip()
                    mtime = os.path.getmtime(p)
                except Exception:
                    continue
                images = self.note_images(p)
                files = self.note_files(p)
                if not text and not images and not files:
                    continue
                cat = self.note_section(p)
                if section and section != "all" and cat != section:
                    continue
                out.append({"file": p, "name": fn, "text": text,
                            "mtime": mtime, "images": images, "files": files,
                            "section": cat})
        out.sort(key=lambda x: x["mtime"], reverse=True)
        return out

    def _attach_images(self, file: str, images, section: str | None = None,
                       files=None) -> None:
        folder = self.note_images_dir(file)
        names = []
        for src in images or ():
            if not src or not os.path.isfile(src):
                continue
            try:
                os.makedirs(folder, exist_ok=True)
                name = os.path.basename(src)
                dst = os.path.join(folder, name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.move(src, dst)
                names.append(name)
            except Exception:
                continue
        # 附件（pdf / docx / zip …）单独放一个目录，重名自动加序号
        fdir = self.note_files_dir(file)
        fnames = []
        used = set()
        for src in files or ():
            if not src or not os.path.isfile(src):
                continue
            try:
                os.makedirs(fdir, exist_ok=True)
                name = os.path.basename(src)
                stem, ext = os.path.splitext(name)
                i = 1
                while name in used or os.path.exists(os.path.join(fdir, name)):
                    i += 1
                    name = "%s (%d)%s" % (stem, i, ext)
                used.add(name)
                dst = os.path.join(fdir, name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.move(src, dst)
                fnames.append(name)
            except Exception:
                continue
        meta = self._note_meta_path(file)
        old = self._read_note_meta(file)
        cat = (section or old.get("section") or NOTE_SECTIONS[0]).strip()
        try:
            payload = {"section": cat, "images": names}
            if fnames:
                payload["files"] = fnames
            if names or fnames or cat != NOTE_SECTIONS[0] or old.get("section"):
                with open(meta, "w", encoding="utf-8") as fh:
                    json.dump(payload, fh, ensure_ascii=False)
            elif os.path.exists(meta):
                os.remove(meta)
        except Exception:
            pass

    def add_note(self, text: str, images=None,
                 section: str = NOTE_SECTIONS[0], files=None) -> bool:
        text = (text or "").strip()
        if not text and not images and not files:
            return False
        d = self.notes_dir()
        os.makedirs(d, exist_ok=True)
        name = "note-%s-%s.txt" % (dt.datetime.now().strftime("%Y%m%d-%H%M%S"),
                                   _uid())
        path = os.path.join(d, name)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except Exception:
            return False
        self._attach_images(path, images, section, files)
        return True

    def update_note(self, file: str, text: str, images=None,
                    section: str | None = None, files=None) -> bool:
        text = (text or "").strip()
        if not text and not images and not self.note_images(file) \
                and not files and not self.note_files(file):
            return False
        try:
            with open(file, "w", encoding="utf-8") as fh:
                fh.write(text)
        except Exception:
            return False
        self._attach_images(file, images, section, files)
        return True

    def del_note(self, file: str) -> None:
        for path in (file, self._note_meta_path(file)):
            try:
                os.remove(path)
            except Exception:
                pass
        for folder in (self.note_images_dir(file), self.note_files_dir(file)):
            try:
                shutil.rmtree(folder)
            except Exception:
                pass

    def random_note(self) -> str:
        notes = self.list_notes()
        if not notes:
            return ""
        return random.choice(notes)["text"]

    def random_note_entry(self, sections=None):
        """概览页用：随机一条便条（含图片）；sections 给定时只在这些分区里抽。"""
        notes = self.list_notes()
        if sections is not None:
            wanted = {sections} if isinstance(sections, str) else set(sections)
            notes = [n for n in notes if n["section"] in wanted]
        if not notes:
            return None
        return random.choice(notes)


    # ------------------------------------------------------------ 大目标 / AI 助手
    def goals(self) -> list:
        return self.data.setdefault("goals", [])

    def goal_by_id(self, gid: str):
        for g in self.goals():
            if g.get("id") == gid:
                return g
        return None

    def add_goal(self, title: str, profile: str = "", deadline: str = "") -> dict:
        g = {"id": _uid("g"), "title": (title or "").strip()[:80] or "大目标",
             "profile": (profile or "").strip()[:4000],
             "deadline": (deadline or "").strip()[:20],
             "created": _now(), "status": "active", "summary": "",
             "milestones": [], "last_adjust": ""}
        self.goals().append(g)
        self.save()
        return g

    def update_goal(self, gid: str, **kw) -> bool:
        g = self.goal_by_id(gid)
        if not g:
            return False
        for k in ("title", "profile", "deadline", "status", "summary",
                  "milestones", "last_adjust"):
            if k in kw and kw[k] is not None:
                g[k] = kw[k]
        self.save()
        return True

    def del_goal(self, gid: str) -> bool:
        if not self.goal_by_id(gid):
            return False
        self.data["goals"] = [g for g in self.goals() if g.get("id") != gid]
        st = self.ai_state()
        st["pending"] = [p for p in (st.get("pending") or [])
                         if p.get("goal_id") != gid]
        self.save()
        return True

    def goal_tasks(self, gid: str) -> list:
        return [t for t in self.tasks() if t.get("goal_id") == gid]

    def ai_state(self) -> dict:
        st = self.data.setdefault("ai", {})
        st.setdefault("pending", [])
        st.setdefault("last_adjust", "")
        return st

    def pending(self) -> list:
        return self.ai_state().get("pending") or []

    def pending_get(self, pid: str):
        for p in self.pending():
            if p.get("id") == pid:
                return p
        return None

    def pending_add(self, items: list) -> list:
        out = []
        for it in items or []:
            it = dict(it)
            it.setdefault("id", _uid("p"))
            it.setdefault("created", _now())
            it.setdefault("op", "add")
            out.append(it)
        if out:
            self.ai_state()["pending"].extend(out)
            self.save()
        return out

    def pending_drop(self, pid: str) -> bool:
        st = self.ai_state()
        before = len(st["pending"])
        st["pending"] = [p for p in st["pending"] if p.get("id") != pid]
        if len(st["pending"]) != before:
            self.save()
            return True
        return False

    def pending_clear(self) -> None:
        st = self.ai_state()
        if st["pending"]:
            st["pending"] = []
            self.save()

    def _level_fallback(self, key: str, fail: bool = False) -> dict:
        """把自动奖励等级折算成固定兜底奖励（自动奖励关着时任务也能发奖）。"""
        lv = self.auto_level(key) or {}
        wallet = lv.get("wallet_fail" if fail else "wallet") or [0, 0]
        rows = lv.get("attrs_fail" if fail else "attrs") or []
        lo, _hi = self._range_pair(*wallet)
        out = {"wallet": max(0, int(lo or 0)) if not fail else int(lo or 0),
               "attrs": {}}
        all_names = [a.get("name") for a in self.attributes() if a.get("name")]
        for row in rows:
            try:
                val = int(row.get("lo", 0) or 0)
            except Exception:
                val = 0
            name = str(row.get("name") or "").strip()
            names = all_names if name == "*" else [name]
            for n in names:
                if n and self.attr_by_name(n):
                    out["attrs"][n] = out["attrs"].get(n, 0) + val
        return out

    def mark_ai_adjust(self, date_text: str, goal_ids=None) -> None:
        """记下今天调整过哪些大目标（每个大目标每天只有一次调整机会）。"""
        st = self.ai_state()
        st["last_adjust"] = date_text
        ids = None if goal_ids is None else {str(g) for g in goal_ids}
        for g in self.goals():
            if ids is None or g.get("id") in ids:
                g["last_adjust"] = date_text
        self.save()

    def accept_pending(self, pid: str):
        item = self.pending_get(pid)
        if not item:
            return False, "没有这条调整"
        op = item.get("op")
        if op == "add":
            spec = item.get("task") or {}
            level = str(spec.get("level") or "")
            attrs = list(spec.get("auto_attrs") or [])
            reward = self._level_fallback(level)
            # 失败惩罚默认由「自动分配奖励」等级里配置的失败扣除生效，不在任务上重复设置；
            # 只有用户在个人目标里明确提到额外惩罚时，AI 才会给出 spec["penalty"]。
            penalty = {}
            rp = spec.get("penalty")
            if isinstance(rp, dict) and isinstance(rp.get("attrs"), dict):
                rows = {}
                for k, v in rp["attrs"].items():
                    try:
                        n = int(v)
                    except Exception:
                        continue
                    if str(k) and self.attr_by_name(str(k)) and n:
                        rows[str(k)] = n
                if rows:
                    penalty = {"attrs": rows}
            task = self.add_task(
                spec.get("name") or "任务", spec.get("kind") or "daily",
                spec.get("target") or 1, spec.get("desc") or "",
                reward=reward, penalty=penalty, due=spec.get("due") or "",
                period=spec.get("period") or 1,
                mode=spec.get("mode") or "manual",
                timer_minutes=spec.get("timer_minutes") or 25,
                auto_level=level, auto_attrs=attrs)
            if item.get("goal_id"):
                task["goal_id"] = item["goal_id"]
            task["source"] = "ai"
            self.pending_drop(pid)
            self.save()
            msg = "已接受「%s」" % task["name"]
            if level and not self.auto_reward_on("task"):
                self.set_auto_reward("task", True)
                msg += "（已开启按难度自动分配奖励）"
            return True, msg
        if op == "remove":
            task = self.task_by_id(item.get("task_id") or "")
            if not task:
                name = str(item.get("name") or "")
                task = next((t for t in self.tasks()
                             if t.get("name") == name), None)
            if not task:
                self.pending_drop(pid)
                return False, "这条任务已经不在了"
            name = task.get("name", "")
            self.del_task(task["id"])
            self.pending_drop(pid)
            return True, "已删除「%s」" % name
        self.pending_drop(pid)
        return False, "未知的调整类型"

    def reject_pending(self, pid: str) -> bool:
        return self.pending_drop(pid)


# ------------------------------------------------------------------ 用户
class UserStore:
    """本地用户注册表。"""

    def __init__(self, data_dir: str):
        self.dir = data_dir
        self.path = os.path.join(data_dir, "users.json")
        self.data = {"active": "", "users": []}
        self.load()

    def load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict) and "users" in data:
                    self.data = data
            except Exception:
                pass
        self.data.setdefault("users", [])
        self.data.setdefault("active", "")

    def save(self) -> None:
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ----------------------------------------------------------
    def users(self) -> list:
        return self.data["users"]

    def active(self):
        for u in self.data["users"]:
            if u["id"] == self.data["active"]:
                return u
        return self.data["users"][0] if self.data["users"] else None

    def register(self, name: str, preset: str = "modern") -> dict:
        name = (name or "").strip() or "我"
        for u in self.data["users"]:
            if u["name"] == name:
                return u
        user = {"id": _uid("u"), "name": name, "created": _today()}
        self.data["users"].append(user)
        self.data["active"] = user["id"]
        self.save()
        SystemData(self.system_path(user["id"]), preset, name).save()
        return user

    def set_active(self, uid: str) -> None:
        self.data["active"] = uid
        self.save()

    def file_of(self, uid: str) -> str:
        return os.path.join(self.dir, "users", "%s.json" % uid)

    def system_path(self, uid: str) -> str:
        return self.file_of(uid)

    def load_system(self, uid: str) -> SystemData:
        return SystemData(self.file_of(uid))
