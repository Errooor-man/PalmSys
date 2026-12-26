# -*- coding: utf-8 -*-
"""配置存取：data/config.json。整个程序的状态就这一个文件。"""
from __future__ import annotations

import hashlib
import json
import os
import time

#: 默认分区（name 的中文原文；英文版在建档时换成英文，见 default_partitions()）
DEFAULT_PARTITIONS = [
    {"name": "办公", "color": 0, "name_en": "Office"},
    {"name": "文档", "color": 7, "name_en": "Documents"},
    {"name": "设计", "color": 1, "name_en": "Design"},
    {"name": "开发", "color": 2, "name_en": "Development"},
    {"name": "工具", "color": 3, "name_en": "Tools"},
    {"name": "影音", "color": 4, "name_en": "Media"},
    {"name": "游戏", "color": 5, "name_en": "Games"},
    {"name": "学习", "color": 6, "name_en": "Study"},
]


def default_partitions() -> list:
    """新用户的默认分区：**始终用中文名**（小球上显示的就是这些字，
    英文版只翻译打开后的说明文字，不改小球本身）。"""
    return [{"name": item["name"], "color": item["color"]}
            for item in DEFAULT_PARTITIONS]


def _pid(name: str, used: set) -> str:
    base = hashlib.md5(name.encode("utf-8")).hexdigest()[:8]
    pid = base
    i = 1
    while pid in used:
        i += 1
        pid = f"{base}{i}"
    used.add(pid)
    return pid


class Store:
    def __init__(self, path: str):
        self.path = path
        self.data = {"version": 1, "dock": {"x": 40, "y": 120}, "partitions": []}
        self.load()

    # ---------------------------------------------------------- 读写
    def load(self) -> None:
        if not os.path.exists(self.path):
            self.data = self._default()
            self.save()
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or "partitions" not in data:
                raise ValueError("bad config")
            self.data = data
        except Exception:
            # 配置坏了不要让程序起不来：备份后重建
            try:
                os.replace(self.path, self.path + ".broken-%d" % int(time.time()))
            except Exception:
                pass
            self.data = self._default()
            self.save()
        self._normalize()

    def _default(self) -> dict:
        used: set = set()
        parts = []
        for item in default_partitions():
            parts.append({
                "id": _pid(item["name"], used),
                "name": item["name"],
                "color": item["color"],
                "apps": [],
            })
        return {"version": 1, "dock": {"x": 40, "y": 120, "edge": None},
                "focus": {"on": False}, "button": {}, "page": {},
                "settings": {"hide_taskbar": True, "show_slot": False,
                             "ai": {"enabled": False, "auto_start": False,
                                    "base_url": "https://api.deepseek.com",
                                    "model": "deepseek-chat", "api_key": ""}},
                "partitions": parts}

    def _normalize(self) -> None:
        used: set = set()
        for p in self.data.get("partitions", []):
            if not p.get("id") or p["id"] in used:
                p["id"] = _pid(p.get("name", "分区"), used)
            used.add(p["id"])
            p.setdefault("name", "分区")
            p.setdefault("color", 0)
            p.setdefault("apps", [])
        dock = self.data.setdefault("dock", {})
        dock.setdefault("x", 40)
        dock.setdefault("y", 120)
        dock.setdefault("edge", None)
        focus = self.data.setdefault("focus", {})
        focus.setdefault("on", False)
        self.data.setdefault("button", {})
        self.data.setdefault("page", {})
        settings = self.data.setdefault("settings", {})
        settings.setdefault("hide_taskbar", True)
        settings.setdefault("show_slot", False)
        ai_cfg = settings.setdefault("ai", {})
        ai_cfg.setdefault("enabled", False)
        ai_cfg.setdefault("auto_start", False)
        ai_cfg.setdefault("base_url", "https://api.deepseek.com")
        ai_cfg.setdefault("model", "deepseek-chat")
        ai_cfg.setdefault("api_key", "")

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ---------------------------------------------------------- 数据
    @property
    def partitions(self) -> list:
        return self.data["partitions"]

    @property
    def dock(self) -> dict:
        return self.data["dock"]

    def get(self, pid: str):
        for p in self.partitions:
            if p["id"] == pid:
                return p
        return None

    def add_partition(self, name: str, color: int | None = None) -> dict:
        used = {p["id"] for p in self.partitions}
        if color is None:
            color = len(self.partitions) % 8
        p = {"id": _pid(name, used), "name": name, "color": color, "apps": []}
        self.partitions.append(p)
        self.save()
        return p

    def remove_partition(self, pid: str) -> None:
        self.data["partitions"] = [p for p in self.partitions if p["id"] != pid]
        self.save()

    def add_app(self, pid: str, app: dict) -> bool:
        p = self.get(pid)
        if not p:
            return False
        key = (app.get("path") or "").lower()
        for old in p["apps"]:
            if (old.get("path") or "").lower() == key and key:
                return False
        p["apps"].append(app)
        self.save()
        return True

    def remove_app(self, pid: str, path: str) -> None:
        p = self.get(pid)
        if not p:
            return
        p["apps"] = [a for a in p["apps"] if (a.get("path") or "").lower() != path.lower()]
        self.save()

    def move_app(self, src_pid: str, dst_pid: str, path: str) -> None:
        src, dst = self.get(src_pid), self.get(dst_pid)
        if not src or not dst or src is dst:
            return
        for app in list(src["apps"]):
            if (app.get("path") or "").lower() == path.lower():
                src["apps"].remove(app)
                dst["apps"].append(app)
                break
        self.save()

    def move_app_index(self, pid: str, src: int, dst: int) -> bool:
        """分区内拖动排序：把第 src 个挪到第 dst 个的位置。"""
        p = self.get(pid)
        if not p:
            return False
        apps = p["apps"]
        if not (0 <= src < len(apps)):
            return False
        dst = max(0, min(dst, len(apps) - 1))
        if src == dst:
            return False
        app = apps.pop(src)
        apps.insert(dst, app)
        self.save()
        return True
