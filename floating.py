"""A compact journal attached to a screen edge, independent of the full workspace."""
import sys
from copy import deepcopy
from tkinter import simpledialog
import journal
import time
import tkinter as tk

from workspace_ui import animate, FONT, glass_image, BG, PAPER, INK, BLUE, MUTED as SUBTLE

GRAY = "#e8f0fb"
WHITE = "#203651"
MUTED = "#58728e"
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
    def __init__(self, root, prefs, pages, rows, commit, pages_changed, open_main, save, sync_text, disk_text, toggle_capture=None, capture_label=None):
        self.root, self.prefs, self.rows = root, prefs, rows
        self.commit, self.open_main, self.save = commit, open_main, save
        self.pages, self.pages_changed = pages, pages_changed
        self.toggle_capture, self.capture_label = toggle_capture, capture_label
        self.page = None
        self.day = journal.today()
        self.history = []
        self.loaded = ""
        self.pending_save = None
        self.inbox = {"id": "", "kind": "tasks", "title": "待办"}
        self.daily = {"id": "", "kind": "notes", "title": "今日记录"}
        self.sync_text, self.disk_text = sync_text, disk_text
        self.edge = prefs.get("edge", "right")
        if self.edge not in ("left", "right", "top", "bottom"):
            self.edge = "right"
        self.offset = prefs.get("offset", 196)
        self.width = clamp(prefs.get("width", 302), 282, 900)
        self.height = clamp(prefs.get("height", 317), 226, 960)
        self.state = "off"
        self.next_check = self.motion_start = 0
        self.hover = self.drag = self.away = None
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
        self.handle.configure(bg="#010101" if sys.platform=="win32" else GRAY)
        self.tab_glass = glass_image(self.tab,"#f9fcff","#ffffff","#bfd7f6",56,26,10)
        self.handle.create_image(0,0,anchor="nw",image=self.tab_glass)
        self.handle.create_text(19, 13, text="日报", fill=WHITE, tags="label", font=(FONT, -12))
        self.arrow = self.handle.create_line(44, 9, 40, 13, 44, 17, fill=MUTED, width=1)
        self.handle.bind("<Enter>", self._enter)
        self.handle.bind("<Leave>", self._cancel)
        self.handle.bind("<Button-1>", lambda e: self.expand() if self.state=="folded" else self.fold())
        self.handle.bind("<Button-3>", self.menu)
        self.add_tab = tk.Canvas(self.tab, width=24, height=25, bg="#e8f0fb",
                                 bd=0, highlightthickness=0, cursor="hand2")
        self.add_tab.create_line(6,12,18,12,fill="#346fc0",width=1)
        self.add_tab.create_line(12,6,12,18,fill="#346fc0",width=1)
        self.add_tab.bind("<Button-1>", self.create_menu)

        self.bar = tk.Frame(self.panel, bg=GRAY, height=30)
        self.bar.pack(fill="x")
        self.bar.pack_propagate(False)
        self.title = tk.Label(self.bar, text="⠿   今日记录", font=(FONT, -12),
                              cursor="fleur", fg=WHITE, bg=GRAY, padx=7)
        self.title.pack(side="left", fill="y")
        self.bind_move(self.title, "move")
        self.bind_move(self.bar, "move")
        self.pin_icon = None
        for name, callback in (("menu", self.menu), ("fold", self.fold),
                               ("pin", self.pin), ("undo", self.revert),
                               ("open", self.full), ("add", self.create_menu)):
            self.icon(name, callback)

        foot = tk.Frame(self.panel, bg=GRAY, height=27)
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        def navigator(text, command):
            label = tk.Label(foot, text=text, font=(FONT, -12), bg=GRAY, fg=WHITE,
                             padx=4, cursor="hand2")
            label.pack(side="left", fill="y")
            label.bind("<Button-1>", lambda e: command())
            label.bind("<Enter>", lambda e: label.configure(bg="#cbdff9"))
            label.bind("<Leave>", lambda e: label.configure(bg=GRAY))
            return label
        navigator("〈", lambda: self.step(-1))
        self.index = navigator("1 / 1", self.page_menu)
        navigator("〉", lambda: self.step(1))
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

        self.checks = tk.Canvas(self.panel, width=25, bg=GRAY, highlightthickness=0,
                                cursor="hand2")
        self.checks.bind("<Button-1>", self.check_click)
        self.body = tk.Text(self.panel, wrap="char", bd=0, highlightthickness=0, padx=8,
                            pady=3, font=(FONT,-14), bg=PAPER, fg=WHITE, spacing1=4,
                            spacing2=7, spacing3=4, cursor="xterm", selectbackground="#3978bf",
                            selectforeground="#ffffff", insertbackground=BLUE, undo=True,
                            maxundo=100, width=1, height=1)
        self.pagebar = tk.Frame(self.panel,bg=GRAY,height=32)
        self.pagebar.pack(fill="x",pady=(1,4))
        self.pagebar.pack_propagate(False)
        self.body.pack(fill="both", expand=True,padx=6,pady=(0,5))
        self.body.tag_configure("done", foreground="#638878", overstrike=True)
        self.body.bind("<Button-1>", lambda e: self.body.focus_force())
        self.body.bind("<FocusOut>", lambda e: self.flush())
        self.body.bind("<Button-3>", self.menu)
        self.body.bind("<KeyPress>", self.touch, add="+")
        self.body.bind("<<Modified>>", self.modified)
        self.body.bind("<Control-a>", self.select_all)
        self.body.bind("<Control-z>", self.revert)
        self.body.bind("<Control-s>", self.flush)
        self.body.bind("<Control-Prior>", lambda e: self.step(-1))
        self.body.bind("<Control-Next>", lambda e: self.step(1))
        self.body.configure(yscrollcommand=self.paint_checks)
        self.panel.bind("<Escape>", lambda e: self.fold())
        self.panel.bind("<Control-n>", self.create_menu)
        self.panel.protocol("WM_DELETE_WINDOW", self.fold)
        self.update_tab()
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
        c.bind("<Enter>", lambda e: c.configure(bg="#cbdff9"))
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
        self.sync.config(text=text, fg="#a05a16" if warn else MUTED)

    def choices(self):
        pages = [self.daily]
        if self.rows(self.inbox, journal.today()) or self.prefs.get("current") == "tasks:":
            pages.append(self.inbox)
        return pages + self.pages

    @staticmethod
    def key(page):
        return page["kind"] + ":" + page["id"]

    def active(self):
        return next((p for p in self.choices() if self.key(p) == self.prefs.get("current")),
                    self.daily)

    def update_tab(self):
        label = "待办" if self.active()["kind"] == "tasks" else "日报"
        self.handle.itemconfigure("label", text=label)

    def popup_menu(self, options):
        self.popup = True
        menu = tk.Menu(self.panel, tearoff=False)
        for label, cmd in options:
            menu.add_command(label=label, command=cmd)
        def closed(event):
            self.popup = False
            self.touch()
            menu.after_idle(menu.destroy)
        menu.bind("<Unmap>", closed)
        menu.tk_popup(*self.root.winfo_pointerxy())
        # Windows uses a blocking native popup, which may not emit Tk's Unmap.
        if self.root.tk.call("tk", "windowingsystem") == "win32" and self.popup:
            closed(None)
        return "break"

    def create_menu(self, event=None):
        return self.popup_menu([("新建今日记录页", lambda: self.new_page("notes")),
                                ("新建待办页", lambda: self.new_page("tasks"))])

    def page_menu(self):
        options = []
        active = self.active()
        for i, p in enumerate(self.choices(), 1):
            mark = "✓ " if p == active else "    "
            options.append((f"{mark}{i}   {p['title']}", lambda page=p: self.switch(page)))
        return self.popup_menu(options)

    def new_page(self, kind):
        self.flush()
        number = 1 + sum(p["kind"] == kind for p in self.choices())
        label = "今日记录" if kind == "notes" else "待办"
        page = {"kind": kind, "id": journal.identifier(),
                "title": label if number == 1 else f"{label} {number}"}
        self.pages.append(page)
        self.switch(page)
        self.pages_changed()

    def rename(self):
        self.popup = True
        try:
            title = simpledialog.askstring("重命名页面", "页面名称", initialvalue=self.page["title"],
                                           parent=self.panel)
            if title and title.strip():
                self.page["title"] = title.strip()[:24]
                self.pages_changed()
                self.refresh()
        finally:
            self.popup = False
            self.touch()

    def switch(self, page):
        self.flush()
        self.prefs["current"] = self.key(page)
        self.save()
        if self.state == "folded":
            self.expand()
        else:
            self.refresh()
        self.touch()
        self.body.focus_force()
        return "break"

    def step(self, by):
        pages = self.choices()
        return self.switch(pages[(pages.index(self.active()) + by) % len(pages)])

    def select_all(self, event=None):
        self.body.focus_force()
        self.body.tag_add("sel", "1.0", "end-1c")
        return "break"

    def text(self):
        return self.body.get("1.0", "end-1c")

    def dirty(self):
        return self.page is not None and self.text() != self.loaded

    def refresh(self, force=False):
        if not force and self.dirty():
            return
        self.update_tab()
        page, day = self.active(), journal.today()
        if self.state == "off":
            self.page = None
            return
        choices = self.choices()
        for child in self.pagebar.winfo_children():
            child.destroy()
        idx=choices.index(page)
        subset=choices[max(0,idx-1):max(0,idx-1)+3]
        for p in subset:
            caption=p["title"][:5]
            b=tk.Label(self.pagebar,text=caption,font=(FONT,-12),
                       padx=7,pady=5,cursor="hand2",bg="#ffffff" if p==page else "#d8e7f9",
                       fg=BLUE if p==page else MUTED)
            b.pack(side="left",padx=(4,0))
            b.bind("<Button-1>",lambda e,target=p:self.switch(target))
        tk.Label(self.pagebar,text="⋯",bg=GRAY,fg=BLUE,cursor="hand2",padx=6).pack(side="right")
        self.pagebar.winfo_children()[-1].bind("<Button-1>",lambda e:self.page_menu())
        self.index.config(text=f"{choices.index(page)+1} / {len(choices)}")
        title = page["title"]
        self.title.config(text="⠿  " + (title if len(title) <= 7 else title[:6]+"…"))
        items = self.rows(page, day)
        same = self.page == page and self.day == day
        self.page, self.day = page, day
        if same and items == self.items and not force:
            return
        self.items = deepcopy(items)
        if page["kind"] == "tasks":
            self.checks.pack(side="left", fill="y", before=self.body)
            self.body.config(padx=2)
        else:
            self.checks.pack_forget()
            self.body.config(padx=8)
        text = journal.page_text(items)
        # Display a legacy unsent draft locally. Only a user edit commits it.
        draft = self.prefs.get("draft")
        if page == self.daily and isinstance(draft, dict) and draft.get("text"):
            target = draft.get("target")
            if target in items:
                lines = [r["text"] for r in items]
                lines[items.index(target)] = draft["text"]
                text = "\n".join(lines)
            elif not target or target.get("text") != draft["text"]:
                text = (text + "\n" if text else "") + draft["text"]
        pos = self.body.index("insert") if same else "end-1c"
        self.body.delete("1.0", "end")
        self.body.insert("1.0", text)
        self.body.mark_set("insert", pos)
        self.body.see("insert")
        self.loaded = text
        self.body.edit_reset()
        self.body.edit_modified(False)
        self.decorate()

    def touch(self, event=None):
        self.last_input = time.monotonic()
        self.away = None

    def modified(self, event):
        if self.body.edit_modified():
            self.body.edit_modified(False)
            self.touch()
            self.decorate()
            if self.pending_save is not None:
                self.root.after_cancel(self.pending_save)
            self.pending_save = self.root.after(350, self.flush)

    def decorate(self):
        text = self.text()
        self.counter.config(text=f"{len(text)-text.count(chr(10))}字")
        self.body.tag_remove("done", "1.0", "end")
        if self.page and self.page["kind"] == "tasks":
            for line, row in journal.page_lines(self.items):
                if row["completed"]:
                    self.body.tag_add("done", f"{line}.0", f"{line}.end")
            self.paint_checks()

    def paint_checks(self, *_):
        if not self.page or self.page["kind"] != "tasks":
            return
        self.checks.delete("all")
        for line, task in journal.page_lines(self.items):
            info = self.body.dlineinfo(f"{line}.0")
            if not info:
                continue
            y = info[1] + info[3]//2
            color = "#16866b" if task["completed"] else MUTED
            self.checks.create_rectangle(8,y-6,20,y+6,outline=color)
            if task["completed"]:
                self.checks.create_line(10,y,13,y+3,18,y-3,fill=color,width=2)

    def check_click(self, event):
        self.flush()
        line = int(self.body.index(f"@0,{event.y}").split(".")[0])
        for num, row in journal.page_lines(self.items):
            if num == line:
                info = self.body.dlineinfo(f"{line}.0")
                if info and abs(event.y-info[1]-info[3]//2) <= 10:
                    self.toggle(row["id"])
                break

    def toggle(self, ident):
        self.flush()
        rows = deepcopy(self.items)
        row = next(t for t in rows if t["id"] == ident)
        row["completed"] = "" if row["completed"] else journal.today()
        self.apply(rows)
        self.touch()

    def apply(self, rows, remember=True):
        if rows != self.items:
            if remember:
                self.history.append((self.key(self.page), self.day, self.items, deepcopy(rows)))
                del self.history[:-30]
            self.commit(self.page, self.day, self.items, rows)
            self.items = deepcopy(rows)
        self.loaded = self.text()
        self.body.edit_reset()
        self.decorate()

    def flush(self, event=None):
        if self.pending_save is not None:
            self.root.after_cancel(self.pending_save)
            self.pending_save = None
        if self.dirty():
            draft = self.page == self.daily and self.prefs.pop("draft", None)
            rows = journal.rewrite_page(self.items, self.text(), self.page, self.day)
            self.apply(rows)
            if draft:
                self.save()
        return "break"

    def revert(self, event=None):
        self.touch()
        if self.dirty():
            try:
                self.body.edit_undo()
            except tk.TclError:
                pass
        else:
            for i in reversed(range(len(self.history))):
                key, day, old, expected = self.history[i]
                if (key, day) == (self.key(self.page), self.day):
                    self.history.pop(i)
                    if expected == self.items:
                        self.apply(old, remember=False)
                        self.refresh(force=True)
                    break
        return "break"

    def pin(self):
        self.pinned = not self.pinned
        self.pin_icon.itemconfigure("pin", fill=WHITE if self.pinned else "")
        self.touch()

    def menu(self, event=None):
        options = [("新建今日记录页", lambda: self.new_page("notes")),
                   ("新建待办页", lambda: self.new_page("tasks")),
                   ("切换页面", self.page_menu)]
        if self.state == "open":
            if self.page["id"]:
                options.append(("重命名页面", self.rename))
            options.extend([("撤回    Ctrl+Z", self.revert), ("全选    Ctrl+A", self.select_all)])
            for name, action in (("剪切", "Cut"), ("复制", "Copy"), ("粘贴", "Paste")):
                options.append((name, lambda a=action: self.body.event_generate(f"<<{a}>>")))
        options.extend([("打开今日记录", lambda: self.full("notes")),
                        ("待办事项", lambda: self.full("tasks")),
                        ("剪贴板", lambda: self.full("clips")),
                        ("常用内容", lambda: self.full("snippets")),
                        ("搜索全部", lambda: self.full("search")),
                        ("设置与同步", lambda: self.full("settings")),
                        ("收起到屏幕边缘", self.fold)])
        if self.toggle_capture is not None:
            options.insert(-1,(self.capture_label.get(), self.toggle_capture))
        self.popup_menu(options)

    def full(self, view=None):
        self.flush()
        self.open_main(view or self.active()["kind"])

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
        self.flush()
        self.update_tab()
        self._cancel()
        self.panel._motion = None
        self.panel.withdraw()
        self.area = work_area(self.root)
        self.state = "folded"
        self.drag = self.away = None
        self.tab.attributes("-topmost", True)
        self.tab.attributes("-alpha", 1.0)
        self.pinned = False
        self.pin_icon.itemconfigure("pin", fill="")
        self.place_tab(*self.position()[1])
        self.tab.deiconify()
        self.tab.lift()

    def hide(self):
        self.flush()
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

    def fold(self):
        if self.state not in ("open", "opening"):
            return
        self._cancel()
        self.drag = None
        self.flush()
        self.state = "closing"
        self.transition(False)

    def transition(self, opening):
        self.motion_start = time.monotonic()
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
        animate(self.panel, 220 if opening else 180, render, finish)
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

    def ensure_visible(self, now):
        """Repair lost tool windows without interrupting normal animation or taking focus."""
        if self.state == "off" or self.popup or self.root.grab_current():
            return
        if self.state in ("opening", "closing"):
            if now - self.motion_start > 2:
                self.show()
            return
        area = work_area(self.root)
        if area[2]-area[0] < 160 or area[3]-area[1] < 100:
            return  # Display driver is still changing modes.
        if area != self.area or not self.tab.winfo_viewable() or (
                self.state == "open" and not self.panel.winfo_viewable()):
            self.show()
            return
        if self.state != "folded":
            return
        x, y = self.position()[1]
        if (abs(self.tab.winfo_rootx()-x) > 2 or abs(self.tab.winfo_rooty()-y) > 2
                or (sys.platform == "win32" and not self.tab.attributes("-topmost"))
                or self.tab.attributes("-alpha") < .9):
            self.show()
        elif sys.platform == "win32":
            # Explorer can reorder tool windows after Win+D or resume. Only raise
            # an obscured handle, never activate it or interrupt the foreground app.
            import ctypes as c
            from ctypes import wintypes as w
            lib = c.WinDLL("user32")
            lib.WindowFromPoint.argtypes = [w.POINT]
            lib.WindowFromPoint.restype = w.HWND
            lib.GetAncestor.argtypes = [w.HWND, w.UINT]
            lib.GetAncestor.restype = w.HWND
            handle = lib.GetAncestor(self.tab.winfo_id(), 2)
            hit = lib.WindowFromPoint(w.POINT(x+TAB_W//2, y+TAB_H//2))
            if handle and hit and lib.GetAncestor(hit, 2) != handle:
                lib.SetWindowPos.argtypes = [w.HWND, w.HWND, c.c_int, c.c_int,
                                              c.c_int, c.c_int, w.UINT]
                lib.SetWindowPos(handle, -1, 0, 0, 0, 0, 0x13)

    def watch(self):
        try:
            now = time.monotonic()
            if now >= self.next_check:
                self.next_check = now + 1.5
                self.ensure_visible(now)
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
