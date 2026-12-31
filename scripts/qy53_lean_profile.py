"""Actual same-host lean UI navigation, stable memory, settings and mini-window comparison. Synthetic data only."""
from pathlib import Path
import sys,os,time,json,statistics,math,faulthandler
from tempfile import TemporaryDirectory
from unittest.mock import patch
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT))
from PySide6.QtCore import Qt,QPoint,QUrl,QCoreApplication,QEvent,QObject,Slot
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure
from scripts.qy46_source_profile import find,point,private_ws as linux_private_ws
from scripts.qy47_nav_profile import seed

ROUTES=("workspace","workspace","clips","每日回顾","全局搜索","灵机一动","备忘录","恢复中心","格式转换")
def private_ws():
    if sys.platform!="win32":return linux_private_ws()
    # Microsoft PROCESS_MEMORY_COUNTERS_EX2, not committed/private bytes.
    # Windows Server 2025 supports the private resident working set field and
    # avoids repeated external WMI/PowerShell process queries during profiling.
    import ctypes as C
    from ctypes import wintypes as W
    class Counters(C.Structure):
        _fields_=[("cb",W.DWORD),("PageFaultCount",W.DWORD)]+[(name,C.c_size_t) for name in
           ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage",
            "PrivateUsage","PrivateWorkingSetSize")]+[("SharedCommitUsage",C.c_uint64)]
    getproc=C.windll.kernel32.GetCurrentProcess;getproc.restype=W.HANDLE
    query=C.windll.psapi.GetProcessMemoryInfo
    query.argtypes=[W.HANDLE,C.POINTER(Counters),W.DWORD];query.restype=W.BOOL
    values=Counters();values.cb=C.sizeof(values)
    if query(getproc(),C.byref(values),values.cb) and values.PrivateWorkingSetSize:
        return values.PrivateWorkingSetSize/(1024**2)
    import subprocess
    cmd=f"$p=Get-CimInstance Win32_PerfRawData_PerfProc_Process | Where-Object IDProcess -eq {os.getpid()}; if(!$p){{throw 'Missing source process'}}; [string]$p.WorkingSetPrivate"
    return int(subprocess.check_output(["powershell","-NoProfile","-NonInteractive","-Command",cmd],text=True,timeout=35).strip())/(1024**2)

def stats(values):
    a=sorted(values)
    if not a:return {"n":0}
    return {"n":len(a),"median_ms":round(statistics.median(a),3),"p95_ms":round(a[max(0,math.ceil(.95*len(a))-1)],3),"max_ms":round(a[-1],3),"over40":sum(v>40 for v in a)}

class FrameProbe(QObject):
    """Queue native frame notifications onto the GUI thread. A direct Python
    callback from a threaded D3D render thread can deadlock QTest's event wait."""
    def __init__(self):
        super().__init__();self.frames=[]
    @Slot()
    def presented(self):self.frames.append(time.perf_counter())

def seed_heavy_notebook(folder):
    # Longer rich notes test bounded catalogue transfer, not only tiny demos.
    for p in sorted((folder/"qingyan-notebook").glob("*.json"))[:48]:
        row=json.loads(p.read_text(encoding="utf8"))
        body=row["body"]+("\n合成长文内容 用来验证全文搜索和本地资料完整 "*420)+"\n合成末尾关键词"
        row["body"]=body
        if row["book"]:row["rich"]="<html><body><p>"+body.replace("\n","</p><p>")+"</p></body></html>"
        p.write_text(json.dumps(row,ensure_ascii=False),encoding="utf8")

def measure_set():
    return round(statistics.median([private_ws() for _ in range(3)]),3)

def find_label(window,label):
    def walk(x):
        if x.isVisible() and x.property("text")==label and hasattr(x,"clicked"):return x
        for ch in x.childItems():
            q=walk(ch)
            if q is not None:return q
    x=walk(window.contentItem());assert x is not None,label
    return x

