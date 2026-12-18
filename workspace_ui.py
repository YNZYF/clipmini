"""Visual components shared by the three desktop views."""
import tkinter as tk
from tkinter import ttk
import time
from glass_ui import PALETTES, photo

BG = "#e9eef6"
PAPER = "#fbfdff"
INK = "#172a43"
MUTED = "#60738c"
BLUE = "#236de0"
HOVER = "#185ac1"
LINE = "#cdd9e9"
RAIL = "#e2eaf5"
MINT = "#146c66"
FONT = "Microsoft YaHei UI"

# Render reusable, scalable curved surfaces, with a reflective upper rim.
def glass_image(root, fill, rim, bottom, w=24, h=24, radius=10):
    from PIL import Image, ImageDraw, ImageTk
    factor = 3
    size = (w*factor, h*factor)
    def rgb(color):
        return tuple(int(color[i:i+2],16) for i in (1,3,5))
    a,b = rgb(fill),rgb(bottom)
    im = Image.new("RGBA",size)
    draw = ImageDraw.Draw(im)
    for y in range(size[1]):
        k = y/max(1,size[1]-1)
        c = tuple(round(x+(z-x)*k) for x,z in zip(a,b))
        draw.line((0,y,size[0],y),fill=(*c,255))
    mask = Image.new("L",size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,size[0]-1,size[1]-1),radius*factor,fill=255)
    im.putalpha(mask)
    draw.rounded_rectangle((1,1,size[0]-2,size[1]-2),radius*factor,outline=rim,width=factor)
    return ImageTk.PhotoImage(im.resize((w,h),Image.Resampling.LANCZOS),master=root)


def glass_buttons(root, style):
    root._glass_images = []
    for name, colors in {
        "TButton": (("#ffffff","#ffffff","#e9f1fc"),("#f0f7ff","#ffffff","#d5e6fb")),
        "Accent.TButton": (("#438ffc","#6fa9fd","#2163d8"),("#4387eb","#9abef8","#184aa5")),
        "FilterActive.TButton": (("#f5fbff","#ffffff","#c4ddf9"),("#e2f1ff","#ffffff","#b9d6f7")),
        "Danger.TButton": (("#fff6f7","#ffffff","#f9e4e8"),("#fce4e8","#ffffff","#f5cbd5")),
        "Topbar.TButton": (("#f3f8fe","#ffffff","#dce7f5"),("#ffffff","#ffffff","#d5e5f9")),
    }.items():
        normal,hover = [glass_image(root,*palette) for palette in colors]
        disabled=glass_image(root,"#e7edf5","#f7fafe","#dfe7f0")
        focus=glass_image(root,colors[0][0],"#528ce6",colors[0][2])
        pressed=glass_image(root,colors[1][2],colors[1][1],colors[1][0])
        root._glass_images.extend((normal,hover,disabled,focus,pressed))
        element = "Glass."+name
        style.element_create(element,"image",normal,("disabled",disabled),("pressed",pressed),
                             ("focus",focus),("active",hover),border=10,sticky="nswe")
        style.configure(name, width=0, padding=(10,5), background=BG)
        style.map(name, background=[("active",BG),("pressed",BG),("disabled",BG)])
        style.layout(name,[(element,{"sticky":"nswe","children":[("Button.label",{"sticky":"nswe"})]})])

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
    s.configure("Title.TLabel", font=(FONT, 20, "bold"))
    s.configure("Count.TLabel", font=(FONT, 10, "bold"), foreground=BLUE)
    s.configure("TButton", padding=(12, 8), anchor="center", relief="flat", borderwidth=1,
                background=PAPER, bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER, focuscolor="")
    s.map("TButton", background=[("pressed", "#dbe4fb"), ("active", "#e8eefc")],
          foreground=[("disabled", "#758398")])
    for name, color, hover, fg in (("Accent", BLUE, HOVER, PAPER),
                                   ("FilterActive", "#e3e9ff", "#d7e0ff", BLUE),
                                   ("Danger", "#fcecef", "#fbdce2", "#ae3952"),
                                   ("Topbar", BG, "#e9eff9", MUTED)):
        key = name + ".TButton"
        s.configure(key, background=color, foreground=fg, borderwidth=0, padding=(13, 8))
        s.map(key, background=[("disabled", "#e5ebf3"), ("active", hover)],
              foreground=[("disabled", "#6b7a91")])
    for key in ("TEntry", "TCombobox"):
        s.configure(key, padding=6, fieldbackground=PAPER, foreground=INK,
                    bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER)
        s.map(key, bordercolor=[("focus", BLUE)], fieldbackground=[("readonly", PAPER)])
    glass_buttons(root, s)
    s.configure("Vertical.TScrollbar", arrowsize=10, background=LINE, troughcolor=PAPER, borderwidth=0)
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


def cancel_pending(root):
    """Cancel Tcl timers before destroying a GUI (including test interpreters)."""
    try:
        for token in root.tk.splitlist(root.tk.call("after","info")):
            try:
                root.tk.call("after","cancel",token)
            except tk.TclError:
                pass
    except tk.TclError:
        pass


def reveal(win):
    win.configure(bg=BG)
    win.attributes("-alpha", 0.0)
    win.after_idle(lambda: animate(win, 200, lambda p: win.attributes("-alpha", .55 + p * .45)))


def feedback(widget, removed=False):
    start = (253, 226, 232) if removed else (208, 244, 235)
    def draw(p):
        color = "#" + "".join(f"{int(v + (255-v)*p):02x}" for v in start)
        widget.configure(bg=color, highlightbackground=color if p < 1 else LINE)
    animate(widget, 510, draw)


