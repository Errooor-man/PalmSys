# -*- coding: utf-8 -*-
"""AI 助手：把大目标拆成任务 / 每天调整任务（OpenAI 兼容接口，默认 DeepSeek）。

只依赖标准库，不依赖 tkinter，桌面端和自检脚本都能用。
"""
from __future__ import annotations

import datetime as dt
import json
import re
import urllib.error
import urllib.request
import uuid

DEFAULT_BASE = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
KINDS = ("daily", "timed", "once", "endless")
MAX_TASKS = 14
MAX_ADJUST_ADD = 3
MAX_ADJUST_REMOVE = 2

_DUE_RE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?")


class AIError(Exception):
    """AI 调用失败（给用户看的友好文字）。"""


def default_cfg() -> dict:
    return {"enabled": False, "auto_start": False, "base_url": DEFAULT_BASE,
            "model": DEFAULT_MODEL, "api_key": ""}


# ---------------------------------------------------------------- HTTP
def _post(url: str, payload: dict, api_key: str, timeout: float) -> str:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + api_key,
                 "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        raise _HttpError(exc.code, detail)
    except Exception as exc:
        raise AIError("网络请求失败：%s" % exc)
    try:
        data = json.loads(raw)
    except Exception:
        raise AIError("接口返回的不是 JSON：%s" % raw[:120])
    try:
        msg = data["choices"][0]["message"]
        content = msg.get("content")
        if content is None:
            content = msg.get("reasoning_content") or ""
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        return content
    except Exception:
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            raise AIError("接口报错：%s" % (err.get("message") or err))
        raise AIError("接口返回格式不对：%s" % raw[:160])


class _HttpError(Exception):
    def __init__(self, code: int, detail: str):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


def _http_message(code: int, detail: str) -> str:
    if code == 401:
        return "API Key 无效或已失效（401）"
    if code == 402:
        return "账户余额不足（402）"
    if code == 404:
        return "接口地址不对（404）：检查 Base URL（默认 https://api.deepseek.com）"
    if code == 429:
        return "请求太频繁或额度用尽（429），稍后再试"
    if 500 <= code < 600:
        return "模型服务暂时不可用（%d），稍后再试" % code
    tail = ("：" + detail.strip()[:120]) if detail.strip() else ""
    return "接口返回错误（%d）%s" % (code, tail)


def chat(cfg: dict, messages: list, *, timeout: float = 90,
         json_mode: bool = True, max_tokens: int | None = None) -> str:
    """调用 OpenAI 兼容的 /chat/completions，返回内容文本。"""
    base = str(cfg.get("base_url") or DEFAULT_BASE).strip().rstrip("/")
    model = str(cfg.get("model") or DEFAULT_MODEL).strip()
    key = str(cfg.get("api_key") or "").strip()
    if not key:
        raise AIError("还没有填 API Key：请打开 设置 → AI 助手 填写")
    if not base:
        raise AIError("接口地址为空")
    if not model:
        raise AIError("模型名为空")
    url = base if base.endswith("/chat/completions") else base + "/chat/completions"
    payload = {"model": model, "messages": messages, "stream": False,
               "temperature": 0.4}
    if max_tokens:
        payload["max_tokens"] = int(max_tokens)
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        return _post(url, payload, key, timeout)
    except _HttpError as exc:
        if exc.code == 400 and json_mode:
            payload.pop("response_format", None)
            try:
                return _post(url, payload, key, timeout)
            except _HttpError as exc2:
                raise AIError(_http_message(exc2.code, exc2.detail))
        raise AIError(_http_message(exc.code, exc.detail))


def test_connection(cfg: dict, timeout: float = 30) -> str:
    text = chat(cfg, [{"role": "user", "content": "只回复两个字：收到"}],
                timeout=timeout, json_mode=False, max_tokens=16)
    return (text or "").strip()[:40]


