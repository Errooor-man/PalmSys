# 移动端业务逻辑层（Android / iOS）

这个文件夹是从桌面版 `app/` **导出**的一份「系统」数据层快照，给另一个工作台做移动端用。
**不在 git 仓库里**（`.gitignore` 已忽略 `mobile_logic/`）；桌面版逻辑更新后，重新导出即可：

```powershell
python scripts\export_mobile_logic.py
```

当前导出版本：**{{VERSION}}**（见 `version.txt`）。

## 里面有什么

```
mobile_logic/
├─ README.md               ← 本文件：数据模型 / API / 移植指南
├─ selfcheck.py            ← 无界面自检（纯数据层，跑一遍主要业务）
├─ defaults.json           ← 中/英两套初始数据（4 种预设的任务/商店/成就/便条/教程…）
├─ i18n_table.json         ← 中→英翻译表（移动端多语言可直接用）
├─ version.txt             ← 来源版本
└─ zs_core/                ← 纯逻辑 Python 包（无 UI、无 Windows 依赖）
   ├─ __init__.py
   ├─ system.py            ← 核心：任务/成就/商店/物品/便条/记录/签到/奖励/教程
   ├─ store.py             ← 桌面分区配置（手机端可映射为「分组」）
   ├─ peak.py              ← 时段计价（高峰 / 空闲）
   ├─ i18n.py              ← 中英翻译表 + 动态句子规则
   └─ _build_lang.py       ← 构建期默认语言
```

> `zs_core` 里**不含**：窗口/控件（tkinter）、Windows API（桌面图标、剪贴板、任务栏）、
> 应用图标提取、资源（图标/桌宠帧）。这些在移动端都要用平台原生能力重写。

## 先跑一下自检

```powershell
cd mobile_logic
python selfcheck.py
# OK: 业务逻辑层自检通过（用户/任务/惩罚/改判/成就/商店/便条/持久化/多语言）
```

自检覆盖：建用户 → 默认数据 → 完成任务 → 放弃扣惩罚 → 结算改判 → 成就领取 →
商店购买/使用 → 便条 → 存档重读 → 中英文切换 → 时段名。**可当移植时的验收清单。**

## 数据文件格式（和桌面版一致，移动端可直接沿用）

```
data/
├─ users.json                     索引：{"users":[{"id":"u…","name":"…","created":"2026-12-14"}],"active":"u…"}
├─ users/<uid>.json               一个用户的全部系统数据（见下）
├─ users/<uid>/notes/
│  ├─ note-YYYYMMDD-HHMMSS-xxxx.txt     便条正文（纯文本）
│  ├─ note-… .json                      该便条的元数据：{"section":"好句","images":[…],"files":[…]}（没有就默认「想法」）
│  ├─ _img/note-…/                      该便条的图片
│  └─ _file/note-…/                     该便条的附件
├─ config.json                    桌面分区（Store）：{"partitions":[{"id":"…","name":"办公","color":0,"apps":[…]}],"dock":{…},"button":{…}}
├─ cache/                         图标缓存（桌面端用，可忽略）
└─ icons/                         桌面快捷方式图标（桌面端用，可忽略）
```

### `users/<uid>.json` 顶层字段

| 字段 | 说明 |
| --- | --- |
| `version` | 数据版本（当前 1） |
| `system` | `{type,name,currency,user_title,attr_label,page_bg,font_size,language}` |
| `user` | `{name,created}` |
| `wallet` | 货币余额（可负，下限 `WALLET_MIN = -100`） |
| `attributes` | `[{id,name,exp,desc}]`（层数由 `LEVEL_TIERS` 换算，每层 10 / 100 / 1000… 经验） |
| `tasks` | 任务数组（见下） |
| `shop` | 商品数组（见下） |
| `inventory` | 背包 `[{id,name,qty,effects,random,wallet,wallet_random,drops,timer,timer_minutes,category,cost}]` |
| `achievements` | 成就数组（见下） |
| `log` / `history` | 最近动态 / 记录（history 里带完整奖励/惩罚文字） |
| `settlements` | 最近结算（最多 60 条），「最近结算」面板与改判用 |
| `tutorial` | `{stage, flags, skipped}` 新手任务进度 |
| `checkin` | `{last,days,streak,rewards:[{name,qty,pct,fixed}]}` |
| `auto_reward` | 自动奖励：`{task:bool, achv:bool, levels:[{key,name,items,attrs,wallet,attrs_fail,wallet_fail}]}` |
| `note_sections` | 便条分区名列表 |
| `shop_sections` | 商品分类名列表 |
| `usage` | 物品使用次数（成就「使用 N 次」条件用） |
| `stats` | `{completed, spent}` |
| `timers` | 任务/物品计时状态（见 `timer_state`） |

### 任务对象（`tasks[i]`）

