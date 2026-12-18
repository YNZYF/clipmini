"""A compact journal attached to a screen edge, independent of the full workspace."""
import sys
from copy import deepcopy
from dataclasses import replace
from tkinter import simpledialog
from datetime import date, timedelta
from glass_ui import PALETTES, floating_preferences, photo
import journal
import time
import tkinter as tk

from workspace_ui import animate, FONT, glass_image, BG, PAPER, INK, BLUE, MUTED as SUBTLE

GRAY = "#e8f0fb"
WHITE = "#203651"
MUTED = "#58728e"
TAB_W, TAB_H = 56, 26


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
    def __init__(self, root, prefs, pages, rows, commit, pages_changed, open_main, save, sync_text, disk_text, toggle_capture=None, capture_label=None, edit_reminder=None, task_details=None, edit_checklist=None, confirm_complete=None, open_calendar=None):
        self.root, self.prefs, self.rows = root, prefs, rows
        self.commit, self.open_main, self.save = commit, open_main, save
        self.pages, self.pages_changed = pages, pages_changed
        self.toggle_capture, self.capture_label = toggle_capture, capture_label
        self.edit_reminder = edit_reminder
        self.edit_checklist=edit_checklist
        self.confirm_complete=confirm_complete or (lambda *_:True)
        self.open_calendar=open_calendar
        self.task_details = task_details or (lambda ident: {})
        self.prefs.update(floating_preferences(prefs))
        self.style = PALETTES[self.prefs["appearance"]]
        self.day_selection = None
        self.page_signature = None
        self.view_cache = {}
        self.editing_focus = False
        self.focus_requested = False
        self.shell_job = None
        self.icon_widgets = {}
        self.page_picker = None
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
        self.width = prefs["width"]
        self.height = prefs["height"]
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
        self.shell = tk.Canvas(self.panel,bd=0,highlightthickness=0,bg=self.key_color())
        self.shell.pack(fill="both",expand=True)
        self.shell_image = self.shell.create_image(0,0,anchor="nw")
        self.content = tk.Frame(self.shell,bg=self.style.surface,bd=0)
        self.content.place(x=8,y=8,relwidth=1,relheight=1,width=-16,height=-16)
        self.shell.bind("<Configure>",self.queue_shell)

        self.handle = tk.Canvas(self.tab, width=TAB_W, height=TAB_H, bg=GRAY,
                                bd=0, highlightthickness=0, cursor="hand2")
        self.handle.pack()
        self.handle.configure(bg="#010101" if sys.platform=="win32" else GRAY)
        self.tab_glass = photo(self.tab,TAB_W,TAB_H,self.style,12,self.key_color())
        self.handle.create_image(0,0,anchor="nw",image=self.tab_glass,tags="material")
        self.handle.create_text(19, 13, text="日报", fill=WHITE, tags="label", font=(FONT, -12))
        self.arrow = self.handle.create_line(44, 9, 40, 13, 44, 17, fill=MUTED, width=1)
        self.handle.bind("<Enter>", self._enter)
        self.handle.bind("<Leave>", self._cancel)
        self.handle.bind("<Button-1>", self.handle_click)
        self.handle.bind("<Button-3>", self.menu)
        self.add_tab = tk.Canvas(self.tab, width=24, height=25, bg="#e8f0fb",
                                 bd=0, highlightthickness=0, cursor="hand2")
        self.add_tab.create_image(0,0,anchor="nw",tags="plus_material")
        self.add_tab.create_line(6,12,18,12,fill="#346fc0",width=1)
        self.add_tab.create_line(12,6,12,18,fill="#346fc0",width=1)
        self.add_tab.bind("<Button-1>", self.create_menu)

        self.bar = tk.Frame(self.content, bg=GRAY, height=32)
        self.bar.pack(fill="x")
        self.bar.pack_propagate(False)
        self.title = tk.Label(self.bar, text="⠿   今日记录", font=(FONT, -13, "bold"),
                              cursor="fleur", fg=WHITE, bg=GRAY, padx=7)
        self.title.pack(side="left", fill="y")
        self.bind_move(self.title, "move")
        self.bind_move(self.bar, "move")
        self.pin_icon = None
        for name, callback in (("menu", self.menu), ("fold", self.fold),
                               ("pin", self.pin), ("undo", self.revert),
                               ("open", self.full), ("add", self.create_menu)):
            self.icon(name, callback)

        foot = self.foot = tk.Frame(self.content, bg=GRAY, height=27)
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        def navigator(text, command):
            label = tk.Label(foot, text=text, font=(FONT, -12), bg=GRAY, fg=WHITE,
                             padx=4, cursor="hand2")
            label.pack(side="left", fill="y")
            label.bind("<Button-1>", lambda e: command())
            label.bind("<Enter>", lambda e: label.configure(bg=self.style.hover))
            label.bind("<Leave>", lambda e: label.configure(bg=self.style.surface))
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

        self.editor_shell=tk.Canvas(self.content,bg=self.style.surface,bd=0,highlightthickness=0)
        self.editor_art=self.editor_shell.create_image(0,0,anchor="nw")
        self.editor_shell.bind("<Configure>",self.queue_shell)
        self.editor = tk.Frame(self.editor_shell,bg=PAPER,highlightthickness=0)
        self.editor.place(x=5,y=5,relwidth=1,relheight=1,width=-10,height=-10)
        self.checks = tk.Canvas(self.editor, width=23, bg=PAPER, highlightthickness=0,
                                cursor="hand2")
        self.checks.bind("<Button-1>", self.check_click)
        self.body = tk.Text(self.editor, wrap="char", bd=0, highlightthickness=0, padx=10,
                            pady=7, font=(FONT,-15), bg=PAPER, fg=WHITE, spacing1=4,
                            spacing2=7, spacing3=4, cursor="xterm", selectbackground="#3978bf",
                            selectforeground="#ffffff", insertbackground=BLUE, undo=True,
                            maxundo=100, width=1, height=1)
        self.pagebar = tk.Frame(self.content,bg=GRAY,height=32)
        self.pagebar.pack(fill="x",pady=(1,3))
        self.pagebar.pack_propagate(False)
        self.more_pages=tk.Label(self.pagebar,text="⋯",fg=BLUE,bg=GRAY,cursor="hand2",font=(FONT,-17),padx=7)
        self.more_pages.pack(side="right",fill="y")
        self.more_pages.bind("<Button-1>",lambda e:self.page_menu())
        self.page_scroll=tk.Canvas(self.pagebar,bg=GRAY,bd=0,highlightthickness=0,height=30)
        self.page_scroll.pack(side="left",fill="both",expand=True)
        self.page_strip=tk.Frame(self.page_scroll,bg=GRAY)
        self.page_window=self.page_scroll.create_window(0,0,anchor="nw",window=self.page_strip)
        self.page_strip.bind("<Configure>",lambda e:self.page_scroll.configure(scrollregion=self.page_scroll.bbox("all")))
        self.page_scroll.bind("<Configure>",lambda e:self.reveal_active_tab())
        self.page_scroll.bind("<MouseWheel>",self.scroll_pages)
        self.daybar=tk.Frame(self.content,bg=GRAY,height=25)
        self.daybar.pack(fill="x",pady=(0,4))
        self.daybar.pack_propagate(False)
        self.prev_day=tk.Label(self.daybar,text="‹",cursor="hand2",font=(FONT,-17),padx=8,bg=GRAY)
        self.prev_day.pack(side="left")
        self.prev_day.bind("<Button-1>",lambda e:self.move_day(-1))
        self.day_label=tk.Label(self.daybar,cursor="hand2",font=(FONT,-12),bg=GRAY)
        self.day_label.pack(side="left",fill="x",expand=True)
        self.day_label.bind("<Button-1>",lambda e:self.remind_selected() if self.page and self.page["kind"]=="tasks" else self.goto_today())
        self.next_day=tk.Label(self.daybar,text="›",cursor="hand2",font=(FONT,-17),padx=8,bg=GRAY)
        self.next_day.pack(side="right")
        self.next_day.bind("<Button-1>",lambda e:self.move_day(1))
        self.editor_shell.pack(fill="both",expand=True,pady=(0,4))
        self.scrollbar=tk.Scrollbar(self.editor,orient="vertical",command=self.body.yview,width=9,bd=0,highlightthickness=0)
        self.body.pack(side="left",fill="both",expand=True)
        self.placeholder=tk.Label(self.editor,text="直接输入，自动保存",font=(FONT,-14),anchor="w",cursor="xterm")
        self.placeholder.bind("<Button-1>",self.focus_editor)
        self.body.bind("<Configure>",lambda e:self.paint_checks(),add="+")
        self.checks.bind("<Button-3>",self.remind_at_pointer)
        self.body.tag_configure("done", foreground="#638878", overstrike=True)
        self.body.bind("<Button-1>", self.focus_editor)
        self.body.bind("<FocusOut>", lambda e: self.flush())
        self.body.bind("<Button-3>", self.menu)
        self.body.bind("<KeyPress>", self.editor_input, add="+")
        self.body.bind("<<Modified>>", self.modified)
        self.body.bind("<Control-a>", self.select_all)
        self.body.bind("<Control-z>", self.revert)
        self.body.bind("<Control-s>", self.flush)
        self.body.bind("<Control-Prior>", lambda e: self.step(-1))
        self.body.bind("<Control-Next>", lambda e: self.step(1))
        self.body.configure(yscrollcommand=self.update_scroll)
        self.body.bind("<Control-r>",self.remind_selected)
        self.body.bind("<Control-l>",self.checklist_selected)
        self.panel.bind("<Escape>", lambda e: self.fold())
        self.panel.bind("<Control-n>", self.create_menu)
        self.panel.bind("<Control-k>",lambda e:self.page_menu())
        self.panel.protocol("WM_DELETE_WINDOW", self.fold)
        self.apply_appearance()
        self.update_tab()
        root.after(150, self.watch)

    def key_color(self):
        return "#010101" if sys.platform == "win32" else self.style.surface

    def queue_shell(self, event=None):
        if self.shell_job is not None:
            self.root.after_cancel(self.shell_job)
        self.shell_job = self.root.after(45, self.render_shell)

    def render_shell(self):
        self.shell_job = None
        w,h=self.shell.winfo_width(),self.shell.winfo_height()
        if w>1 and h>1:
            self.shell_art=photo(self.shell,w,h,self.style,20,self.key_color())
            self.shell.itemconfigure(self.shell_image,image=self.shell_art)
        if hasattr(self,"editor_shell"):
            w,h=self.editor_shell.winfo_width(),self.editor_shell.winfo_height()
            if w>1 and h>1:
                p=replace(self.style,surface=self.style.paper,base=self.style.paper)
                self.editor_photo=photo(self.editor_shell,w,h,p,13,self.style.surface)
                self.editor_shell.itemconfigure(self.editor_art,image=self.editor_photo)

    def apply_appearance(self):
        self.style=PALETTES[self.prefs["appearance"]]
        p=self.style
        self.panel.configure(bg=self.key_color())
        self.shell.configure(bg=self.key_color())
        self.tab.configure(bg=self.key_color())
        self.handle.configure(bg=self.key_color())
        self.tab_glass=photo(self.tab,TAB_W,TAB_H,p,12,self.key_color())
        self.handle.itemconfigure("material",image=self.tab_glass)
        self.handle.itemconfigure("label",fill=p.ink)
        self.handle.itemconfigure(self.arrow,fill=p.muted)
        self.add_tab.configure(bg=self.key_color())
        self.plus_photo=photo(self.add_tab,24,25,p,9,self.key_color())
        self.add_tab.itemconfigure("plus_material",image=self.plus_photo)
        for item in self.add_tab.find_all():
            if self.add_tab.type(item)=="line":
                self.add_tab.itemconfigure(item,fill=p.accent)
        for widget in (self.content,self.bar,self.foot,self.pagebar,self.page_strip,self.page_scroll,self.daybar):
            widget.configure(bg=p.surface)
        for parent in (self.bar,self.foot,self.daybar):
            for child in parent.winfo_children():
                if isinstance(child,tk.Label):
                    child.configure(bg=p.surface,fg=p.ink)
                elif isinstance(child,tk.Canvas):
                    child.configure(bg=p.surface)
        for icon in self.icon_widgets.values():
            for item in icon.find_all():
                if icon.type(item)=="polygon":
                    icon.itemconfigure(item,outline=p.muted,fill=p.accent if self.pinned else "")
                else:
                    icon.itemconfigure(item,fill=p.muted)
        self.more_pages.configure(bg=p.surface,fg=p.accent)
        self.editor_shell.configure(bg=p.surface)
        self.editor.configure(bg=p.paper)
        self.checks.configure(bg=p.paper)
        self.body.configure(bg=p.paper,fg=p.ink,insertbackground=p.accent,
                            selectbackground=p.selection,selectforeground=p.selection_text)
        self.body.tag_configure("done",foreground=p.success,overstrike=True)
        self.placeholder.configure(bg=p.paper,fg=p.muted)
        self.scrollbar.configure(bg=p.base,troughcolor=p.paper,activebackground=p.hover)
        self.page_signature=None
        self.sync_status()
        self.queue_shell()
        self.refresh()

    def configure_preferences(self, **values):
        self.prefs.update(values)
        self.prefs.update(floating_preferences(self.prefs))
        self.edge=self.prefs["edge"]
        self._cancel()
        self.apply_appearance()
        if self.state=="folded":
            self.show()
        elif self.state=="open":
            self.snap_to_edge()
        self.save()

    def editor_input(self,event=None):
        self.editing_focus=True
        self.touch()

    @staticmethod
    def no_activate(win, enabled):
        """Do not steal another application's keyboard focus during passive hover."""
        if sys.platform!="win32":
            return
        try:
            import ctypes as c
            from ctypes import wintypes as w
            lib=c.WinDLL("user32")
            lib.GetAncestor.argtypes=[w.HWND,w.UINT]
            lib.GetAncestor.restype=w.HWND
            hwnd=lib.GetAncestor(win.winfo_id(),2)
            get=getattr(lib,"GetWindowLongPtrW",lib.GetWindowLongW)
            put=getattr(lib,"SetWindowLongPtrW",lib.SetWindowLongW)
            get.argtypes=[w.HWND,c.c_int]
            get.restype=c.c_ssize_t
            put.argtypes=[w.HWND,c.c_int,c.c_ssize_t]
            put.restype=c.c_ssize_t
            old=get(hwnd,-20)
            new=old|0x08000000 if enabled else old&~0x08000000
            if new!=old:
                put(hwnd,-20,new)
        except (OSError,AttributeError,tk.TclError):
            pass

    def focus_editor(self,event=None):
        self.no_activate(self.panel,False)
        self.editing_focus=True
        self.body.focus_force()
        self.touch()

    def focus_inside(self):
        if sys.platform=="win32":
            try:
                import ctypes as c
                from ctypes import wintypes as w
                lib=c.WinDLL("user32")
                lib.GetAncestor.argtypes=[w.HWND,w.UINT]
                lib.GetAncestor.restype=w.HWND
                lib.GetForegroundWindow.restype=w.HWND
                return lib.GetForegroundWindow()==lib.GetAncestor(self.panel.winfo_id(),2)
            except (OSError,AttributeError):
                return False
        try:
            f=self.panel.focus_displayof()
            return f is not None and f.winfo_toplevel()==self.panel
        except tk.TclError:
            return False

    def handle_click(self,event=None):
        if self.state=="folded":
            self.expand(focus=True)
        elif self.state=="opening":
            self.focus_requested=True
        elif self.state=="closing":
            self.show()
            self.expand(focus=True)
        elif self.state=="open":
            # Click the side tab to explicitly toggle; hover is passive.
            self.fold()

    def scroll_pages(self,event):
        delta=getattr(event,"delta",0)
        if delta:
            self.page_scroll.xview_scroll(-1 if delta>0 else 1,"units")
        return "break"

    def reveal_active_tab(self):
        children=self.page_strip.winfo_children()
        active=next((c for c in children if getattr(c,"page_key",None)==self.key(self.active())),None)
        if active is None:
            return
        width=self.page_strip.winfo_reqwidth()
        viewport=self.page_scroll.winfo_width()
        if width<=viewport:
            self.page_scroll.xview_moveto(0)
            return
        first,last=self.page_scroll.xview()
        start,end=active.winfo_x(),active.winfo_x()+active.winfo_width()
        if start<first*width:
            self.page_scroll.xview_moveto(start/width)
        elif end>last*width:
            self.page_scroll.xview_moveto(max(0,end-viewport)/width)

    def render_pages(self, choices, page):
        sig=(tuple((self.key(p),p["title"]) for p in choices),self.key(page),self.prefs["appearance"])
        if self.page_signature==sig:
            return
        self.page_signature=sig
        for child in self.page_strip.winfo_children():
            child.destroy()
        for p in choices:
            active=self.key(p)==self.key(page)
            title=p["title"]
            caption=title if len(title)<=10 else title[:9]+"…"
            # Reflective capsule for the current page, softer glass for others.
            chip_palette=replace(self.style,surface=self.style.selected,
                                 base=self.style.hover if active else self.style.surface)
            width=max(44,min(148,len(caption)*13+22))
            img=photo(self.page_strip,width,28,chip_palette,11,self.style.surface)
            b=tk.Label(self.page_strip,text=caption,font=(FONT,-12,"bold" if active else "normal"),
                       padx=0,pady=0,bd=0,cursor="hand2",bg=self.style.surface,
                       fg=self.style.accent if active else self.style.muted,
                       image=img,compound="center")
            b.chip=img
            b.page_key=self.key(p)
            b.pack(side="left",padx=(1,3),pady=1)
            b.bind("<Button-1>",lambda e,target=p:self.switch(target))
            b.bind("<MouseWheel>",self.scroll_pages)
            b.bind("<Button-4>",lambda e:self.page_scroll.xview_scroll(-1,"units"))
            b.bind("<Button-5>",lambda e:self.page_scroll.xview_scroll(1,"units"))
            b.bind("<Enter>",lambda e,w=b:w.configure(bg=self.style.hover))
            b.bind("<Leave>",lambda e,w=b:w.configure(bg=self.style.surface))
        self.page_scroll.after_idle(self.reveal_active_tab)

    def remember_view(self):
        if self.page:
            key=(self.key(self.page),self.day if self.page["kind"]=="notes" else "")
            self.view_cache[key]=(self.body.index("insert"),self.body.yview()[0])
            while len(self.view_cache)>40:
                self.view_cache.pop(next(iter(self.view_cache)))

    def current_day(self):
        return self.day_selection or journal.today()

    def move_day(self, step):
        if not self.page or self.page["kind"]!="notes":
            return
        self.flush()
        self.remember_view()
        next_=min(date.today(),date.fromisoformat(self.current_day())+timedelta(days=step))
        self.day_selection=None if next_==date.today() else next_.isoformat()
        self.refresh()
        self.touch()

    def goto_today(self):
        if self.page and self.page["kind"]=="notes" and self.day_selection:
            self.flush()
            self.remember_view()
            self.day_selection=None
            self.refresh()
            self.touch()

    def update_scroll(self,first,last):
        self.scrollbar.set(first,last)
        if float(first)>0 or float(last)<1:
            if not self.scrollbar.winfo_manager():
                self.scrollbar.pack(side="right",fill="y",before=self.body)
        elif self.scrollbar.winfo_manager():
            self.scrollbar.pack_forget()
        self.paint_checks()

    def selected_task(self, line=None):
        if not self.page or self.page["kind"]!="tasks":
            return None
        self.flush()
        line=line or int(self.body.index("insert").split(".")[0])
        return next((r for n,r in reversed(list(journal.page_lines(self.items))) if n<=line),None)

    def remind_at_pointer(self,event):
        line=int(self.body.index(f"@0,{event.y}").split(".")[0])
        return self.remind_selected(line=line)

    def remind_selected(self,event=None,line=None):
        task=self.selected_task(line)
        if task and self.edit_reminder:
            self.popup=True
            try:
                self.edit_reminder(task["id"],self.panel)
                self.refresh()
                self.decorate()
            finally:
                self.popup=False
                self.touch()
        return "break"

    def checklist_selected(self,event=None):
        task=self.selected_task()
        if task and self.edit_checklist:
            self.popup=True
            try:
                self.edit_checklist(task["id"],self.panel)
                self.refresh()
                self.decorate()
            finally:
                self.popup=False
                self.touch()
        return "break"

    def calendar(self):
        if self.open_calendar:
            self.flush()
            self.popup=True
            try:
                self.open_calendar(self.panel)
            finally:
                self.popup=False
                self.touch()
        return "break"

    def goto_date(self,when):
        self.flush()
        self.remember_view()
        self.day_selection=None if when==journal.today() else when
        if self.page and self.page["kind"]=="notes":
            self.refresh()
        else:
            self.switch(self.daily)
        self.touch()

    def snap_to_edge(self):
        (x,y),folded,attached=self.position()
        self.panel.geometry(f"{self.width}x{self.height}+{x}+{y}")
        self.panel.attributes("-alpha",self.prefs["opacity"]/100)
        self.place_tab(*attached,plus=True)
        self.touch()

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
        self.icon_widgets[name]=c
        c.bind("<Button-1>", lambda e: callback())
        c.bind("<Enter>", lambda e: c.configure(bg=self.style.hover))
        c.bind("<Leave>", lambda e: c.configure(bg=self.style.surface))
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
        elif hasattr(self,"body") and self.dirty():
            text = "保存中…"
        elif text == "连接云端":
            text = "仅本机"
        warn = any(k in text for k in ("失败", "异常", "HTTP", "重试", "失效"))
        self.sync.config(text=text, fg=self.style.warn if warn else self.style.muted)

    def choices(self):
        order=self.prefs.get("page_order",[])
        if not isinstance(order,list):
            order=[]
        ordered=[p for key in order if isinstance(key,str) for p in self.pages if self.key(p)==key]
        seen=set()
        ordered=[p for p in ordered+self.pages if not (self.key(p) in seen or seen.add(self.key(p)))]
        return [self.daily,self.inbox]+ordered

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
        if self.page_picker and self.page_picker.winfo_exists():
            self.page_picker.lift()
            return "break"
        self.flush()
        self.popup=True
        win=self.page_picker=tk.Toplevel(self.panel)
        win.title("页面管理")
        win.geometry("340x360")
        win.attributes("-topmost",True)
        p=self.style
        win.configure(bg=p.surface)
        frame=tk.Frame(win,bg=p.surface,padx=12,pady=12)
        frame.pack(fill="both",expand=True)
        search=tk.StringVar()
        tk.Label(frame,text="查找页面",bg=p.surface,fg=p.ink,font=(FONT,11,"bold")).pack(anchor="w")
        field=tk.Entry(frame,textvariable=search,bg=p.paper,fg=p.ink,insertbackground=p.accent,relief="flat",font=(FONT,11))
        field.pack(fill="x",pady=8,ipady=5)
        listing=tk.Listbox(frame,exportselection=False,bg=p.paper,fg=p.ink,
                           selectbackground=p.selection,selectforeground=p.selection_text,
                           font=(FONT,11),bd=0,highlightthickness=0)
        listing.pack(fill="both",expand=True)
        shown=[]
        def refresh(*_):
            current=selected()
            shown[:]=[x for x in self.choices() if search.get().casefold() in x["title"].casefold()]
            listing.delete(0,"end")
            for i,page in enumerate(shown):
                listing.insert("end",("✓  " if self.key(page)==self.key(self.active()) else "    ")+page["title"])
                if page==(current or self.active()):
                    listing.selection_set(i)
        def selected():
            indices=listing.curselection()
            return shown[indices[0]] if indices and indices[0]<len(shown) else None
        def close():
            self.popup=False
            self.page_picker=None
            win.destroy()
            self.touch()
        def choose(event=None):
            page=selected()
            if page:
                close()
                self.switch(page)
            return "break"
        def create(kind):
            close()
            self.new_page(kind)
        def reorder(delta):
            page=selected()
            custom=self.choices()[2:]
            if page not in custom:
                return
            idx=custom.index(page)
            dest=idx+delta
            if 0<=dest<len(custom):
                custom[idx],custom[dest]=custom[dest],custom[idx]
                self.prefs["page_order"]=[self.key(x) for x in custom]
                self.save()
                self.refresh()
                refresh()
        def action(parent,label,command):
            b=tk.Button(parent,text=label,command=command,relief="flat",bd=0,bg=p.selected,fg=p.ink,
                        activebackground=p.hover,activeforeground=p.ink,padx=7,pady=5)
            b.pack(side="left",padx=(0,4),pady=(6,0))
        row=tk.Frame(frame,bg=p.surface)
        row.pack(fill="x")
        action(row,"＋ 记录页",lambda:create("notes"))
        action(row,"＋ 待办页",lambda:create("tasks"))
        action(row,"打开",choose)
        order_row=tk.Frame(frame,bg=p.surface)
        order_row.pack(fill="x")
        action(order_row,"↑ 前移",lambda:reorder(-1))
        action(order_row,"↓ 后移",lambda:reorder(1))
        action(order_row,"关闭",close)
        search.trace_add("write",refresh)
        listing.bind("<Double-Button-1>",choose)
        win.bind("<Return>",choose)
        win.bind("<Escape>",lambda e:close())
        win.protocol("WM_DELETE_WINDOW",close)
        refresh()
        win.grab_set()
        field.focus_force()
        return "break"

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
        self.remember_view()
        self.prefs["current"] = self.key(page)
        self.save()
        if self.state == "folded":
            self.expand(focus=True)
        else:
            self.refresh()
            self.focus_editor()
        self.touch()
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
        page = self.active()
        day = self.current_day() if page["kind"]=="notes" else journal.today()
        if self.state == "off":
            self.page = None
            return
        choices = self.choices()
        self.render_pages(choices,page)
        self.index.config(text=f"{choices.index(page)+1} / {len(choices)}")
        title = page["title"]
        self.title.config(text="⠿  " + (title if len(title) <= 7 else title[:6]+"…"))
        items = self.rows(page, day)
        same = self.page is not None and self.key(self.page)==self.key(page) and self.day==day
        if page["kind"]=="notes":
            self.prev_day.pack(side="left",before=self.day_label)
            self.next_day.pack(side="right")
            self.day_label.configure(text="今天 · "+day[5:] if day==journal.today() else day+" · 点此回今天",
                                     fg=self.style.ink if day==journal.today() else self.style.warn)
            self.next_day.configure(fg=self.style.muted if day==journal.today() else self.style.accent)
        else:
            self.prev_day.pack_forget()
            self.next_day.pack_forget()
            self.day_label.configure(text=f"完成 {sum(bool(t['completed']) for t in items)} / {len(items)}  ·  设置提醒",fg=self.style.muted)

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
        if page == self.daily and day==journal.today() and isinstance(draft, dict) and draft.get("text"):
            target = draft.get("target")
            if target in items:
                lines = [r["text"] for r in items]
                lines[items.index(target)] = draft["text"]
                text = "\n".join(lines)
            elif not target or target.get("text") != draft["text"]:
                text = (text + "\n" if text else "") + draft["text"]
        view_key=(self.key(page),day if page["kind"]=="notes" else "")
        pos,yview=(self.body.index("insert"),self.body.yview()[0]) if same else self.view_cache.get(view_key,("end-1c",None))
        self.body.delete("1.0", "end")
        self.body.insert("1.0", text)
        self.body.mark_set("insert", pos)
        if yview is None:
            self.body.see("insert")
        else:
            self.body.yview_moveto(yview)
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
            self.sync_status()
            if self.pending_save is not None:
                self.root.after_cancel(self.pending_save)
            self.pending_save = self.root.after(350, self.flush)

    def decorate(self):
        text = self.text()
        self.counter.config(text=f"{len(text)-text.count(chr(10))}字")
        if text:
            self.placeholder.place_forget()
        else:
            self.placeholder.configure(text="输入待办，Enter 换行" if self.page and self.page["kind"]=="tasks" else "直接输入，自动保存")
            self.placeholder.place(x=29 if self.page and self.page["kind"]=="tasks" else 11,y=8)
            self.placeholder.lift()

        self.body.tag_remove("done", "1.0", "end")
        if self.page and self.page["kind"] == "tasks":
            self.day_label.configure(text=f"完成 {sum(bool(t['completed']) for t in self.items)} / {len(self.items)}  ·  提醒 / 循环")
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
            color = self.style.success if task["completed"] else self.style.muted
            self.checks.create_rectangle(8,y-6,20,y+6,outline=color)
            if task["completed"]:
                self.checks.create_line(10,y,13,y+3,18,y-3,fill=color,width=2)
            else:
                opt=self.task_details(task["id"])
                if task.get("due") and opt.get("reminder"):
                    self.checks.create_oval(18,y-9,23,y-4,fill=self.style.accent,outline="")
                if opt.get("repeat") or opt.get("checklist"):
                    self.checks.create_oval(18,y+4,23,y+9,fill=self.style.success,outline="")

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
        if not row["completed"] and not self.confirm_complete(ident,self.panel):
            return
        row["completed"] = "" if row["completed"] else journal.today()
        self.apply(rows)
        self.touch()

    def apply(self, rows, remember=True):
        if rows != self.items:
            before=deepcopy(self.items)
            actual=self.commit(self.page,self.day,self.items,rows)
            if actual is None:
                actual=rows
            if remember:
                self.history.append((self.key(self.page),self.day,before,deepcopy(actual)))
                del self.history[:-30]
            self.items=deepcopy(actual)
            if actual!=rows:
                # Completion can add the next recurrence. Reflect the committed
                # page, without making the new row look like an unsaved draft.
                cursor=self.body.index("insert")
                self.body.delete("1.0","end")
                self.body.insert("1.0",journal.page_text(actual))
                self.body.mark_set("insert",cursor)
                self.body.edit_modified(False)
        self.loaded = self.text()
        self.sync_status()
        self.body.edit_reset()
        self.decorate()

    def flush(self, event=None):
        if self.pending_save is not None:
            self.root.after_cancel(self.pending_save)
            self.pending_save = None
        if self.dirty():
            draft = self.page == self.daily and self.day==journal.today() and self.prefs.pop("draft", None)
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
        self.pin_icon.itemconfigure("pin", fill=self.style.accent if self.pinned else "")
        self.touch()

    def menu(self, event=None):
        options = [("新建今日记录页", lambda: self.new_page("notes")),
                   ("新建待办页", lambda: self.new_page("tasks")),
                   ("切换页面", self.page_menu)]
        if self.state == "open":
            if self.page["id"]:
                options.append(("重命名页面", self.rename))
            if self.page["kind"]=="tasks" and self.edit_reminder:
                options.append(("提醒 / 循环  Ctrl+R", self.remind_selected))
            if self.page["kind"]=="tasks" and self.edit_checklist:
                options.append(("当前待办子任务  Ctrl+L",self.checklist_selected))
            options.extend([("撤回    Ctrl+Z", self.revert), ("全选    Ctrl+A", self.select_all)])
            for name, action in (("剪切", "Cut"), ("复制", "Copy"), ("粘贴", "Paste")):
                options.append((name, lambda a=action: self.body.event_generate(f"<<{a}>>")))
        if self.open_calendar:
            options.append(("日历",self.calendar))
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
        target=view or self.active()["kind"]
        if target=="notes" and self.day_selection:
            target="notes:"+self.day_selection
        self.open_main(target)

    def _cancel(self, event=None):
        if self.hover is not None:
            self.root.after_cancel(self.hover)
            self.hover = None

    def _enter(self, event):
        self._cancel()
        if self.state == "folded" and self.prefs["activation"]=="悬停或点击":
            self.hover = self.root.after(self.prefs["hover_ms"], self.expand)

    def position(self):
        l,t,r,b = self.area
        self.width = min(self.width, r-l-TAB_W)
        self.height = min(self.height, b-t-TAB_H-28)
        return layout(self.area,self.edge,self.offset,self.width,self.height)

    def place_tab(self, x, y, plus=False):
        height=TAB_H+(31 if plus else 0)
        if self.edge == "bottom" and plus:
            y -= 31
        l,t,r,b=self.area
        x,y=clamp(x,l,r-TAB_W),clamp(y,t,b-height)
        self.tab.geometry(f"{TAB_W}x{height}+{x}+{y}")
        self.tab.configure(bg=self.key_color())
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
        self.width,self.height=self.prefs["width"],self.prefs["height"]
        self.state = "folded"
        self.drag = self.away = None
        self.editing_focus=self.focus_requested=False
        self.tab.attributes("-topmost", True)
        self.tab.attributes("-alpha", 1.0)
        self.pinned = False
        self.pin_icon.itemconfigure("pin", fill="")
        self.place_tab(*self.position()[1])
        self.no_activate(self.tab,True)
        self.tab.deiconify()
        self.tab.lift()

    def hide(self):
        self.flush()
        if self.page_picker is not None and self.page_picker.winfo_exists():
            self.page_picker.destroy()
            self.page_picker=None
            self.popup=False
        self._cancel()
        self.panel._motion = None
        self.state = "off"
        self.panel.withdraw()
        self.tab.withdraw()

    def expand(self, focus=False):
        self._cancel()
        if self.state != "folded":
            return
        self.refresh()
        self.focus_requested=focus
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
            self.panel.attributes("-alpha", (.24 + .76*k)*self.prefs["opacity"]/100)
            self.place_tab(*(round(a+(z-a)*k) for a,z in zip(folded,attached)))
        def finish():
            if opening:
                self.state = "open"
                self.place_tab(*attached, plus=True)
                self.touch()
                if self.focus_requested:
                    self.focus_editor()
            else:
                self.show()
        if opening:
            # Set the first animation frame before mapping a no-activate preview.
            render(0)
            self.no_activate(self.panel,not self.focus_requested)
            self.panel.deiconify()
            self.panel.lift()
        if self.prefs["reduced_motion"]:
            token=self.panel._motion=object()
            def settle():
                if self.panel._motion is token:
                    render(1)
                    finish()
            # Mapping a withdrawn layered tool window is asynchronous on Windows.
            # Settle after Tk processes the map, including when animations are off.
            self.panel.after_idle(settle)
        else:
            animate(self.panel, 240 if opening else 185, render, finish)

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
                self.snap_to_edge()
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
            if (inside(self.panel,x,y) or inside(self.tab,x,y) or now-self.last_input < .55
                    or (self.prefs["keep_editing"] and self.editing_focus and self.focus_inside())):
                self.away = None
            elif self.away is None:
                self.away = now
            elif now-self.away >= self.prefs["hide_ms"]/1000:
                self.fold()
        finally:
            self.root.after(150,self.watch)
