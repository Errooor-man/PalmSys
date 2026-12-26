# -*- coding: utf-8 -*-
"""界面语言：中文 / English。

翻译表的 key 是**中文原文**，不是自造的 id —— 这样调用处几乎不用改：
    T("任务")  ->  "Tasks"
查不到的字符串原样返回，所以少翻译一条只是显示成中文，不会崩。

Tk 控件在 `install_hooks()` 里统一包了一层（Label / Button / Radiobutton /
Checkbutton / Menu / Canvas.create_text），页面里绝大多数文字会自动走翻译；
需要在"先量尺寸再画"的地方（气泡、Tip）另行在入口处翻译。
"""
from __future__ import annotations

import re

#: 可选语言：(代码, 显示名)
LANGUAGES = (("zh", "中文"), ("en", "English"))

try:                                  # 构建英文版时由打包脚本改写这个文件
    from . import _build_lang
    DEFAULT_LANG = getattr(_build_lang, "DEFAULT_LANG", "zh")
except Exception:                     # 源码运行时没有它 -> 中文
    DEFAULT_LANG = "zh"

_current = DEFAULT_LANG


def language() -> str:
    return _current


def is_english() -> bool:
    return _current == "en"


def set_language(lang: str) -> None:
    global _current
    _current = lang if lang in ("zh", "en") else DEFAULT_LANG


def language_label(lang: str) -> str:
    for code, name in LANGUAGES:
        if code == lang:
            return name
    return lang


