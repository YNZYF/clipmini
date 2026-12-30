"""Paired source-only note drag, input and private working-set benchmark.
Never starts, rebuilds or scans a delivered installer. Uses synthetic data.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,statistics,time,sys,os,subprocess as sp
from PySide6.QtCore import QObject,QUrl,Qt,QPointF
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure

def find(w,name):
    def walk(x):
        if x.isVisible() and x.objectName()==name:return x
        for child in x.childItems():
            sub=walk(child)
            if sub is not None:return sub
    item=walk(w.contentItem());assert item is not None,name
    return item

def point(o):return o.mapToScene(QPointF(o.width()/2,o.height()/2)).toPoint()
def stats(values):
    v=sorted(values)
    assert v,"No observed samples"
    return dict(n=len(v),median_ms=statistics.median(v),p95_ms=v[min(len(v)-1,int(.95*len(v)))],max_ms=max(v),over40=sum(x>40 for x in v))

def private_ws():
    if sys.platform!="win32":
        with open("/proc/self/smaps_rollup") as f:
            return sum(int(l.split()[1]) for l in f if l.startswith(("Private_Clean:","Private_Dirty:")))/1024
    cmd=f"$p=Get-CimInstance Win32_PerfRawData_PerfProc_Process | Where-Object IDProcess -eq {os.getpid()}; if(!$p){{throw 'Missing source process'}}; [string]$p.WorkingSetPrivate"
    return int(sp.check_output(["powershell","-NoProfile","-NonInteractive","-Command",cmd],text=True).strip())/(1024**2)

def main():
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    root=Path.cwd();candidate=(root/"clipmini_qt/qml/MechanicalIndex.qml").exists()
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store)
        work.write("\n".join("合成记录 %03d，轻延原生序号性能测量"%(i+1) for i in range(600)))
        b=Controller(work,d,configure(d));b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,display_mode=1,pinned=True,start_docked=True,activation="仅点击"))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        e.load(QUrl.fromLocalFile(str(root/"clipmini_qt/qml/Main.qml")));assert e.rootObjects()
        w=e.rootObjects()[0];w.resize(960,630);w.show();w.requestActivate();assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(400)
        renderer=str(w.rendererInterface().graphicsApi())
        if sys.platform=="win32":assert "Direct3D11" in renderer,renderer
        # Open the real settings fold and visit the catalog, then return to notes.
        QTest.qWait(1000);cold=statistics.median([private_ws() for _ in range(3)])
        w.setProperty("section","settings");QTest.qWait(250)
        fold=w.findChild(QObject,"group浮标与透明度");assert fold is not None
        fold.clicked.emit();QTest.qWait(150)
        if candidate:
            find(w,"dockChoiceToggle").clicked.emit();QTest.qWait(80)
            find(w,"dockCategory_2").clicked.emit();QTest.qWait(100)
            find(w,"dockChoice_jelly-cat").clicked.emit();QTest.qWait(100)
            find(w,"dockChoiceToggle").clicked.emit()
        else:
            find(w,"dockChoice_cat").clicked.emit()
        w.setProperty("section","workspace");QTest.qWait(750)
        QTest.qWait(1500);warm=statistics.median([private_ws() for _ in range(3)])
        frames=[]
        w.frameSwapped.connect(lambda:frames.append(time.perf_counter()),Qt.DirectConnection)
        trials=[]
        for _ in range(3):
            before=b.noteText.splitlines()
            a=point(find(w,"noteActionGrip1"));z=point(find(w,"noteActionGrip4"))
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,a);QTest.qWait(410)
            assert find(w,"mainEditor").property("arranging")
            frames.clear();lat=[];wall=time.perf_counter();cpu=time.process_time()
            for i in range(1,13):
                p=QPointF(a.x()+(z.x()-a.x())*i/12,a.y()+(z.y()-a.y())*i/12).toPoint()
                t=time.perf_counter();QTest.mouseMove(w,p);lat.append((time.perf_counter()-t)*1000);QTest.qWait(15)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,z);QTest.qWait(325)
            end=b.noteText.splitlines();assert len(end)==600 and end[3]==before[0],end[:5]
            gaps=[(y-x)*1000 for x,y in zip(frames,frames[1:])]
            trials.append(dict(frames=stats(gaps),input=stats(lat),cpu_s=time.process_time()-cpu,wall_s=time.perf_counter()-wall))
            QTest.qWait(160)
        result=dict(candidate=candidate,renderer=renderer,rows=600,cold_private_ws_mib=cold,warm_private_ws_mib=warm,trials=trials)
        print(json.dumps(result),flush=True)
        Path(sys.argv[-1]).write_text(json.dumps(result,indent=2),encoding="utf-8")
        b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();e.deleteLater();QTest.qWait(100);store.close()

if __name__=="__main__":main()
