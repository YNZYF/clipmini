"""A compact journal attached to a screen edge, independent of the full workspace."""
import sys
import time
import tkinter as tk

from workspace_ui import animate, FONT

GRAY = "#666666"
WHITE = "#fafafa"
MUTED = "#e0e0e0"
TAB_W, TAB_H = 56, 26
HOVER_MS = 320
IDLE = 1.25


def work_area(root):
    if sys.platform == "win32":
        import ctypes
        from ctypes.wintypes import RECT
        area = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
            return area.left, area.top, area.right, area.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def clamp(n, low, high):
    return max(low, min(high, n))


def layout(area, edge, offset, width, height):
    """Return panel and tab positions, keeping the handle within the working area."""
    l, t, r, b = area
    if edge in ("left", "right"):
        y = clamp(t + offset - 24, t, b - height)
        x = l if edge == "left" else r - width
        folded = (l if edge == "left" else r - TAB_W, y + 24)
        attached = (x + width if edge == "left" else x - TAB_W, y + 24)
    else:
        x = clamp(l + offset - 24, l, r - width)
        y = t if edge == "top" else b - height
        folded = (x + 24, t if edge == "top" else b - TAB_H)
        attached = (x + 24, y + height if edge == "top" else y - TAB_H)
    return (x, y), folded, attached


def nearest(area, x, y, w, h):
    l, t, r, b = area
    distance = {"right": r-x-w, "left": x-l, "top": y-t, "bottom": b-y-h}
    edge = min(distance, key=distance.get)
    return edge, (y-t if edge in ("left", "right") else x-l) + 24


def inside(widget, x, y):
    return (widget.winfo_viewable()
            and 0 <= x-widget.winfo_rootx() < widget.winfo_width()
            and 0 <= y-widget.winfo_rooty() < widget.winfo_height())


