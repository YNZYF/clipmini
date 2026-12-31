"""Native pointer/keyboard acceptance of the exact installed redesign. Disposable synthetic Windows only."""
import ctypes as C
from ctypes import wintypes as W
from datetime import date
import json,os,sqlite3,subprocess as sp,sys,tempfile,time
from pathlib import Path
from PIL import ImageGrab
from clipmini_qt.store import Store
from test_review_calendar import note,task
from scripts.ole_ring_smoke import U,win,until,activate,rect,snap,key,slide,title
from scripts.frozen_workbench_smoke import click,find_control,shown_control
from clipmini_qt.selection import automation
if os.getenv("RUNNER_ENVIRONMENT")!="github-hosted" or sys.platform!="win32":
    raise SystemExit("Disposable Windows runner only")
ROOT=Path(__file__).resolve().parents[1]
VERSION=(ROOT/"VERSION").read_text(encoding="utf8").strip()
THEME="深色" if os.getenv("QT_SCALE_FACTOR")=="1.25" else "浅色"
SCALE=float(os.getenv("QT_SCALE_FACTOR","1"))

def exists(h,name):
    return until(lambda:find_control(h,name,kind=0),8,"Missing installed native control "+name)
def dbread(path,sql,params=()):
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=4) as db:return db.execute(sql,params).fetchall()
def fields(path,keyname):
    return json.loads(dbread(path,"SELECT body FROM fields WHERE name=?",(keyname,))[0][0])
def read_clip():
    K=C.windll.kernel32
    U.GetClipboardData.argtypes=[W.UINT];U.GetClipboardData.restype=W.HANDLE
    K.GlobalLock.argtypes=[W.HGLOBAL];K.GlobalLock.restype=C.c_void_p
    K.GlobalUnlock.argtypes=[W.HGLOBAL]
    if not U.OpenClipboard(None):return None
    try:
        raw=U.GetClipboardData(13)
        if not raw:return None
        p=K.GlobalLock(raw)
        if not p:return None
        try:return C.wstring_at(p)
        finally:K.GlobalUnlock(raw)
    finally:U.CloseClipboard()
def combo(c):
    key(17);key(18)
    try:key(ord(c));time.sleep(.06);key(ord(c),False)
    finally:key(18,False);key(17,False)
def press(c):
    key(c);time.sleep(.035);key(c,False)
def top_grip(h):
    # UIA result order is not a visual row order. Choose the first actual
    # visible row by native coordinates and physically click its grip.
    client,_=automation();root=client.ElementFromHandle(h)
    hits=root.FindAll(4,client.CreatePropertyCondition(30005,"行操作"))
    l,t,r,b=rect(h);points=[]
    U.WindowFromPoint.restype=W.HWND;U.GetAncestor.restype=W.HWND
    for i in range(hits.Length):
        node=hits.GetElement(i);q=node.CurrentBoundingRectangle
        x,y=(q.left+q.right)//2,(q.top+q.bottom)//2
        if q.right<=q.left+2 or q.bottom<=q.top+2 or not (l<=x<=r and t<=y<=b) or node.CurrentIsOffscreen:continue
        hit=U.WindowFromPoint(W.POINT(x,y))
        if hit and (hit==h or U.GetAncestor(W.HWND(hit),2)==h):points.append((y,x))
    assert points,"No exposed native row grip"
    y,x=min(points);U.SetCursorPos(x,y);time.sleep(.12)
    U.mouse_event(2,0,0,0,0);time.sleep(.035);U.mouse_event(4,0,0,0,0);time.sleep(.28)
def by_pid(pid,control,exclude=()):
    hits=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def cb(h,_):
        if not U.IsWindowVisible(h) or h in exclude:return True
        p=W.DWORD();U.GetWindowThreadProcessId(W.HWND(h),C.byref(p))
        if p.value==pid:hits.append(h)
        return True
    U.EnumWindows(cb,0)
    for h in hits:
        try:
            if shown_control(h,control,kind=0):return h
        except Exception:pass
    return 0

