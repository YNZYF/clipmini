"""Same-host source navigation/idle comparison, actual Qt clicks, synthetic data only."""
from pathlib import Path
import sys,os,time,json,statistics,math,faulthandler
from tempfile import TemporaryDirectory
from unittest.mock import patch
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT))
from PySide6.QtCore import Qt,QPoint,QUrl,QCoreApplication,QEvent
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

def main():
    faulthandler.dump_traceback_later(70,repeat=True)
    print("PROFILE stage app",ROOT,flush=True)
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    candidate=(ROOT/"clipmini_qt/qml/StarDateHero.qml").exists()
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);print("PROFILE stage seeding",flush=True);seed(store,work,d);print("PROFILE stage seeded",flush=True)
        b=Controller(work,d,configure(d));b.cloud.pair=None;b.poll.stop();print("PROFILE stage controller ready",flush=True)
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,display_mode=1,pinned=True,start_docked=True,activation="仅点击"))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        print("PROFILE stage loading hidden main",flush=True)
        e.load(QUrl.fromLocalFile(str(ROOT/"clipmini_qt/qml/Main.qml")));assert e.rootObjects()
        print("PROFILE stage main loaded",flush=True)
        w=e.rootObjects()[0];w.resize(1240,820);w.show();w.requestActivate();print("PROFILE stage requested show",flush=True)
        assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(900);print("PROFILE stage exposed",flush=True)
        renderer=str(w.rendererInterface().graphicsApi())
        if sys.platform=="win32" and os.environ.get("QT_QUICK_BACKEND")!="software":assert "Direct3D11" in renderer,renderer
        positions=[point(find(w,"sideNav"+str(i))) for i in range(9)]
        neutral=QPoint(w.width()-35,54);QTest.mouseMove(w,neutral);QTest.qWait(700)
        print("PROFILE stage measuring resident memory",flush=True)
        cold=statistics.median([private_ws() for _ in range(3)]);print("PROFILE ready/cold",candidate,renderer,cold,flush=True)
        frames=[]
        w.frameSwapped.connect(lambda:frames.append(time.perf_counter()),Qt.DirectConnection)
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
        warm=statistics.median([private_ws() for _ in range(3)])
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
        result={"candidate":candidate,"renderer":renderer,"cold_private_ws_mib":round(cold,3),
                "returned_private_ws_mib":round(warm,3),"idle":idle,"sustained_hover":hover,
                "synthetic":{"notes":600,"tasks":600,"clips":200,"notebook":300,"recovery":150},
                "groups":groups}
        Path(sys.argv[1]).resolve().write_text(json.dumps(result,indent=2),encoding="utf8")
        print(json.dumps(result,ensure_ascii=False),flush=True)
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