# ---------------------------------------------------------------- 静态翻译
# 组织方式：页面骨架 / 按钮 / 设置 / 任务 / 成就 / 商店 / 便条 / 记录 / 新手 / 默认数据
_EN: dict[str, str] = {
    # ---- 导航 / 页面骨架（带全角空格的原文）
    "概　览": "Overview", "任　务": "Tasks", "属　性": "Stats",
    "商　店": "Shop", "物　品": "Items", "成　就": "Achievements",
    "便　条": "Notes", "新　手": "Guide", "设　置": "Settings",
    "概览": "Overview", "任　务": "Tasks", "任务": "Tasks",
    "物品": "Items", "道具": "Items",
    "签到 · 未解锁": "Check-in · locked", "签到 · 已解锁": "Check-in",
    "签到": "Check-in", "未解锁": "Locked",
    "经验": "exp", "失败": "Failed",
    "奖励 ": "Reward ", "获得": "Got", "扣除": "Deducted",
    "成　就": "Achievements", "成就": "Achievements",
    "商　店": "Shop", "商店": "Shop",
    "便　条": "Notes", "便条": "Notes",
    "记　录": "Records", "记录": "Records",
    "设　置": "Settings", "设置": "Settings",
    "新　手": "Guide", "新手": "Guide", "新手任务": "Tutorial",
    "属　性": "Stats", "属性": "Stats",
    "今日任务": "Today", "今日完成": "Done today", "今日完成数": "Completed today",
    "最近完成": "Recent", "最近结算": "Recent results",
    "最近还没有结算过的任务": "No settled tasks yet",
    "全部": "All", "未达成": "Locked", "已达成": "Unlocked",
    "未完成": "Failed", "已完成": "Done", "已完成": "Done",
    "每日": "Daily", "限时": "Timed", "特殊": "Special", "无尽": "Endless",
    "全部属性": "All stats", "全部属性（按任务上勾选的）": "All stats (as checked on the task)",
    "全部成就都达成了，厉害": "Every achievement unlocked. Impressive.",
    "还没有达成的成就，继续加油": "No achievements unlocked yet. Keep going.",
    "全部完成，去探索吧": "All done — go explore.",

    # ---- 通用按钮 / 交互
    "＋ 新任务": "+ New task", "＋ 新成就": "+ New achievement",
    "＋ 新物品": "+ New item", "＋ 新属性": "+ New stat",
    "＋ 新建便条": "+ New note", "＋ 新建分区": "+ New section",
    "＋ 新建用户": "+ New user", "新任务": "New task",
    "新建任务": "New task", "新建成就": "New achievement",
    "新建物品": "New item", "新建商品": "New item",
    "新建属性": "New stat", "新建分区": "New section",
    "新建本地用户": "New local user", "新建用户": "New user",
    "新建便条分区": "New note section", "新建商品分类": "New item category",
    "添加": "Add", "增加": "Add", "新增": "Add", "保存": "Save",
    "保存设定": "Save settings", "取消": "Cancel", "确定": "OK",
    "关闭": "Close", "关闭面板": "Close panel", "返回": "Back",
    "← 返回": "← Back", "删除": "Delete", "删": "Del", "编辑": "Edit",
    "修改": "Edit", "复制": "Copy", "粘贴": "Paste", "打开": "Open",
    "打开系统": "Open system", "开始": "Start", "完成": "Done",
    "已完成 ": "Done ", "撤销": "Undo", "领取": "Claim",
    "改为完成": "Mark done", "改为未完成": "Mark failed",
    "放弃": "Give up", "放弃任务": "Give up task", "提前结算": "Settle now",
    "提前结算？": "Settle now?", "去结算": "Settle",
    "筛选": "Filter", "搜索": "Search", "全选": "Select all",
    "展开 ▾": "Expand ▾", "收起 ▴": "Collapse ▴",
    "使用": "Use", "兑换": "Redeem", "回收": "Sell", "丢弃": "Discard",
    "丢弃物品": "Discard item", "回收物品": "Sell item",
    "全收": "Collect all", "刷新": "Refresh", "修复": "Repair",
    "更新": "Update", "升级": "Upgrade", "关于": "About",
    "帮助": "Help", "教程": "Tutorial", "查看": "View", "更多": "More",
    "确认": "Confirm", "可确认": "Ready to claim",
    "今天已签到": "Checked in today", "今天还没签": "Not checked in yet",
    "已签到 ✓": "Checked in ✓", "签到": "Check in",
    "今天已经签过了，明天再来": "Already checked in today — come back tomorrow",
    "提交": "Submit", "导入": "Import", "导出": "Export",
    "导入档案": "Import profile", "导入档案…": "Import profile…", "导出系统档案": "Export profile",
    "导入系统档案": "Import profile", "切换用户": "Switch user",
    "切换类型": "Switch type", "打开数据文件夹": "Open data folder",
    "以管理员身份运行": "Run as administrator",
    "开机自动启动": "Start with Windows", "卸载": "Uninstall",
    "卸载程序": "Uninstaller", "扫描本机软件": "Scan installed apps",
    "文档": "Documents", "添加软件或文件…": "Add apps or files…",
    "扫描桌面与软件…": "Scan desktop & apps…",
    "扫描桌面…": "Scan desktop…", "扫描桌面": "Scan desktop",
    "正在读取桌面上的软件与文件…": "Reading apps and files on the desktop…",
    "请把文件拖到某个小球上再松手": "Drop the file directly on a ball",
    "这些内容已经在该分区里了": "Those items are already in this section",
    "没有可以加入的内容": "Nothing to add",
    "添加软件或文件（电脑里挑 / 从桌面拖）":
        "Add apps or files (pick from PC / drag from desktop)",
    "选择要加入分区的程序或文件": "Pick apps or files to add",
    "程序与快捷方式": "Programs & shortcuts",
    "全部支持的类型": "All supported types", "所有文件": "All files",
    "文档 / 图片 / 压缩包": "Documents / images / archives",
    "只支持拖入程序、快捷方式、文档、图片或文件夹":
        "Only programs, shortcuts, documents, images or folders can be dropped here",
    "没有发现新的软件或文件。": "No new apps or files found.",
    "扫描桌面与软件": "Scan desktop & apps",
    "正在读取桌面上的软件与文件…": "Reading apps and files on the desktop…",
    "正在读取开始菜单与桌面…": "Reading Start menu and desktop…",
    "找到 %d 个项目，正在提取图标…": "Found %d items, extracting icons…",
    "确定清空「%s」里的所有内容吗？": "Clear everything in «%s»?",
    "找不到这个文件或程序：\n%s": "File or program not found:\n%s",
    "扫描本机软件…": "Scan installed apps…", "整理桌面": "Tidy desktop",
    "整理桌面 · 点一下": "Tidy desktop · click",
    "显示桌面图标（救急）": "Show desktop icons (rescue)",
    "重启资源管理器（修桌面卡顿）": "Restart Explorer (fix lag)",

    # ---- 设置页
    "页面外观": "Appearance", "背景颜色": "Background",
    "浅色": "Light", "深色": "Dark", "科幻": "Sci-fi",
    "字号": "Font size", "小": "Small", "中": "Medium", "大": "Large",
    "语言 / Language": "Language",
    "系统设定": "System settings", "系统类型": "System type",
    "修仙": "Cultivation", "魔法": "Magic", "成长": "Growth",
    "自定义": "Custom", "系统名称": "System name",
    "货币名称": "Currency name", "用户称呼": "Your title",
    "属性栏名": "Stats label", "本地用户": "Local user",
    "数据与迁移": "Data & migration", "工具": "Tools",
    "开发者介绍": "About the developer", "近": "Recent",
    "自动奖励": "Auto rewards", "任务端开启": "Tasks on",
    "成就端开启": "Achievements on",
    "奖励等级": "Reward level", "新增奖励等级": "New reward level",
    "奖励属性经验": "Stat exp reward", "奖励货币": "Currency reward",
    "奖励物品": "Item reward", "失败惩罚": "Failure penalty",
    "固定属性经验": "Fixed stat exp", "参与分配的属性": "Stats to include",
    "简单": "Easy", "进阶": "Advanced", "困难": "Hard", "极难": "Extreme",
    "奖励 / 惩罚": "Reward / penalty", "奖励": "Reward", "惩罚": "Penalty",
    "奖励经验": "Exp reward", "扣除经验": "Exp penalty",
    "发放经验": "Grant exp", "扣除": "Deduct", "固定": "Fixed",
    "上限": "Max", "下限": "Min", "概率": "Chance", "数量": "Qty",
    "名称": "Name", "价格": "Price", "分类": "Category",
    "商品分类": "Category", "时间": "Time", "周期": "Period",
    "周期(天)": "Period (days)", "截止时间": "Deadline",
    "判定方式": "Completion mode", "自判断": "Manual",
    "计时型": "Timer", "所需时间(分钟)": "Minutes",
    "使用计时": "Timed use", "不计时": "No timer",
    "条件": "Conditions", "完成条件": "Conditions",
    "哪个任务": "Which task", "哪个属性": "Which stat",
    "哪个物品": "Which item", "哪个成就": "Which achievement",
    "完成某个任务": "Complete a task", "属性等级": "Stat level",
    "使用物品": "Use an item", "今日完成数": "Completed today",
    "叫法": "Tier names", "初始经验": "Starting exp",
    "属性名在界面上的写法（": "How this stat is shown (",
    "名字、货币都自己定": "Name and currency are yours",
    "没有上限，点一次算一次": "No cap — one tap, one reward",

    # ---- 任务页
    "新建任务": "New task", "新增任务": "New task",
    "任务名": "Task name", "说明": "Description",
    "奖励 / 惩罚": "Reward / penalty", "奖励：": "Reward: ",
    "到期": "Due", "已过期": "Expired", "剩余": "Left",
    "今日": "Today", "本周": "This week", "本月": "This month",
    "连续完成": "Streak", "完成次数": "Completed",
    "任务失败": "Task failed", "任务相关": "Task related",
    "全部任务": "All tasks", "没有任务": "No tasks yet",
    "还没有任务，点右上角加一个": "No tasks yet — add one in the top right",
    "新建或编辑一个任务": "Create or edit a task",
    "删除任务": "Delete task", "放弃这个任务？": "Give up this task?",

    # ---- 成就页
    "成就名": "Achievement name", "成就相关": "Achievement related",
    "新建或编辑一个成就": "Create or edit an achievement",
    "删除成就": "Delete achievement",
    "已获奖励：": "Earned: ", "还没有成就": "No achievements yet",
    "一键达成（调试）": "Unlock all (debug)",

    # ---- 商店页
    "商品名": "Item name", "商品": "Item", "价格": "Price",
    "使用效果：": "Effect: ", "使用效果：无（纯纪念品）": "Effect: none (souvenir)",
    "商店里还没有物品": "The shop is empty",
    "商店是空的，点右上角加点想买的东西":
        "Shop is empty — add something in the top right",
    "新建或编辑一个物品": "Create or edit an item",
    "删除商品": "Delete item", "余额": "Balance",
    "兑换 / 回收": "Redeem / sell", "兑换 / 回收": "Redeem / sell",

    # ---- 便条页
    "写一条便条": "Write a note", "写一条…": "Write something…",
    "便条分区": "Note sections", "想法": "Ideas", "好句": "Quotes",
    "知识点": "Knowledge", "系统小知识": "System tips",
    "未分类": "Uncategorised", "便条没存下来": "Note was not saved",
    "删除便条": "Delete note", "新建或编辑一个便条": "Create or edit a note",
    "写一条便条 · %s": "Write a note · %s",
    "先把便条拖进「便条」页再存": "Drop the note on the Notes page first",
    "拖到「便条」页里才会粘成便条": "Drop it on the Notes page to keep it",
    "便条 · 随机一条": "Notes · random one",
    "还没有便条": "No notes yet",

    # ---- 记录页
    "最近 20 条": "Latest 20", "跳到日期…": "Jump to date…",
    "共 %d 条记录": "%d records", "没有记录": "No records",
    "把「最近动态」全部清空？": "Clear all recent activity?",

    # ---- 新手 / 教程
    "完成前面的任务后解锁": "Unlocked after earlier steps",
    "完成所有新手任务": "Finish all tutorial steps",
    "我是老手，直接跳过": "I'm experienced — skip",
    "已跳过新手任务，全部功能解锁":
        "Tutorial skipped — everything unlocked",
    "新手任务已经全部完成了": "Tutorial complete",
    "新手任务达成，去「新手」页领取":
        "Tutorial step reached — claim it on the Guide page",
    "可以在设置中修改你的系统设定哦":
        "You can change these later in Settings",
    "双击小白同样可以召唤系统页面哦":
        "Double-click the pet to open the system page too.",
    "可在设置开启系统自动分配奖励功能，省时又能体验随机的乐趣":
        "Turn on auto rewards in Settings — saves time and adds some randomness.",
    "右键小白可以开启开机自动启动哦":
        "Right-click the pet to start with Windows",
    "可用键盘方向键的上下来滑动滚轮哦":
        "Use the arrow keys to scroll the list",

    # ---- 属性
    "学识": "Knowledge", "体质": "Stamina", "魅力": "Charm",
    "快乐": "Joy", "悟性": "Insight", "感知": "Perception",
    "力量": "Strength", "敏捷": "Agility", "智力": "Intellect",
    "初始经验": "Starting exp", "还没有属性": "No stats yet",
    "新增属性": "New stat", "新建属性": "New stat",
    "删除属性": "Delete stat", "属性名": "Stat name",
    "已经有同名属性了": "A stat with that name already exists",

    # ---- 默认数据：任务
    "背 10 个单词": "Learn 10 words",
    "每天十个，积少成多": "Ten a day adds up",
    "力量训练": "Strength training",
    "俯卧撑/深蹲，做到力竭为止": "Push-ups or squats until failure",
    "专注45分钟": "Focus for 45 minutes",
    "专注学45分钟或做45分钟工作": "Study or work with full focus for 45 minutes",
    "规律作息": "Keep a regular schedule",
    "早睡早起身体好": "Early to bed, early to rise",

    # ---- 默认数据：成就
    "背单词大王": "Vocabulary king",
    "把背单词坚持成习惯": "Make vocabulary practice a habit",
    "小赌怡情": "A little gamble",
    "攒够钱": "Save up some money",
    "大赌伤身": "Big gamble, real cost",
    "刷10分钟手机": "Scroll your phone for 10 minutes",
    "开心就好": "Just be happy",
    "把一个个大目标化解为小任务完成了吧":
        "Turn big goals into small wins",
    "小炸鸡": "Fried chicken", "一杯奶茶": "Milk tea",
    "小货币袋": "Small coin bag", "大货币袋": "Big coin bag",

    # ---- 默认数据：物品
    "使用效果": "Effect", "使用需计时 %d 分钟": "Takes %d minutes to use",
    "小炸鸡": "Fried chicken", "一杯奶茶": "Milk tea",
    "刷题": "Practice questions", "背单词": "Vocabulary",
    "看电影": "Watch a movie", "打游戏": "Play games",
    "睡觉": "Sleep", "散步": "Take a walk",

    # ---- 默认：货币 / 系统名
    "金币": "Coins", "货币": "coins", "系统币": "System coins", "灵石": "Spirit stones", "魔力结晶": "Mana crystals",
    "修仙系统": "Cultivation system", "成长系统": "Growth system",
    "宿主": "Host", "我的系统": "My system",
    "任务奖励自动创建": "Auto-created by a task reward",

    # ---- 默认：属性层级
    "凡阶": "Mortal", "黄阶": "Yellow", "玄阶": "Mystic",
    "地阶": "Earth", "天阶": "Heaven", "神阶": "Divine",
    "见习": "Novice", "初等": "Basic", "高等": "Advanced",
    "魔导": "Mage", "通玄": "Arcane", "神诣": "Transcendent",
    "普通": "Common", "精良": "Fine", "卓越": "Superb",
    "史诗": "Epic", "传奇": "Legendary", "不朽": "Immortal",

    # ---- 对话框
    "注册本地用户": "Create local user",
    "进度会记在这个用户名下，换电脑拷走 data 就行":
        "Your progress is stored under this name. Copy data\\ to move it.",
    "先起个名字": "Enter a name first", "名字不能为空": "Name cannot be empty",
    "选择颜色": "Pick a colour", "选择颜色…": "Pick a colour…",
    "更换颜色…": "Change colour…",
    "输入内容": "Enter text", "提示": "Notice", "注意": "Warning",
    "教程": "Tutorial", "关于掌上系统": "About Palm System",
    "掌上系统": "Palm System", "掌上系统.lnk": "Palm System.lnk",
    "关于掌上系统": "About Palm System",

    # ---- 托盘 / 小白 / 分区
    "分区": "Section", "新建分区": "New section", "删除分区": "Delete section",
    "删除此分区…": "Delete this section…", "分区菜单": "Section menu",
    "从分区移除": "Remove from section", "拖出去": "Drag out",
    "从边缘取回": "Pull back in", "写到哪个分区？": "Which section?",
    "分区里的便条会一起改名": "Notes in this section get renamed too",
    "从头开始": "Start over", "空分区": "Empty section",
    "个软件": "apps", "整理一次桌面": "Tidy the desktop",
    "临时露出桌面": "Peek at desktop", "关闭面板": "Close panel",
    "开着掌上系统时自动隐藏任务栏": "Hide the taskbar while tidying",
    "整理时自动隐藏任务栏": "Hide the taskbar while tidying",
    "显示时段（梁文峰/梁文谷时间）": "Show peak / idle time on hover",
    "整理时隐藏任务栏": "Hide the taskbar while tidying",
    "没有找到任何软件": "No apps found",
    "扫描完成": "Scan finished", "扫描失败": "Scan failed",
    "打不开这个文件": "Cannot open this file",
    "打不开文件夹": "Cannot open this folder",
    "打开所在文件夹": "Open containing folder",
    "打开文件所在位置": "Open file location",
    "复制文件路径": "Copy file path", "复制图片路径": "Copy image path",
    "复制图片": "Copy image", "复制失败了": "Copy failed",
    "查看大图": "View full size",

    # ---- 底部状态 / 常见提示
    "已经用完了": "Already used", "已经达成过了": "Already unlocked",
    "已结算": "Settled", "已获奖励：": "Earned: ",
    "扣了：": "Deducted: ", "获得：": "Gained: ",
    "没有奖励": "no reward", "没有惩罚": "no penalty",
    "奖励： ": "Reward: ", "奖励：": "Reward: ",
    "余额 %d %s": "Balance %d %s",
    "升级": "Level up", "达到 %d 层": "reached tier %d",
    "称号": "Title", "宿主！": "Host!",
    "恭喜宿主！": "Congratulations!",
    "欢迎，%s": "Welcome, %s",
    "已跳过": "Skipped", "跳过": "Skip",
    "数据与迁移": "Data & migration",
    "导入档案": "Import profile", "导入档案…": "Import profile…", "导出当前档案…": "Export current profile…",
    "导入失败": "Import failed", "导出失败": "Export failed",
    "共 %d 个用户": "%d users",
    "累计完成": "Completed", "清空": "Clear", "查看记录": "View records",
    "每日签到": "Daily check-in", "现在签到": "Check in now",
    "物品栏": "Inventory", "多选": "Multi-select", "设定": "Settings",
    "计时器": "Timer", "暂停": "Pause", "时": "h", "分": "min", "秒": "sec",
    "待解锁": "Locked", "重置": "Reset", "＋ 写一条": "+ Write",
    "自动分配奖励": "Auto rewards",
    "关闭自动分配奖励": "Turn off auto rewards",
    "还没有记录，完成一个任务就会有":
        "No records yet — finish a task and one will appear.",
    "还没有完成记录，去完成任务吧":
        "No completed tasks yet — go finish one.",
    "还没有物品。完成任务、或在商店兑换，都会放进这里":
        "No items yet. Task rewards and shop redemptions land here.",
    "勾选的分区里还没有便条，换个勾选或点右上角写一条":
        "No notes in the checked sections — pick another or write one.",
    "开启后，新建任务 / 成就时不用自己填奖励，只要选一个奖励等级，完成后按等级随机发放。":
        "When on, new tasks/achievements just pick a reward level instead of a custom reward.",
    "物品：每件按自己的概率独立判定（可以同时中好几个，也可以都不中）；属性 / 货币：在自己设的区间里随机取一个数，负数就是惩罚。":
        "Items: each rolls independently (several or none can hit). Stats/currency: a random "
        "number in your range — a negative number is a penalty.",
    "所有数据都在程序目录的 data\\ 里，":
        "Everything lives in data\\ next to the program —",
    "把整个文件夹拷走 = 迁移到另一台电脑，用户和系统都会跟着走。":
        "copy that folder and the user plus system move with it.",
    "到点会响一声，小白也会被吓一跳":
        "It beeps when time is up — even the pet jumps.",
    "切换后立即生效；已经建好的任务 / 便条保留原文":
        "Applies immediately; existing tasks/notes keep their original text.",
    "✅ 已经检测到啦，点右边「完成」":
        "✅ Detected — hit “Done” on the right.",
    "⏳ 还没检测到，去做一次吧": "⏳ Not detected yet — go do it once.",
    # ---- 日期选择 / 少量提示
    "点这里选日期时间…": "Click to pick a date & time…",
    "先设个时间吧": "Pick a time first",
    "先勾几条便条": "Select some notes first",
    "剪贴板里没有图片（先截图或复制一张图）":
        "No image on the clipboard (screenshot or copy one first)",
    "删掉这个奖励等级？": "Delete this reward level?",
    "删除分类": "Delete category", "删除等级": "Delete level",
    "会用文件里的内容覆盖当前用户的数据，确定？":
        "This overwrites the current user's data with the file. Continue?",
    "没有条件，点下面按钮加": "No conditions yet — add one below",
    "没有可选的": "(nothing to choose)",
    "时间到": "Time's up",

    # ---- 零碎单位 / 空状态
    "件": "pcs", "周": "W", "固": "Fix",
    "时间到，去结算": "Time's up — settle it",
    "筛选记录": "Filter records",
    "还没有每日任务": "No daily tasks yet",
    "还没有属性，点右上角新建": "No stats yet — add one in the top right",
    "（没有可选的）": "(nothing to choose)",
    "（没有条件）": "(no conditions)",
    "（浅色 / 深色，整页一起换）": "(light / dark — the whole page switches)",
    "物品（按分类折叠，点标题展开）": "Items (grouped by category; click a title to expand)",
    "按当前筛选没有记录（点右上角「筛选」改回来）":
        "No records match the filter (use “Filter” in the top right).",
    "目录：": "Folder: ",

    # ---- 表单字段（新建任务 / 物品 / 成就 / 属性 / 奖励等级）
    "任务名": "Task name", "说明": "Description", "类型": "Type",
    "判定方式": "Completion mode", "所需时间(分钟)": "Minutes",
    "周期(天)": "Period (days)", "目标次数": "Target count",
    "奖励货币": "Currency reward", "奖励 / 惩罚": "Reward / penalty",
    "奖励物品": "Item reward", "截止时间": "Deadline",
    "名称": "Name", "初始经验": "Starting exp", "累计经验": "Total exp",
    "商品名": "Item name", "分类": "Category", "价格": "Price",
    "固定属性经验": "Fixed stat exp", "随机属性经验": "Random stat exp",
    "随机获得物品": "Random drops", "使用计时": "Timed use",
    "计时时间(分钟)": "Timer (minutes)", "成就名": "Achievement name",
    "完成条件": "Conditions", "随机货币下限": "Random currency min",
    "随机货币上限": "Random currency max", "奖励属性经验": "Stat exp reward",
    "签到奖励（按概率抽一份）": "Check-in reward (one roll)",
    "用户名": "User name", "用户": "User", "条件": "Condition",
    "哪个任务": "Which task", "哪个属性": "Which stat",
    "哪个物品": "Which item", "需要多少": "How many",
    "物品": "Item", "数量": "Qty", "奖励等级": "Reward level",
    "参与分配的属性": "Stats included",

    # 表单提示
    "任务次数 / 属性层数 / 使用次数 / 货币数 / 今日完成数 / 累计完成数":
        "task count / stat tier / uses / currency / done today / total done",
    "概率加进来后会平均分配，之后可以单独改":
        "Added drops share the chance evenly; tweak each one after.",
    "完成后按这个等级随机发放（在 设置 → 自动分配奖励 里调）":
        "Paid out by this level (edit in Settings → Auto rewards).",
    "勾上的属性才会按等级里的区间随机加经验 / 扣经验，没勾的不动":
        "Only checked stats get the random exp gain/penalty.",
    "计时型任务：点「开始」后走完这段时间才算完成":
        "Timer task: finishes only after the countdown.",
    "每日任务用：每 N 天一轮，到截止时间自动重置":
        "Daily tasks: one round every N days, resets at the deadline.",
    "当前 %s，每层分别要 10 / 100 / 1000 … 经验":
        "Currently %s; each tier needs 10 / 100 / 1000 … exp",
    "用了固定给多少货币，0 表示不给":
        "Fixed currency granted on use; 0 means none.",
    "上下限都 0 表示不给随机货币":
        "Both 0 means no random currency.",
    "每次使用在下限~上限之间随机（含两端）":
        "Random between min and max (inclusive) each use.",
    "计时型物品：点「使用」后先开始计时，到点再问要不要给效果":
        "Timed item: using it starts a countdown, then asks to apply the effect.",
    "上下限都 0 表示不发随机货币":
        "Both 0 means no random currency.",
    "达成时在区间里随机（含两端）":
        "Random on completion (inclusive).",
    "选「货币」就是直接给钱；概率合计要 100%":
        "Choosing currency grants money directly; chances must total 100%.",
    "没设置，点这里展开": "Not set — click to expand",
    "没选择，点这里展开": "Nothing selected — click to expand",
    "还没有条件，点下面按钮加": "No conditions yet — add one below",
    "＋ 添加条件": "+ Add condition", "＋ 添加物品": "+ Add item",
    "＋ 添加属性": "+ Add stat", "＋ 添加失败属性": "+ Add failure stat",
    "＋ 添加掉落": "+ Add drop",
    "还没有掉落。同一个物品可以加多次（数量/概率不同即可）":
        "No drops yet. The same item can be added several times (different qty/chance).",

    # 奖励等级弹窗
    "奖励等级 · %s": "Reward level · %s",
    "等级名": "Level name",
    "奖励物品（每件按自己的概率独立判定，可以同时中好几个）":
        "Rewards (each rolls independently — several can hit at once)",
    "属性 · 完成时（在区间里随机取一个数）":
        "Stats · on success (random value in range)",
    "属性 · 失败时（在区间里随机取一个数，负数 = 扣经验）":
        "Stats · on failure (random value in range; negative = penalty)",
    "货币 · 完成时（区间里随机取一个数）":
        "Currency · on success (random value in range)",
    "货币 · 失败时（区间里随机取一个数，负数 = 扣钱）":
        "Currency · on failure (random value in range; negative = deduction)",
    "从": "From", "到": "To",

    # 写便条
    "写一条便条 · %s": "Write a note · %s",
    "可直接粘贴文字/图片，或把图片或 pdf/docx 等文件拖进来":
        "Paste text/images, or drop images, pdf/docx and other files in.",
    "还没有图片：拖进来、粘贴或点「添加图片」":
        "No images yet — drop, paste, or click “Add image”.",
    "（可以拖 pdf / docx / zip 等文件进来当附件）":
        "(you can drop pdf / docx / zip files as attachments)",
    "＋ 添加图片…": "+ Add image…", "粘贴图片": "Paste image",
    "＋ 添加附件…": "+ Add attachment…",
    "Section": "Section",

    # ---- 右键菜单（小白 / 悬浮球 / 面板）
    "还原桌面": "Restore desktop", "整理桌面": "Tidy desktop",
    "整理时自动隐藏任务栏": "Hide the taskbar while tidying",
    "显示时段（梁文峰/梁文谷时间）": "Show peak / idle time on hover",
    "显示桌面图标（救急）": "Show desktop icons (rescue)",
    "重启资源管理器（修桌面卡顿）": "Restart Explorer (fix lag)",
    "开机自动启动": "Start with Windows",
    "退出": "Quit", "打开系统": "Open system",
    "添加软件…": "Add apps…", "重命名…": "Rename…",
    "重命名分区…": "Rename section…", "更换颜色…": "Change colour…",
    "清空此分区": "Clear this section",
    "删除此分区…": "Delete this section…",
    "从边缘取回": "Pull back in",
    "贴到最近的屏幕边缘": "Snap to nearest screen edge",
    "新建分区…": "New section…",
    "扫描本机软件…": "Scan installed apps…",
    "从此电脑中添加…": "Add from this PC…",
    "从桌面上添加（会先还原桌面）": "Add from desktop (restores it first)",
    "打开文件所在位置": "Open file location",
    "移动到": "Move to",
    "添加软件（电脑里挑 / 从桌面拖）":
        "Add apps (pick from PC / drag from desktop)",

    # ---- 默认分区名
    "办公": "Office", "设计": "Design", "开发": "Development",
    "工具": "Tools", "影音": "Media", "游戏": "Games", "学习": "Study",

    # ---- 时段名（梁文峰 / 梁文谷）
    "梁文峰时间": "peak time", "梁文谷时间": "idle time",
    "全价": "full price", "半价": "half price",
    "当前为%s · %s": "Current: %s · %s",

    # ---- 小白的悬浮气泡 / 分区球
    "整理桌面 · 点一下": "Tidy desktop · click",
    "还原桌面 · 点一下": "Restore desktop · click",
    "桌面已清空，再点一次圆钮还原":
        "Desktop cleared — click the pet again to restore.",
    "点我：清空桌面 + 显示悬浮球":
        "Click me: clear the desktop and show the app balls",
    "已归入 %d 个软件": "Grouped %d apps",
    "已归入 %d 个项目": "Grouped %d items",
    "桌面软件已归类，点一下小白开始整理":
        "Apps sorted — click the pet to start tidying.",
    "桌面已归类，点一下小白开始整理":
        "Desktop sorted — click the pet to start tidying.",
    "购物": "Shopping", "美食": "Food", "休闲": "Leisure", "特殊": "Special",

    # ---- 最近完成 / 结算面板
    "最近 10 次任务结算。可以撤销（钱和物品退回去、惩罚还回来），也可以改成完成 / 未完成。":
        "The last 10 task results. You can undo one (refund the reward / "
        "give back the penalty) or flip it to done / failed.",

    "热爱生活的西瓜": "LivelyMelon",
    "，一颗会敲键盘的西瓜": ", a typing melon",
    "从注册以来完成的任务、签到、成就都记在这里，按时间由新到老。":
        "Everything you finish after signing up — tasks, check-ins, achievements — "
        "newest first.",
    "编辑签到奖励…": "Edit check-in rewards…",
    "点一行切换分区；按住 ⋮⋮ 上下拖可以换顺序":
        "Click a row to switch sections; drag the ⋮⋮ handle to reorder.",
    "＋ 新增": "+ Add", "＋ 新建": "+ New",
    "（当前：小）": "(current: Small)", "（当前：中）": "(current: Medium)",
    "（当前：大）": "(current: Large)",
    "已选 %d 条": "%d selected",
    "随机获得：": "Random drops: ",
    "商品分类": "Item categories", "便条分区": "Note sections",
    "全部 13": "All 13",
    "版本号": "Version",
    "🔒 编辑签到奖励…": "🔒 Edit check-in rewards…",
    "🔒 ＋ 新商品": "🔒 + New item",

    # ---- 预设（系统名 / 称呼 / 属性栏 / 属性）
    "修仙系统": "Cultivation system", "魔法系统": "Magic system",
    "成长系统": "Growth system", "我的系统": "My system",
    "道友": "Fellow cultivator", "法师": "Mage",
    "道行": "Cultivation", "魔纹": "Sigils", "属性": "Stats",
    "精神": "Spirit", "悟性": "Insight", "气运": "Fortune",
    "魔力": "Mana", "社交": "Social", "魅力": "Charm",
    "灵力": "Spirit power", "意志": "Willpower",
    "我": "Me", "还没有解锁": "Not unlocked yet",

    # ---- 新手任务标题 / 说明
    "整理一次桌面": "Tidy your desktop once",
    "系统的自动分类不准确时，就自己将零散的软件归类分类吧":
        "When auto-sorting guesses wrong, drag apps into the right section yourself.",
    "修改一次系统设定": "Change your system settings once",
    "每个人都有自己憧憬的系统，去设置处设定独属于你的系统吧":
        "Everyone pictures their own system — make it yours in Settings.",
    "更换一次背景": "Change the background once",
    "高级的体验往往是简洁的": "Great experiences are usually simple.",
    "新增或编辑一个属性": "Add or edit a stat",
    "创建一个独特的属性然后提升它吧": "Create a stat of your own and level it up.",
    "新增或编辑一个任务": "Add or edit a task",
    "新增或编辑一个物品": "Add or edit an item",
    "有了货币总得有可以兑换的东西吧，不过记得价格要合理呀，不然本系统就罢工啦":
        "Coins need something to buy — just keep the prices sane or the system goes on strike.",
    "新增或编辑一个成就": "Add or edit an achievement",
    "完成一个个或古怪或困难或有趣的成就，回头看，正是这些经历构成了你！":
        "Finish odd, hard or fun achievements — looking back, they are what made you.",
    "新增或编辑一个便条": "Add or edit a note",
    "记下你转瞬而逝的奇思妙想、或某一句激励你很久的话，也可以是最近新收获的小知识点（win+shift+s可快速截图）":
        "Capture a fleeting idea, a line that keeps you going, or a small thing you just learned (Win+Shift+S to screenshot).",
    "修改一次签到奖品": "Edit a check-in reward once",
    "每日签到能抽到什么，也可以由你说了算":
        "What the daily check-in rolls is up to you too.",

    # ---- 功能解锁名
    "更换系统设定": "Change system settings", "更换背景": "Change background",
    "新增属性": "Add stats", "新增任务": "Add tasks",
    "新增物品": "Add items", "新增成就": "Add achievements",
    "修改签到奖品": "Edit check-in rewards",

    # ---- 默认便条
    "少年有梦，不应止于心动，更应付之行动":
        "Dreams are not for the heart alone — act on them.",
    "既然选择了远方，便只顾风雨兼程":
        "Once you choose a far destination, you just keep walking.",
    "好景难遇，如你一般": "Rare scenery, rare people — like you.",
    "种一棵树最好的时间是十年前，其次是现在":
        "The best time to plant a tree was ten years ago; the next best is now.",
    "日日行，不怕千万里": "Walk every day and ten thousand miles is nothing.",
    "再勇敢一点": "Be a little braver.",
    "一以贯之的努力，不得懈怠的人生":
        "Steady effort, a life without slack.",
    "可以在设置中的记录中查看所有做过的事情":
        "Settings → Records keeps everything you have done.",
    "右键小白可以开启开机自动启动哦":
        "Right-click the pet to start with Windows.",
    "可以在便条中新增多个分区，如：a的知识点、b的知识点、菜谱等":
        "You can add note sections like \"A's notes\", \"Recipes\" and so on.",
    "可用键盘方向键的上下来滑动滚轮哦":
        "Use the arrow keys to scroll the list.",
    "你可以根据自己的情况对初始任务进行编辑或添加新任务。其实，你才是自己的系统":
        "Edit the starter tasks or add your own. In the end, you are the system.",

    # ---- 默认商店
    "热量换热量": "Calories for calories.",
    "美味Ψ(￣∀￣)Ψ": "Delicious Ψ(￣∀￣)Ψ",
    "小手机真好玩": "Phones are so fun.",
    "来场酣畅淋漓的K歌吧！": "Time for a proper karaoke session!",
    "美食": "Food", "休闲": "Leisure", "特殊": "Special",
    "KTV唱歌": "Karaoke night", "KTV": "Karaoke",
    "文字 / 文档": "Text / docs", "影音": "Media", "学习": "Study",

    # ---- 默认成就
    "玩会手机冷静一下吧": "Play on your phone and cool down.",
    "玩的时候认真玩": "When you play, play for real.",
    "初出茅庐": "First steps",
    "一代大侠初出茅庐": "A hero takes the first step",
    "恭喜宿主探索完本系统的所有功能^(*￣(oo)￣)^，接下来的旅途我会与你一起向前的！":
        "You have explored every feature. I will be with you for the rest of the journey!",
}