# ---------------------------------------------------------------- JSON
def extract_json(text: str):
    """从模型输出里取出 JSON 对象（允许 ```json 代码块和前后废话）。"""
    s = (text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        try:
            return json.loads(s[i:j + 1])
        except Exception:
            pass
    raise AIError("AI 返回的不是有效 JSON，请再试一次")


# ---------------------------------------------------------------- 清洗
def _int(v, lo: int, hi: int, default: int) -> int:
    try:
        n = int(float(v))
    except Exception:
        return default
    return max(lo, min(hi, n))


def _level_key(raw, levels: list) -> str:
    keys = [str(lv.get("key") or "") for lv in levels if lv.get("key")]
    names = {str(lv.get("name") or "").strip().lower(): lv.get("key")
             for lv in levels if lv.get("key")}
    text = str(raw or "").strip()
    if text in keys:
        return text
    if text.lower() in names:
        return str(names[text.lower()])
    for k, lv in zip(keys, levels):
        if str(lv.get("name") or "").strip() == text:
            return str(k)
    return keys[0] if keys else ""


def _clean_attrs(raw, attrs: list) -> list:
    names = [str(a) for a in attrs if a]
    if isinstance(raw, str):
        raw = [x.strip() for x in re.split(r"[,，、/]", raw) if x.strip()]
    if isinstance(raw, list):
        picked = []
        for x in raw:
            s = str(x or "").strip()
            if s in names and s not in picked:
                picked.append(s)
        if picked:
            return picked
    return list(names)


def _parse_due(raw, kind: str, today: dt.date, deadline: dt.date | None) -> str:
    text = str(raw or "").strip()
    m = _DUE_RE.search(text)
    due_dt = None
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) else 23
        mm = int(m.group(5)) if m.group(5) else 59
        try:
            due_dt = dt.datetime(y, mo, d, hh, mm)
        except ValueError:
            due_dt = None
    if due_dt is not None:
        if due_dt.date() < today:
            due_dt = dt.datetime.combine(today, dt.time(23, 59))
        if deadline and due_dt.date() > deadline:
            due_dt = dt.datetime.combine(deadline, dt.time(23, 59))
    elif kind in ("timed", "once"):
        if deadline:
            due_dt = dt.datetime.combine(deadline, dt.time(23, 59))
        else:
            due_dt = dt.datetime.combine(today + dt.timedelta(days=14),
                                         dt.time(23, 59))
    return due_dt.strftime("%Y-%m-%d %H:%M") if due_dt else ""


def _date_of(text: str) -> dt.date | None:
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(text or ""))
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


_PENALTY_HINTS = ("惩罚", "处罚", "罚款", "扣钱", "扣币", "扣货币", "扣属性",
                  "扣经验", "扣除", "罚", "未完成", "没完成", "失败",
                  "punish", "penalty", "deduct", "fail", "consequence")


def _mentions_penalty(*texts) -> bool:
    """用户的个人情况/大目标里是否明确提到失败惩罚。

    只有明确提到时才让 AI 给任务加额外惩罚；否则任务的失败后果由
    「自动分配奖励」等级里已经设置好的失败扣除自动生效，不重复设置。
    """
    joined = " ".join(str(t or "") for t in texts).lower()
    return any(k in joined for k in _PENALTY_HINTS)


def _clean_penalty(raw, attrs: list) -> dict:
    """解析 AI 给出的额外失败惩罚：只接受属性负整数（任务级惩罚只支持属性）。"""
    if not isinstance(raw, dict):
        return {}
    rows = raw.get("attrs")
    if not isinstance(rows, dict):
        return {}
    names = {str(a) for a in attrs}
    out = {}
    for key, val in rows.items():
        name = str(key or "").strip()
        if name not in names:
            continue
        try:
            n = int(float(val))
        except Exception:
            continue
        if n:
            out[name] = max(-100, min(-1, -abs(n)))
    return {"attrs": out} if out else {}


def clean_task(raw, levels: list, attrs: list, today: dt.date,
               deadline: dt.date | None = None, goal_title: str = "",
               allow_penalty: bool = False):
    """把模型给的一条任务清理成可写入的数据；不合格返回 None。

    默认不带任务级的失败惩罚（失败扣什么由用户在自动奖励等级里设置好）；
    仅当用户在大目标/个人情况里明确提到惩罚（allow_penalty=True）时才保留。
    """
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or raw.get("title") or "").strip()[:40]
    if not name:
        return None
    kind = str(raw.get("kind") or "daily").strip().lower()
    if kind not in KINDS:
        kind = "daily"
    target = _int(raw.get("target"), 1, 999, 1)
    period = _int(raw.get("period"), 1, 90, 1)
    desc = str(raw.get("desc") or raw.get("description") or "").strip()[:300]
    level = _level_key(raw.get("level") or raw.get("difficulty"), levels)
    auto_attrs = _clean_attrs(raw.get("attrs") or raw.get("auto_attrs"), attrs)
    timer = bool(raw.get("timer")) or str(raw.get("mode") or "").lower() == "timer"
    timer_min = _int(raw.get("timer_minutes"), 5, 300, 25)
    due = _parse_due(raw.get("due"), kind, today, deadline)
    if kind == "endless":
        due = ""
    goal = str(raw.get("goal") or goal_title or "").strip()[:80]
    spec = {"name": name, "desc": desc, "kind": kind, "target": target,
            "period": period, "due": due, "level": level,
            "auto_attrs": auto_attrs, "mode": "timer" if timer else "manual",
            "timer_minutes": timer_min, "goal": goal}
    penalty = _clean_penalty(raw.get("penalty"), attrs) if allow_penalty else {}
    if penalty:
        spec["penalty"] = penalty
    return spec


