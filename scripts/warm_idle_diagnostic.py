"""Diagnostic: measure idle memory after ACTUALLY visiting settings and returning."""
import json,os,statistics as S,subprocess as sp,sys,tempfile,time
from pathlib import Path
from clipmini_qt.store import Store
from scripts.conversion_idle_compare import memory
from scripts.ole_ring_smoke import win,until,activate
from scripts.frozen_workbench_smoke import click,snap
from scripts.native_zoom_smoke import stop
def cycle(exe,v,k):
    with tempfile.TemporaryDirectory(prefix="QY-warm-idle-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);db=Store(root/"clipmini-v3.sqlite",root/"unused.json")
        d=dict(db.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        db.commit(d);db.close()
        p=sp.Popen([str(exe),"--data-dir",str(root)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        try:
            h=until(lambda:win("轻延 · "+v),65,"warm test initial main")
            activate(h);click(h,"设置");time.sleep(.55);snap(h,v+"-settings-"+str(k)+".png")
            click(h,"今日记录");time.sleep(15)
            values=[memory(exe) for _ in range(4)]
            value=S.median(values);print(v,"warm sample MiB",values,flush=True)
            return value
        finally:stop(p);time.sleep(2)
def main():
    paths=[Path(x).resolve() for x in sys.argv[1:]]
    versions=["3.0.38","3.0.44",(Path(__file__).resolve().parents[1]/"VERSION").read_text().strip()]
    m={v:[] for v in versions}
    for k,order in enumerate((range(3),reversed(range(3)))):
        for i in order:m[versions[i]].append(cycle(paths[i],versions[i],k))
    s={v:S.median(values) for v,values in m.items()}
    report=dict(samples=m,median=s,after_settings_delta_vs_38=s[versions[-1]]-s[versions[0]],after_settings_delta_vs_44=s[versions[-1]]-s[versions[1]])
    o=Path(os.environ["QY_UI_PREVIEW"]);o.mkdir(exist_ok=True)
    (o/"warm-idle.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report),flush=True)
    assert report['after_settings_delta_vs_38']<=10,('Warm cumulative idle memory exceeds original 10 MiB budget',report)
    assert report['after_settings_delta_vs_44']<=3,('Warm incremental idle memory exceeds 3 MiB target',report)
if __name__=="__main__":main()
