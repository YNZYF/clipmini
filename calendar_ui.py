"""Month calendar shared by the record and task workspaces."""
import tkinter as tk
from tkinter import ttk
from datetime import date
import productivity
import workspace_ui as ui


def open_calendar(parent, notes, tasks, open_note, open_task, selected=None):
    chosen=date.fromisoformat(selected) if selected else date.today()
    cursor=chosen.replace(day=1)
    win=tk.Toplevel(parent)
    win.title("日历 · 记录与待办")
    win.geometry("700x590")
    win.minsize(600,480)
    win.attributes("-topmost",True)
    body=ttk.Frame(win,padding=16)
    body.pack(fill="both",expand=True)
    head=ttk.Frame(body)
    head.pack(fill="x",pady=(0,8))
    title=ttk.Label(head,style="Title.TLabel")
    title.pack(side="left")
    def move(delta):
        nonlocal cursor,chosen
        index=cursor.year*12+cursor.month-1+delta
        y,m=divmod(index,12)
        if 2<=y<=9998:
            cursor=date(y,m+1,1)
            chosen=cursor
            draw()
    def today():
        nonlocal chosen,cursor
        chosen=date.today()
        cursor=chosen.replace(day=1)
        draw()
    ttk.Button(head,text="今天",command=today).pack(side="right")
    ttk.Button(head,text="›",command=lambda:move(1)).pack(side="right",padx=4)
    ttk.Button(head,text="‹",command=lambda:move(-1)).pack(side="right")
    grid=ttk.Frame(body)
    grid.pack(fill="both",expand=True)
    detail=ttk.Label(body,style="Count.TLabel")
    detail.pack(anchor="w",pady=(10,4))
    wrap,listing=ui.list_panel(body,"这一天还没有记录或排期")
    wrap.configure(height=135)
    wrap.pack(fill="x",pady=(0,8))
    actions=ttk.Frame(body)
    actions.pack(fill="x")
    def choose(kind):
        when=chosen.isoformat()
        win.destroy()
        (open_note if kind=="notes" else open_task)(when)
    note_button=ttk.Button(actions,text="查看当天记录",command=lambda:choose("notes"))
    note_button.pack(side="left")
    ttk.Button(actions,text="查看当天待办",style="Accent.TButton",command=lambda:choose("tasks")).pack(side="left",padx=6)
    ttk.Button(actions,text="关闭",command=win.destroy).pack(side="right")
    def draw():
        nonlocal cursor,chosen
        for child in grid.winfo_children():
            child.destroy()
        for r in range(1,7):
            grid.rowconfigure(r,weight=0)
        title.configure(text=f"{cursor.year} 年 {cursor.month} 月")
        weeks,data=productivity.calendar_days(cursor.year,cursor.month,notes,tasks)
        for i,label in enumerate("一二三四五六日"):
            grid.columnconfigure(i,weight=1,uniform="day")
            ttk.Label(grid,text=label,anchor="center",style="Muted.TLabel").grid(row=0,column=i,sticky="ew")
        def pick(d):
            nonlocal chosen,cursor
            chosen=d
            cursor=d.replace(day=1)
            draw()
        for r,week in enumerate(weeks,1):
            grid.rowconfigure(r,weight=1,uniform="week")
            for c,d in enumerate(week):
                entry=data[d.isoformat()]
                count=len(entry["notes"])
                pending=sum(not t["completed"] for t in entry["tasks"])
                complete=len(entry["tasks"])-pending
                label=str(d.day)+(" · 今" if d==date.today() else "")
                parts=([f"{count} 记"] if count else [])+([f"{pending} 待"] if pending else [])+([f"{complete} 完"] if complete else [])
                if parts:
                    label+="\n"+" ".join(parts)
                style="Accent.TButton" if d==chosen else "TButton" if d.month==cursor.month else "Topbar.TButton"
                ttk.Button(grid,text=label,style=style,command=lambda d=d:pick(d)).grid(row=r,column=c,sticky="nsew",padx=2,pady=2)
        entry=data[chosen.isoformat()]
        detail.config(text=f"{chosen.isoformat()}  ·  {len(entry['notes'])} 条记录  ·  {len(entry['tasks'])} 项待办")
        listing.delete(0,"end")
        for n in entry["notes"]:
            listing.insert("end","  记录  "+n["text"].replace("\n"," "))
        for t in entry["tasks"]:
            listing.insert("end",("  完成  " if t["completed"] else "  待办  ")+t["text"].replace("\n"," "))
        ui.finish_list(listing)
        note_button.configure(state="normal" if chosen<=date.today() else "disabled")
    draw()
    win.bind("<Escape>",lambda e:win.destroy())
    win.grab_set()
    win.wait_window()