```jsonc
{
  "id": "t…", "name": "背 10 个单词", "desc": "每天十个，积少成多",
  "kind": "daily",          // daily 每日 / timed 限时 / once 特殊 / endless 无尽
  "target": 1, "progress": 0, "done": false, "completions": 0,
  "reward": {"wallet": 2, "attrs": {"学识": 1}, "wallet_random": [], "attrs_random": {}, "items": []},
  "penalty": {"attrs": {"学识": -1}},
  "due": "",                // 每日+截止：'YYYY-MM-DD HH:MM'；限时任务同样
  "period": 1,              // 每日任务的周期（天）
  "reset": "2026-12-14",    // 无截止每日任务的清零日期
  "created": "2026-12-14 10:00:00",
  "auto_level": "", "auto_attrs": [],   // 自动奖励（开 auto_reward.task 时）
  "timer": false, "timer_minutes": 25, // 计时型任务
  "failed": true,           // 主动放弃/过期失败
  "last_grant": {"wallet":2,"attrs":{…},"items":[…],"log_id":"l…"},
  "grants": [ … ],          // 无尽任务的每次发放记录
  "last_penalty": {"wallet":0,"attrs":{…}}
}
```

奖励/惩罚里的 `wallet_random: [lo,hi]`、`attrs_random: {属性:[lo,hi]}` 是随机区间（含两端）；
`items: [{name, qty}]`；自动奖励按 `auto_reward.levels` 的区间随机。

### 成就对象

```jsonc
{ "id":"h…", "name":"背单词大王", "desc":"…",
  "conditions":[ {"kind":"task","task_id":"t…","need":30} ],
  "reward":{"wallet":0,"attrs":{},"wallet_random":[10,50],"attrs_random":{"学识":[5,30]},"items":[]},
  "claimed":false, "claimed_at":"", "granted":{…} }
```

条件类型：`task`（`task_id`,`need`）、`attr`（`attr_name`,`need` 层数）、
`item`（`item_name`,`need` 使用次数）、`wallet`（`need` 余额）、`today`（`need` 今日完成数）、
`tutorial`（`need` 教程进度）、缺省 = 累计完成数。**全部满足才达成**，点「领取」时发奖。

### 商品对象

```jsonc
{ "id":"s…", "name":"小金币袋", "cost":5, "desc":"…", "category":"特殊",
  "effects":{"快乐":2}, "random":{"快乐":[0,2]},
  "wallet":0, "wallet_random":[0,9],      // 使用/兑换时的货币效果（随机区间）
  "drops":[{"name":"小炸鸡","qty":1,"pct":50}],   // 随机掉落（概率独立）
  "timer":false, "timer_minutes":25 }
```

## API 速查（`zs_core.system.SystemData`，共 140+ 方法，移动端只需实现用到的）

**用户/存档**：`UserStore(work_dir)` → `register(name,preset)`, `set_active(id)`, `load_system(id)`；
`SystemData.save()` / 每次改动都会自动 `save()`（写临时文件再 `os.replace`，原子写）。

**钱包/日志**：`wallet`, `_add_wallet`, `spend`, `earn`, `log`, `log_history`, `history()`,
`del_history`, `drop_history`, `clear_log`, `checkin*`。

**属性**：`attributes()`, `attr_by_name(name)`, `attr_view(a)`（返回层数/进度）,
`add_attribute`, `update/set_attribute`, `rename_attribute`, `del_attribute`, `bump_attribute(name, delta)`（经验下限 0）。

**任务**：`tasks()`, `task_by_id`, `add_task(name, kind, target, desc, reward, penalty, due, period, …)`,
`update_task`, `del_task`, `complete(tid)`（推进度/发奖/写记录）, `undo(tid)`（退回奖励）,
`give_up(tid)`（扣惩罚）, `resettle(sid, "undo"|"done"|"failed")`（最近结算改判）,
`settlements(n=10)`, `refresh_daily()`, `check_cycles()`（每日截止自动新一轮 + 扣分）,
`check_expired()`（限时任务过期）,
计时：`timer_state`, `timer_remaining`, `start_task_timer`, `cancel_task_timer`, `settle_task_timer`,
`start_item_timer`, `cancel_item_timer`, `settle_item_timer`。

**商店/物品**：`shop()`, `shop_by_id`, `add_shop_item`, `update_shop_item`, `del_shop_item`,
`shop_categories`, `add_shop_section`, `rename_shop_section`, `del_shop_section`,
`buy(sid)`, `inventory()`, `add_inventory`, `use_item(iid)`, `recycle_price`, `recycle_item`, `del_inventory`。

**成就**：`achievements()`, `condition_progress(cond)`, `achievement_progress(ach)`,
`achievement_met(ach)`, `add/update/del_achievement`, `claim_achievement(aid)`。

