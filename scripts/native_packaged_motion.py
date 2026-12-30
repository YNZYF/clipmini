"""Physical hotkey burst and user hit targets on the exact accepted binary."""
import os,sys,tempfile,time,subprocess as sp,ctypes as C
from ctypes import wintypes as W
from pathlib import Path
from clipmini_qt.store import Store,Workspace
from clipmini_qt.features import system_motion_enabled
from scripts.ole_ring_smoke import U,win,until,rect,activate,key
from scripts.native_zoom_smoke import own_pid,read_zoom,wheel,stop,BODY
from scripts.frozen_workbench_smoke import snap,shown_control

def hotkey():
    for vk,sc in ((17,29),(18,56),(77,50)):U.keybd_event(vk,sc,0,0)
    for vk,sc in ((77,50),(18,56),(17,29)):U.keybd_event(vk,sc,2,0)

def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="QY-43-motion-packaged-",ignore_cleanup_errors=True) as tmp:
        data=Path(tmp);db=data/"clipmini-v3.sqlite";s=Store(db,data/"unused.json")
        Workspace(s).write(BODY)
        d=dict(s.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["floating"]={**d.get("floating",{}),"reduce_motion":False,"start_docked":False,"display_mode":1,"pinned":True,"activation":"仅点击","background":"默认","translation_key":False}
        s.commit(d);s.close()
        print("Actual Windows system animations",system_motion_enabled(),flush=True)
        p=sp.Popen([str(exe),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        try:
            h=until(lambda:win("轻延 · 3.0.45"),45,"actual frozen main")
            activate(h);pid=own_pid(h)
            # The window can appear before the startup routine registers hotkeys.
            # Wait for a real UI Automation response and the event loop, not
            # simply for a visible HWND.
            until(lambda:shown_control(h,"今日记录"),10,"interactive main UI ready")
            time.sleep(.9)
            def mini():
                x=U.GetForegroundWindow()
                if not x or x==h or own_pid(x)!=pid:return None
                l,t,r,b=rect(x);return x if 250<r-l<650 and b-t>180 else None
            hotkey()
            try:m=until(mini,12,"actual registered mini shortcut")
            except Exception:
                owned=[]
                @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
                def each(w,_):
                    if own_pid(w)==pid:
                        b=C.create_unicode_buffer(200);U.GetWindowTextW(w,b,len(b))
                        owned.append((int(w),b.value,bool(U.IsWindowVisible(w)),rect(w)))
                    return True
                U.EnumWindows(each,0)
                print("Foreground after shortcut",U.GetForegroundWindow(),"owned windows",owned,flush=True)
                snap(h,"99-hotkey-startup-failure.png")
                raise
            time.sleep(.4);bounds=rect(m);snap(m,"01-frozen-mini-glass.png")
            for i in range(6):
                hotkey();time.sleep(.06);hotkey()
                until(lambda:mini()==m,5,"rapid reversal restored original mini")
                time.sleep(.40)
                assert rect(m)==bounds,("geometry changed after quick hotkey",rect(m),bounds)
            print("PASS six real rapid shortcut reversals, original HWND and bounds stable",flush=True)
            wheel(m,-120)
            until(lambda:read_zoom(db).get("mini-notes")==90,6,"physical wheel still reaches correct mini content")
            snap(m,"02-frozen-mini-rolling-zoom.png")
            hotkey();until(lambda:rect(m)[2]-rect(m)[0]<150,5,"actual mini collapse")
            hotkey();until(lambda:mini()==m and rect(m)==bounds,6,"actual mini reopen returns original geometry")
            check=Store(db,data/"unused.json")
            try:assert Workspace(check).note_text()==BODY
            finally:check.close()
            print("PASS real zoom hit target with original note intact; final collapse and reopen stable",flush=True)
        finally:key(17,False);key(18,False);stop(p)
if __name__=="__main__":main()