def main():
    exe=Path(sys.argv[1]).resolve();today=date.today().isoformat()
    first="合成记录一｜整理资料"
    long="合成长段落 需要自动换行、保留真实文字与光标 "*7+" QYSEARCH53"
    archived="历史合成正文 "*1700+" QYHISTORY53"
    initial=[note("current-a",today,first,"09:00"),note("current-b",today,"合成记录二｜继续整理","10:00"),note("current-c",today,long,"11:00")]
    tasks=[task("fresh-task",today,created=today,text="合成待办番茄计时"),task("done-task",today,today,created=today,text="合成已完成待办")]
    with tempfile.TemporaryDirectory(prefix="QY-frozen-redesign-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);data=root/"data";data.mkdir();path=data/"clipmini-v3.sqlite"
        db=Store(path,data/"unused.json");d=dict(db.data)
        d.update(notes=initial,tasks=tasks,pages=[],task_options={},history=[],pinned=[],privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["floating"]={**d.get("floating",{}),"reduce_motion":True,"start_docked":False,"appearance":THEME,"display_mode":1,"pinned":True,"activation":"仅点击","mini_width":390,"mini_height":470}
        db.commit(d)
        with db.db:
            db.db.execute("INSERT INTO recovery(stamp,page,day,kind,body) VALUES(?,?,?,?,?)",(int(time.time()),"",today,"记录版本",json.dumps([note("history-old",today,archived)],ensure_ascii=False)))
        db.close();oldnotes={r["id"]:r["text"] for r in fields(path,"notes")};oldtasks={r["id"]:r["text"] for r in fields(path,"tasks")}
        p=sp.Popen([str(exe),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        h=0
        try:
            h=until(lambda:win("轻延 · "+VERSION),60,"Exact frozen main window")
            U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)]
            U.SendMessageTimeoutW.restype=C.c_ssize_t
            result=C.c_size_t();until(lambda:U.SendMessageTimeoutW(W.HWND(h),0,0,0,3,500,C.byref(result)),20,"Frozen responsive message loop")
            # Onefile bootstrap Popen PID is not necessarily the GUI child.
            owner=W.DWORD();U.GetWindowThreadProcessId(W.HWND(h),C.byref(owner))
            app_pid=owner.value;assert app_pid
            activate(h);sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            U.MoveWindow(W.HWND(h),8,8,min(sw-16,round(1060*SCALE)),min(sh-40,round(710*SCALE)),True);time.sleep(.35)
            click(h,"今日记录")
            # Exact current source body is rendered in the installed app. Real
            # row click/copy and original unchanged DB verify interaction.
            exists(h,"报表")
            snap(h,"01-冻结B时序记录.png")
            top_grip(h);exists(h,"复制");snap(h,"02-冻结彩色六点操作.png")
            click(h,"复制",kind=0)
            until(lambda:read_clip()==first,8,"Real frozen row copy exact original")
            assert {r["id"]:r["text"] for r in fields(path,"notes")}==oldnotes
            # Independent window through the actual native menu.
            click(h,"+",kind=0);click(h,"独立悬浮此页",kind=0)
            sheet=until(lambda:by_pid(app_pid,"关闭",(h,)),8,"Installed detached record")
            activate(sheet);snap(sheet,"03-冻结独立记录B.png");click(sheet,"关闭",kind=0);activate(h)
            click(h,"待办事项");exists(h,"合成待办番茄计时");exists(h,"合成已完成待办")
            snap(h,"04-冻结C索引待办.png")
            top_grip(h)
            click(h,"番茄计时",kind=0);exists(h,"番茄计时")
            click(h,"专注 25′",kind=0)
            until(lambda:dbread(path,"SELECT task FROM focus_clock WHERE id=1")==[("fresh-task",)],8,"Actual task-specific timer")
            click(h,"暂停",kind=0);exists(h,"已暂停")
            until(lambda:dbread(path,"SELECT deadline FROM focus_clock WHERE id=1")==[(0.0,)],8,"Timer pause persisted")
            snap(h,"05-冻结番茄暂停.png")
            click(h,"继续",kind=0)
            until(lambda:dbread(path,"SELECT deadline FROM focus_clock WHERE id=1")[0][0]>time.time(),8,"Timer resumed")
            click(h,"结束并记录",kind=0)
            until(lambda:not dbread(path,"SELECT task FROM focus_clock WHERE id=1"),8,"Timer ended")
            click(h,"关闭",kind=0)
            click(h,"+",kind=0);click(h,"独立悬浮此页",kind=0)
            sheet=until(lambda:by_pid(app_pid,"关闭",(h,)),8,"Installed detached task list")
            activate(sheet);exists(sheet,"合成待办番茄计时");snap(sheet,"06-冻结独立待办C.png");click(sheet,"关闭",kind=0);activate(h)
            # Registered Windows mini hotkey, actual separate top-level
            # window; all four named buttons are real native controls.
            click(h,"今日记录");combo("M")
            mini=until(lambda:by_pid(app_pid,"窗口工具",(h,)),12,"Frozen real mini window")
            activate(mini)
            for name in ("今日记录","待办事项","备忘录","剪贴板"):exists(mini,name)
            click(mini,"今日记录",kind=0);snap(mini,"07-冻结迷你B彩图标.png")
            click(mini,"待办事项",kind=0);exists(mini,"合成待办番茄计时");snap(mini,"08-冻结迷你C彩图标.png")
            click(mini,"备忘录",kind=0);snap(mini,"09-冻结迷你四彩图标.png")
            click(mini,"剪贴板",kind=0);click(mini,"今日记录",kind=0)
            combo("V");until(lambda:U.IsWindowVisible(W.HWND(h)),10,"Restore actual main");activate(h)
            # Search preview and complete copy even when result is long.
            click(h,"全局搜索");click(h,"全局搜索输入",kind=0)
            for char in "QYSEARCH53":press(ord(char))
            press(13);exists(h,"预览 · 记录");snap(h,"10-冻结搜索预览.png")
            click(h,"复制全文",kind=0);until(lambda:read_clip()==long,8,"Search preview full original exact")
            click(h,"关闭搜索预览",kind=0)
            click(h,"恢复中心");click(h,"预览",kind=0);exists(h,"恢复副本")
            click(h,"复制全文",kind=0);until(lambda:read_clip()==archived,8,"Recovery preview full original exact")
            snap(h,"11-冻结恢复中心.png")
            click(h,"恢复副本",kind=0);exists(h,"恢复为副本？");click(h,"取消",kind=0)
            assert {r["id"]:r["text"] for r in fields(path,"notes")}==oldnotes
            click(h,"恢复副本",kind=0);click(h,"确认",kind=0)
            def restored():
                actual={r["id"]:r["text"] for r in fields(path,"notes")}
                return len(actual)==len(oldnotes)+1 and all(actual.get(k)==v for k,v in oldnotes.items()) and archived in actual.values()
            until(restored,8,"Recovery added copy, preserved old originals")
            assert {r["id"]:r["text"] for r in fields(path,"tasks")}==oldtasks
            # Actual settings badge list and screenshot toolbar using only this
            # disposable host and synthetic application as the selected region.
            click(h,"设置");exists(h,"格式转换");exists(h,"记录排版");snap(h,"12-冻结彩色设置.png")
            click(h,"今日记录");activate(h);combo("S")
            shot=until(lambda:win("轻延 · 截图"),12,"Installed screenshot hotkey")
            activate(shot);l,t,r,b=rect(h)
            a=(l+int((r-l)*.35),t+int((b-t)*.30));z=(l+int((r-l)*.70),t+int((b-t)*.55))
            U.SetCursorPos(*a);U.mouse_event(2,0,0,0,0)
            try:slide(a,z,14)
            finally:U.mouse_event(4,0,0,0,0)
            exists(shot,"完成 · 复制");exists(shot,"画笔");snap(shot,"13-冻结截图彩图标工具栏.png")
            click(shot,"完成 · 复制",kind=0)
            until(lambda:not U.IsWindowVisible(W.HWND(shot)),8,"Screenshot operation completed")
            until(lambda:bool(U.IsClipboardFormatAvailable(8) or U.IsClipboardFormatAvailable(17) or U.IsClipboardFormatAvailable(2)),8,"Real screenshot image copied")
            print("FROZEN REDESIGN PASS",VERSION,"scale",SCALE,"theme",THEME,"main/mini/detached B/C, native colored buttons, row copy, task timer start/pause/resume/end, search full copy, recovery copy/cancel/confirm original retention, screenshot",flush=True)
        except Exception:
            if h and U.IsWindowVisible(W.HWND(h)):snap(h,"99-frozen-redesign-failure.png")
            raise
        finally:
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
if __name__=="__main__":main()