# AI 助手 / 大目标（0.6.0）
_EN.update({
    "目　标": "Goals",
    "AI 助手": "AI assistant",
    "AI 助手（系统自动规划分配任务）": "AI assistant (auto-plans and assigns tasks)",
    "系统自动规划分配任务：告诉系统你的大目标和你的个人情况，AI 会按你自设的难度等级生成每日、限时、特殊、无尽任务，并每天给出增删调整；你可以逐条接受或拒绝。":
        "Auto task planning: tell the system your big goal and your situation; AI creates daily / timed / special / endless tasks using your own difficulty levels and suggests daily add/remove changes that you accept or reject one by one.",
    "告诉 AI 你的大目标和你的情况，它会按你自设的难度等级生成每日 / 限时 / 特殊 / 无尽任务；每天启动时还能自动调整任务，由你逐条接受或拒绝。API Key 只保存在本机 config.json，导出的档案不会带上。":
        "Tell AI your big goal and your situation; it creates daily / timed / special / endless tasks using your own difficulty levels, and can auto-adjust them each day for you to accept or reject. The API key is stored only in the local config.json and is not included in exported profiles.",
    "启用 AI 助手": "Enable AI assistant",
    "开机自启动时自动调整任务": "Auto-adjust tasks at startup (needs Start with Windows)",
    "接口地址": "API base URL",
    "模型": "Model",
    "保存 AI 设置": "Save AI settings",
    "测试连接": "Test connection",
    "AI 已启用（模型：%s）": "AI is on (model: %s)",
    "AI 已启用，但还没有填好 API Key / 模型（去设置里填）":
        "AI is on, but the API key / model is missing (fill it in Settings)",
    "AI 未启用（去 设置 → AI 助手 里启用并填写 API Key）":
        "AI is off (enable it in Settings → AI assistant and enter an API key)",
    "今日调整（AI）": "Adjust today (AI)",
    "系统自动规划分配任务：告诉系统你的大目标和你的个人情况，AI 会按你自设的难度等级生成每日、限时、特殊、无尽任务，并每天给出增删调整（包括删去冗余重复的任务）；每个大目标每天可调整一次，增删都会先让你逐条接受或拒绝。":
        "Auto task planning: tell the system your big goal and your situation; AI creates daily / timed / special / endless tasks using your own difficulty levels and proposes daily add/remove changes (including removing redundant or duplicate tasks). Each big goal can be adjusted once per day; every change waits for your accept or reject.",
    "今日还可调整 %d / %d 个大目标": "Adjustable today: %d / %d goals",
    "今日已全部调整 ✓": "All adjusted today ✓",
    "今日已调整 ✓": "Adjusted today ✓",
    "「%s」今天已经调整过了，明天再来":
        "«%s» was already adjusted today — come back tomorrow",
    "今天的调整机会都用完了，明天再来":
        "Today's adjustment chances are used up — come back tomorrow",
    "这个目标不存在或已完成": "That goal does not exist or is already done",
    "添加": "Add",
    "新建大目标（AI 规划…）": "New big goal (AI plan…)",
    "AI 正在思考…": "AI is thinking…",
    "待确认的任务调整（%d）": "Pending task changes (%d)",
    "待确认的任务调整": "Pending task changes",
    "暂无待确认的任务调整。": "No pending task changes.",
    "全部接受": "Accept all",
    "全部拒绝": "Reject all",
    "接受": "Accept",
    "拒绝": "Reject",
    "大目标（%d）": "Goals (%d)",
    "大目标": "Big goals",
    "还没有大目标。点上面的「新建大目标（AI 规划…）」，把你的目标和情况告诉 AI，它会帮你拆成每日 / 限时 / 特殊 / 无尽任务。":
        "No big goals yet. Click “New big goal (AI plan…)” above, tell AI your goal and situation, and it will break it down into daily / timed / special / endless tasks.",
    "你的大目标": "Your big goal",
    "比如：考上 XX 大学 / 拿到 XX 工作机会（会发送给你配置的 AI 服务）":
        "e.g. Get into XX university / land the XX job offer (sent to the AI service you configured)",
    "你的个人情况": "Your situation",
    "截止日期（可选）": "Deadline (optional)",
    "新建大目标（AI 规划）": "New big goal (AI plan)",
    "编辑大目标": "Edit big goal",
    "删除大目标": "Delete big goal",
    "确定删除大目标「%s」吗？关联的任务不会被删除。":
        "Delete big goal «%s»? Its linked tasks will be kept.",
    "先写下你的大目标": "Write your big goal first",
    "大目标已更新": "Goal updated",
    "已删除大目标": "Goal deleted",
    "AI 设置已保存": "AI settings saved",
    "＋ 新增「%s」": "+ New «%s»",
    "%s · 难度：%s": "%s · difficulty: %s",
    "截止：%s": "Due: %s",
    "周期：每 %s 天": "Every %s days",
    "目标次数：%s": "Target: %s",
    "计时 %s 分钟": "Timer %s min",
    "额外惩罚：%s": "Extra penalty: %s",
    "－ 删除「%s」": "– Remove «%s»",
    "截止 %s": "Due %s",
    "已完成": "Done",
    "AI 调整": "AI adjust",
    "删除": "Delete",
    "编辑": "Edit",
    "关联任务：%d 个 · 已完成 %d 个": "Linked tasks: %d · done %d",
    "个人情况：%s": "Situation: %s",
    "规划摘要：%s": "Plan: %s",
    "里程碑：": "Milestones: ",
    "上次 AI 调整：%s": "Last AI adjustment: %s",
    "AI 已生成 %d 条任务，请在「目标」里接受或拒绝":
        "AI created %d tasks — accept or reject them on the Goals page",
    "AI 生成了 %d 条任务调整，请在「目标」里接受或拒绝":
        "AI suggested %d task changes — accept or reject them on the Goals page",
    "AI 今日没有需要调整的任务": "AI has no task changes for today",
    "有 %d 条待确认的 AI 任务调整，打开「目标」查看":
        "%d pending AI task changes — open the Goals page to review",
    "已接受 %d 条调整": "Accepted %d changes",
    "已全部拒绝": "Rejected all",
    "已拒绝": "Rejected",
    "AI 助手出错了：%s": "AI assistant error: %s",
    "连接成功：%s": "Connected: %s",
    "AI 助手正在思考，请稍候…": "AI assistant is busy, please wait…",
    "请先在 设置 → AI 助手 里填好 API Key 和模型":
        "First fill in the API key and model in Settings → AI assistant",
    "先处理完待确认的任务调整": "Handle the pending task changes first",
    "还没有大目标": "No big goals yet",
    "没有这条调整": "No such change",
    "这条任务已经不在了": "That task no longer exists",
    "未知的调整类型": "Unknown change type",
    "已接受「%s」": "Accepted «%s»",
    "已接受「%s」（已开启按难度自动分配奖励）":
        "Accepted «%s» (auto reward by difficulty is now on)",
    "已删除「%s」": "Deleted «%s»",
})

