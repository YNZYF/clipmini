"""Real Explorer->OLE drag/drop integration using only generated files on a disposable Windows host."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import hashlib,math,os,sys,time,tempfile,threading,subprocess as sp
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
        # An app restart can cover the Explorer's title bar. Expose the target
        # without changing its size, then issue the same real click a user does.
        U.SetWindowPos(W.HWND(h),W.HWND(0),0,0,0,0,0x0043)
        time.sleep(.18)
        l,t,r,b=rect(h);U.SetCursorPos((l+r)//2,t+18);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
    until(lambda:U.GetForegroundWindow()==h,5,"Explorer failed to become foreground")
def item_element(h,name):
    client,api=automation();root=client.ElementFromHandle(h)
    for value in (name,Path(name).stem):
        cond=client.CreatePropertyCondition(30005,value)
        e=root.FindFirst(4,cond)
        if e:
            q=e.CurrentBoundingRectangle
            if q.right>q.left+4 and q.bottom>q.top+4:return e
    return None
def item(h,name):
    e=item_element(h,name)
    if e:
        q=e.CurrentBoundingRectangle
        return (q.left+q.right)//2,(q.top+q.bottom)//2
    return None
def selected(h,name):
    e=item_element(h,name)
    return e is not None and e.GetCurrentPropertyValue(30079)==True
def move(point):U.SetCursorPos(*point);time.sleep(.05)
def slide(a,b,steps=22):
    for i in range(1,steps+1):
        U.SetCursorPos(round(a[0]+(b[0]-a[0])*i/steps),round(a[1]+(b[1]-a[1])*i/steps))
        time.sleep(.016)
def key(mod,down=True):
    scans={17:29,18:56,16:42,9:15,27:1}
    if mod:U.keybd_event(mod,scans.get(mod,0),0 if down else 2,0)
def start(point,mod=17):
    move(point);key(mod)
    if mod:until(lambda:bool(U.GetAsyncKeyState(mod)&0x8000),3,"configured modifier held")
    U.mouse_event(2,0,0,0,0);time.sleep(.08)
def finish(mod=17):
    U.mouse_event(4,0,0,0,0);time.sleep(.45);key(mod,False)
def escape(mod=17):
    key(27);time.sleep(.10);key(27,False);finish(mod)
def cursor():
    p=W.POINT();U.GetCursorPos(C.byref(p));return p.x,p.y
def hash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(h,name):
    where=os.environ.get("QY_UI_PREVIEW")
    if where:
        path=Path(where);path.mkdir(parents=True,exist_ok=True)
        ImageGrab.grab(bbox=rect(h)).save(path/name)
def flip_tab():
    key(9);time.sleep(.15);key(9,False);time.sleep(.17)
def flip_wheel():
    U.mouse_event(0x800,0,0,120,0);time.sleep(.25)
def begin_direct(a,mod=17,late=False):
    # No waiting for a visible gate, nor a second movement to an entry: cross the drag threshold once.
    start(a,0 if late else mod)
    t=time.monotonic()
    b=(a[0]+32,a[1]+22)
    slide(a,b,6)
    if late:
        key(mod);time.sleep(.08);slide(b,(b[0]+10,b[1]+7),4)
    # Continue the same small movement while Windows resolves the newly shown OLE target.
    deadline=time.monotonic()+5
    while not (h:=win("轻延 · 格式转换")) and time.monotonic()<deadline:
        x,y=cursor();U.SetCursorPos(x+1,y);time.sleep(.045)
    if not h:
        print("FAILED actual drag source",a,"last cursor",cursor(),"invisible probe window",win("轻延 · 拖拽识别"),flush=True)
        where=os.environ.get("QY_UI_PREVIEW")
        if where:ImageGrab.grab().save(Path(where)/"failed-drag-disposable-desktop.png")
    assert h,"direct donut did not open on genuine OLE file DragEnter"
    assert not win("轻延 · 拖拽识别"),"the invisible probe must have become the actual donut"
    print("PASS direct real OLE donut",round(time.monotonic()-t,3),"seconds after movement","DPI",U.GetDpiForWindow(W.HWND(h)),"physical rect",rect(h),"Qt scale",os.environ.get("QT_SCALE_FACTOR","native"),flush=True)
    return h
def polar(h,radius,angle):
    x,y=center(h);return round(x+math.cos(angle)*radius),round(y+math.sin(angle)*radius)
def target(h,index=0,count=6,radius=None):
    l,t,r,b=rect(h);R=min(r-l,b-t)*.325
    return polar(h,R*.70 if radius is None else radius,-math.pi/2+index*2*math.pi/count)
def next_output(src,ext,previous):
    after=[p for p in src.parent.glob("*."+ext) if p.name not in previous and not p.name.startswith(".qingyan-convert-")]
    return after[0] if after and after[0].stat().st_size>0 else None
def converted(src,ext,previous):
    p=until(lambda:next_output(src,ext,previous),30,"the selected real format must be published: "+ext)
    with Image.open(p) as im:assert im.size==(41,27)
    return p
def main():
    with tempfile.TemporaryDirectory(prefix="QY-OLE-",ignore_cleanup_errors=True) as x:
        root=Path(x);data=root/"fresh";data.mkdir()
        source=root/"QY_OLE_SOURCE";target_dir=root/"QY_OLE_TARGET";source.mkdir();target_dir.mkdir();other=root/"WORKBENCH_OUTPUT";other.mkdir()
        src=source/"QY_Only_Generated_Shape.png";Image.new("RGBA",(41,27),(30,140,210,150)).save(src);original=hash(src)
        db=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        doc=dict(db.data);doc["privacy_mode"]="offline";doc["auto_update"]=False
        doc["conversion_settings"]={"directory":str(other),"collision":"ask"}
        doc["floating"]={**doc.get("floating",{}),"reduce_motion":True,"translation_key":False}
        db.commit(doc);db.close()
        cmd=[sys.argv[1],"--data-dir",str(data)] if len(sys.argv)>1 else [sys.executable,str(Path("run_qt.py").resolve()),"--data-dir",str(data)]
        def launch():
            # Window creation precedes conversion.start()/hook installation. Never race a
            # real Explorer press against the application startup sequence in this test.
            env={**os.environ,"QY_OLE_DIAGNOSTIC":"1"}
            proc=sp.Popen(cmd,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,
                encoding="utf-8",errors="replace",bufsize=1) if len(sys.argv)==1 else sp.Popen(cmd,env=env)
            proc.hook_ready=threading.Event()
            if proc.stdout is not None:
                def forward():
                    for line in proc.stdout:
                        print(line,end="",flush=True)
                        if "conversion gesture: hook installed=True" in line:proc.hook_ready.set()
                threading.Thread(target=forward,daemon=True).start()
            return proc
        def wait_ready(proc,description):
            hwnd=until(lambda:win("轻延 · 3.0."),45,description)
            if proc.stdout is not None:
                assert proc.hook_ready.wait(20),"native mouse hook was not installed"
            # Require a responsive GUI message loop, not only a created HWND. Packaged
            # GUI executables may have no stdout, so this also works for installed builds.
            U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)]
            U.SendMessageTimeoutW.restype=C.c_ssize_t
            result=C.c_size_t()
            until(lambda:U.SendMessageTimeoutW(W.HWND(hwnd),0,0,0,3,500,C.byref(result)),20,"application message loop ready")
            print("Native drag fixture: responsive main window and source hook readiness",flush=True)
        def stop(proc):
            if proc.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(proc.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        p=launch();sh=dh=0;mod=17
        def source_point():
            activate(sh);return until(lambda:item(sh,src.name),15,"actual synthetic source file in Explorer")
        def begin(modifier=17,late=False):
            try:return begin_direct(source_point(),modifier,late)
            except Exception:escape(modifier);raise
        try:
            wait_ready(p,"application startup")
            sp.Popen(["explorer.exe","/n,"+str(target_dir)]);dh=until(lambda:win(target_dir.name),20,"target Explorer")
            sp.Popen(["explorer.exe","/n,/select,"+str(src)]);sh=until(lambda:win(source.name),20,"source Explorer")
            sw,shgt=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            U.ShowWindow(W.HWND(sh),9);U.ShowWindow(W.HWND(dh),9)
            U.MoveWindow(W.HWND(sh),0,15,sw//2,shgt-70,True)
            U.MoveWindow(W.HWND(dh),sw//2,15,sw-sw//2,shgt-70,True)
            # Ordinary Ctrl drag may encounter a donut near its origin; leaving it must
            # release the true shell's destination, preserve COPY and never publish a conversion.
            a=source_point();l,t,r,b=rect(dh);dest=(l+int((r-l)*.72),t+int((b-t)*.68))
            start(a)
            try:
                slide(a,dest,40)
                assert U.GetAsyncKeyState(17)&0x8000
                U.mouse_event(4,0,0,0,0);copy=target_dir/src.name
                def copied():
                    try:return copy.is_file() and hash(copy)==original
                    except OSError:return False  # Explorer may still hold its write handle.
                until(copied,20,"normal Explorer Ctrl-drag complete, readable, identical destination")
                assert hash(src)==original
            finally:finish()
            assert {q.name for q in source.iterdir()}=={src.name}
            print("PASS ordinary Explorer Ctrl-drag copying outside donut; original byte-identical",flush=True)
            U.MoveWindow(W.HWND(sh),sw//6,20,(sw*2)//3,shgt-60,True);time.sleep(.25)
            prev={q.name for q in source.iterdir()}
            h=begin()
            try:
                snap(h,"01-direct-native-donut.png")
                slide(cursor(),target(h),15);time.sleep(.06)
            except Exception:escape();raise
            finish()
            out=converted(src,"jpg",prev)
            assert out.suffix.lower()==".jpg" and hash(src)==original
            progress=until(lambda:win("轻延 · 转换环进度"),3,"in-place progress ring after OLE drop")
            snap(progress,"02-native-progress-ring.png")
            # At enlarged Qt scales the old progress ring physically covered
            # this source row, swallowing the next genuine mouse-down.
            a=source_point();pl,pt,pr,pb=rect(progress)
            assert not (pl<=a[0]<pr and pt<=a[1]<pb),("progress obscures actual next source",a,rect(progress))
            print("PASS direct donut one-motion JPG conversion and near-release progress away from source",flush=True)
            # Real OLE release on every other visible default front wedge.
            # The common formats are intentionally on the front, not buried behind BMP/TIFF.
            for idx,ext in ((1,"webp"),(2,"gif"),(3,"pdf"),(4,"png"),(5,"ico")):
                prev={q.name for q in source.iterdir()};h=begin()
                try:
                    slide(cursor(),target(h,index=idx),16);time.sleep(.15)
                    snap(h,f"direction-{idx}-{ext}.png")
                except Exception:escape();raise
                finish()
                out=until(lambda:next_output(src,ext,prev),35,"expected direction target "+ext)
                if ext=="pdf":assert out.read_bytes().startswith(b"%PDF")
                else:
                    with Image.open(out) as image:
                        if ext=="ico":assert image.format=="ICO"
                        else:assert image.size==(41,27)
                assert hash(src)==original
                print("PASS native visible sector",idx,"=>",ext,"source retained",flush=True)
            # Place the actual cursor close to each working-area corner
            # before pressing the late modifier. The donut must fit the
            # monitor, and selecting a painted target still gives the right file.
            wa=W.RECT();assert U.SystemParametersInfoW(48,0,C.byref(wa),0)
            for corner,xy in enumerate(((wa.left+9,wa.top+9),(wa.right-10,wa.top+9),
                                       (wa.left+9,wa.bottom-10),(wa.right-10,wa.bottom-10))):
                prev={q.name for q in source.iterdir()};a=source_point();start(a,0)
                try:
                    slide(a,xy,32);key(17);time.sleep(.08)
                    deadline=time.monotonic()+6
                    dx=1 if corner%2==0 else -1;dy=1 if corner<2 else -1
                    while not (h:=win("轻延 · 格式转换")) and time.monotonic()<deadline:
                        x0,y0=cursor();U.SetCursorPos(x0+dx,y0+dy);time.sleep(.06)
                    assert h,"native clamped donut did not open "+str(corner)
                    l,t,r,b=rect(h);assert l>=wa.left-2 and t>=wa.top-2 and r<=wa.right+2 and b<=wa.bottom+2,(corner,rect(h),tuple(xy))
                    # A corner can make the starting point lie over the
                    # ring; move through the hub before explicitly aiming.
                    slide(cursor(),center(h),22)
                    slide(cursor(),target(h,index=1),16);time.sleep(.09)
                    snap(h,f"edge-{corner}-webp.png")
                except Exception:escape();raise
                finish();converted(src,"webp",prev);assert hash(src)==original
                print("PASS real corner",corner,"aligned at physical bbox",(l,t,r,b),flush=True)
            # Tab and wheel both present the back face without a gate. First back action is AVIF
            # with the default six-item front face for a PNG source.
            for flip,name in ((flip_tab,"03-native-back-tab.png"),(flip_wheel,"04-native-back-wheel.png")):
                prev={q.name for q in source.iterdir()};h=begin()
                try:
                    flip();assert win("轻延 · 格式转换"),"the donut disappeared during face switch"
                    snap(h,name)
                    slide(cursor(),target(h,count=8),15);time.sleep(.08)
                except Exception:escape();raise
                finish();converted(src,"avif",prev)
                print("PASS native face switch generated AVIF",name,flush=True)
            # The preset fan grows outside the original slice; follow it radially, then pick 原画.
            prev={q.name for q in source.iterdir()};h=begin()
            try:
                main=target(h);slide(cursor(),main,12);time.sleep(.36)
                snap(h,"05-native-outward-preset-fan.png")
                l,t,r,b=rect(h);D=min(r-l,b-t);R=D*.325;fan=R+(D/2-7-R)*.57
                top=polar(h,fan,-math.pi/2);slide(main,top,10)
                first=polar(h,fan,-math.pi/2-4*.52/2+.52/2);slide(top,first,10);time.sleep(.10)
            except Exception:escape();raise
            finish();out=converted(src,"jpg",prev)
            with Image.open(out) as im:assert im.quantization[0][0]<=3
            print("PASS outer preset fan applied original 95% quality, JPEG quantization verified",flush=True)
            # Real late modifier while the native drag is already underway.
            prev={q.name for q in source.iterdir()};h=begin(late=True)
            try:slide(cursor(),target(h),15);time.sleep(.06)
            except Exception:escape();raise
            finish();converted(src,"jpg",prev)
            print("PASS modifier pressed after drag began",flush=True)
            before={q.name for q in source.iterdir()};h=begin()
            slide(cursor(),center(h),10);finish()
            until(lambda:not win("轻延 · 格式转换"),5,"center cancelled")
            assert before=={q.name for q in source.iterdir()} and hash(src)==original, (sorted(before),sorted(q.name for q in source.iterdir()))
            print("PASS cancel in center leaves original files",flush=True)
            h=begin()
            key(17,False);until(lambda:not win("轻延 · 格式转换"),5,"modifier release cancels ring")
            escape(0);assert before=={q.name for q in source.iterdir()}
            print("PASS dropping modifier closes without conversion",flush=True)
            # A different configured modifier works natively, not merely in the settings label.
            stop(p);time.sleep(.6)
            db=Store(data/"clipmini-v3.sqlite",data/"unused.json");doc=dict(db.data)
            doc["conversion_settings"]={**doc.get("conversion_settings",{}),"modifier":"Alt"}
            db.commit(doc);db.close();p=launch();mod=18
            wait_ready(p,"Alt profile startup")
            prev={q.name for q in source.iterdir()};h=begin(modifier=18)
            try:snap(h,"06-native-alt-donut.png");slide(cursor(),target(h),15);time.sleep(.06)
            except Exception:escape(18);raise
            finish(18);converted(src,"jpg",prev)
            assert hash(src)==original
            print("PASS actually configured Alt drag converts; all original bytes retained",flush=True)
            assert not list(other.iterdir()),"ring output must not use the workbench's explicit alternate directory"
            # Pretend these exact saved faces were edited through the real UI (separately exercised in
            # the workbench tests). On restart the actual Explorer OLE ring must obey them.
            stop(p);time.sleep(.6)
            db=Store(data/"clipmini-v3.sqlite",data/"unused.json");doc=dict(db.data)
            doc["conversion_settings"]={**doc.get("conversion_settings",{}),
                "ring_profiles":{"图片":{"front":["webp"],"back":["qoi"]}}}
            db.commit(doc);db.close();p=launch()
            wait_ready(p,"custom face profile startup")
            prev={q.name for q in source.iterdir()};h=begin(modifier=18)
            try:
                snap(h,"07-native-custom-front.png")
                slide(cursor(),target(h,count=1),15);time.sleep(.06)
            except Exception:escape(18);raise
            finish(18);converted(src,"webp",prev)
            prev={q.name for q in source.iterdir()};h=begin(modifier=18)
            try:
                flip_wheel();snap(h,"08-native-custom-back.png")
                slide(cursor(),target(h,count=1),15);time.sleep(.06)
            except Exception:escape(18);raise
            finish(18);converted(src,"qoi",prev)
            assert hash(src)==original and not list(other.iterdir())
            print("PASS persisted custom WebP/QOI fronts and backs actually convert; source-near location independent of workbench; repeats preserve original",flush=True)
            # Start from an explicit multi-selection (two generated PNGs).
            # Both outputs must be the exact user-selected target, no source changes.
            multi=root/"QY_OLE_MULTI";multi.mkdir()
            files=[multi/"Alpha.png",multi/"Beta.png"]
            for j,file in enumerate(files):Image.new("RGBA",(41,27),(60+j*80,120,180,200)).save(file)
            hashes=[hash(file) for file in files]
            sp.Popen(["explorer.exe","/n,/select,"+str(files[0])]);mh=until(lambda:win(multi.name),20,"multi Explorer")
            try:
                activate(mh);U.MoveWindow(W.HWND(mh),sw//6,20,(sw*2)//3,shgt-60,True);time.sleep(.3)
                a=until(lambda:item(mh,files[0].name),10,"multi synthetic source")
                move(a);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
                key(17);key(65);key(65,False);key(17,False);time.sleep(.25)
                if not all(selected(mh,file.name) for file in files):
                    # The native list may keep keyboard focus on the address
                    # bar. Use the actual two item rectangles, not a fake drop.
                    q=until(lambda:item(mh,files[1].name),10,"second generated file")
                    move(a);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
                    key(16);move(q);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0);key(16,False);time.sleep(.25)
                assert all(selected(mh,file.name) for file in files),"both actual Explorer items must be selected before multi-drag"
                print("Native UI Automation confirms both Explorer source files selected",flush=True)
                h=begin_direct(a,18)
                try:slide(cursor(),target(h,count=1),17);time.sleep(.09);snap(h,"multi-native-webp.png")
                except Exception:escape(18);raise
                finish(18)
                for file,v in zip(files,hashes):
                    until(lambda f=file:f.with_suffix(".webp").is_file(),30,"real multi output")
                    assert hash(file)==v
                    with Image.open(file.with_suffix(".webp")) as im:assert im.size==(41,27)
                print("PASS real Explorer multi-selection converts both files beside their sources",flush=True)
            finally:U.PostMessageW(W.HWND(mh),0x10,0,0)

        finally:
            escape(mod)
            if sh:U.PostMessageW(W.HWND(sh),0x10,0,0)
            if dh:U.PostMessageW(W.HWND(dh),0x10,0,0)
            stop(p)
if __name__=="__main__":main()
