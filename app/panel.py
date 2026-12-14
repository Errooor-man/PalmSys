# -*- coding: utf-8 -*-
"""分区面板：标题 + 软件图标网格，点图标即启动，点 ✕ 关闭。"""
from __future__ import annotations

import math
import os
import tkinter as tk
import tkinter.font as tkfont

from .winapi import DropCatcher, work_area


class Panel:
    def __init__(self, app, pid: str):
        self.app = app
        self.pid = pid
        self.t = app.theme
        self.win = None
        self.cv = None
        self.visible = False
        self.items: list[dict] = []
        self.hits: list[dict] = []
        self._imgs = []
        self._press = None
        self._dragging = False
        self._win_pos = (0, 0)
        self._hover = None
        self._hover_id = None
        self.anchor = (0.0, 0.0)
        self._size = (0, 0)
        self.drop = None
        self._close_hit = (0, 0)
        self._menu_hit = (0, 0)
        self._press_hit = None
        self._press_header = False
        self._drag = None
        self._item_ids: list = []
        self._cols = 1
        self._rows = 1
        self._n = 0
        self._add_rect = None
        self._del_rect = None
        self._del_ids: list = []
        self._press_del = False
        self._press_add = False

    def _on_drop(self, paths, point) -> None:
        self.app.queue_drop(paths, point, self.pid)

    # ------------------------------------------------------------ 构建
    def build(self) -> None:
        t = self.t
        part = self.app.store.get(self.pid)
        if part is None:
            return
        apps = part.get("apps", [])
        n = len(apps)
        total = n + 1                      # 多留一格放"＋"
        cols = 2 if n == 0 else min(t.cols, max(1, n))
        left, top, right, bottom = work_area()
        max_h = bottom - top - t.S(60)
        while True:
            rows = max(1, math.ceil(total / cols))
            w = t.panel_pad * 2 + cols * t.cell_w
            h = t.header_h + rows * t.cell_h + t.panel_pad
            if h <= max_h or cols >= 8:
                break
            cols += 1

        if self.win is None:
            self.win = tk.Toplevel(self.app.root)
            self.win.overrideredirect(True)
            self.win.attributes("-topmost", True)
            self.win.configure(bg=t.key)
            self.win.attributes("-transparentcolor", t.key)
            self.cv = tk.Canvas(self.win, bg=t.key, highlightthickness=0, bd=0,
                                cursor="hand2")
            self.cv.pack(fill="both", expand=True)
            self.cv.bind("<Button-1>", self.on_press)
            self.cv.bind("<B1-Motion>", self.on_motion)
            self.cv.bind("<ButtonRelease-1>", self.on_release)
            self.cv.bind("<Button-3>", self.on_menu)
            self.cv.bind("<Motion>", self.on_move)
            self.cv.bind("<Leave>", self.on_leave)
            self.win.attributes("-alpha", t.panel_alpha)
            # 拖文件到面板里 = 加进这个分区（顶层 + canvas 都挂）
            self.drop = DropCatcher(self.win, self._on_drop)
            self.drop_cv = DropCatcher(self.cv, self._on_drop)

        self._size = (w, h)
        self.win.geometry("%dx%d" % (w, h))
        self.cv.configure(width=w, height=h)
        self.cv.delete("all")
        self.hits = []
        self._imgs = []
        self._item_ids = []
        self._drag = None
        self._n = n
        self._cols = cols
        self._rows = max(1, math.ceil(total / cols))
        self._add_rect = None
        self._del_rect = None

        bg = self.app.skin.panel_bg(w, h)
        self._imgs.append(bg)
        self.cv.create_image(0, 0, image=bg, anchor="nw", tags=("bg",))

        # 标题
        self.cv.create_text(w / 2, t.header_h / 2, text=part.get("name", ""),
                           fill=t.text, font=t.f_title)
        self.cv.create_line(t.panel_pad, t.header_h - 1, w - t.panel_pad,
                            t.header_h - 1, fill="#e2e4ea")

        # 右上角按钮
        cx_close = w - t.panel_pad - t.S(8)
        cy_head = t.header_h / 2
        self._close_hit = (cx_close, cy_head)
        self.cv.create_text(cx_close, cy_head, text="✕", fill=t.text_dim,
                            font=(t.font_family, -t.S(13)))
        cx_menu = cx_close - t.S(26)
        self._menu_hit = (cx_menu, cy_head)
        self.cv.create_text(cx_menu, cy_head, text="⋯", fill=t.text_dim,
                            font=(t.font_family, -t.S(16), "bold"))

        if n == 0:
            # 没有软件也照样画网格：最后一格是"＋"
            pass

        # 图标网格
        fi = tkfont.Font(font=t.f_name)
        for i, app in enumerate(apps):
            r, c = divmod(i, cols)
            cell_x = t.panel_pad + c * t.cell_w
            cell_y = t.header_h + r * t.cell_h
            icon_cx = cell_x + t.cell_w / 2
            icon_top = cell_y + t.S(10)
            ids = []
            icon_path = self.app.icon_for(app)
            if icon_path:
                try:
                    img = tk.PhotoImage(master=self.win, file=icon_path)
                    self._imgs.append(img)
                    ids.append(self.cv.create_image(icon_cx, icon_top + t.icon / 2,
                                                    image=img, anchor="center"))
                    # 抽不到图标时是"字母色块"，补一个首字母，别是个空方块
                    if self.app.is_fallback_icon(app):
                        letter = (app.get("name") or "?").strip()[:1].upper()
                        ids.append(self.cv.create_text(
                            icon_cx, icon_top + t.icon / 2, text=letter,
                            fill="#ffffff", font=(t.font_family, -t.S(18), "bold")))
                except Exception:
                    pass
            label = app.get("name") or ""
            text = self.app.wrap_label(fi, label, t.cell_w - t.S(12), 2)
            ids.append(self.cv.create_text(icon_cx, icon_top + t.icon + t.S(7),
                                           text=text, fill=t.text, font=t.f_name,
                                           anchor="n", justify="center"))
            self._item_ids.append(tuple(ids))
            self.hits.append({"rect": (cell_x + 2, cell_y + 2,
                                       cell_x + t.cell_w - 2, cell_y + t.cell_h - 2),
                              "app": app, "idx": i})

        # 最后一格：＋（从这里添加软件）
        r, c = divmod(n, cols)
        ax = t.panel_pad + c * t.cell_w
        ay = t.header_h + r * t.cell_h
        self._add_rect = (ax + 2, ay + 2, ax + t.cell_w - 2, ay + t.cell_h - 2)
        cx, cy = ax + t.cell_w / 2, ay + t.cell_h / 2
        pad = t.S(16)
        self.cv.create_line(cx - pad, cy, cx + pad, cy, fill="#a9adb8",
                            width=max(1, t.S(2)), capstyle="round")
        self.cv.create_line(cx, cy - pad, cx, cy + pad, fill="#a9adb8",
                            width=max(1, t.S(2)), capstyle="round")

    # ------------------------------------------------------------ 显示
    def show(self, cx=None, cy=None, animate: bool = True) -> None:
        if self.win is None:
            self.build()
        if self.win is None:
            return
        self.place(cx, cy)
        self.win.deiconify()
        self.win.lift()
        self.win.attributes("-topmost", True)
        self.visible = True
        self._hover = None
        if animate:
            self._fade_in()
        else:
            self.win.attributes("-alpha", self.t.panel_alpha)

    def _fade_in(self) -> None:
        steps = 7
        self.win.attributes("-alpha", 0.05)

        def step(i):
            if not self.visible:
                return
            self.win.attributes("-alpha", 0.05 + (self.t.panel_alpha - 0.05) * i / steps)
            if i < steps:
                self.win.after(11, lambda: step(i + 1))

        step(1)

    def hide(self) -> None:
        self.visible = False
        if self.win is None:
            return
        self.app.tip.hide()
        self._clear_hover()

        def done():
            if not self.visible:
                self.win.withdraw()

        self.win.after(60, done)

    def place(self, cx=None, cy=None) -> None:
        t = self.t
        if cx is None or cy is None:
            cx, cy = self.anchor
        self.anchor = (cx, cy)
        w, h = self._size
        dock = self.app.dock
        dx, dy = dock.win.winfo_x(), dock.win.winfo_y()
        dw, dh = dock.win.winfo_width(), dock.win.winfo_height()
        gap = t.S(12)
        left, top, right, bottom = work_area()
        ax = dx + cx   # 小球圆心（相对悬浮球窗口 -> 屏幕坐标）
        ay = dy + cy
        if dock.edge in ("top", "bottom"):
            x = int(ax - w / 2)
            y = dy + dh + gap if dock.edge == "top" else dy - h - gap
        else:
            x = dx - w - gap
            if x < left + t.S(6):
                x = dx + dw + gap
            y = int(ay - h / 2)
        x = min(max(x, left + t.S(6)), right - w - t.S(6))
        y = min(max(y, top + t.S(6)), bottom - h - t.S(6))
        self.win.geometry("%dx%d+%d+%d" % (w, h, int(x), int(y)))
        self._win_pos = (int(x), int(y))

    def contains(self, x: int, y: int) -> bool:
        if not self.visible or self.win is None:
            return False
        return (self._win_pos[0] <= x <= self._win_pos[0] + self._size[0]
                and self._win_pos[1] <= y <= self._win_pos[1] + self._size[1])

    # ------------------------------------------------------------ 交互
    def _hit_item(self, x: float, y: float):
        for h in self.hits:
            x0, y0, x1, y1 = h["rect"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return h
        return None

    def _in_circle(self, x, y, center, r) -> bool:
        return (x - center[0]) ** 2 + (y - center[1]) ** 2 <= r * r

    def on_press(self, event) -> None:
        self.app.guard_click()
        self._press = (event.x_root, event.y_root)
        self._dragging = False
        self._drag = None
        self._press_del = False
        self._press_add = False
        self._press_header = False
        self._win_pos = (self.win.winfo_x(), self.win.winfo_y())
        on_header = event.y < self.t.header_h + self.t.S(6)
        on_button = (self._in_circle(event.x, event.y, self._close_hit, self.t.S(16))
                     or self._in_circle(event.x, event.y, self._menu_hit, self.t.S(16)))
        if not on_header and self._del_rect is not None:
            x0, y0, x1, y1 = self._del_rect
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._press_del = True
                self._press_hit = None
                return
        if not on_header and self._add_rect is not None:
            x0, y0, x1, y1 = self._add_rect
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._press_add = True
                self._press_hit = None
                return
        self._press_header = bool(on_header and not on_button)
        self._press_hit = None if on_header else self._hit_item(event.x, event.y)

    def on_motion(self, event) -> None:
        if not self._press:
            return
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        moved = abs(dx) + abs(dy) > self.t.S(5)
        if moved and not self._dragging and self._drag is None:
            if self._press_header:
                self._dragging = True
            elif self._press_hit is not None:
                self._start_item_drag(self._press_hit)
        if self._drag is not None:
            self._update_item_drag(event)
            return
        if self._dragging:
            nx, ny = self._win_pos[0] + dx, self._win_pos[1] + dy
            self.win.geometry("+%d+%d" % (nx, ny))
            self._win_pos = (nx, ny)

    def on_release(self, event) -> None:
        press, self._press = self._press, None
        self._press_hit = None
        if self._press_del:
            self._press_del = False
            target = self._hover["app"] if self._hover else None
            if target is not None:
                self.app.remove_app(self.pid, target)
            return
        if self._press_add:
            self._press_add = False
            if self._add_rect is not None:
                x0, y0, x1, y1 = self._add_rect
                if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                    self.show_add_menu(event)
            return
        if self._drag is not None:
            self._end_item_drag(event)
            return
        if self._dragging:
            self._dragging = False
            return
        if not press:
            return
        if self._in_circle(event.x, event.y, self._close_hit, self.t.S(16)):
            self.app.close_panel(self.pid)
            return
        if self._in_circle(event.x, event.y, self._menu_hit, self.t.S(16)):
            self.show_panel_menu(event)
            return
        hit = self._hit_item(event.x, event.y)
        if hit:
            self.app.launch_app(self.pid, hit["app"])

    # ------------------------------------------------------------ 拖动排序
    def _cell_index(self, x: float, y: float):
        """落在第几格（超出范围返回 None，落到底部空白算最后一格）。"""
        t = self.t
        if y < t.header_h:
            return None
        col = int((x - t.panel_pad) // t.cell_w)
        row = int((y - t.header_h) // t.cell_h)
        if col < 0 or col >= self._cols or row < 0:
            return None
        idx = row * self._cols + col
        if self._n == 0:
            return None
        return min(idx, self._n - 1)

    def _start_item_drag(self, hit) -> None:
        self._clear_hover()
        self.app.tip.hide()
        try:
            self.cv.configure(cursor="fleur")
        except Exception:
            pass
        self._drag = {"idx": hit["idx"], "app": hit["app"], "target": hit["idx"],
                      "icon_id": None, "text_id": None, "tile": None}
        for item in self._item_ids[hit["idx"]]:
            self.cv.itemconfigure(item, state="hidden")

    def _update_item_drag(self, event) -> None:
        drag = self._drag
        if drag is None:
            return
        t = self.t
        gx, gy = event.x, event.y
        if drag["icon_id"] is None and drag["text_id"] is None:
            icon_path = self.app.icon_for(drag["app"])
            if icon_path:
                try:
                    img = tk.PhotoImage(master=self.win, file=icon_path)
                    self._imgs.append(img)
                    drag["icon_id"] = self.cv.create_image(
                        gx, gy - t.S(6), image=img, anchor="center", tags=("ghost",))
                except Exception:
                    drag["icon_id"] = None
            fi = tkfont.Font(font=t.f_name)
            text = self.app.wrap_label(fi, drag["app"].get("name", ""),
                                       t.cell_w - t.S(12), 2)
            drag["text_id"] = self.cv.create_text(
                gx, gy + t.icon / 2 + t.S(2), text=text, fill=t.text,
                font=t.f_name, anchor="n", justify="center", tags=("ghost",))
        else:
            if drag["icon_id"] is not None:
                self.cv.coords(drag["icon_id"], gx, gy - t.S(6))
            if drag["text_id"] is not None:
                self.cv.coords(drag["text_id"], gx, gy + t.icon / 2 + t.S(2))

        target = self._cell_index(gx, gy)
        drag["target"] = drag["idx"] if target is None else target
        self._show_drop_tile(drag["target"], drag)
        for item in (drag["icon_id"], drag["text_id"]):
            if item is not None:
                self.cv.tag_raise(item)
        # 拖到面板外面：提示"放到「X」"，让用户知道能跨分区搬
        if not self._inside_window(event.x_root, event.y_root):
            dst = self.app.partition_under(event.x_root, event.y_root,
                                           exclude=self.pid)
            if dst:
                part = self.app.store.get(dst)
                self.app.tip.show("放到「%s」" % (part.get("name", "") if part else ""),
                                  event.x_root + t.S(14), event.y_root)
            else:
                self.app.tip.hide()
        else:
            self.app.tip.hide()

    def _show_drop_tile(self, target, drag: dict) -> None:
        t = self.t
        if drag["tile"] is not None:
            self.cv.delete(drag["tile"])
            drag["tile"] = None
        if target is None or target == drag["idx"]:
            return
        r, c = divmod(target, self._cols)
        cell_x = t.panel_pad + c * t.cell_w
        cell_y = t.header_h + r * t.cell_h
        img = self.app.skin.drop_tile(t.cell_w - 6, t.cell_h - 6,
                                      cell_y + t.cell_h / 2, self._size[1])
        self._imgs.append(img)
        drag["tile"] = self.cv.create_image(cell_x + 3, cell_y + 3, image=img,
                                            anchor="nw")
        self.cv.tag_raise(drag["tile"], "bg")

    def _inside_window(self, xr: float, yr: float) -> bool:
        """拖到面板外面了吗（外面可能落到别的小球/面板上）。"""
        try:
            x0, y0 = self.win.winfo_rootx(), self.win.winfo_rooty()
            return (x0 <= xr <= x0 + self.win.winfo_width()
                    and y0 <= yr <= y0 + self.win.winfo_height())
        except Exception:
            return True

    def _end_item_drag(self, event) -> None:
        drag, self._drag = self._drag, None
        try:
            self.cv.configure(cursor="hand2")
        except Exception:
            pass
        if not drag:
            return
        for item in (drag["icon_id"], drag["text_id"], drag["tile"]):
            if item is not None:
                try:
                    self.cv.delete(item)
                except Exception:
                    pass
        self.app.tip.hide()
        # 拖到面板外面 → 看看是不是落到别的小球 / 另一个面板上（跨分区搬软件）
        if event is not None and not self._inside_window(event.x_root, event.y_root):
            dst = self.app.partition_under(event.x_root, event.y_root,
                                           exclude=self.pid)
            if dst:
                self.app.move_app_to(self.pid, drag["idx"], dst)
                return
        target = drag["target"]
        if target is not None and target != drag["idx"]:
            if self.app.store.move_app_index(self.pid, drag["idx"], target):
                self.app.mark_tutorial("organize")
                self.app.rebuild_panel(self.pid)
                return
        self.build()

    def on_move(self, event) -> None:
        if self._press:
            return
        hit = self._hit_item(event.x, event.y)
        self._set_hover(hit)
        if hit:
            app = hit["app"]
            self.app.tip.show_later(app.get("name", ""), 
                                    self._win_pos[0], event.y_root)
            return
        if self._add_rect is not None:
            x0, y0, x1, y1 = self._add_rect
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.app.tip.show_later("添加软件或文件（电脑里挑 / 从桌面拖）",
                                        self._win_pos[0], event.y_root)
                return
        on_close = self._in_circle(event.x, event.y, self._close_hit, self.t.S(16))
        on_menu = self._in_circle(event.x, event.y, self._menu_hit, self.t.S(16))
        if event.y < self.t.header_h + self.t.S(6) and (on_close or on_menu):
            self.app.tip.show_later("关闭面板" if on_close else "分区菜单",
                                    self._win_pos[0], event.y_root)
        else:
            self.app.tip.hide()

    def on_leave(self, event) -> None:
        self._set_hover(None)
        self.app.tip.hide()

    def _clear_hover(self) -> None:
        if self._hover_id is not None:
            try:
                self.cv.delete(self._hover_id)
            except Exception:
                pass
            self._hover_id = None
        for item in self._del_ids:
            try:
                self.cv.delete(item)
            except Exception:
                pass
        self._del_ids = []
        self._del_rect = None
        self._hover = None

    def _set_hover(self, hit) -> None:
        if hit is self._hover:
            return
        self._clear_hover()
        self._hover = hit
        if not hit:
            return
        t = self.t
        x0, y0, x1, y1 = hit["rect"]
        tw, th = x1 - x0, y1 - y0
        img = self.app.skin.hover_tile(tw, th)
        self._imgs.append(img)
        self._hover_id = self.cv.create_image(x0, y0, image=img, anchor="nw")
        # 放在底图之上、图标之下
        self.cv.tag_raise(self._hover_id, "bg")
        # 右上角的删除叉：只在悬浮时出现
        r = t.S(8)
        cx, cy = x1 - t.S(10), y0 + t.S(10)
        self._del_ids = [
            self.cv.create_oval(cx - r, cy - r, cx + r, cy + r,
                                fill="#e2526b", outline="#ffffff",
                                width=max(1, t.S(1))),
            self.cv.create_text(cx, cy, text="✕", fill="#ffffff",
                                font=(t.font_family, -t.S(8), "bold")),
        ]
        self._del_rect = (cx - r - t.S(2), cy - r - t.S(2),
                          cx + r + t.S(2), cy + r + t.S(2))
        for item in self._del_ids:
            self.cv.tag_raise(item)

    def on_menu(self, event) -> None:
        self.app.guard_click()
        hit = self._hit_item(event.x, event.y)
        if hit:
            self.show_item_menu(event, hit["app"])
        else:
            self.show_panel_menu(event)

    # ------------------------------------------------------------ 菜单
    def show_add_menu(self, event) -> None:
        """「＋」格子的菜单：从电脑里挑，或者先把桌面还原出来拖进来。"""
        self.app.guard_click()
        pid = self.pid
        menu = tk.Menu(self.app.root, tearoff=0)
        menu.add_command(label="从此电脑中添加…",
                         command=lambda: self.app.add_apps(pid))
        menu.add_command(label="从桌面上添加（会先还原桌面）",
                         command=lambda: self.app.begin_desktop_add(pid))
        self._popup(menu, event)

    def show_panel_menu(self, event) -> None:
        self.app.guard_click()
        pid = self.pid
        menu = tk.Menu(self.app.root, tearoff=0)
        menu.add_command(label="添加软件或文件…", command=lambda: self.app.add_apps(pid))
        menu.add_command(label="重命名分区…", command=lambda: self.app.rename_partition(pid))
        menu.add_command(label="更换颜色…", command=lambda: self.app.pick_color(pid))
        menu.add_separator()
        menu.add_command(label="删除此分区…", command=lambda: self.app.delete_partition(pid))
        self._popup(menu, event)

    def show_item_menu(self, event, app: dict) -> None:
        self.app.guard_click()
        pid = self.pid
        menu = tk.Menu(self.app.root, tearoff=0)
        menu.add_command(label="打开",
                         command=lambda: self.app.launch_app(pid, app, close=False))
        # 只有可执行文件才给「以管理员身份运行」，文档/图片不显示
        if os.path.splitext(app.get("path", ""))[1].lower() in (
                ".exe", ".bat", ".cmd", ".com", ".msc"):
            menu.add_command(label="以管理员身份运行",
                             command=lambda: self.app.launch_app(pid, app, close=False, admin=True))
        menu.add_command(label="打开文件所在位置",
                         command=lambda: self.app.reveal_app(app))
        menu.add_separator()
        menu.add_command(label="重命名…",
                         command=lambda: self.app.rename_app(pid, app))
        others = [p for p in self.app.store.partitions if p["id"] != pid]
        if others:
            sub = tk.Menu(menu, tearoff=0)
            for p in others:
                sub.add_command(label=p.get("name", ""),
                                command=lambda q=p["id"]: self.app.move_app(pid, q, app))
            menu.add_cascade(label="移动到", menu=sub)
        menu.add_separator()
        menu.add_command(label="从分区移除",
                         command=lambda: self.app.remove_app(pid, app))
        self._popup(menu, event)

    def _popup(self, menu, event) -> None:
        self.app.tip.hide()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