# ---------------------------------------------------------------- 动态句子
# 这些是"拼出来的"句子（带变量），用正则整体替换，r"..." 里用 \1 \2 引用分组。
_RULES = [
    # 成就条件（带 ○ / ✓ 前缀）
    (re.compile(r"^([○✓]) 完成任务「(.+?)」×(\d+)$"),
     r"\1 Complete task «\2» ×\3"),
    (re.compile(r"^([○✓]) 使用「(.+?)」×(\d+)$"), r"\1 Use «\2» ×\3"),
    (re.compile(r"^([○✓]) 「(.+?)」达到 (\d+) 层$"),
     r"\1 Stat «\2» reaches tier \3"),
    (re.compile(r"^([○✓]) 今日完成 (\d+) 个任务$"),
     r"\1 Complete \2 task(s) today"),
    (re.compile(r"^([○✓]) (.+?)数达到 (\d+)$"), r"\1 \2 balance reaches \3"),
    # 商店效果 / 奖励
    (re.compile(r"^使用效果：(.+)$"), r"Effect: \1"),
    (re.compile(r"^奖励：(.+)$"), r"Reward: \1"),
    (re.compile(r"^奖励等级（(\d+) 个：(.+)）$"), r"Reward levels (\1: \2)"),
    (re.compile(r"^签到奖励：(.+)$"), r"Check-in rewards: \1"),
    (re.compile(r"^累计签到 (\d+) 天 · 连续 (\d+) 天 · 今天还没签$"),
     r"Checked in \1 days · streak \2 · not yet today"),
    (re.compile(r"^累计签到 (\d+) 天 · 连续 (\d+) 天$"),
     r"Checked in \1 days · streak \2"),
    (re.compile(r"^第 (\d+) 步 · (.+)$"), r"Step \1 · \2"),
    (re.compile(r"^当前：(.+)$"), r"Current: \1"),
    (re.compile(r"^（当前：(.*)）$"), r"(current: \1)"),
    (re.compile(r"^目录：(.+)$"), r"Folder: \1"),
    (re.compile(r"^共 (\d+) 件$"), r"\1 items"),
    (re.compile(r"^共 (\d+) 条记录$"), r"\1 records"),
    (re.compile(r"^共 (\d+) 条$"), r"\1 entries"),
    (re.compile(r"^已达成 (\d+) / (\d+)$"), r"Unlocked \1 / \2"),
    (re.compile(r"^共 (\d+) 个用户$"), r"\1 user(s)"),
    # 便条 / 商店分区上的数量
    (re.compile(r"^想法 (\d+)$"), r"Ideas \1"),
    (re.compile(r"^好句 (\d+)$"), r"Quotes \1"),
    (re.compile(r"^知识点 (\d+)$"), r"Knowledge \1"),
    (re.compile(r"^系统小知识 (\d+)$"), r"Tips \1"),
    (re.compile(r"^美食 (\d+)$"), r"Food \1"),
    (re.compile(r"^休闲 (\d+)$"), r"Leisure \1"),
    (re.compile(r"^特殊 (\d+)$"), r"Special \1"),
    (re.compile(r"^购物 (\d+)$"), r"Shopping \1"),
    # 「固定Coins」「随机Coins下限」这类带货币名的字段
    (re.compile(r"^固定(.+)$"), r"Fixed \1"),
    (re.compile(r"^随机(.+)下限$"), r"Random \1 min"),
    (re.compile(r"^随机(.+)上限$"), r"Random \1 max"),
    # 引导按钮上的小红点：新　手 ●
    (re.compile(r"^(新[　 ]?手) ●$"), r"Guide ●"),
    # 分类按钮上的数量：全部 4 / 每日 3 / 限时 0 / 特殊 0 / 无尽 1
    (re.compile(r"^全部 (\d+)$"), r"All \1"),
    (re.compile(r"^每日 (\d+)$"), r"Daily \1"),
    (re.compile(r"^限时 (\d+)$"), r"Timed \1"),
    (re.compile(r"^特殊 (\d+)$"), r"Special \1"),
    (re.compile(r"^无尽 (\d+)$"), r"Endless \1"),
    (re.compile(r"^未达成 (\d+)$"), r"Locked \1"),
    (re.compile(r"^已达成 (\d+)$"), r"Unlocked \1"),
    # 倒计时：每 1 天 · 2026-12-09 23:59 · 剩 3 小时
    (re.compile(r"^每 (\d+) 天 · (.+) · 剩 (\d+) 小时$"),
     r"Every \1 day · \2 · \3h left"),
    (re.compile(r"^每 (\d+) 天 · (.+) · 剩 (\d+) 分钟$"),
     r"Every \1 day · \2 · \3m left"),
    (re.compile(r"^每 (\d+) 天 · (.+)$"), r"Every \1 day · \2"),
    (re.compile(r"^剩 (\d+) 小时$"), r"\1h left"),
    (re.compile(r"^剩 (\d+) 分钟$"), r"\1m left"),
    (re.compile(r"^剩余 (\d{2}):(\d{2})$"), r"\1:\2 left"),
    (re.compile(r"^计时 (\d+) 分钟$"), r"Timer \1 min"),
    (re.compile(r"^使用需计时 (\d+) 分钟$"), r"Use takes \1 min"),
    (re.compile(r"^开始计时 (\d+) 分钟$"), r"Started a \1 minute timer"),
    (re.compile(r"^已完成 (\d+) 次$"), r"Done \1 times"),
    (re.compile(r"^(\d+) / (\d+)$"), r"\1 / \2"),
    (re.compile(r"^奖励 \+(\d+) (.+)$"), r"Reward +\1 \2"),
    (re.compile(r"^失败 (.+)$"), r"Penalty \1"),
    (re.compile(r"^余额 (-?\d+) (.+)$"), r"Balance \1 \2"),
    (re.compile(r"^欢迎，(.+)$"), r"Welcome, \1"),
    (re.compile(r"^完成任务「(.+?)」：(.+)$"), r"Task completed «\1»: \2"),
    (re.compile(r"^完成任务「(.+?)」$"), r"Task completed «\1»"),
    (re.compile(r"^「(.+?)」完成，奖励 (.+)$"), r"«\1» done — reward: \2"),
    (re.compile(r"^「(.+?)」完成$"), r"«\1» done"),
    (re.compile(r"^任务「(.+?)」失败了：(.+)$"), r"Task «\1» failed: \2"),
    (re.compile(r"^任务「(.+?)」失败了$"), r"Task «\1» failed"),
    (re.compile(r"^任务「(.+?)」补记为完成：(.+)$"), r"Task «\1» marked done: \2"),
    (re.compile(r"^任务「(.+?)」补记为完成$"), r"Task «\1» marked done"),
    (re.compile(r"^任务「(.+?)」改记为未完成：(.+)$"), r"Task «\1» marked failed: \2"),
    (re.compile(r"^任务「(.+?)」改记为未完成$"), r"Task «\1» marked failed"),
    (re.compile(r"^撤销了「(.+?)」的一次结算$"), r"Undid one settlement of «\1»"),
    (re.compile(r"^已撤销：(.+)$"), r"Undone: \1"),
    (re.compile(r"^已改为完成：(.+)$"), r"Marked done: \1"),
    (re.compile(r"^已改为未完成：(.+)$"), r"Marked failed: \1"),
    (re.compile(r"^「(.+?)」(.+?) 这一轮没完成，扣(.+)$"),
     r"«\1» missed the \2 round — deducted \3"),
    (re.compile(r"^限时任务「(.+?)」已过期：(.+)$"),
     r"Timed task «\1» expired: \2"),
    (re.compile(r"^限时任务「(.+?)」已过期$"), r"Timed task «\1» expired"),
    (re.compile(r"^限时任务「(.+?)」过期未完成，已扣(.+)$"),
     r"Timed task «\1» expired — deducted \2"),
    (re.compile(r"^限时任务「(.+?)」已到期，移出任务列表$"),
     r"Timed task «\1» expired and was removed from the list"),
    (re.compile(r"^达成成就「(.+?)」：(.+)$"), r"Achievement «\1» unlocked: \2"),
    (re.compile(r"^达成成就「(.+?)」$"), r"Achievement «\1» unlocked"),
    (re.compile(r"^属性「(.+?)」升到第 (\d+) 层$"),
     r"Stat «\1» reached tier \2"),
    (re.compile(r"^属性「(.+?)」从第 (\d+) 层升级为第 (\d+) 层$"),
     r"Stat «\1» went from tier \2 to \3"),
    (re.compile(r"^使用「(.+?)」：(.+)$"), r"Used «\1»: \2"),
    (re.compile(r"^使用「(.+?)」$"), r"Used «\1»"),
    (re.compile(r"^使用「(.+?)」×(\d+)$"), r"Used «\1» ×\2"),
    (re.compile(r"^兑换「(.+?)」，花费 (\d+)$"), r"Redeemed «\1» for \2"),
    (re.compile(r"^删除「(.+?)」$"), r"Delete «\1»"),
    (re.compile(r"^(.+?)×(\d+)$"), r"\1×\2"),
    (re.compile(r"^(.+?)\s*·\s*(\d+)\s*个项目$"), r"\1 · \2 items"),
    (re.compile(r"^(.+?)\s*·\s*(\d+)\s*个软件$"), r"\1 · \2 apps"),
    (re.compile(r"^(.+?) · 空分区$"), r"\1 · empty"),
    (re.compile(r"^「(.+?)」$"), r"«\1»"),
    (re.compile(r"^\+(\d+) (.+)$"), r"+\1 \2"),
    (re.compile(r"^(.+?)\+(\d+) 经验$"), r"\1 +\2 exp"),
    (re.compile(r"^(.+?)-(\d+) 经验$"), r"\1 -\2 exp"),
    (re.compile(r"^已接受「(.+?)」（已开启按难度自动分配奖励）$"),
     r"Accepted «\1» (auto reward by difficulty is now on)"),
    (re.compile(r"^已接受「(.+?)」$"), r"Accepted «\1»"),
    (re.compile(r"^已删除「(.+?)」$"), r"Deleted «\1»"),
]


