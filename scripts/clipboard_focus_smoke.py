"""Real Windows focus-sensitive clipboard acceptance, synthetic directories only."""
import ctypes as C
from ctypes import wintypes as W
import os, pathlib, sys, tempfile, time, subprocess as sp
from clipmini_qt.clip_target import focus_target
from clipmini_qt.selection import automation
from scripts.real_sheet_smoke import U, until, window, click, rect, own, chord, terminate
from scripts.ole_ring_smoke import item, selected
from clipmini_qt.store import Store

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Synthetic disposable runner only")
ROOT=pathlib.Path(__file__).resolve().parents[1]
VALUE="QY-剪贴板-名称"
PANEL="轻延 · 剪贴板"
CLIENT,API=automation()

def focus_info():
    native=focus_target()
    e=CLIENT.GetFocusedElement()
    typ=e.CurrentControlType if e else 0
    hwnd=e.CurrentNativeWindowHandle if e else 0
    return native,typ,hwnd

def value(h):
    if U.GetForegroundWindow()!=h:return None
    el=CLIENT.GetFocusedElement()
    if not el or el.CurrentControlType!=50004:return None
    pat=el.GetCurrentPattern(10002)
    if not pat:return None
    try:return str(pat.QueryInterface(API.IUIAutomationValuePattern).CurrentValue)
    except (OSError,AttributeError):return None

def shot(label,h):
    try:
        print(label, "focus", focus_info(), "edit",repr(value(h)),
              "foreground",hex(U.GetForegroundWindow() or 0), "panel",hex(window(PANEL) or 0),flush=True)
    except OSError as exc:print(label,"UIA changed",type(exc).__name__,flush=True)
    return value(h)

def start_app(data,shortcut,exe=None):
    data.mkdir();s=Store(data/"clipmini-v3.sqlite",data/"unused.json")
    s.capture(VALUE,[])
    d=dict(s.data);d["privacy_mode"]="offline";d["auto_update"]=False
    d["floating"]={**d.get("floating",{}),"clip_hotkey":shortcut,"clip_pinned":False,
        "reduce_motion":True,"translation_key":False,"text_bar":False,"image_bar":False}
    s.commit(d);s.db.close()
    p=sp.Popen(([str(exe)] if exe else [sys.executable,str(ROOT/"run_qt.py")])+["--data-dir",str(data)])
    until(lambda:window("轻延 · "+(ROOT/"VERSION").read_text().strip()),40,"app startup")
    return p

def make_explorer(folder,name,is_file=False):
    folder.mkdir()
    f=folder/name
    if is_file:f.write_text("synthetic",encoding="ascii")
    else:f.mkdir()
    another=folder/"QY-neighbor"
    another.mkdir()
    sp.Popen(["explorer.exe","/n,/select,"+str(f)])
    h=until(lambda:window(folder.name),20,"synthetic file explorer")
    own(h)
    point=until(lambda:item(h,name),15,"visible synthetic Explorer item")
    r=rect(h);click(h,point[0]-r.left,point[1]-r.top)
    until(lambda:selected(h,name),6,"synthetic item selected")
    chord((113,60))
    before=until(lambda:value(h),5,"Explorer inline naming field")
    assert name.split(".")[0] in before,(name,before)
    return h,f,another,before

def close_explorer(h):
    if h and U.IsWindow(W.HWND(h)):
        U.PostMessageW(W.HWND(h),0x10,0,0);time.sleep(.5)

def dispatch_shortcut(h,shortcut,has_panel=True,verify=False):
    keys=((18,56),(86,47)) if shortcut=="Alt+V" else ((17,29),(16,42),(119,66))
    for vk,scan in keys[:-1]:U.keybd_event(vk,scan,0,0)
    time.sleep(.15);shot("modifier down",h)
    vk,scan=keys[-1];U.keybd_event(vk,scan,0,0)
    time.sleep(.25);shot("key down",h)
    if has_panel:
        until(lambda:window(PANEL),7,"actual shortcut opens panel")
        shot("panel shown with chord held",h)
    for vk,scan in reversed(keys):U.keybd_event(vk,scan,2,0)
    time.sleep(.35);after=shot("released",h)
    return after

def diagnostic(root,shortcut,app):
    folder=root/("QY_DIAG_"+("APP_" if app else "DUMMY_")+shortcut.replace("+","_"))
    p=h=None
    try:
        if app:p=start_app(root/(folder.name+"_app"),shortcut)
        else:
            mods,key=(1,86) if shortcut=="Alt+V" else (6,119)
            assert U.RegisterHotKey(None,1234,mods|0x4000,key)
        h,f,another,before=make_explorer(folder,"QY-original")
        print("DIAGNOSTIC",shortcut,"app",app,"before",repr(before),flush=True)
        after=dispatch_shortcut(h,shortcut,app)
        print("RESULT",shortcut,"app",app,"preserved",before==after,flush=True)
        if app and window(PANEL):
            chord((27,1));time.sleep(.2)
        if value(h):chord((27,1))
    finally:
        close_explorer(h)
        if p:terminate(p)
        if not app:U.UnregisterHotKey(None,1234)

def main():
    with tempfile.TemporaryDirectory(prefix="QY-focus-",ignore_cleanup_errors=True) as d:
        root=pathlib.Path(d)
        for shortcut,app in (("Alt+V",False),("Alt+V",True),("Ctrl+Shift+F8",True)):
            diagnostic(root,shortcut,app)
if __name__=="__main__":main()
