"""Actual disposable Windows keyboard/mouse acceptance of the exact packaged UI."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess as sp
import sys
import tempfile
import time
from PIL import ImageGrab
from clipmini_qt.store import Store, Workspace
from clipmini_qt.clip_target import same_text
from clipmini_qt.selection import automation
from scripts.ole_ring_smoke import U, win, until, rect, activate, slide, key
from scripts.frozen_workbench_smoke import shown_control, click, snap

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":raise SystemExit("Disposable Windows runner only")
FIRST="这是第一条合成验收文字，普通正文拖动必须保留文字选择，不打开操作条"
BODY=FIRST+"\n"+"这是一段用于测试长文本缩放后换行和可视范围的合成内容 "*18+"\n"+"\n".join("记录验收 "+str(i) for i in range(60))
SCOPE=hashlib.sha256(b"ui:section-zoom").hexdigest()
def read_zoom(db):
    con=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=4)
    try:
        row=con.execute("SELECT layout FROM local_placement WHERE scope=?",(SCOPE,)).fetchone()
        return json.loads(row[0]) if row else {}
    finally:con.close()
def wheel(hwnd,delta,ctrl=True):
    l,t,r,b=rect(hwnd)
    U.SetCursorPos(l+int((r-l)*.68),t+int((b-t)*.60));time.sleep(.10)
    if ctrl:key(17)
    try:U.mouse_event(0x800,0,0,delta,0);time.sleep(.20)
    finally:
        if ctrl:key(17,False)
    time.sleep(.25)
def actual_right(hwnd,p):
    U.SetCursorPos(*p);time.sleep(.10)
    U.mouse_event(8,0,0,0,0);U.mouse_event(16,0,0,0,0);time.sleep(.30)
def actual_drag(p,q):
    U.SetCursorPos(*p);time.sleep(.10)
    U.mouse_event(2,0,0,0,0)
    try:slide(p,q,18)
    finally:U.mouse_event(4,0,0,0,0)
    time.sleep(.30)
def grips(hwnd):
    client,api=automation();root=client.ElementFromHandle(hwnd)
    cond=client.CreatePropertyCondition(30005,"行操作")
    hits=root.FindAll(4,cond);l,t,r,b=rect(hwnd);rows=[]
    for i in range(hits.Length):
        e=hits.GetElement(i);q=e.CurrentBoundingRectangle
        if not e.CurrentIsOffscreen and q.right>q.left+4 and q.bottom>q.top+4 and l<q.left<r and t<q.top<b-10:
            rows.append(q)
    return sorted(rows,key=lambda q:q.top)
def first_grip(hwnd):
    return until(lambda:grips(hwnd),8,"visible dedicated note-action handle")[0]
def midpoint(q):return (q.left+q.right)//2,(q.top+q.bottom)//2
def own_pid(hwnd):
    out=W.DWORD();U.GetWindowThreadProcessId(W.HWND(hwnd),C.byref(out));return out.value
def stop(p):
    if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=12)
def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="QY-zoom-native-",ignore_cleanup_errors=True) as temp:
        data=Path(temp)/"data";data.mkdir();db=data/"clipmini-v3.sqlite"
        s=Store(db,data/"unused.json");Workspace(s).write(BODY);s.capture("合成剪贴板",[])
        d=dict(s.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["floating"]={**d.get("floating",{}),"reduce_motion":True,"start_docked":False,"display_mode":1,"pinned":True,"text_bar":False,"image_bar":False}
        s.commit(d);s.close()
        env={**os.environ,"QT_ACCESSIBILITY":"1"}
        def launch():return sp.Popen([str(exe),"--data-dir",str(data)],env=env)
        p=launch()
        try:
            h=until(lambda:win("轻延 · 3.0.44"),45,"native main window")
            activate(h);sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            U.MoveWindow(W.HWND(h),10,10,min(sw-25,980),min(sh-35,680),True);time.sleep(.30)
            g=first_grip(h);x,y=midpoint(g);body=(x-150,y)
            actual_drag(body,(body[0]-100,body[1]))
            assert not shown_control(h,"复制"),"normal text drag exposed actions"
            # Open from the original body via actual secondary mouse button.
            actual_right(h,body)
            until(lambda:shown_control(h,"复制"),6,"right-click reveals unified themed operations")
            assert not any(shown_control(h,name,kind=0) for name in ("Undo","Redo","Cut","Copy","Paste","Delete","Select All")), "duplicate native English context menu"
            snap(h,"01-native-right-click-actions.png")
            click(h,"复制");until(lambda:same_text(FIRST),5,"right-click actual copied original row")
            g=first_grip(h);x,y=midpoint(g)
            actual_drag((x,y),(x-95,y));until(lambda:shown_control(h,"复制"),6,"dedicated left swipe reveals operation bar")
            snap(h,"02-native-dedicated-swipe.png")
            click(h,"更多")
            click(h,"文字编辑",kind=0)
            until(lambda:shown_control(h,"撤销",kind=0) and shown_control(h,"粘贴",kind=0),6,"themed localized editor context menu")
            snap(h,"02a-native-themed-editor-context.png")
            U.keybd_event(27,1,0,0);U.keybd_event(27,1,2,0);time.sleep(.25)
            print("PASS real physical body drag no actions, right click and explicit grip left swipe, copy exact note, single Chinese themed editor context",flush=True)
            wheel(h,-120)
            until(lambda:read_zoom(db).get("notes")==90,4,"real Ctrl+wheel notes 90%")
            snap(h,"03-native-notes-90.png")
            before=read_zoom(db);wheel(h,-120,False)
            assert read_zoom(db)==before,"ordinary scroll must not alter scale"
            click(h,"剪贴板");wheel(h,120)
            until(lambda:read_zoom(db).get("clips")==110,4,"independent main clipboard zoom")
            click(h,"今日记录")
            assert read_zoom(db).get("notes")==90
            mainpid=own_pid(h)
            # Trigger the user's normal registered mini shortcut, not internal QML methods.
            for vk,sc in ((17,29),(18,56),(77,50)):U.keybd_event(vk,sc,0,0)
            for vk,sc in ((77,50),(18,56),(17,29)):U.keybd_event(vk,sc,2,0)
            def mini():
                w=U.GetForegroundWindow()
                if not w or w==h or own_pid(w)!=mainpid:return None
                l,t,r,b=rect(w)
                return w if 250<r-l<650 and b-t>180 else None
            m=until(mini,10,"real mini-note hotkey window")
            time.sleep(.25)
            wheel(m,-120);wheel(m,-120);wheel(m,-120)
            until(lambda:read_zoom(db).get("mini-notes")==70,5,"mini independent 70% scale")
            snap(m,"04-native-mini-70.png")
            assert read_zoom(db)=={"notes":90,"clips":110,"mini-notes":70}
            print("PASS real Ctrl+wheel main 90%, clipboard 110%, mini 70%, ordinary wheel preserves zoom; independent local values",flush=True)
            stop(p);p=launch()
            h=until(lambda:win("轻延 · 3.0.44"),45,"restart main")
            activate(h);wheel(h,120)
            until(lambda:"notes" not in read_zoom(db),5,"restart loaded persisted 90%; one step restores default")
            assert read_zoom(db).get("mini-notes")==70 and read_zoom(db).get("clips")==110
            check=Store(db,data/"unused.json")
            try:assert Workspace(check).note_text()==BODY,"zoom/swipe altered original notes"
            finally:check.close()
            print("PASS restart reloads scales; original long text byte-equivalent",flush=True)
        except Exception:
            dest=Path(os.environ.get("QY_UI_PREVIEW","ui-preview"));dest.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab().save(dest/"99-native-zoom-failure.png")
            print("Synthetic zoom state:",read_zoom(db),flush=True)
            raise
        finally:key(17,False);key(18,False);stop(p)
if __name__=="__main__":main()