class Workspace(tk.Frame):
    def __init__(self, parent, version, settings, quick):
        super().__init__(parent, bg=BG)
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both",expand=True,padx=14,pady=(14,3))
        # Original glass sidebar: a diffuse gradient with a bright inset rim,
        # opaque navigation for legibility, and no expensive per-frame blur.
        material=PALETTES["浅色"]
        rail_shell=tk.Canvas(outer,bg=BG,width=188,highlightthickness=0,bd=0)
        rail_shell.pack(side="left",fill="y",padx=(0,18))
        rail_shell.pack_propagate(False)
        art=rail_shell.create_image(0,0,anchor="nw")
        self.rail=rail=tk.Frame(rail_shell,bg=material.surface)
        rail.place(x=9,y=9,relwidth=1,relheight=1,width=-18,height=-18)
        def paint(event=None):
            w,h=rail_shell.winfo_width(),rail_shell.winfo_height()
            if w>1 and h>1:
                rail_shell.art=photo(rail_shell,w,h,material,22,BG)
                rail_shell.itemconfigure(art,image=rail_shell.art)
        rail_shell.bind("<Configure>",paint)
        logo = tk.Canvas(rail,width=55,height=55,bg=material.surface,highlightthickness=0)
        logo.pack(anchor="w",padx=18,pady=(20,8))
        self.logo = glass_image(rail,"#63adff","#e8f6ff","#3266df",52,52,16)
        logo.create_image(1,1,anchor="nw",image=self.logo)
        for y,w in ((17,25),(26,20),(35,15)):
            logo.create_line(15,y,15+w,y,fill="white",width=3,capstyle="round")
        tk.Label(rail,text="Lenny",font=("Segoe UI",19,"bold"),fg=INK,bg=material.surface).pack(anchor="w",padx=17)
        tk.Label(rail,text="轻记  ·  "+version,font=(FONT,9),fg=MUTED,bg=material.surface).pack(anchor="w",padx=19,pady=(2,26))
        self.nav = []
        self.pages = []
        self.active = None
        content = tk.Frame(outer,bg=BG)
        content.pack(side="right",fill="both",expand=True)
        toolbar = tk.Frame(content,bg=BG)
        toolbar.pack(fill="x",pady=(0,14))
        self.context = tk.Label(toolbar,text="",fg=MUTED,bg=BG,font=(FONT,10))
        # Each page already has a clear heading; no duplicate toolbar label.
        self.search_btn = ttk.Button(toolbar,text="⌕  搜索  Ctrl+K",style="Topbar.TButton")
        self.search_btn.pack(side="right")
        self.update_btn = ttk.Button(toolbar,text="检查更新",style="Topbar.TButton")
        self.update_btn.pack(side="right",padx=5)
        self.area = tk.Frame(content,bg=BG)
        self.area.pack(fill="both",expand=True)
        self.button("设置与同步",settings,bottom=True)
        self.button("＋  记一笔", quick, bottom=True, accent=True)

    def button(self,title,cmd,bottom=False,accent=False):
        btn=ttk.Button(self.rail,text=title,style="Accent.TButton" if accent else "Topbar.TButton",command=cmd)
        btn.pack(side="bottom" if bottom else "top",fill="x",padx=10,pady=5,ipady=5)
        return btn

    def add(self,title):
        page=ttk.Frame(self.area)
        self.pages.append(page)
        self.nav.append(self.button(title,lambda: self.select(page)))
        if self.active is None:
            self.select(page)
        return page

    def select(self,page=None):
        old=self.active
        if page is None or page is old:
            return old
        self.active=page
        for item,btn in zip(self.pages,self.nav):
            btn.configure(style="Accent.TButton" if page is item else "Topbar.TButton")
        self.context.configure(text=str(self.nav[self.pages.index(page)].cget("text")).split("   ")[0])
        page.place(x=0,y=0,relwidth=1,relheight=1)
        page.lift()
        if old is not None:
            old.place_forget()
            offset=34 if self.pages.index(page)>self.pages.index(old) else -34
            animate(self.area,220,lambda p:page.place_configure(x=round(offset*(1-p))))
            page.focus_set()
        return page

def list_panel(parent, message):
    wrap = tk.Frame(parent,bg=BG)
    shell=tk.Canvas(wrap,bg=BG,bd=0,highlightthickness=0,width=80,height=120)
    shell.pack(fill="both",expand=True)
    panel=PALETTES["浅色"]
    art=shell.create_image(0,0,anchor="nw")
    inset=tk.Frame(shell,bg=PAPER)
    inset.place(x=6,y=6,relwidth=1,relheight=1,width=-12,height=-12)
    def paint(e):
        if e.width>1 and e.height>1:
            shell.art=photo(shell,e.width,e.height,panel,15,BG)
            shell.itemconfigure(art,image=shell.art)
    shell.bind("<Configure>",paint)
    box = tk.Listbox(inset, selectmode=tk.EXTENDED, font=(FONT, 12),
                     bg=PAPER, fg=INK, selectbackground="#cbe1ff", selectforeground="#1d3596",
                     relief="flat", exportselection=False, bd=0, height=4, highlightthickness=1,
                     highlightbackground=PAPER, highlightcolor="#c2cffc", activestyle="none")
    scroll = ttk.Scrollbar(inset, orient="vertical", command=box.yview)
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
