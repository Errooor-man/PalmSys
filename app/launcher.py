# -*- coding: utf-8 -*-
"""启动按钮：屏幕角落的圆钮。

点一下 -> 隐藏桌面图标 + 亮出悬浮球（"整理桌面"）
再点   -> 恢复桌面图标 + 收起悬浮球（"还原桌面"）
按住可拖动，位置会记住。
"""
from __future__ import annotations

import random
import time
import tkinter as tk
import tkinter.font as tkfont

from . import i18n, peak
from .pet import Pet, drag_anim
from .winapi import DropCatcher, work_area

#: 贴到哪条边就播哪个缩小动画
PET_SHRINK = {"top": "shrinkTop", "bottom": "shrinkBottom",
              "left": "shrinkLeft", "right": "shrinkRight"}


class ToolButton:
    def __init__(self, app):
        self.app = app
        self.t = app.theme
        self.size = self.t.S(72)
        self.rest = self.t.S(26)
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.t.key)
        self.win.attributes("-transparentcolor", self.t.key)
        self.cv = tk.Canvas(self.win, bg=self.t.key, highlightthickness=0, bd=0,
                            cursor="hand2")
        self.cv.pack(fill="both", expand=True)
        # 拖文件 / 快捷方式到小白上 = 放进「文档」分区（小球和面板同样支持拖放）
        try:
            self.drop = DropCatcher(self.win, self._on_drop)
            self.drop_cv = DropCatcher(self.cv, self._on_drop)
        except Exception:
            pass

        self._press = None
        self._dragging = False
        self._win_pos = (0, 0)

        # 桌宠：整颗球就是它（素材包缺了才退回原来的圆形按钮）
        self.pet = None
        self.pet_item = None
        self.pet_edge = None
        self._pet_idle_job = None
        self._pet_sleep_job = None
        self._asleep = False
        self._hover = False
        self._last_touch = time.monotonic()
        try:
            self.pet = Pet(self.win, self.app.base, self._on_pet_frame)
            if not self.pet.ok:
                self.pet = None
        except Exception:
            self.pet = None

        self._imgs = {}
        self._item = None
        if self.pet is None:
            self._imgs = {
                False: self.app.skin.tool_button(False),
                True: self.app.skin.tool_button(True),
            }
            self._item = self.cv.create_image(self.size / 2, self.size / 2,
                                              image=self._imgs[False])
        else:
            # 形象直接当球用，稍微放大一点，铺满整个窗口
            self.pet.px = self.size
            self.pet.rest()
            img = self.pet.image()
            if img is not None:
                self.pet_item = self.cv.create_image(
                    self.size / 2, self.size / 2, image=img,
                    anchor="center", tags=("pet",))

        self.win.geometry("%dx%d+%d+%d" % (self.size, self.size, *self._default_pos()))
        self.cv.bind("<Button-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_motion)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Double-Button-1>", self._double_click)
        self.cv.bind("<Button-3>", self.on_menu)
        self.cv.bind("<Enter>", self.on_enter)
        self.cv.bind("<Leave>", self.on_leave)
        # 启动先膨胀出现一次，然后开始 10~15 秒一次的待机
        self.win.after(520, self.pet_enter)
        self._pet_schedule_idle()
        self._pet_schedule_sleep()

    # ------------------------------------------------------------ 桌宠
    def _on_pet_frame(self) -> None:
        if self.pet is None or self.pet_item is None:
            return
        try:
            img = self.pet.image()
            if img is not None:
                self.cv.itemconfig(self.pet_item, image=img)
        except Exception:
            pass

    def pet_enter(self) -> None:
        """膨胀出现：启动、以及小球重新亮出来的时候。"""
        if self.pet is None or self.pet.docked or self._asleep:
            return
        now = time.monotonic()
        if now - getattr(self, "_pet_enter_at", 0.0) < 2.0:
            return                    # 刚演过就别连着放两遍
        self._pet_enter_at = now
        self.pet.play("enter", loop=False, next_anim=None,
                      on_done=self._pet_rest)

    def _pet_rest(self) -> None:
        if self.pet is not None:
            self.pet.rest()

    def _pet_schedule_idle(self) -> None:
        if self.pet is None or self._pet_idle_job is not None:
            return
        # 待机动画间隔：5~7 秒随机一次
        self._pet_idle_job = self.win.after(random.randint(5000, 7000),
                                            self._pet_idle_tick)

    def _pet_idle_tick(self) -> None:
        self._pet_idle_job = None
        if self.pet is not None and not self.pet.docked and not self._asleep \
                and not self._hover and not self._dragging and not self.pet.playing:
            self.pet.play("idle", loop=False, next_anim=None,
                          on_done=self._pet_rest)
        self._pet_schedule_idle()

    # ------------------------------------------------------------ 睡着 / 唤醒
    def _pet_schedule_sleep(self) -> None:
        if self._pet_sleep_job is not None:
            return
        self._pet_sleep_job = self.win.after(30000, self._pet_sleep_check)

    def _pet_sleep_check(self) -> None:
        self._pet_sleep_job = None
        if self.pet is not None and not self._asleep \
                and not self._dragging and not self._hover:
            if time.monotonic() - self._last_touch >= 30 * 60:
                self._pet_sleep()
        self._pet_schedule_sleep()

    def _pet_sleep(self) -> None:
        """30 分钟没人理：困了，停在最后一帧，直到有人碰它。"""
        if self.pet is None or self._asleep:
            return
        self._asleep = True
        if self._pet_idle_job is not None:
            try:
                self.win.after_cancel(self._pet_idle_job)
            except Exception:
                pass
            self._pet_idle_job = None
        self.pet.play("sleepy", loop=False, next_anim=None)

    def _touch(self) -> None:
        """拖动 / 悬停 / 点击都算"有人在"：记一笔并把它叫醒。"""
        self._last_touch = time.monotonic()
        if self._asleep:
            self._asleep = False
            self._pet_rest()
            self._pet_schedule_idle()

    def _pet_drag(self, dx: float, dy: float) -> None:
        if self.pet is None or self.pet.docked:
            return
        name = drag_anim(dx, dy)
        if self.pet.anim != name:
            self.pet.play(name, loop=True)

    def _pet_shrink(self, edge: str) -> None:
        if self.pet is None:
            return
        anim = PET_SHRINK.get(edge)
        if not anim:
            return
        self.pet_edge = edge
        if self._pet_idle_job is not None:
            try:
                self.win.after_cancel(self._pet_idle_job)
            except Exception:
                pass
            self._pet_idle_job = None
        self.pet.docked = False
        self.pet.play(anim, loop=False, next_anim=None,
                      on_done=self._pet_docked, force=True)

    def _pet_docked(self) -> None:
        if self.pet is None:
            return
        self.pet.docked = True
        self._pet_crop()

    def _pet_crop(self) -> None:
        """缩完之后把窗口收成半个球那么大，只留缩进边缘的那一块。"""
        edge = self.pet_edge
        if not edge:
            return
        full = self.size
        half = max(24, full // 2)
        pad = (full - half) // 2
        x, y = self.win.winfo_x(), self.win.winfo_y()
        ox, oy = {"left": (0, pad), "right": (half, pad),
                  "top": (pad, 0), "bottom": (pad, half)}.get(edge, (0, 0))
        self._crop = (ox, oy, half)
        self.win.geometry("%dx%d+%d+%d" % (half, half, x + ox, y + oy))
        self.cv.configure(width=half, height=half)
        if self.pet_item is not None:
            self.cv.itemconfigure(self.pet_item, anchor="nw")
            self.cv.coords(self.pet_item, -ox, -oy)

    def _pet_uncrop(self) -> None:
        crop = getattr(self, "_crop", None)
        if not crop:
            return
        ox, oy, half = crop
        self._crop = None
        x, y = self.win.winfo_x(), self.win.winfo_y()
        self.win.geometry("%dx%d+%d+%d" % (self.size, self.size, x - ox, y - oy))
        self.cv.configure(width=self.size, height=self.size)
        if self.pet_item is not None:
            self.cv.itemconfigure(self.pet_item, anchor="center")
            self.cv.coords(self.pet_item, self.size / 2, self.size / 2)

    def _pet_restore(self) -> None:
        """从贴边缩小状态展开：把缩小动画倒放一遍。"""
        if self.pet is None or not self.pet.docked:
            return
        anim = PET_SHRINK.get(self.pet_edge)
        self.pet.docked = False
        self.pet_edge = None
        self._pet_uncrop()
        self._pet_schedule_idle()
        if anim:
            self.pet.play(anim, loop=False, reverse=True, next_anim=None,
                          on_done=self._pet_rest, force=True)

    def pet_react(self, name: str) -> None:
        """反应动画；name="rest" 表示收回到待机帧。"""
        if self.pet is None or self.pet.docked or self._dragging or self._asleep:
            return
        if name == "rest":
            self._pet_rest()
            return
        if name == "realization":
            # 恍然大悟：停在最后那张脸一会儿再回待机
            self.pet.play(name, loop=False, next_anim=None,
                          on_done=lambda: self._pet_hold_rest(1400))
            return
        loop = name == "question"      # 新建东西的时候一直冒问号
        self.pet.play(name, loop=loop, next_anim=None,
                      on_done=self._pet_rest)

    def _pet_hold_rest(self, delay: int) -> None:
        if self.pet is not None:
            self.win.after(delay, self._pet_rest)

    # ------------------------------------------------------------ 位置
    def _default_pos(self):
        left, top, right, bottom = work_area()
        x = right - self.size - self.t.S(30)
        y = bottom - self.size - self.t.S(60)
        saved = self.app.store.data.get("button") or {}
        if isinstance(saved.get("x"), int) and isinstance(saved.get("y"), int):
            x, y = saved["x"], saved["y"]
        x = min(max(x, left), max(left, right - self.size))
        y = min(max(y, top), max(top, bottom - self.size))
        return x, y

    def place(self, x: int, y: int) -> None:
        self.win.geometry("%dx%d+%d+%d" % (self.size, self.size, int(x), int(y)))

    # ------------------------------------------------------------ 状态
    def set_active(self, active: bool) -> None:
        active = bool(active)
        changed = active != getattr(self, "_active", None)
        self._active = active
        if self._item is not None and self._imgs:
            self.cv.itemconfigure(self._item, image=self._imgs[active])
        if changed:
            self.pet_enter()          # 整理 / 还原时小球重新亮一下

    def _on_drop(self, paths, point) -> None:
        self.app.queue_drop(paths, point, "__docs__")

    def _tip_text(self) -> str:
        return "还原桌面 · 点一下" if self.app.focus else "整理桌面 · 点一下"

    def _slot_text(self) -> str:
        """停留一会儿显示：当前是梁文峰时间还是梁文谷时间（右键菜单里开，默认关）。"""
        try:
            if not self.app.show_slot_enabled():
                return ""
            return peak.label()
        except Exception:
            return ""

    # ------------------------------------------------------------ 交互
    def on_enter(self, event) -> None:
        x, y = self.win.winfo_x(), self.win.winfo_y()
        self.app.tip.show_later(self._tip_text(), x, y + self.size // 2,
                                sub=self._slot_text())
        self._hover = True
        self._touch()
        # 鼠标停在球上：害羞待机，一次停留只演一遍
        if self.pet is not None and not self.pet.docked and not self._dragging:
            if not self.pet.playing:
                self.pet.play("idleShy", loop=False)

    def on_leave(self, event) -> None:
        self.app.tip.hide()
        self._hover = False
        if self.pet is not None and self.pet.anim == "idleShy":
            self._pet_rest()

    def on_press(self, event) -> None:
        self.app.guard_click()
        self._press = (event.x_root, event.y_root)
        self._win_pos = (self.win.winfo_x(), self.win.winfo_y())
        self._dragging = False
        self._touch()
        self._pet_restore()

    def on_motion(self, event) -> None:
        if not self._press:
            return
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        if not self._dragging and abs(dx) + abs(dy) > self.t.S(5):
            self._dragging = True
            self.app.tip.hide()
            self._touch()
            if self._pet_idle_job is not None:
                try:
                    self.win.after_cancel(self._pet_idle_job)
                except Exception:
                    pass
                self._pet_idle_job = None
        if self._dragging:
            self.place(self._win_pos[0] + dx, self._win_pos[1] + dy)
            self._pet_drag(dx, dy)

    def on_release(self, event) -> None:
        press, self._press = self._press, None
        if self._dragging:
            self._dragging = False
            self._snap_button()
            return
        if press:
            # 刚双击过就跳过：用时间戳判断，不会像布尔标记那样"卡住"
            if time.time() - getattr(self, "_dbl_at", 0.0) < 0.45:
                return
            # 单击 = 整理/还原桌面；等一下再执行，好让"双击"有机会取消它
            job = getattr(self, "_click_job", None)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
            self._click_job = self.win.after(260, self._single_click)

    def _single_click(self) -> None:
        self._click_job = None
        self.app.toggle_focus()

    def _double_click(self, _event=None) -> None:
        """连点两下小白：直接打开掌上系统页面。"""
        self._dbl_at = time.time()
        job, self._click_job = getattr(self, "_click_job", None), None
        if job is not None:
            try:
                self.win.after_cancel(job)
            except Exception:
                pass
        self._touch()
        self.app.open_system()

    # ------------------------------------------------------------ 说话气泡
    def say(self, text: str, sub: str = "", hold: int = 4200) -> None:
        """小白冒一个气泡播报（比如这次拿到什么奖励），几秒后自动消失。"""
        # 气泡是先量宽度再画，必须在入口就翻好，不然英文会被裁掉
        text = i18n.T(text)
        sub = i18n.T(sub) if sub else sub
        if not text:
            return
        t = self.t
        self._say_close()
        try:
            win = tk.Toplevel(self.app.root)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=t.key)
            win.attributes("-transparentcolor", t.key)
            pad_x, pad_y = t.S(14), t.S(10)
            wrap = t.S(300)
            f_main = (t.font_family, -t.S(11), "bold")
            f_sub = (t.font_family, -t.S(10))
            fm = tkfont.Font(font=f_main)
            fs = tkfont.Font(font=f_sub)
            lines = self.app.wrap_label(fm, text, wrap, 3)
            main_w = max((fm.measure(x) for x in lines.split("\n")), default=0)
            sub_lines = ""
            if sub:
                sub_lines = self.app.wrap_label(fs, sub, wrap, 3)
            sub_w = max((fs.measure(x) for x in sub_lines.split("\n")), default=0)
            w = int(min(wrap, max(main_w, sub_w)) + pad_x * 2)
            h = pad_y * 2 + fm.metrics("linespace") * (lines.count("\n") + 1)
            if sub:
                h += t.S(4) + fs.metrics("linespace") * (sub_lines.count("\n") + 1)
            img = self.app.skin.flat_panel(w, h, "#ffffff", t.S(14),
                                           border="#e2e4ea")
            self._say_img = img
            cv = tk.Canvas(win, width=w, height=h, bg=t.key,
                           highlightthickness=0, bd=0)
            cv.pack()
            cv.create_image(0, 0, image=img, anchor="nw")
            cv.create_text(pad_x, pad_y, text=lines, anchor="nw",
                           font=f_main, fill=t.text, justify="left")
            if sub:
                cv.create_text(pad_x, pad_y + fm.metrics("linespace")
                               * (lines.count("\n") + 1) + t.S(4),
                               text=sub_lines, anchor="nw", font=f_sub,
                               fill=t.text_dim, justify="left")
            # 摆在小白正上方（贴边就挪进屏幕里）
            left, top, right, bottom = work_area()
            bx, by = self.win.winfo_x(), self.win.winfo_y()
            x = bx + self.size // 2 - w // 2
            y = by - h - t.S(8)
            if y < top + t.S(6):
                y = by + self.size + t.S(8)
            x = max(left + t.S(6), min(x, right - w - t.S(6)))
            win.geometry("%dx%d+%d+%d" % (w, h, int(x), int(y)))
            win.deiconify()
            win.lift()
            self._say_win = win
            self._say_job = self.win.after(hold, self._say_close)
        except Exception:
            pass

    def _say_close(self) -> None:
        job, self._say_job = getattr(self, "_say_job", None), None
        if job is not None:
            try:
                self.win.after_cancel(job)
            except Exception:
                pass
        win, self._say_win = getattr(self, "_say_win", None), None
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    def shutdown(self) -> None:
        """退出前取消待机/呼吸/悬停的 after 任务。"""
        for attr in ("_pet_idle_job", "_pet_sleep_job", "_click_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)

    def _snap_button(self) -> None:
        """松手：靠哪条边近就贴上去，同时播对应的缩小动画。"""
        left, top, right, bottom = work_area()
        x, y = self.win.winfo_x(), self.win.winfo_y()
        dist = {"left": x - left, "right": right - (x + self.size),
                "top": y - top, "bottom": bottom - (y + self.size)}
        best = min(dist, key=lambda k: dist[k])
        if dist[best] > self.t.S(34):
            self.place(x, y)
            self._pet_rest()
            self._pet_schedule_idle()
        else:
            if best == "left":
                x = left
            elif best == "right":
                x = right - self.size
            elif best == "top":
                y = top
            else:
                y = bottom - self.size
            self.place(x, y)
            self._pet_shrink(best)
        self.app.store.data["button"] = {"x": self.win.winfo_x(),
                                         "y": self.win.winfo_y()}
        self.app.store.save()

    def on_menu(self, event) -> None:
        self.app.guard_click()
        self.app.tip.hide()
        menu = tk.Menu(self.app.root, tearoff=0)
        menu.add_command(label="还原桌面" if self.app.focus else "整理桌面",
                         command=self.app.toggle_focus)
        hide_bar = tk.BooleanVar(value=self.app.hide_taskbar_enabled())
        menu.add_checkbutton(label="整理时自动隐藏任务栏", variable=hide_bar,
                             command=lambda: self.app.set_hide_taskbar(hide_bar.get()))
        show_slot = tk.BooleanVar(value=self.app.show_slot_enabled())
        menu.add_checkbutton(label="显示时段（梁文峰/梁文谷时间）",
                             variable=show_slot,
                             command=lambda: self.app.set_show_slot(show_slot.get()))
        menu.add_command(label="显示桌面图标（救急）",
                         command=self.app.show_desktop_icons_now)
        menu.add_command(label="重启资源管理器（修桌面卡顿）",
                         command=self.app.restart_explorer)
        menu.add_separator()
        autostart = tk.BooleanVar(value=self.app.autostart_enabled())
        menu.add_checkbutton(label="开机自动启动", variable=autostart,
                             command=lambda: self.app.set_autostart(autostart.get()))
        menu.add_command(label="退出", command=self.app.quit)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