**自动奖励**：`auto_reward`, `auto_reward_on("task"|"achv")`, `set_auto_reward*`,
`auto_levels`, `add/update/del_auto_level`, `task_reward(task)`, `achievement_reward(ach)`。

**便条**：`list_notes()`, `add_note(text, images, section, files)`, `update_note`, `del_note`,
`del_notes`, `move_notes`, `move_section`, `note_sections`, `add/rename/del_note_section`,
`note_section(file)`, `note_images(file)`, `note_files(file)`, `random_note_entry()`。

**教程/解锁**：`tutorial()`, `tutorial_index()`, `tutorial_current()`, `mark_tutorial(key)`,
`feature_unlocked(feature)`, `feature_locked_text`, `tutorial_skip()`, `tutorial_done`。

**其它模块**：`store.Store(path)`（桌面分区：`partitions`, `add_partition`, `rename_partition`,
`remove_partition`…；移动端可当「分组」用）；`peak.label(moment)`（时段名与价格：高峰/空闲，
按北京时间、含法定节假日表）；`i18n.T(text)` + `set_language("zh"|"en")`（翻译表）。

## 关键业务规则（移植时别丢）

1. **经验下限 0**：`bump_attribute` 扣到 0 就停；`_apply_penalty` 记录的是**实际变化**（扣不动就记 0）。
2. **结算可改判**：完成/失败都会写 `settlements`；`resettle` 先撤销原效果（退奖励 / 还惩罚），再按新结果重算；
   已撤销的条目不再显示。经验有下限，来回改判不会凭空生出经验（实测）。
3. **自动奖励**：开启后任务/成就完成时按等级区间随机；失败按 `*_fail` 区间随机扣（含负数=惩罚）。
4. **成就条件**全部满足才可领；领取后 `claimed=True` 且记录奖励到 `history`（`达成成就「X」：+7 金币…`）。
5. **每日任务**：无 `due` 时按自然日清零（`refresh_daily`）；有 `due` 时到点自动开新一轮并补扣漏掉的轮次（最多 30 轮）。
6. **限时任务**过期即扣一次惩罚并从 `tasks` 移除（记录保留）。
7. **无尽任务**每次 `complete` 都发奖并追加到 `grants`，`undo` 可以一直退。
8. **随机数**：奖励/惩罚/掉落/签到都是独立随机；`random.choices` 按 `pct` 权重。
9. **时段计价**：周一至周五（除法定节假日）高峰=全价，其余空闲=半价（`peak.slot()` 返回 `(key,name,price)`）。
10. **文字**：默认数据与便条在中文建档时存中文、英文建档时存英文（`_t()`），显示时再翻译；切换语言不回改已存文本。

## 移动端移植建议

| 平台 | 建议 |
| --- | --- |
| **Android（Kotlin）** | 数据层用 Kotlin 重写，JSON 存储可用 `kotlinx.serialization` + 内部存储 `filesDir`；桌面图标不可用，但可以做成「应用分组 / 快捷方式」；任务计时用 `AlarmManager` / `WorkManager` 通知。 |
| **iOS（Swift）** | `Codable` 直接映射上面的 JSON；`UserNotifications` 做任务截止/计时通知；便条文件放 `Documents/`；桌面分区概念可改为「标签」。 |
| **跨平台（Flutter / KMP）** | 数据 schema 与规则直接用本目录 JSON/文档；`defaults.json` 可作为首次启动种子数据，`i18n_table.json` 可做中英资源。 |
| **要不要直接用 Python？** | 不建议在手机上内嵌 CPython；上面的规则/格式都写清了，用原生重写即可。 |

**必须重写（平台相关）**：桌面图标整理（Android 只能管理应用快捷方式；iOS 没有桌面图标概念）、
全局悬浮窗（Android 需 `SYSTEM_ALERT_WINDOW`；iOS 不允许）、资源管理器拖拽、任务栏隐藏、开机自启、
图标提取（桌面版 `icons.py`）、便条图片处理（桌面版 `noteimg.py` 用 ctypes 调 GDI+）。

**可以直接照搬的**：本目录的 `zs_core` 逻辑（移植为 Kotlin/Swift 时逐函数对照）、
`defaults.json` 的初始任务/成就/商店/便条/教程、`i18n_table.json` 的文案翻译、
数据文件结构与字段含义。

## 与桌面版保持同步

桌面版逻辑改动后（`app/system.py`、`store.py`、`peak.py`、`i18n.py`）：

```powershell
python scripts\export_mobile_logic.py
```

会重新拷贝 `zs_core/`、重新生成 `defaults.json` / `i18n_table.json`、跑一遍 `selfcheck.py`。
本目录不进 git，所以不会污染仓库；需要分享给另一工作台时，直接拷这个文件夹（或打包 zip）。
