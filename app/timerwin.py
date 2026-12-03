# -*- coding: utf-8 -*-
"""计时型任务的小窗口：进度条 + 剩余时间，到点了问要不要结算。

窗口可以拖、可以用 ✕ 藏起来（计时不会停），藏起来后从任务卡片上再点开；
时间到了即使藏着也会自己冒出来结算。
"""
from __future__ import annotations

import time
import tkinter as tk

from .winapi import work_area

ACCENT = "#6c5ce7"
OKC = "#18a058"
BAD = "#d03050"


class TimerWindow:
    W, H = 360, 172
    TICK = 250
    SNAP = 26      # 离边缘多少像素内算"要吸附"（逻辑像素）

    def __init__(self, app, ref_kind: str, ref_id: str):
        self.app = app            # Manager：窗口独立存在，不跟着系统页面走
        self.kind = "item" if ref_kind == "item" else "task"
        self.ref_id = ref_id
        self.t = t = app.theme
        self._anim = 0
        self._job = None
        self._no_drag: set = set()      # 这些画布元素是"按钮"，按在上面不算拖动
        self._armed = False
        self._item_ids: list = []
        self._press = None
        self._geo = (0, 0)
        self.edge = None
        self.peek = False
        self._auto = False        # 这次展开是不是"鼠标悬停临时拉出来的"
        self._full_pos = (0, 0)
        self._hover_job = None
        self.w, self.h = t.S(self.W), t.S(self.H)

        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)      # 和小球一样常驻顶层
        self.win.configure(bg=t.key)
        self.win.attributes("-transparentcolor", t.key)
        self.win.attributes("-alpha", 0.97)
        self.cv = tk.Canvas(self.win, width=self.w, height=self.h, bg=t.key,
                            highlightthickness=0, bd=0, cursor="hand2")
        self.cv.pack(fill="both", expand=True)
        self._bg = self.app.skin.flat_panel(self.w, self.h, "#ffffff", t.S(16))
        self.cv.create_image(0, 0, image=self._bg, anchor="nw")

        left, top, right, bottom = work_area()
        x = right - self.w - t.S(30)
        y = bottom - self.h - t.S(30)
        self._geo = (x, y)
        self._full_pos = (x, y)
        self.win.geometry("%dx%d+%d+%d" % (self.w, self.h, x, y))
        self.win.bind("<Escape>", lambda e: self.hide())
        self.cv.bind("<Button-1>", self._on_press)
        self.cv.bind("<B1-Motion>", self._on_motion)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<Enter>", self._on_enter)
        self.cv.bind("<Leave>", self._on_leave)
        self.render()
        self._tick()

    # ------------------------------------------------------------ 状态
    @property
    def data(self):
        return self.app.sysdata

    @property
    def entry(self):
        """当前计时的对象：任务或物品。"""
        d = self.app.sysdata
        if d is None:
            return None
        if self.kind == "item":
            return d.inventory_by_id(self.ref_id)
        return d.task_by_id(self.ref_id)

    def alive(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:
            return False

    def bring_forward(self) -> None:
        """和小球一样常驻顶层。"""
        try:
            if not self.win.winfo_exists():
                return
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.win.lift()
        except Exception:
            pass

    def hide(self) -> None:
        try:
            self.win.withdraw()
        except Exception:
            pass

    def close(self) -> None:
        if self._job is not None:
            try:
                self.win.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        try:
            self.win.destroy()
        except Exception:
            pass

    # ------------------------------------------------------------ 绘制
    def _clear(self) -> None:
        for item in self._item_ids:
            try:
                self.cv.delete(item)
            except Exception:
                pass
        self._item_ids = []

    def render(self) -> None:
        t = self.t
        task = self.entry
        if not task:
            self.close()
            return
        self._clear()
        self._settlement = False
        name = task.get("name", "")
        self._item_ids.append(self.cv.create_text(
            t.S(20), t.S(26), anchor="w", text=name, fill="#2b2545",
            font=(t.font_family, -t.S(12), "bold"), width=self.w - t.S(70)))
        # 右上角 ✕
        self._close_id = self.cv.create_text(
            self.w - t.S(20), t.S(24), text="✕", fill="#8a83a0",
            font=(t.font_family, -t.S(12), "bold"))
        self._item_ids.append(self._close_id)
        self.cv.tag_bind(self._close_id, "<Button-1>", lambda e: self._on_close())
        self._no_drag.add(self._close_id)

        self._time_id = self.cv.create_text(
            t.S(20), t.S(72), anchor="w", text="", fill=ACCENT,
            font=(t.font_family, -t.S(26), "bold"))
        self._item_ids.append(self._time_id)
        self._sub_id = self.cv.create_text(
            t.S(20) + t.S(150), t.S(80), anchor="w", text="", fill="#8a83a0",
            font=(t.font_family, -t.S(10)))
        self._item_ids.append(self._sub_id)

        bar_y = self.h - t.S(30)
        self._bar_x0 = t.S(20)
        self._bar_x1 = self.w - t.S(20)
        self._bar_y = bar_y
        self._track_id = self.cv.create_rectangle(
            self._bar_x0, bar_y - t.S(3), self._bar_x1, bar_y + t.S(3),
            fill="#e6e2f2", outline="")
        self._item_ids.append(self._track_id)
        self._fill_id = self.cv.create_rectangle(
            self._bar_x0, bar_y - t.S(3), self._bar_x0 + 1, bar_y + t.S(3),
            fill=ACCENT, outline="")
        self._item_ids.append(self._fill_id)
        self._update()

    def _update(self) -> None:
        t = self.t
        task = self.entry
        if not task:
            self.close()
            return
        state = self.data.timer_state(task)
        total = max(1, int(task.get("timer_minutes", 25) or 25)) * 60
        remain = self.data.timer_remaining(task)
        if state == "finished":
            self._show_settlement()
            return
        mm, ss = divmod(remain, 60)
        try:
            self.cv.itemconfigure(self._time_id, text="%02d:%02d" % (mm, ss))
            self.cv.itemconfigure(self._sub_id,
                                  text="共 %d 分钟 · 时间到了会提醒你" % (total // 60))
            done = 1.0 - remain / total
            x1 = self._bar_x0 + (self._bar_x1 - self._bar_x0) * max(0.0, min(1.0, done))
            self.cv.coords(self._fill_id, self._bar_x0, self._bar_y - t.S(3),
                           max(self._bar_x0 + 2, x1), self._bar_y + t.S(3))
        except Exception:
            pass

    def _show_settlement(self, early: bool = False) -> None:
        if getattr(self, "_settlement", False):
            self.expand()
            self.bring_forward()
            return
        t = self.t
        self._settlement = True
        self.expand()
        self.bring_forward()
        self._clear()
        self._item_ids.append(self.cv.create_text(
            t.S(20), t.S(26), anchor="w",
            text=(self.entry or {}).get("name", ""),
            fill="#2b2545", font=(t.font_family, -t.S(12), "bold"),
            width=self.w - t.S(70)))
        close_id = self.cv.create_text(self.w - t.S(20), t.S(24), text="✕",
                                       fill="#8a83a0",
                                       font=(t.font_family, -t.S(12), "bold"))
        self._item_ids.append(close_id)
        self.cv.tag_bind(close_id, "<Button-1>", lambda e: self.hide())
        self._no_drag.add(close_id)
        self._item_ids.append(self.cv.create_text(
            t.S(20), t.S(62), anchor="w",
            text="提前结算？" if early else "时间到！", fill=ACCENT,
            font=(t.font_family, -t.S(20), "bold")))
        self._item_ids.append(self.cv.create_text(
            t.S(20), t.S(92), anchor="w", text="是否结算奖励？", fill="#5b5470",
            font=(t.font_family, -t.S(12))))
        bx = self.w - t.S(20)
        yes = self.cv.create_text(bx - t.S(52), t.S(120), text="是", fill="#ffffff",
                                  font=(t.font_family, -t.S(12), "bold"))
        no = self.cv.create_text(bx - t.S(108), t.S(120), text="否", fill="#5b5470",
                                 font=(t.font_family, -t.S(12), "bold"))
        self.cv.create_rectangle(bx - t.S(78), t.S(105), bx - t.S(26), t.S(136),
                                 fill=ACCENT, outline="")
        self.cv.create_rectangle(bx - t.S(134), t.S(105), bx - t.S(82), t.S(136),
                                 fill="#eceef2", outline="")
        self.cv.tag_raise(yes)
        self.cv.tag_raise(no)
        self._item_ids.extend([yes, no])
        self.cv.tag_bind(yes, "<Button-1>", lambda e: self._settle(True))
        self.cv.tag_bind(no, "<Button-1>", lambda e: self._settle(False))
        self._no_drag.update({yes, no})

    # ------------------------------------------------------------ 交互
    def _settle(self, grant: bool) -> None:
        self.app.settle_timer(self.kind, self.ref_id, grant)
        self.close()

    def _on_close(self) -> None:
        t = self.t
        menu = tk.Menu(self.app.root, tearoff=0)
        menu.add_command(label="隐藏窗口（继续计时）", command=self.hide)
        if not getattr(self, "_settlement", False):
            menu.add_command(label="提前结算",
                             command=lambda: self._show_settlement(early=True))
        try:
            menu.tk_popup(self.win.winfo_rootx() + self.w - t.S(20),
                          self.win.winfo_rooty() + t.S(24))
        finally:
            menu.grab_release()

    def _on_press(self, event) -> None:
        was_peek = self.peek
        # 按在 ✕ / 是 / 否 上就交给它们，别当成拖动
        try:
            current = self.cv.find_withtag("current")
        except Exception:
            current = ()
        if current and current[0] in self._no_drag:
            return
        if was_peek:                  # 收起状态一按就滑出来
            self.expand()
        self._press = (event.x_root, event.y_root)
        self._geo = self._full_pos
        self._armed = False           # 还没超过"算拖动"的距离
        # 等滑出来的动画走完再开始跟手，避免一顿
        self._drag_at = time.time() + (0.12 if was_peek else 0)

    def _snap_pos(self, x: int, y: int):
        """靠边就吸上去（和小球一样贴四边），返回 (x, y, edge)。"""
        t = self.t
        left, top, right, bottom = work_area()
        w, h = self.w, self.h
        # 已经越界（哪怕推过头）就算距离 0，这样"拖出去"也一定吸得住
        dist = {
            "left": 0 if x <= left else x - left,
            "right": 0 if x + w >= right else right - (x + w),
            "top": 0 if y <= top else y - top,
            "bottom": 0 if y + h >= bottom else bottom - (y + h),
        }
        best = min(dist, key=lambda k: dist[k])
        edge = best if dist[best] <= t.S(self.SNAP) else None
        if edge == "left":
            x = left
        elif edge == "right":
            x = right - w
        elif edge == "top":
            y = top
        elif edge == "bottom":
            y = bottom - h
        x = max(left - w + t.S(24), min(x, right - t.S(24)))
        y = max(top, min(y, bottom - h))
        return x, y, edge

    def _on_motion(self, event) -> None:
        if not self._press:
            return
        if time.time() < getattr(self, "_drag_at", 0):
            # 滑出动画还没走完，先别跟手，免得一顿
            self._press = (event.x_root, event.y_root)
            self._geo = self._full_pos
            return
        t = self.t
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        if not self._armed:
            # 动了一点点才算拖动，免得单击一下窗口就跟着跑
            if abs(dx) + abs(dy) < t.S(4):
                return
            self._armed = True
        self._anim = getattr(self, "_anim", 0) + 1      # 拖动优先，停掉动画
        # 一拖起来就脱离吸附，纯自由移动
        self.edge = None
        left, top, right, bottom = work_area()
        x = self._geo[0] + dx
        y = self._geo[1] + dy
        x = max(left - self.w + t.S(24), min(x, right - t.S(24)))
        y = max(top, min(y, bottom - self.h))
        self._geo = (x, y)
        self._full_pos = (x, y)
        self._press = (event.x_root, event.y_root)
        self.win.geometry("+%d+%d" % (x, y))

    def _on_release(self, event) -> None:
        if not self._press:
            return
        self._press = None
        if not self._armed:
            # 只是点了一下、没拖动：保持原样，别把它吸到边上收起来
            return
        x, y, edge = self._snap_pos(self.win.winfo_x(), self.win.winfo_y())
        self.edge = edge
        self._geo = (x, y)
        self._full_pos = (x, y)
        self.win.geometry("+%d+%d" % (x, y))
        # 和小球一样：拖到边上就直接收进去，只露一条
        if edge:
            self.collapse()

    # ------------------------------------------------------------ 收进边缘
    PEEK = 14      # 收起时露出来的宽度（逻辑像素）

    def collapse(self) -> None:
        """贴着边收进去，只留一条能抓的边（和小球一样滑进去）。"""
        if not self.edge:
            return
        t = self.t
        left, top, right, bottom = work_area()
        x, y = self._full_pos
        pk = t.S(self.PEEK)
        if self.edge == "right":
            x = right - pk
        elif self.edge == "left":
            x = left - self.w + pk
        elif self.edge == "top":
            y = top - self.h + pk
        elif self.edge == "bottom":
            y = bottom - pk
        self.peek = True
        self._auto = False
        self._collapsed_at = time.time()
        self._slide_to(x, y)

    def expand(self, auto: bool = False) -> None:
        """从边缘拉出来（同样走滑动动画）。"""
        if not self.peek:
            return
        self.peek = False
        self._auto = auto
        self._slide_to(*self._full_pos)

    def _slide_to(self, x: int, y: int, frames: int = 7, ms: int = 14) -> None:
        """和小球一模一样的滑行动画。"""
        self._anim = getattr(self, "_anim", 0) + 1
        token = self._anim
        try:
            sx, sy = self.win.winfo_x(), self.win.winfo_y()
        except Exception:
            self.win.geometry("+%d+%d" % (x, y))
            return

        def step(i: int) -> None:
            if token != getattr(self, "_anim", 0):
                return
            k = i / frames
            try:
                self.win.geometry("+%d+%d" % (int(sx + (x - sx) * k),
                                              int(sy + (y - sy) * k)))
            except Exception:
                return
            if i < frames:
                self.win.after(ms, lambda: step(i + 1))

        step(1)

    def _on_enter(self, _event=None) -> None:
        if self._hover_job is not None:
            try:
                self.win.after_cancel(self._hover_job)
            except Exception:
                pass
            self._hover_job = None
        if not self.peek or self._press:
            return
        # 刚收进去的 0.7 秒内先不理鼠标，免得刚贴边又弹出来
        if time.time() - getattr(self, "_collapsed_at", 0) < 0.7:
            return
        self.expand(auto=True)

    def _on_leave(self, _event=None) -> None:
        if self._auto and not self._press:
            try:
                self._hover_job = self.win.after(450, self._maybe_collapse)
            except Exception:
                self._hover_job = None

    def _maybe_collapse(self) -> None:
        self._hover_job = None
        if self._auto and self.edge and not self._press and not self._settlement:
            self.collapse()

    def _tick(self) -> None:
        if not self.alive():
            return
        try:
            self._update()
        except Exception:
            pass
        try:
            self._job = self.win.after(self.TICK, self._tick)
        except Exception:
            self._job = None
