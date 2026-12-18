"""Visual components shared by the three desktop views."""
import tkinter as tk
from tkinter import ttk
import time

BG = "#f4f6fa"
PAPER = "#ffffff"
INK = "#17263a"
MUTED = "#586b83"
BLUE = "#3856d6"
HOVER = "#2d43af"
LINE = "#dce3ed"
RAIL = "#14243b"
MINT = "#80e3cb"
FONT = "Microsoft YaHei UI"


def style_app(root):
    s = ttk.Style(root)
    s.theme_use("clam")
    root.configure(bg=BG)
    s.configure(".", font=(FONT, 10), background=BG, foreground=INK)
    s.configure("TFrame", background=BG)
    s.configure("Border.TFrame", background=LINE)
    s.configure("Paper.TFrame", background=PAPER)
    s.configure("TLabel", background=BG, foreground=INK)
    s.configure("Muted.TLabel", foreground=MUTED, font=(FONT, 9))
    s.configure("Title.TLabel", font=(FONT, 16, "bold"))
    s.configure("Count.TLabel", font=(FONT, 10, "bold"), foreground=BLUE)
    s.configure("TButton", padding=(9, 6), anchor="center", relief="flat", borderwidth=1,
                background=PAPER, bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER, focuscolor="")
    s.map("TButton", background=[("pressed", "#dbe4fb"), ("active", "#e8eefc")],
          foreground=[("disabled", "#9faaba")])
    for name, color, hover, fg in (("Accent", BLUE, HOVER, PAPER),
                                   ("FilterActive", "#e3e9ff", "#d7e0ff", BLUE),
                                   ("Danger", "#fcecef", "#fbdce2", "#ae3952"),
                                   ("Topbar", BG, "#e9eff9", MUTED)):
        key = name + ".TButton"
        s.configure(key, background=color, foreground=fg, borderwidth=0, padding=(10, 6))
        s.map(key, background=[("disabled", "#e5ebf3"), ("active", hover)],
              foreground=[("disabled", "#8694ac")])
    for key in ("TEntry", "TCombobox"):
        s.configure(key, padding=6, fieldbackground=PAPER, foreground=INK,
                    bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER)
        s.map(key, bordercolor=[("focus", BLUE)], fieldbackground=[("readonly", PAPER)])
    s.configure("Vertical.TScrollbar", arrowsize=12, background=LINE, troughcolor=PAPER, borderwidth=0)
    s.configure("Horizontal.TProgressbar", background=BLUE, troughcolor="#e2e8f5",
                borderwidth=0, lightcolor=BLUE, darkcolor=BLUE, thickness=5)


def animate(widget, duration, draw, finish=lambda: None):
    """One cancelable animation per widget. Never run nested Tk event loops."""
    token = widget._motion = object()
    start = time.monotonic()
    def step():
        if widget._motion is not token or not widget.winfo_exists():
            return
        t = min(1, (time.monotonic() - start) * 1000 / duration)
        draw(1 - (1 - t) ** 3)
        if t < 1:
            widget.after(16, step)
        else:
            finish()
    step()


def reveal(win):
    win.configure(bg=BG)
    win.attributes("-alpha", 0.0)
    win.after_idle(lambda: animate(win, 155, lambda p: win.attributes("-alpha", .55 + p * .45)))


def feedback(widget, removed=False):
    start = (253, 226, 232) if removed else (208, 244, 235)
    def draw(p):
        color = "#" + "".join(f"{int(v + (255-v)*p):02x}" for v in start)
        widget.configure(bg=color, highlightbackground=color if p < 1 else LINE)
    animate(widget, 510, draw)