class FloatingJournal:
    def __init__(self, root, prefs, rows, commit, undo, open_main, save, sync_text, disk_text):
        self.root, self.prefs, self.rows = root, prefs, rows
        self.commit, self.undo, self.open_main, self.save = commit, undo, open_main, save
        self.sync_text, self.disk_text = sync_text, disk_text
        self.edge = prefs.get("edge", "right")
        if self.edge not in ("left", "right", "top", "bottom"):
            self.edge = "right"
        self.offset = prefs.get("offset", 196)
        self.width = clamp(prefs.get("width", 302), 282, 900)
        self.height = clamp(prefs.get("height", 317), 226, 960)
        self.state = "off"
        self.hover = self.drag = self.away = None
        self.editing = False
        self.target = None
        self.items = []
        self.popup = False
        self.last_input = 0
        self.pinned = False
        self.area = work_area(root)
        self.panel = self.window()
        self.tab = self.window()
        self.handle = tk.Canvas(self.tab, width=TAB_W, height=TAB_H, bg=GRAY,
                                bd=0, highlightthickness=0, cursor="hand2")
        self.handle.pack()
        self.handle.create_text(19, 13, text="日报", fill=WHITE, font=(FONT, -12))
        self.arrow = self.handle.create_line(44, 9, 40, 13, 44, 17, fill=MUTED, width=1)
        self.handle.bind("<Enter>", self._enter)
        self.handle.bind("<Leave>", self._cancel)
        self.handle.bind("<Button-1>", lambda e: self.expand() if self.state=="folded" else self.fold())
        self.handle.bind("<Button-3>", self.menu)
        self.add_tab = tk.Canvas(self.tab, width=24, height=25, bg="#f6f6f6",
                                 bd=0, highlightthickness=0, cursor="hand2")
        self.add_tab.create_line(6,12,18,12,fill="#888888",width=1)
        self.add_tab.create_line(12,6,12,18,fill="#888888",width=1)
        self.add_tab.bind("<Button-1>", lambda e: self.edit())

        self.bar = tk.Frame(self.panel, bg=GRAY, height=30)
        self.bar.pack(fill="x")
        self.bar.pack_propagate(False)
        self.title = tk.Label(self.bar, text="▱  个人   今日记录", font=(FONT, -12),
                              cursor="fleur", fg=WHITE, bg=GRAY, padx=7)
        self.title.pack(side="left", fill="y")
        self.bind_move(self.title, "move")
        self.bind_move(self.bar, "move")
        self.pin_icon = None
        for name, callback in (("menu", self.menu), ("fold", self.fold),
                               ("pin", self.pin), ("undo", self.revert),
                               ("open", self.full), ("add", self.edit)):
            self.icon(name, callback)

        foot = tk.Frame(self.panel, bg=GRAY, height=27)
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        tk.Label(foot, text="日报", font=(FONT, -12), fg=MUTED,
                 bg=GRAY).pack(side="left", padx=(7, 5))
        grip = tk.Canvas(foot, bg=GRAY, width=17, height=22, highlightthickness=0,
                         cursor="sizing" if sys.platform=="win32" else "bottom_right_corner")
        grip.pack(side="right")
        for i in (4, 8, 12):
            grip.create_line(15-i,20,15,20-i,fill="#cdcdcd")
        self.bind_move(grip, "resize")
        self.counter = tk.Label(foot, bg=GRAY, fg=WHITE, font=(FONT, -12))
        self.counter.pack(side="right")
        self.sync = tk.Label(foot, bg=GRAY, fg=MUTED, font=(FONT, -11), cursor="hand2", anchor="w")
        self.sync.pack(fill="x", expand=True, side="left")
        self.sync.bind("<Button-1>", lambda e: self.full("settings"))
        for variable in (sync_text, disk_text):
            variable.trace_add("write", self.sync_status)
        self.sync_status()

        self.composer = tk.Frame(self.panel, bg="#525252", padx=6, pady=5)
        self.input = tk.Text(self.composer, height=3, undo=True, wrap="char", bd=0,
                             highlightthickness=0, fg=WHITE, bg="#525252",
                             font=(FONT, -14), insertbackground=WHITE, width=8, spacing2=3)
        for label, cmd in (("保存", self.submit), ("取消", self.cancel)):
            tk.Button(self.composer, text=label, command=cmd, bg="#525252", fg=WHITE,
                      activebackground=GRAY, activeforeground=WHITE, font=(FONT,-12),
                      bd=0, relief="flat", cursor="hand2").pack(side="right", padx=2)
        self.input.pack(fill="both", expand=True)
        self.input.bind("<Return>", self.submit)
        self.input.bind("<Shift-Return>", lambda e: None)
        self.input.bind("<Escape>", self.cancel)
        self.input.bind("<KeyPress>", self.touch, add="+")
        self.input.bind("<<Modified>>", self.modified)
        self.body = tk.Text(self.panel, wrap="char", bd=0, highlightthickness=0, padx=8,
                            pady=3, font=(FONT,-14), bg=GRAY, fg=WHITE, spacing1=4,
                            spacing2=7, spacing3=4, cursor="xterm", selectbackground="#3978bf",
                            selectforeground=WHITE, state="disabled")
        self.body.pack(fill="both", expand=True)
        self.body.tag_configure("hint", foreground="#dedede")
        self.body.tag_configure("tag", foreground="#cce9df", font=(FONT,-12))
        self.body.bind("<Double-Button-1>", self.edit_at)
        self.body.bind("<Button-3>", self.menu)
        self.panel.bind("<Escape>", lambda e: self.fold())
        self.panel.bind("<Control-n>", lambda e: self.edit())
        self.body.bind("<Control-z>", lambda e: self.revert())
        self.panel.protocol("WM_DELETE_WINDOW", self.fold)
        self.pending_save = None
        root.after(150, self.watch)

    def window(self):
        win = tk.Toplevel(self.root, bg=GRAY, bd=0, highlightthickness=0)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        if sys.platform == "win32":
            win.attributes("-toolwindow", True)
            win.attributes("-transparentcolor", "#010101")
        return win

    def icon(self, name, callback):
        c = tk.Canvas(self.bar, width=24, height=26, bg=GRAY, highlightthickness=0,
                      bd=0, cursor="hand2")
        c.pack(side="right", padx=1)
        c.bind("<Button-1>", lambda e: callback())
        c.bind("<Enter>", lambda e: c.configure(bg="#777777"))
        c.bind("<Leave>", lambda e: c.configure(bg=GRAY))
        def line(*points):
            c.create_line(*points, fill=MUTED, width=1.25)
        if name == "menu":
            for y in (8,13,18):
                line(6,y,18,y)
        elif name == "fold":
            line(6,13,18,13)
        elif name == "add":
            line(6,13,18,13)
            line(12,7,12,19)
        elif name == "pin":
            self.pin_icon = c
            line(6,19,11,14)
            c.create_polygon(7,11,12,10,15,6,19,10,15,13,14,18,
                             outline=MUTED, fill="", tags="pin")
        elif name == "open":
            line(11,8,6,8,6,19,17,19,17,14)
            line(11,14,18,7,13,7)
            line(18,7,18,12)
        else:
            line(6,11,14,11,17,13,17,16,14,18,10,18)
            line(10,7,6,11,10,15)

    def sync_status(self, *_):
        text = self.sync_text.get()
        if "失败" in self.disk_text.get():
            text = self.disk_text.get()
        elif text == "连接云端":
            text = "仅本机"
        warn = any(k in text for k in ("失败", "异常", "HTTP", "重试", "失效"))
        self.sync.config(text=text, fg="#ffe2ad" if warn else MUTED)

    def refresh(self):
        self.items = list(self.rows())
        pos = self.body.yview()[0]
        self.body.config(state="normal")
        self.body.delete("1.0", "end")
        if not self.items:
            self.body.insert("end", "点击 ＋ 记下今天的第一笔", "hint")
        for i, item in enumerate(self.items):
            if i:
                self.body.insert("end", "\n", ())
            tag = f"row{i}"
            self.body.insert("end", item["text"], (tag,))
            if item["tags"]:
                self.body.insert("end", "  #" + "  #".join(item["tags"]), (tag,"tag"))
        self.body.config(state="disabled")
        self.body.yview_moveto(pos)
        self.counter.config(text=f"{sum(len(r['text']) for r in self.items)}字")

    def touch(self, event=None):
        self.last_input = time.monotonic()
        self.away = None

    def modified(self, event):
        if self.input.edit_modified():
            self.touch()
            self.input.edit_modified(False)
            if self.pending_save is not None:
                self.root.after_cancel(self.pending_save)
            self.pending_save = self.root.after(700, self.preserve_draft)

    def preserve_draft(self):
        if self.pending_save is not None:
            self.root.after_cancel(self.pending_save)
            self.pending_save = None
        if not self.editing:
            return
        text = self.input.get("1.0", "end-1c")
        draft = {"text": text, "target": self.target}
        if self.prefs.get("draft") != draft:
            self.prefs["draft"] = draft
            self.save()

    def edit_at(self, event):
        for tag in self.body.tag_names(f"@{event.x},{event.y}"):
            if tag.startswith("row"):
                self.edit(self.items[int(tag[3:])])
                return "break"
        self.edit()
        return "break"

    def edit(self, item=None):
        if self.state == "folded":
            self.expand()
        if not self.editing:
            self.editing = True
            self.target = dict(item) if item else None
            self.composer.pack(side="bottom", fill="x", before=self.body)
            self.input.delete("1.0", "end")
            self.input.insert("1.0", item["text"] if item else "")
            self.input.edit_reset()
            self.input.mark_set("insert", "end-1c")
            self.input.see("insert")
        self.touch()
        self.input.focus_force()
        return "break"

    def cancel(self, event=None):
        self.composer.pack_forget()
        self.editing = False
        self.target = None
        if self.prefs.pop("draft", None) is not None:
            self.save()
        self.input.delete("1.0", "end")
        self.body.focus_set()
        return "break"

    def submit(self, event=None):
        value = self.input.get("1.0", "end-1c").strip()
        if not value:
            return "break"
        draft = self.prefs.pop("draft", None)
        if self.commit(self.target, value):
            self.cancel()
            self.refresh()
            self.body.see("end")
            if draft is not None:
                self.save()
        elif draft is not None:
            self.prefs["draft"] = draft
        return "break"

    def revert(self):
        if self.editing:
            try:
                self.input.edit_undo()
            except tk.TclError:
                pass
        else:
            self.undo()
            self.refresh()

    def pin(self):
        self.pinned = not self.pinned
        self.pin_icon.itemconfigure("pin", fill=WHITE if self.pinned else "")
        self.touch()

    def menu(self, event=None):
        self.popup = True
        menu = tk.Menu(self.panel, tearoff=False)
        for label, cmd in (("记一笔    Ctrl+N", self.edit), ("撤回", self.revert),
                           ("打开今日记录", self.full), ("待办事项", lambda: self.full("tasks")),
                           ("剪贴板", lambda: self.full("clips")),
                           ("设置与同步", lambda: self.full("settings")),
                           ("收起到屏幕边缘", self.fold)):
            menu.add_command(label=label, command=cmd)
        try:
            menu.tk_popup(*self.root.winfo_pointerxy())
        finally:
            menu.grab_release()
            menu.destroy()
            self.popup = False
            self.touch()

    def full(self, view="notes"):
        self.preserve_draft()
        self.open_main(view)

    def _cancel(self, event=None):
        if self.hover is not None:
            self.root.after_cancel(self.hover)
            self.hover = None

    def _enter(self, event):
        self._cancel()
        if self.state == "folded":
            self.hover = self.root.after(HOVER_MS, self.expand)

    def position(self):
        l,t,r,b = self.area
        self.width = min(self.width, r-l-TAB_W)
        self.height = min(self.height, b-t-TAB_H-28)
        return layout(self.area,self.edge,self.offset,self.width,self.height)

    def place_tab(self, x, y, plus=False):
        if self.edge == "bottom" and plus:
            y -= 31
        self.tab.geometry(f"{TAB_W}x{TAB_H+(31 if plus else 0)}+{x}+{y}")
        self.tab.configure(bg="#010101" if sys.platform=="win32" else GRAY)
        self.add_tab.place_forget()
        if plus:
            self.add_tab.place(x=0 if self.edge=="left" else TAB_W-24, y=TAB_H+5)
        self.handle.coords(self.arrow, *{
            "left": (40,9,44,13,40,17), "right": (44,9,40,13,44,17),
            "top": (38,11,42,15,46,11), "bottom": (38,15,42,11,46,15)
        }[self.edge])

    def show(self):
        self._cancel()
        self.panel._motion = None
        self.panel.withdraw()
        self.area = work_area(self.root)
        self.state = "folded"
        self.pinned = False
        self.pin_icon.itemconfigure("pin", fill="")
        self.place_tab(*self.position()[1])
        self.tab.deiconify()
        self.tab.lift()

    def hide(self):
        self._cancel()
        self.panel._motion = None
        self.state = "off"
        self.panel.withdraw()
        self.tab.withdraw()

    def expand(self):
        self._cancel()
        if self.state != "folded":
            return
        self.refresh()
        self.state = "opening"
        self.touch()
        self.transition(True)
        draft = self.prefs.get("draft")
        if not self.editing and isinstance(draft, dict) and isinstance(draft.get("text"), str):
            self.editing = True
            self.target = draft.get("target")
            self.composer.pack(side="bottom", fill="x", before=self.body)
            self.input.delete("1.0", "end")
            self.input.insert("1.0", draft["text"])
            self.input.edit_reset()

    def fold(self):
        if self.state not in ("open", "opening"):
            return
        self._cancel()
        self.drag = None
        self.preserve_draft()
        self.state = "closing"
        self.transition(False)

    def transition(self, opening):
        (x,y), folded, attached = self.position()
        l,t,r,b = self.area
        if not opening:
            x,y = self.panel.winfo_x(), self.panel.winfo_y()
            attached = self.tab.winfo_x(), self.tab.winfo_y()
        dx,dy = {"right": (r-x,0), "left": (l-x-self.width,0),
                 "top": (0,t-y-self.height), "bottom": (0,b-y)}[self.edge]
        def render(p):
            k = p if opening else 1-p
            px,py = round(x + dx*(1-k)),round(y + dy*(1-k))
            self.panel.geometry(f"{self.width}x{self.height}+{px}+{py}")
            self.panel.attributes("-alpha", .24 + .76*k)
            self.place_tab(*(round(a+(z-a)*k) for a,z in zip(folded,attached)))
        def finish():
            if opening:
                self.state = "open"
                self.place_tab(*attached, plus=True)
            else:
                self.show()
        animate(self.panel, 195 if opening else 155, render, finish)
        if opening:
            self.panel.deiconify()
            self.panel.lift()

    def bind_move(self, widget, mode):
        def begin(e):
            if self.state == "open":
                self.drag = (e.x_root,e.y_root,self.panel.winfo_x(),self.panel.winfo_y(),
                             self.width,self.height)
        def move(e):
            if not self.drag:
                return
            ax,ay,x,y,w,h = self.drag
            dx,dy = e.x_root-ax,e.y_root-ay
            l,t,r,b = self.area
            if mode == "resize":
                self.width = clamp(w+dx,282,min(900,r-l-TAB_W))
                self.height = clamp(h+dy,226,min(960,b-t-TAB_H-32))
            else:
                x,y = x+dx,y+dy
            x,y = clamp(x,l,r-self.width),clamp(y,t,b-self.height)
            self.edge,self.offset = nearest(self.area,x,y,self.width,self.height)
            self.panel.geometry(f"{self.width}x{self.height}+{x}+{y}")
            tx,ty = {"left":(x+self.width,y+24), "right":(x-TAB_W,y+24),
                     "top":(x+24,y+self.height), "bottom":(x+24,y-TAB_H)}[self.edge]
            self.place_tab(tx,ty,True)
        def end(e):
            if self.drag:
                self.drag = None
                self.prefs.update(edge=self.edge, offset=self.offset, width=self.width, height=self.height)
                self.save()
        widget.bind("<ButtonPress-1>",begin)
        widget.bind("<B1-Motion>",move)
        widget.bind("<ButtonRelease-1>",end)

    def watch(self):
        try:
            if self.state in ("open","folded") and not self.drag:
                area = work_area(self.root)
                if area != self.area:
                    self.show()
            if self.state != "open" or self.pinned or self.drag or self.popup or self.root.grab_current():
                self.away = None
                return
            x,y = self.root.winfo_pointerxy()
            now = time.monotonic()
            if inside(self.panel,x,y) or inside(self.tab,x,y) or now-self.last_input < .35:
                self.away = None
            elif self.away is None:
                self.away = now
            elif now-self.away >= IDLE:
                self.fold()
        finally:
            self.root.after(150,self.watch)