def _clean_milestones(raw) -> list:
    out = []
    if not isinstance(raw, list):
        return out
    for row in raw[:8]:
        if isinstance(row, str):
            name, due = row, ""
        elif isinstance(row, dict):
            name = str(row.get("name") or row.get("title") or "").strip()
            due = str(row.get("due") or "").strip()
        else:
            continue
        if not name:
            continue
        d = _date_of(due)
        out.append({"name": name[:60], "due": d.isoformat() if d else ""})
    return out


def _level_lines(levels: list) -> str:
    rows = []
    for lv in levels:
        key = str(lv.get("key") or "")
        name = str(lv.get("name") or key)
        hint = str(lv.get("hint") or "").strip()
        tail = ("；奖励参考：" + hint) if hint else ""
        rows.append("- key=%s，name=%s%s" % (key, name, tail))
    return "\n".join(rows) or "- key=easy，name=简单"


def _lang_name(lang: str) -> str:
    return "英文（English）" if lang == "en" else "中文"


# ---------------------------------------------------------------- 规划：大目标
def _chat_json(cfg: dict, messages: list, timeout: float, max_tokens: int):
    """调用模型并解析 JSON；不是合法 JSON 时带提示重试一次。"""
    last = None
    for attempt in range(2):
        content = chat(cfg, messages, timeout=timeout, json_mode=True,
                       max_tokens=max_tokens)
        try:
            return extract_json(content)
        except AIError as exc:
            last = exc
            if attempt == 0:
                messages = list(messages) + [{
                    "role": "user",
                    "content": "上一次的输出不是合法 JSON。请只输出一个合法 JSON "
                               "对象，不要任何解释或 Markdown 代码块。"}]
    raise last or AIError("AI 返回的不是有效 JSON")


