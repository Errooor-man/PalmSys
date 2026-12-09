# -*- coding: utf-8 -*-
"""梁文峰时间 / 梁文谷时间：按北京时间判断当前属于哪个时段。

规则：
    高峰（梁文峰时间，全价）：周一至周五（不含法定节假日）
        09:00–12:00、14:00–18:00
    空闲（梁文谷时间，半价）：上述之外，包括 12:00–14:00、18:00–次日 09:00、
        周末和法定节假日全天

节假日表内置了 2025、2026（国务院办公厅通知），也可以在
``data/holidays.json`` 里追加，格式是字符串数组，每项可以是单日
``"2027-01-01"`` 或者区间 ``"2027-02-01~2027-02-07"``。
"""
from __future__ import annotations

import datetime as dt
import json
import os

#: 北京时间（不跟随系统时区，永远 UTC+8）
BEIJING = dt.timezone(dt.timedelta(hours=8), "北京时间")

#: 内置法定节假日（含调休放假的那几天；只用于判断"工作日是不是节假日"）
_BUILTIN_RANGES = [
    # 2025
    ("2025-01-01", "2025-01-01"),
    ("2025-01-28", "2025-02-04"),
    ("2025-04-04", "2025-04-06"),
    ("2025-05-01", "2025-05-05"),
    ("2025-05-31", "2025-06-02"),
    ("2025-10-01", "2025-10-08"),
    # 2026（国办发明电〔2025〕7号）
    ("2026-01-01", "2026-01-03"),
    ("2026-02-15", "2026-02-23"),
    ("2026-04-04", "2026-04-06"),
    ("2026-05-01", "2026-05-05"),
    ("2026-06-19", "2026-06-21"),
    ("2026-09-25", "2026-09-27"),
    ("2026-10-01", "2026-10-07"),
]

PEAK_NAME = "梁文峰时间"
PEAK_PRICE = "全价"
IDLE_NAME = "梁文谷时间"
IDLE_PRICE = "半价"

_holidays_cache = {"key": None, "days": frozenset()}


def _parse_day(text: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(text.strip())
    except Exception:
        return None


def _expand(ranges) -> set:
    out = set()
    for item in ranges:
        if not isinstance(item, str) or not item.strip():
            continue
        text = item.strip()
        if "~" in text:
            a, _, b = text.partition("~")
            start, end = _parse_day(a), _parse_day(b)
            if not start or not end:
                continue
            if end < start:
                start, end = end, start
            day = start
            while day <= end:
                out.add(day.isoformat())
                day += dt.timedelta(days=1)
        else:
            day = _parse_day(text)
            if day:
                out.add(day.isoformat())
    return out


def holidays() -> frozenset:
    """节假日集合；带文件缓存（data/holidays.json 改了会自动重读）。"""
    extra_path = _extra_path()
    try:
        stamp = os.path.getmtime(extra_path) if extra_path else 0
    except OSError:
        stamp = 0
    if _holidays_cache["key"] == stamp:
        return _holidays_cache["days"]
    days = _expand([a if a == b else "%s~%s" % (a, b)
                    for a, b in _BUILTIN_RANGES])
    if extra_path and os.path.exists(extra_path):
        try:
            with open(extra_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                days |= _expand(data)
        except Exception:
            pass
    frozen = frozenset(days)
    _holidays_cache["key"] = stamp
    _holidays_cache["days"] = frozen
    return frozen


def _extra_path() -> str:
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data")
    return os.path.join(base, "holidays.json")


def is_holiday(day: dt.date) -> bool:
    return day.isoformat() in holidays()


def now_beijing() -> dt.datetime:
    return dt.datetime.now(BEIJING)


def is_peak(moment: dt.datetime | None = None) -> bool:
    m = moment or now_beijing()
    if hasattr(m, "astimezone"):
        m = m.astimezone(BEIJING)
    if m.weekday() >= 5:                 # 周六、周日
        return False
    if is_holiday(m.date()):             # 法定节假日（工作日也放）
        return False
    minutes = m.hour * 60 + m.minute
    return (9 * 60 <= minutes < 12 * 60) or (14 * 60 <= minutes < 18 * 60)


def slot(moment: dt.datetime | None = None) -> tuple[str, str, str]:
    """返回 (key, 名称, 价格)，key 是 "peak" 或 "idle"。"""
    if is_peak(moment):
        return "peak", PEAK_NAME, PEAK_PRICE
    return "idle", IDLE_NAME, IDLE_PRICE


def label(moment: dt.datetime | None = None) -> str:
    """给提示气泡用的一行：当前为梁文峰时间 · 全价（英文版：peak / idle time）"""
    from . import i18n
    _key, name, price = slot(moment)
    if i18n.is_english():
        return "Current: %s · %s" % (i18n.T(name), i18n.T(price))
    return "当前为%s · %s" % (name, price)