class Workspace(tk.Frame):
    def __init__(self, parent, version, settings, quick):
        super().__init__(parent, bg=BG)
        self.rail = rail = tk.Frame(self, bg=RAIL, width=142)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        logo = tk.Canvas(rail, width=42, height=42, bg=RAIL, highlightthickness=0)
        logo.pack(anchor="w", padx=18, pady=(22, 6))
        for x, y, c in [(6, 3, BLUE), (1, 8, MINT)]:
            logo.create_rectangle(x, y, x+27, y+30, outline=c, fill=c)
        for y, w in [(17, 15), (23, 10), (29, 13)]:
            logo.create_line(7, y, 7+w, y, fill=RAIL, width=2)
        tk.Label(rail, text="Lennycopy", font=("Segoe UI", 14, "bold"),
                 fg=PAPER, bg=RAIL).pack(anchor="w", padx=17)
        tk.Label(rail, text=version, font=("Segoe UI", 9), bg=RAIL,
                 fg="#9caec5").pack(anchor="w", padx=19, pady=(0, 26))
        self.nav = []
        self.pages = []
        self.active = None
        self.area = tk.Frame(self, bg=BG)
        self.area.pack(side="right", fill="both", expand=True, padx=22, pady=(14, 0))
        self.button("设置与同步", settings, bottom=True)
        self.button("＋  记一笔", quick, bottom=True, accent=True)

    def button(self, title, cmd, bottom=False, accent=False):
        bg = "#24445a" if accent else RAIL
        btn = tk.Button(self.rail, text=title, bg=bg, fg=MINT if accent else "#d9e4f4",
                        activebackground="#2c4562", activeforeground=PAPER,
                        anchor="w", font=(FONT, 10, "bold"), relief="flat",
                        bd=0, highlightthickness=0, padx=13, pady=10,
                        command=cmd, cursor="hand2")
        btn.pack(side="bottom" if bottom else "top", fill="x", padx=10, pady=5)
        btn.bind("<Enter>", lambda e: btn.config(bg="#2c4562") if btn.cget("bg")==RAIL else None)
        btn.bind("<Leave>", lambda e: btn.config(bg=bg) if btn.cget("bg")=="#2c4562" else None)
        return btn

    def add(self, title):
        page = ttk.Frame(self.area)
        self.pages.append(page)
        self.nav.append(self.button(title, lambda: self.select(page)))
        if self.active is None:
            self.select(page)
        return page

    def select(self, page=None):
        old = self.active
        if page is None or page is old:
            return old
        self.active = page
        for item, btn in zip(self.pages, self.nav):
            btn.configure(bg=BLUE if page is item else RAIL, fg=PAPER if page is item else "#c1d0e5")
        page.place(x=0, y=0, relwidth=1, relheight=1)
        page.lift()
        if old is not None:
            old.place_forget()
            offset = 28 if self.pages.index(page) > self.pages.index(old) else -28
            animate(self.area, 190, lambda p: page.place_configure(x=round(offset*(1-p))))
            page.focus_set()
        return page


def list_panel(parent, message):
    wrap = ttk.Frame(parent, style="Border.TFrame")
    box = tk.Listbox(wrap, selectmode=tk.EXTENDED, font=("Microsoft YaHei", 12),
                     bg=PAPER, fg=INK, selectbackground="#dbe4ff", selectforeground="#1d3596",
                     relief="flat", exportselection=False, bd=0, height=4, highlightthickness=3,
                     highlightbackground=LINE, highlightcolor="#c2cffc", activestyle="none")
    scroll = ttk.Scrollbar(wrap, orient="vertical", command=box.yview)
    scroll.pack(side="right", fill="y")
    box.configure(yscrollcommand=scroll.set)
    box.pack(fill="both", expand=True)
    box.empty = tk.Label(box, text=message, bg=PAPER, fg=MUTED, font=(FONT, 11), justify="center")
    return wrap, box


def finish_list(box):
    if not box.size():
        box.empty.place(relx=.5, rely=.5, anchor="center")
    else:
        box.empty.place_forget()
        for i in range(1, box.size(), 2):
            box.itemconfigure(i, background="#f6f9fd")


def title_line(parent, title):
    head = ttk.Frame(parent)
    head.pack(fill="x", pady=(0, 10))
    ttk.Label(head, text=title, style="Title.TLabel").pack(side="left")
    return head