def main():
    faulthandler.dump_traceback_later(70,repeat=True)
    print("PROFILE stage app",ROOT,flush=True)
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    candidate=(ROOT/"clipmini_qt/qml/StarDateHero.qml").exists()
    lean=(ROOT/"clipmini_qt/qml/LazySurface.qml").exists()
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);print("PROFILE stage seeding",flush=True);seed(store,work,d);seed_heavy_notebook(d);print("PROFILE stage seeded",flush=True)
        construct_start=time.perf_counter()
        b=Controller(work,d,configure(d));b.cloud.pair=None;b.poll.stop();print("PROFILE stage controller ready",flush=True)
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,display_mode=1,pinned=True,start_docked=True,activation="仅点击"))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        print("PROFILE stage loading hidden main",flush=True)
        e.load(QUrl.fromLocalFile(str(ROOT/"clipmini_qt/qml/Main.qml")));assert e.rootObjects()
        construct_ms=(time.perf_counter()-construct_start)*1000
        print("PROFILE stage main loaded",flush=True)
        w=e.rootObjects()[0];w.resize(1240,820);show_start=time.perf_counter();w.restoreMain();print("PROFILE stage requested show",flush=True)
        assert QTest.qWaitForWindowExposed(w,5000);show_ms=(time.perf_counter()-show_start)*1000;QTest.qWait(900);print("PROFILE stage exposed",flush=True)
        renderer=str(w.rendererInterface().graphicsApi())
        if sys.platform=="win32" and os.environ.get("QT_QUICK_BACKEND")!="software":assert "Direct3D11" in renderer,renderer
        positions=[point(find(w,"sideNav"+str(i))) for i in range(9)]
        neutral=QPoint(w.width()-35,54);QTest.mouseMove(w,neutral);QTest.qWait(700)
        print("PROFILE stage measuring resident memory",flush=True)
        cold=measure_set();print("PROFILE ready/cold",candidate,renderer,cold,flush=True)
        probe=FrameProbe();frames=probe.frames
        w.frameSwapped.connect(probe.presented,Qt.QueuedConnection)
        frames.clear();a=time.process_time();t=time.perf_counter();QTest.qWait(1400)
        idle={"cpu_s":time.process_time()-a,"wall_s":time.perf_counter()-t,"frames":len(frames)}
        groups={}
        for label,sequence,wait in (("warm",list(range(1,9))+[0]+list(range(1,9))+[0],210),
                                    ("rapid",[1,7,8,2,5,6,3,4,0]*2,85)):
            inputs=[];first=[];gaps=[];by_route=[];cpu=time.process_time();wall=time.perf_counter()
            for i in sequence:
                print("PROFILE route",label,i,flush=True)
                frames.clear();before=time.perf_counter()
                QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,positions[i]);returned=time.perf_counter()
                assert w.property("section")==ROUTES[i],(i,w.property("section"))
                if i<2:assert b.kind==("notes" if i==0 else "tasks")
                QTest.qWait(wait)
                if i==3:
                    assert find(w,"reviewMonthView").isVisible()
                    if candidate:assert find(w,"reviewStarDateHero").isVisible()
                inputs.append((returned-before)*1000)
                by_route.append({"route":i,"input_ms":round(inputs[-1],3),"first_frame_ms":round((frames[0]-before)*1000,3) if frames else None})
                if frames:first.append((frames[0]-before)*1000)
                gaps.extend((y-x)*1000 for x,y in zip(frames,frames[1:]))
            groups[label]={"input":stats(inputs),"first_frame":stats(first),"frame_gaps":stats(gaps),
                           "cpu_s":time.process_time()-cpu,"wall_s":time.perf_counter()-wall,"routes":by_route}
            print("PROFILE phase",label,groups[label]["input"],groups[label]["frame_gaps"],flush=True)
        # Cold and returned memory use identical synthetic profile and same host.
        QTest.mouseMove(w,neutral);QTest.qWait(5400)
        warm=measure_set()
        QTest.qWait(6600);stable=measure_set()
        # Settings is a real entry and must release after an idle return
        # without losing any confirmed preference.
        QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,point(find_label(w,"设置")))
        QTest.qWait(400);assert w.property("section")=="settings"
        settings_open=measure_set()
        QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,positions[0]);QTest.qWait(5500)
        settings_returned=measure_set()
        if lean:assert w.findChild(QObject,"preferencesPage") is None
        print("PROFILE settings",settings_open,settings_returned,flush=True)
        # User-facing mini window: actual four entries and dock state.
        w.openPanel();QTest.qWait(450)
        mini=w.findChild(QObject,"floatingWindow");assert mini and mini.isVisible() and mini.property("expanded")
        mini_open=measure_set()
        mini_times=[]
        for name in ("miniTasks","miniClips","miniMemo","miniNotes"):
            target=find(mini,name);before=time.perf_counter()
            QTest.mouseClick(mini,Qt.LeftButton,Qt.NoModifier,point(target));returned=time.perf_counter();QTest.qWait(220)
            assert (b.kind=="tasks" if name=="miniTasks" else mini.property("showingClips") if name=="miniClips" else mini.property("writing") if name=="miniMemo" else b.kind=="notes")
            mini_times.append([name,round((returned-before)*1000,3)])
        mini.foldNow();QTest.qWait(1000);mini_docked=measure_set()
        w.restoreMain();QTest.qWait(5500);post_mini=measure_set()
        print("PROFILE mini",mini_times,mini_open,mini_docked,post_mini,flush=True)
        # The user explicitly rejected breathing. Retain the pointer in place
        # after the single reveal and independently observe subsequent frames.
        QTest.mouseMove(w,positions[2]);QTest.qWait(900)
        if candidate:
            icon=find(w,"navColor-clip")
            assert icon.property("engaged") and not icon.property("animating") and icon.property("phase")==1
        frames.clear();a=time.process_time();t=time.perf_counter();QTest.qWait(1100)
        hover={"cpu_s":time.process_time()-a,"wall_s":time.perf_counter()-t,"frames":len(frames)}
        if candidate:assert not icon.property("animating") and icon.property("phase")==1
        QTest.mouseMove(w,neutral)
        result={"candidate":candidate,"lean":lean,"renderer":renderer,"frame_measure":"queued GUI-present notifications","cold_private_ws_mib":cold,
                "construct_ms":round(construct_ms,3),"window_exposure_ms":round(show_ms,3),
                "returned_private_ws_mib":warm,"stable_12s_private_ws_mib":stable,"settings_open_mib":settings_open,"settings_returned_mib":settings_returned,
                "mini_open_mib":mini_open,"mini_docked_mib":mini_docked,"post_mini_mib":post_mini,"mini_inputs":mini_times,
                "idle":idle,"sustained_hover":hover,
                "synthetic":{"notes":600,"tasks":600,"clips":200,"notebook":300,"long_notebook":48,"recovery":150},
                "groups":groups}
        Path(sys.argv[1]).resolve().write_text(json.dumps(result,indent=2),encoding="utf8")
        print(json.dumps(result,ensure_ascii=False),flush=True)
        w.frameSwapped.disconnect(probe.presented)
        b.conversion.stop();b.services.stop();b.desktop.stop();b.desktopPins.beginShutdown()
        b.poll.stop();b.draftTimer.stop();b.stopCleanup()
        b.clipboard.dataChanged.disconnect(b.capture)
        e.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete);QTest.qWait(80)
        b.tools._temp.cleanup();store.close()
        for handler in b.log.handlers[:]:
            handler.close();b.log.removeHandler(handler)
        b.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete);QTest.qWait(20)
        print("PROFILE clean exit",flush=True)
        faulthandler.cancel_dump_traceback_later()
if __name__=="__main__":main()