_COUNT_RX = re.compile(r"^(.+?)[\s\u3000]+(\d+)$")


def T(text):
    """把一句中文（或已经拼好的中文句子）翻成当前语言；翻不了就原样返回。"""
    if _current == "zh" or not isinstance(text, str) or not text:
        return text
    hit = _EN.get(text)
    if hit is not None:
        return hit
    # 「想法   0」「全部 13」这种「名字 + 数量」：拆开翻名字（空格数量不敏感）
    m = _COUNT_RX.match(text)
    if m:
        name = _EN.get(m.group(1))
        if name is not None:
            return "%s %s" % (name, m.group(2))
    for rx, rep in _RULES:
        if rx.match(text):
            return rx.sub(rep, text)
    return text


# ---------------------------------------------------------------- Tk 钩子
_HOOKED = False


def install_hooks() -> None:
    """给 Tk 控件加一层翻译（只加一次）。

    页面里大量文字是以 `text="…"` 交给 Label / Button 的，统一在这里翻，
    省得逐个改调用点；菜单项和 Canvas 上的文字同理。
    """
    global _HOOKED
    if _HOOKED:
        return
    try:
        import tkinter as tk
    except Exception:                 # 没有 tk 的环境（比如移动端导出）只跳过 UI 钩子
        return
    _HOOKED = True

    def wrap_widget(cls):
        orig = cls.__init__

        def init(self, *args, **kwargs):
            val = kwargs.get("text")
            if isinstance(val, str) and val:
                kwargs["text"] = T(val)
            orig(self, *args, **kwargs)

        cls.__init__ = init

    for cls in (tk.Label, tk.Button, tk.Radiobutton, tk.Checkbutton,
                tk.Menubutton, tk.LabelFrame, tk.Message):
        try:
            wrap_widget(cls)
        except Exception:
            pass
        # 很多地方是建好控件后再 configure(text=...)，这里也顺带翻一下
        for name in ("configure", "config"):
            if not hasattr(cls, name):
                continue
            orig_cfg = getattr(cls, name)

            def make_cfg(orig_cfg):
                def cfg(self, *args, **kwargs):
                    val = kwargs.get("text")
                    if isinstance(val, str) and val:
                        kwargs["text"] = T(val)
                    return orig_cfg(self, *args, **kwargs)
                return cfg

            try:
                setattr(cls, name, make_cfg(orig_cfg))
            except Exception:
                pass

    # 菜单项文字
    for name in ("add_command", "add_cascade", "add_radiobutton",
                 "add_checkbutton", "add_separator"):
        if not hasattr(tk.Menu, name):
            continue
        orig = getattr(tk.Menu, name)

        def make(orig):
            def add(self, *args, **kwargs):
                for key in ("label", "command_label"):
                    if isinstance(kwargs.get(key), str):
                        kwargs[key] = T(kwargs[key])
                return orig(self, *args, **kwargs)
            return add

        setattr(tk.Menu, name, make(orig))

    # Canvas 上的文字（对话框标题/提示、气泡等）
    orig_text = tk.Canvas.create_text

    def create_text(self, *args, **kwargs):
        val = kwargs.get("text")
        if isinstance(val, str) and val:
            kwargs["text"] = T(val)
        return orig_text(self, *args, **kwargs)

    tk.Canvas.create_text = create_text
