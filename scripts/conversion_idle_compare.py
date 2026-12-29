"""Measure exact v3.0.38 and candidate on the same isolated Windows host."""
import ctypes as C,ctypes.wintypes as W,json,os,statistics as S,subprocess as sp,sys,tempfile,time
from pathlib import Path
from clipmini_qt.store import Store
U=C.windll.user32
def titled(fragment):
    result=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def cb(h,_):
        b=C.create_unicode_buffer(260);U.GetWindowTextW(h,b,len(b))
        if U.IsWindowVisible(h) and b.value==fragment:result.append(h)
        return True
    U.EnumWindows(cb,0);return bool(result)
def memory(exe):
    # Same executable basename and only this exact isolated image path; sum bootloader and child.
    cmd="$e="+("\x27"+str(exe).replace("\x27","\x27\x27")+"\x27")+"; $ids=@(Get-CimInstance Win32_Process | Where-Object ExecutablePath -eq $e | ForEach-Object ProcessId); $v=@(Get-CimInstance Win32_PerfRawData_PerfProc_Process | Where-Object { $_.IDProcess -in $ids }); if($v.Count -ne $ids.Count -or $ids.Count -lt 1) { throw 'Missing memory samples' }; [string](($v | Measure-Object WorkingSetPrivate -Sum).Sum)"
    return int(sp.check_output(["powershell","-NoProfile","-NonInteractive","-Command",cmd],text=True).strip())/(1024**2)
def cycle(exe,v):
    with tempfile.TemporaryDirectory(prefix="qy-idle-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);db=Store(root/"clipmini-v3.sqlite",root/"unused.json")
        d=dict(db.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        db.commit(d);db.close()
        t=time.monotonic();p=sp.Popen([str(exe),"--data-dir",str(root)])
        try:
            while not titled("轻延 · "+v):
                if p.poll() is not None or time.monotonic()-t>65:raise RuntimeError("Window startup failed "+v)
                time.sleep(.05)
            start=time.monotonic()-t
            time.sleep(20)
            samples=[]
            for _ in range(6):
                samples.append(memory(exe));time.sleep(.5)
            print(v,"startup secs",round(start,3),"private working set MiB",samples,flush=True)
            return {"startup_s":start,"private_ws_mib":S.median(samples)}
        finally:
            sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL);time.sleep(2)
if __name__=="__main__":
    a,b=[Path(p).resolve() for p in sys.argv[1:]]
    old=[];new=[]
    for k in range(2):
        if not k:old.append(cycle(a,"3.0.38"));new.append(cycle(b,"3.0.42"))
        else:new.append(cycle(b,"3.0.42"));old.append(cycle(a,"3.0.38"))
    delta=S.median(x["private_ws_mib"] for x in new)-S.median(x["private_ws_mib"] for x in old)
    startup_delta=S.median(x["startup_s"] for x in new)-S.median(x["startup_s"] for x in old)
    result={"baseline":old,"candidate":new,"delta_private_ws_mib":delta,"delta_startup_s":startup_delta}
    print(json.dumps(result),flush=True);Path("idle-comparison.json").write_text(json.dumps(result,indent=2))
    assert delta<=10,("Private working set grew by more than 10 MiB",delta)