def plan_goal(cfg: dict, *, goal: str, profile: str = "", deadline: str = "",
              levels: list, attrs: list, currency: str = "", lang: str = "zh",
              today: dt.date | None = None, existing_names: list | None = None,
              timeout: float = 120) -> dict:
    """把大目标拆成任务计划：{"summary","milestones","tasks"}。"""
    today = today or dt.date.today()
    deadline_d = _date_of(deadline)
    name_list = ""
    if existing_names:
        name_list = "、".join(str(n) for n in existing_names[:40])
    user = """今天是 {today}。请用{language}写任务名字和说明。
【大目标】{goal}
【个人情况】{profile}
【截止日期】{deadline}
【可选属性】{attrs}
【货币名称】{currency}
【可选难度等级（level 只能填 key；请按工作量选择相称的难度）】
{levels}
【已有任务（不要重名）】{existing}

请生成 6~14 条任务，覆盖「每日 / 限时 / 特殊（一次）/ 无尽」中合适的类型：
- kind="daily" 每日任务：period 1~7 天一轮，target 是每轮次数；可留空 due（每天清零）或设 due；
- kind="timed" 限时任务：必须设 due（YYYY-MM-DD HH:MM），需在截止日期前，target 可大于 1；
- kind="once" 特殊 / 一次性任务：可设 due；
- kind="endless" 无尽任务：持续累计，target 一般 1，due 留空。
要求：
1. 难度 level 必须从上面列出的 key 里选，并和工作量相称；
2. attrs 选 1~2 个最相关的属性原名（只能从「可选属性」里选）；
3. 每日任务最多 2 条，要现实、可坚持；其他类型分担阶段性任务；
4. 任务名不超过 20 个字，做得到、可验证；desc 一句话写清怎么做（≤60 字）；
5. 需要计时的任务设 "timer": true 和 timer_minutes（10~180）；
6. 截止日期存在时，所有 due 都不能晚于截止日期；今天已过期的不算；
7. 只输出 JSON 对象，不要解释、不要 Markdown。
8. **不要设置失败惩罚（penalty）**：未完成时，系统会按「自动分配奖励」等级里用户已经设置好的
   「失败扣除」自动生效，不需要在任务上重复设置。
   只有【大目标】或【个人情况】里**明确写了**未完成要额外扣什么时，才给对应任务加
   "penalty": {{"attrs": {{"属性名": -数字}}}}（负数、只能用上面列出的属性名）；没写就别填。

输出结构：
{{"summary": "一句话总结这个规划", "milestones": [{{"name": "阶段名", "due": "YYYY-MM-DD"}}],
 "tasks": [{{"name": "任务名", "desc": "怎么做", "kind": "daily", "target": 1,
   "period": 1, "due": "", "level": "key", "timer": false, "timer_minutes": 25,
   "attrs": ["属性名"]}}]}}"""
    user = user.format(
        today=today.isoformat(), language=_lang_name(lang), goal=goal,
        profile=(profile or "（未填写）"), deadline=(deadline or "（未设定）"),
        attrs="、".join(attrs) or "（无）", currency=currency or "币",
        levels=_level_lines(levels), existing=name_list or "（无）")
    system = ("你是「掌上系统」的 AI 助手，负责把用户的大目标拆成可执行的每日、限时、"
              "特殊、无尽任务。只输出一个合法 JSON 对象。"
              "不要生成违法、作弊、自伤或伤害他人的任务内容。")
    raw = _chat_json(cfg, [{"role": "system", "content": system},
                           {"role": "user", "content": user}],
                     timeout=timeout, max_tokens=3000)
    if not isinstance(raw, dict):
        raise AIError("AI 返回的不是任务计划")
    rows = raw.get("tasks")
    if not isinstance(rows, list):
        raise AIError("AI 没有返回任务列表")
    seen = {str(n).strip().lower() for n in (existing_names or [])}
    allow_penalty = _mentions_penalty(goal, profile)
    tasks = []
    for row in rows:
        spec = clean_task(row, levels, attrs, today, deadline_d, goal,
                          allow_penalty=allow_penalty)
        if not spec or spec["name"].lower() in seen:
            continue
        seen.add(spec["name"].lower())
        tasks.append(spec)
        if len(tasks) >= MAX_TASKS:
            break
    if not tasks:
        raise AIError("AI 没有返回可用的任务，请再试一次")
    return {"summary": str(raw.get("summary") or "").strip()[:300],
            "milestones": _clean_milestones(raw.get("milestones")),
            "tasks": tasks}


