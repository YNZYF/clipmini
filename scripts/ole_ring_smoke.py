"""Real Explorer->OLE drag/drop integration using only generated files on a disposable Windows host."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import hashlib,os,sys,time,tempfile,subprocess as sp
from PIL import Image,ImageGrab
from clipmini_qt.store import Store
from clipmini_qt.selection import automation

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":raise SystemExit("Disposable Windows host only")
U=C.windll.user32;U.SetProcessDpiAwarenessContext(C.c_void_p(-4));U.GetForegroundWindow.restype=W.HWND

def until(f,secs,msg):
    end=time.monotonic()+secs
    while time.monotonic()<end:
        r=f()
        if r:return r
        time.sleep(.08)
    raise RuntimeError(msg)
def title(hwnd):
    b=C.create_unicode_buffer(350);U.GetWindowTextW(W.HWND(hwnd),b,len(b));return b.value
def win(fragment):
    found=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def cb(h,_):
        if U.IsWindowVisible(h) and fragment in title(h):found.append(h)
        return True
    U.EnumWindows(cb,0);return found[0] if found else 0
def rect(h):
    q=W.RECT();assert U.GetWindowRect(W.HWND(h),C.byref(q));return q.left,q.top,q.right,q.bottom
def center(h):
    l,t,r,b=rect(h);return (l+r)//2,(t+b)//2
def activate(h):
    U.ShowWindow(W.HWND(h),9);U.SetForegroundWindow(W.HWND(h))
    if U.GetForegroundWindow()!=h:
        l,t,r,b=rect(h);U.SetCursorPos((l+r)//2,t+18);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
    until(lambda:U.GetForegroundWindow()==h,5,"Explorer failed to become foreground")
def item(h,name):
    client,api=automation();root=client.ElementFromHandle(h)
    for value in (name,Path(name).stem):
        cond=client.CreatePropertyCondition(30005,value)
        e=root.FindFirst(4,cond)
        if e:
            q=e.CurrentBoundingRectangle
            if q.right>q.left+4 and q.bottom>q.top+4:return (q.left+q.right)//2,(q.top+q.bottom)//2
    return None
def move(point):U.SetCursorPos(*point);time.sleep(.05)
def slide(a,b,steps=22):
    for i in range(1,steps+1):
        U.SetCursorPos(round(a[0]+(b[0]-a[0])*i/steps),round(a[1]+(b[1]-a[1])*i/steps))
        time.sleep(.016)
def start(point):
    move(point);U.keybd_event(17,29,0,0)
    until(lambda:bool(U.GetAsyncKeyState(17)&0x8000),3,"Ctrl held before actual mouse-down")
    U.mouse_event(2,0,0,0,0);time.sleep(.10)
def finish():
    U.mouse_event(4,0,0,0,0);time.sleep(.45);U.keybd_event(17,29,2,0)
def escape():
    U.keybd_event(27,1,0,0);U.keybd_event(27,1,2,0);finish()
def hash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(h,name):
    where=os.environ.get("QY_UI_PREVIEW")
    if where:
        path=Path(where);path.mkdir(parents=True,exist_ok=True)
        ImageGrab.grab(bbox=rect(h)).save(path/name)
def flip_tab():
    U.keybd_event(9,15,0,0);time.sleep(.18);U.keybd_event(9,15,2,0);time.sleep(.20)
def flip_wheel():
    U.mouse_event(0x800,0,0,120,0);time.sleep(.25)

def main():
    with tempfile.TemporaryDirectory(prefix="QY-OLE-",ignore_cleanup_errors=True) as x:
        root=Path(x);data=root/"fresh";data.mkdir()
        source=root/"QY_OLE_SOURCE";target=root/"QY_OLE_TARGET";source.mkdir();target.mkdir()
        src=source/"QY_Only_Generated_Shape.png";Image.new("RGBA",(41,27),(30,140,210,150)).save(src);original=hash(src)
        db=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        doc=dict(db.data);doc["privacy_mode"]="offline";doc["auto_update"]=False
        doc["floating"]={**doc.get("floating",{}),"reduce_motion":True,"translation_key":False}
        db.commit(doc);db.close()
        if len(sys.argv)>1:cmd=[sys.argv[1],"--data-dir",str(data)]
        else:cmd=[sys.executable,str(Path("run_qt.py").resolve()),"--data-dir",str(data)]
        p=sp.Popen(cmd,env={**os.environ,"QY_OLE_DIAGNOSTIC":"1"})
        sh=dh=0
        try:
            until(lambda:win("轻延 · 3.0."),35,"application startup")
            sp.Popen(["explorer.exe","/n,"+str(target)]);dh=until(lambda:win(target.name),20,"target Explorer")
            sp.Popen(["explorer.exe","/n,/select,"+str(src)]);sh=until(lambda:win(source.name),20,"source Explorer")
            sw,shgt=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            U.ShowWindow(W.HWND(sh),9);U.ShowWindow(W.HWND(dh),9)
            U.MoveWindow(W.HWND(sh),0,15,sw//2,shgt-70,True)
            U.MoveWindow(W.HWND(dh),sw//2,15,sw-sw//2,shgt-70,True)
            activate(sh)
            a=until(lambda:item(sh,src.name),20,"actual selected source file item")
            l,t,r,b=rect(dh);dest=(l+int((r-l)*.72),t+int((b-t)*.68))
            # Ordinary Ctrl-drag: never enter our explicitly offered target.
            start(a)
            try:
                slide(a,dest,30)
                assert U.GetAsyncKeyState(17)&0x8000, "Ctrl unexpectedly released during drag"
                U.mouse_event(4,0,0,0,0)
                # Do not release the modifier until Explorer has consumed the real OLE drop.
                # A fixed 100ms delay on a busy runner may cause Explorer to treat it as a move.
                copy=target/src.name
                until(lambda:copy.exists() and copy.stat().st_size>0,20,"normal Explorer Ctrl-drag copy")
                time.sleep(.45)
                assert U.GetAsyncKeyState(17)&0x8000, "Ctrl unexpectedly released during copy"
                assert src.is_file(), "Ordinary Ctrl-drag moved the original"
                assert hash(copy)==original and hash(src)==original
            finally:finish()
            assert not (source/(src.stem+".jpg")).exists()
            print("PASS native Explorer Ctrl+drag copied the original; conversion did not trigger",flush=True)
            activate(sh)
            # Enlarge / position source near center so the gate and ring fit entirely on the screen.
            U.MoveWindow(W.HWND(sh),sw//6,20,(sw*2)//3,shgt-60,True);time.sleep(.2)
            a=until(lambda:item(sh,src.name),15,"selected source after moving")
            middle=(sw//2,shgt//2-30)
            start(a)
            try:
                slide(a,middle);time.sleep(.42)
                gate=until(lambda:win("轻延 · 格式转换"),7,"real global Ctrl-drag gate")
                l,t,r,b=rect(gate);assert r-l<300
                slide(middle,center(gate),12)
                ring=until(lambda:h if (h:=win("轻延 · 格式转换")) and rect(h)[2]-rect(h)[0]>300 else 0,8,"real OLE DragEnter expanded the ring")
                l,t,r,b=rect(ring);x=(l+r)//2;y=(t+b)//2
                snap(ring,"06-native-donut.png")
                # PNG input excludes PNG, first meaningful sector is JPG at 12 o'clock.
                dest=(x,y-int((b-t)*.39))
                slide(center(ring),dest,15);time.sleep(.10)
            except Exception:escape();raise
            finish()
            out=source/(src.stem+".jpg")
            until(lambda:out.exists() and out.stat().st_size>0,22,"native OLE ring drop generated local JPG")
            with Image.open(out) as im:assert im.size==(41,27) and im.format=="JPEG"
            assert hash(src)==original
            print("PASS actual Explorer OLE CF_HDROP entered the themed ring and produced a 41x27 JPG; original hash unchanged",flush=True)
            # Native page switch via Tab and wheel, then target on the second face.
            for turn,flip,filename in ((1,flip_tab,"07-native-donut-tab.png"),(2,flip_wheel,"08-native-donut-wheel.png")):
                activate(sh);a=until(lambda:item(sh,src.name),12,"selected file for page switch")
                start(a)
                try:
                    slide(a,middle);time.sleep(.42)
                    gate=until(lambda:win("轻延 · 格式转换"),7,"page switch gate")
                    slide(middle,center(gate),12)
                    ring=until(lambda:h if (h:=win("轻延 · 格式转换")) and rect(h)[2]-rect(h)[0]>300 else 0,8,"page switch ring")
                    snap(ring,"before-"+filename);flip();snap(ring,filename)
                    assert win("轻延 · 格式转换"),"The ring disappeared during a page switch"
                    l,t,r,b=rect(ring);x=(l+r)//2;y=(t+b)//2
                    # APNG is the eighth image action: 12 o'clock on face two.
                    slide(center(ring),(x,y-int((b-t)*.39)),15);time.sleep(.10)
                except Exception:escape();raise
                finish()
                out=source/(src.stem+(" (2)" if turn==2 else "")+".apng")
                until(lambda:out.exists() and out.stat().st_size>0,24,"native page switch -> real APNG; present: "+str([p.name for p in source.iterdir()]))
                with Image.open(out) as im:assert im.size==(41,27)
                assert hash(src)==original
                print("PASS native page switch",filename,"produced APNG",flush=True)
            # Hover the JPG sector to expand the second quality ring, then drop on the original-quality preset.
            activate(sh);a=until(lambda:item(sh,src.name),12,"source for quality submenu")
            start(a)
            try:
                slide(a,middle);time.sleep(.42)
                gate=until(lambda:win("轻延 · 格式转换"),7,"quality gate")
                slide(middle,center(gate),12)
                ring=until(lambda:h if (h:=win("轻延 · 格式转换")) and rect(h)[2]-rect(h)[0]>300 else 0,8,"quality ring")
                l,t,r,b=rect(ring);x=(l+r)//2;y=(t+b)//2
                outer=(x,y-int((b-t)*.39));inner=(x,y-int((b-t)*.19))
                slide(center(ring),outer,15);time.sleep(.72)
                snap(ring,"09-native-donut-quality.png")
                slide(outer,inner,10);time.sleep(.1)
            except Exception:escape();raise
            finish()
            out=source/(src.stem+" (2).jpg")
            until(lambda:out.exists() and out.stat().st_size>0,24,"nested quality choice produced another JPG")
            with Image.open(out) as im:assert im.size==(41,27) and im.quantization[0][0]<=3
            assert hash(src)==original
            print("PASS native inner ring applied 95% quality as verified by JPEG quantization",flush=True)
            # A second real drag entering the center must cancel without publishing a file.
            activate(sh)
            a=until(lambda:item(sh,src.name),12,"source for cancel")
            before=set(p.name for p in source.iterdir())
            start(a)
            try:
                slide(a,middle);time.sleep(.42)
                gate=until(lambda:win("轻延 · 格式转换"),7,"cancel gate")
                slide(middle,center(gate),12)
                ring=until(lambda:h if (h:=win("轻延 · 格式转换")) and rect(h)[2]-rect(h)[0]>300 else 0,8,"cancel ring")
                move(center(ring));finish()
            except Exception:escape();raise
            until(lambda:not win("轻延 · 格式转换"),5,"center dismissed the ring")
            time.sleep(.45);assert before==set(p.name for p in source.iterdir()) and hash(src)==original
            print("PASS real OLE drag back into center cancelled without file or source changes",flush=True)
        finally:
            # An interrupted test must never leave injected control keys held.
            escape()
            if sh:U.PostMessageW(W.HWND(sh),0x10,0,0)
            if dh:U.PostMessageW(W.HWND(dh),0x10,0,0)
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
if __name__=="__main__":main()
