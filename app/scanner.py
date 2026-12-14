# -*- coding: utf-8 -*-
"""扫描开始菜单 / 桌面上的快捷方式，并按关键词自动归到分区。

这是"软件分区"最省事的一步：不用一个个拖，先扫一遍，再手动微调。
"""
from __future__ import annotations

import os

#: 桌面上可以直接收进分区的常见文件类型（文档 / 图片 / 压缩包）
FILE_SUFFIXES = (
    ".docx", ".doc", ".rtf", ".pptx", ".ppt", ".pdf", ".xlsx", ".xls",
    ".txt", ".md", ".csv", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    ".zip", ".rar", ".7z",
)
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")

# 明显不是"要打开的软件"的关键词
_SKIP = (
    "卸载", "uninstall", "remove", "帮助", "help", "readme", "自述",
    "更新", "update", "升级", "官网", "website", "官网", "许可", "license",
    "关于", "about", "文档", "documentation", "手册", "manual", "教程",
    "修复", "repair", "卸载程序", "设置向导", "示例", "sample", "changelog",
)

# (分区名, 关键词) —— 从上到下依次匹配，先命中先归类
RULES = [
    ("办公", ("word", "excel", "powerpoint", "outlook", "onenote", "publisher",
              "access", "visio", "wps", "office", "acrobat", "foxit", "pdf",
              "notion", "typora", "obsidian", "钉钉", "飞书", "企业微信", "石墨",
              "有道", "印象笔记", "xmind", "processon", "网易邮箱")),
    ("设计", ("photoshop", "illustrator", "indesign", "lightroom", "after effects",
              "premiere", "audition", "adobe", "autocad", "3ds max", "maya", "c4d",
              "cinema 4d", "blender", "sketch", "figma", "coreldraw", "剪映",
              "达芬奇", "davinci", "krita", "inkscape", "gimp", "paint")),
    ("开发", ("visual studio", "vs code", "vscode", "code", "pycharm", "intellij",
              "idea", "webstorm", "goland", "clion", "android studio", "unity",
              "unreal", "git", "sourcetree", "xshell", "putty", "mobaxterm",
              "navicat", "dbeaver", "docker", "postman", "python", "node.js",
              "dev-c++", "keil", "vivado", "quartus", "matlab", "anaconda",
              "jupyter", "eclipse", "hbuilder", "微信开发者工具")),
    ("影音", ("potplayer", "vlc", "mpc-hc", "foobar", "网易云音乐", "qq音乐",
              "酷狗", "spotify", "bilibili", "哔哩哔哩", "爱奇艺", "腾讯视频",
              "优酷", "netflix", "iina", "kmplayer", "audacity", "obs")),
    ("游戏", ("steam", "epic", "wegame", "battle.net", "暴雪", "origin", "ubisoft",
              "育碧", "游戏", "game", "xbox", "riot", "minecraft", "启动器")),
    ("学习", ("单词", "背单词", "百词斩", "扇贝", "anki", "duolingo", "多邻国",
              "学习", "课程", "网课", "题库", "考试", "刷题", "慕课", "mooc",
              "coursera", "大学", "公开课", "词典", "字典", "kindle", "阅读器",
              "思维导图", "错题", "听力", "雅思", "托福", "考研", "四六级")),
    ("工具", ("everything", "snipaste", "bandizip", "7-zip", "winrar", "peazip",
              "chrome", "edge", "firefox", "浏览器", "微信", "qq", "tim",
              "远程桌面", "teamviewer", "todesk", "向日葵", "ccleaner", "火绒",
              "360", "驱动", "控制面板", "设置", "计算器", "记事本", "截图",
              "powerToys", "dism", "分区", "压缩", "翻译", "词典")),
]


def _roots(desktop_only: bool = True):
    """只扫桌面（当前用户桌面 + 公共桌面），**不再扫开始菜单**。
    优先用 Shell API 取桌面路径（OneDrive 重定向过的桌面也能找到），
    失败再退回 %USERPROFILE%\\Desktop / %PUBLIC%\\Desktop。
    参数 desktop_only 只为兼容旧调用保留。
    """
    out = []

    def add(path):
        if path and os.path.isdir(path) and path not in out:
            out.append(path)

    try:
        import ctypes
        shell32 = ctypes.windll.shell32
        for csidl in (0x0010, 0x0019):      # DESKTOPDIRECTORY / COMMON_DESKTOPDIRECTORY
            buf = ctypes.create_unicode_buffer(520)
            if shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0:
                add(buf.value)
    except Exception:
        pass
    for env in ("USERPROFILE", "PUBLIC"):
        base = os.environ.get(env)
        if base:
            add(os.path.join(base, "Desktop"))
    return out


def _should_skip(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in _SKIP)


def collect(limit: int = 90, desktop_only: bool = False) -> list[dict]:
    """收集候选软件 + 桌面文件，返回 [{'name','path'}]。

    只扫桌面（用户桌面 + 公共桌面）：快捷方式 / exe，以及桌面上的文档 / 图片 /
    压缩包（文件保留扩展名）。不在桌面上的东西（开始菜单里的程序等）不会被收进来。
    """
    found: list[dict] = []
    seen: set[str] = set()
    for root in _roots(desktop_only):
        is_desktop = os.path.basename(root.rstrip("\\/")).lower() == "desktop"
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath[len(root):].count(os.sep)
            if depth > 4:
                dirnames[:] = []
                continue
            # 卸载/帮助之类的目录整棵跳过
            dirnames[:] = [d for d in dirnames if not _should_skip(d)]
            for fn in filenames:
                low = fn.lower()
                if low.endswith(".url") or low.endswith(".website"):
                    continue
                is_prog = low.endswith(".lnk") or low.endswith(".exe")
                is_file = is_desktop and low.endswith(FILE_SUFFIXES)
                if not (is_prog or is_file):
                    continue
                if is_prog:
                    name = os.path.splitext(fn)[0]
                    if _should_skip(name):
                        continue
                else:
                    name = fn
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                found.append({"name": name, "path": os.path.join(dirpath, fn)})
    found.sort(key=lambda x: x["name"].lower())

    # 桌面优先（用户最常用），其次是开始菜单
    def rank(item):
        d = item["path"].lower()
        return (0 if "desktop" in d else 1, len(d), item["name"].lower())

    found.sort(key=rank)
    return found[:limit]


def classify(name: str, path: str = "") -> str:
    """按文件名/扩展名归分区；桌面文档、图片统一进「文档」。"""
    low = (name or "").lower()
    suffix = os.path.splitext(path or name or "")[1].lower()
    if suffix in FILE_SUFFIXES:
        return "文档"
    for partition, keys in RULES:
        for k in keys:
            if k in low:
                return partition
    return "其他"