# ---------------------------------------------------------------- 规划：每日调整
def plan_adjust(cfg: dict, *, goals: list, tasks: list, levels: list,
                attrs: list, currency: str = "", lang: str = "zh",
                today: dt.date | None = None, timeout: float = 120) -> dict:
    """根据大目标和现有任务，给出今天的增删提案。

    goals: [{"title","deadline","summary","profile"}]
    tasks: [{"id","name","kind","level","done","progress","target","due","goal"}]
    返回 {"note": str, "add": [spec...], "remove": [{"name","task_id","reason"}]}
    """
    today = today or dt.date.today()
    goal_lines = []
    for g in goals[:6]:
        goal_lines.append("- 「%s」%s%s%s" % (
            g.get("title") or "大目标",
            ("（截止 %s）" % g["deadline"]) if g.get("deadline") else "",
            ("：" + g["summary"]) if g.get("summary") else "",
            ("（个人情况：" + str(g["profile"])[:200] + "）")
            if g.get("profile") else ""))
    task_lines = []
    for t in tasks[:60]:
        task_lines.append("- %s | %s | 进度 %s/%s | %s | %s%s" % (
            t.get("name", ""), t.get("kind", ""),
            t.get("progress", 0), t.get("target", 1),
            "已完成" if t.get("done") else "未完成",
            ("期限 " + str(t["due"])) if t.get("due") else "无期限",
            (" | 目标：" + str(t["goal"])) if t.get("goal") else ""))
    user = """今天是 {today}。请用{language}写任务名字和说明。
【大目标】
{goals}
【现有任务】
{tasks}
【可选属性】{attrs}
【货币名称】{currency}
【可选难度等级（level 只能填 key）】
{levels}

请给出今天的任务调整（新增 0~3 条、删除 0~2 条）。先检查有没有冗余、重复或偏离目标的任务，再考虑新增：
- add：新的任务（结构同下），补上大目标实现中缺失/今天该推进的部分，尽量是每日或小步限时任务；
  新任务的 goal 填对应大目标标题；难度 level 从上面 key 里选；不能和现有任务重名；
- remove：**主动删去冗余、重复、互相覆盖、或明显偏离当前大目标的未完成任务**；已完成的任务不要删；
  没有冗余就不要硬删；每条写 name（现有任务名）和 reason（说清为什么冗余/重复/偏离）；
- 增、删都只是提案，最终由用户在界面上逐条接受或拒绝；
- note：一句话说明今天为什么这样调整（≤80 字）；
- 新增任务**不要设置失败惩罚（penalty）**：未完成时按用户自设难度等级里的「失败扣除」自动生效；
  只有大目标/个人情况里明确写了未完成要额外扣什么时，才给对应任务加
  "penalty": {{"attrs": {{"属性名": -数字}}}}（负数、只能用上面列出的属性名）；
- 如果没有必要调整，可以两个数组都返回空。
只输出 JSON 对象：
{{"note": "……", "add": [{{"name": "任务名", "desc": "怎么做", "kind": "daily",
  "target": 1, "period": 1, "due": "", "level": "key", "timer": false,
  "timer_minutes": 25, "attrs": ["属性名"], "goal": "大目标标题"}}],
 "remove": [{{"name": "现有任务名", "reason": "……"}}]}}"""
    user = user.format(
        today=today.isoformat(), language=_lang_name(lang),
        goals="\n".join(goal_lines) or "（无）",
        tasks="\n".join(task_lines) or "（无）",
        attrs="、".join(attrs) or "（无）", currency=currency or "币",
        levels=_level_lines(levels))
    system = ("你是「掌上系统」的 AI 助手，负责根据大目标和现有任务，每天适量调整任务。"
              "只输出一个合法 JSON 对象。"
              "不要生成违法、作弊、自伤或伤害他人的任务内容。")
    raw = _chat_json(cfg, [{"role": "system", "content": system},
                           {"role": "user", "content": user}],
                     timeout=timeout, max_tokens=2200)
    if not isinstance(raw, dict):
        raise AIError("AI 返回的不是调整方案")
    goal_titles = [str(g.get("title") or "") for g in goals if g.get("title")]
    deadline_by_goal = {str(g.get("title") or ""): g.get("deadline") or ""
                        for g in goals}
    existing = {str(t.get("name") or "").strip().lower() for t in tasks}
    by_name = {str(t.get("name") or "").strip().lower(): t for t in tasks}
    allow_penalty = any(_mentions_penalty(g.get("title"), g.get("profile"),
                                          g.get("summary")) for g in goals)

    adds = []
    raw_add = raw.get("add") if isinstance(raw.get("add"), list) else []
    for row in raw_add:
        goal_hint = str(row.get("goal") or "").strip() if isinstance(row, dict) else ""
        if goal_hint not in goal_titles:
            goal_hint = goal_titles[0] if goal_titles else ""
        deadline = _date_of(deadline_by_goal.get(goal_hint, ""))
        spec = clean_task(row, levels, attrs, today, deadline, goal_hint,
                          allow_penalty=allow_penalty)
        if not spec or spec["name"].lower() in existing:
            continue
        existing.add(spec["name"].lower())
        adds.append(spec)
        if len(adds) >= MAX_ADJUST_ADD:
            break

    removes = []
    seen_remove = set()
    raw_remove = raw.get("remove") if isinstance(raw.get("remove"), list) else []
    for row in raw_remove:
        if isinstance(row, dict):
            name = str(row.get("name") or "").strip()
            reason = str(row.get("reason") or "").strip()[:120]
        else:
            name, reason = str(row or "").strip(), ""
        task = by_name.get(name.lower())
        if not task or task.get("done"):
            continue
        tid = str(task.get("id") or "")
        if not tid or tid in seen_remove:
            continue
        seen_remove.add(tid)
        removes.append({"name": task.get("name", name), "task_id": tid,
                        "reason": reason})
        if len(removes) >= MAX_ADJUST_REMOVE:
            break

    return {"note": str(raw.get("note") or "").strip()[:200],
            "add": adds, "remove": removes}


# ---------------------------------------------------------------- 提案
def proposal_id() -> str:
    return "p" + uuid.uuid4().hex[:10]
