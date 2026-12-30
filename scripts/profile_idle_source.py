"""AB/BA comparison of source startup/idle private memory with exact prior source (synthetic profile)."""
import sys,tempfile,subprocess as sp,time,statistics as S,os,json
from pathlib import Path
from clipmini_qt.store import Store

def private_mib(pid):
    if os.name=="nt":
        cmd=f'(Get-CimInstance Win32_PerfRawData_PerfProc_Process | Where-Object IDProcess -eq {pid}).WorkingSetPrivate'
        return int(sp.check_output(["powershell","-NoProfile","-NonInteractive","-Command",cmd],text=True).strip())/1024**2
    text=Path(f"/proc/{pid}/smaps_rollup").read_text()
    return sum(int(line.split()[1]) for line in text.splitlines() if line.startswith(("Private_Clean:","Private_Dirty:")))/1024

def cycle(source):
    with tempfile.TemporaryDirectory(prefix="QY-profile-idle-",ignore_cleanup_errors=True) as tmp:
        d=Path(tmp);db=Store(d/"clipmini-v3.sqlite",d/"unused.json");state=dict(db.data);state.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False);db.commit(state);db.close()
        t=time.monotonic();p=sp.Popen([sys.executable,str(source/"run_qt.py"),"--data-dir",str(d)],cwd=source,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        try:
            if os.name=="nt":
                from scripts.ole_ring_smoke import win,until
                until(lambda:win("轻延 · 3.0.49"),45,"actual idle app window")
            else:
                time.sleep(3)
            elapsed=time.monotonic()-t
            time.sleep(10)
            assert p.poll() is None,"app failed to remain running"
            values=[]
            for _ in range(4):values.append(private_mib(p.pid));time.sleep(.6)
            return {"start_s":round(elapsed,3),"private_mib":values,"median":S.median(values)}
        finally:
            if p.poll() is None:
                if os.name=="nt":sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                else:p.terminate()
                p.wait(timeout=8)
            time.sleep(.8)
def main():
    prev,now=map(lambda p:Path(p).resolve(),sys.argv[1:3])
    results={"baseline":[],"candidate":[]}
    for name,root in (("baseline",prev),("candidate",now),("candidate",now),("baseline",prev)):
        s=cycle(root);results[name].append(s);print(name,s,flush=True)
    delta=S.median(x["median"] for x in results["candidate"])-S.median(x["median"] for x in results["baseline"])
    results["delta_private_mib"]=delta;print(json.dumps(results),flush=True)
    assert delta<=10,results
if __name__=="__main__":main()
