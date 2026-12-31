"""Same-host source navigation/idle comparison, actual Qt clicks, synthetic data only."""
from pathlib import Path
import sys,os,time,json,statistics,math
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
from scripts.qy46_source_profile import find,point,private_ws
from scripts.qy47_nav_profile import seed

ROUTES=("workspace","workspace","clips","每日回顾","全局搜索","灵机一动","备忘录","恢复中心","格式转换")
def stats(values):
    a=sorted(values)
    if not a:return {"n":0}
    return {"n":len(a),"median_ms":round(statistics.median(a),3),"p95_ms":round(a[max(0,math.ceil(.95*len(a))-1)],3),"max_ms":round(a[-1],3),"over40":sum(v>40 for v in a)}

def main():
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    candidate=(ROOT/"clipmini_qt/qml/StarDateHero.qml").exists()
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);seed(store,work,d)
        b=Controller(work,d,configure(d));b.cloud.pair=None;b.poll.stop()
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,display_mode=1,pinned=True,start_docked=False,activation="仅点击"))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        e.load(QUrl.fromLocalFile(str(ROOT/"clipmini_qt/qml/Main.qml")));assert e.rootObjects()
        w=e.rootObjects()[0];w.resize(1240,820);w.show();w.requestActivate()
        assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(900)
        renderer=str(w.rendererInterface().graphicsApi())
        if sys.platform=="win32":assert "Direct3D11" in renderer,renderer
        positions=[point(find(w,"sideNav"+str(i))) for i in range(9)]
        neutral=QPoint(w.width()-35,54);QTest.mouseMove(w,neutral);QTest.qWait(700)
        cold=statistics.median([private_ws() for _ in range(3)])
        frames=[]
        w.frameSwapped.connect(lambda:frames.append(time.perf_counter()),Qt.DirectConnection)
        frames.clear();a=time.process_time();t=time.perf_counter();QTest.qWait(1400)
        idle={"cpu_s":time.process_time()-a,"wall_s":time.perf_counter()-t,"frames":len(frames)}
        groups={}
        for label,sequence,wait in (("warm",list(range(1,9))+[0]+list(range(1,9))+[0],210),
                                    ("rapid",[1,7,8,2,5,6,3,4,0]*2,85)):
            inputs=[];first=[];gaps=[];cpu=time.process_time();wall=time.perf_counter()
            for i in sequence:
                frames.clear();before=time.perf_counter()
                QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,positions[i]);returned=time.perf_counter()
                assert w.property("section")==ROUTES[i],(i,w.property("section"))
                if i<2:assert b.kind==("notes" if i==0 else "tasks")
                QTest.qWait(wait)
                if i==3:
                    assert find(w,"reviewMonthView").isVisible()
                    if candidate:assert find(w,"reviewStarDateHero").isVisible()
                inputs.append((returned-before)*1000)
                if frames:first.append((frames[0]-before)*1000)
                gaps.extend((y-x)*1000 for x,y in zip(frames,frames[1:]))
            groups[label]={"input":stats(inputs),"first_frame":stats(first),"frame_gaps":stats(gaps),
                           "cpu_s":time.process_time()-cpu,"wall_s":time.perf_counter()-wall}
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
        b.conversion.stop();b.services.stop();b.desktop.stop();b.desktopPins.beginShutdown();b.stopCleanup()
        b.clipboard.dataChanged.disconnect(b.capture);e.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        QTest.qWait(100);store.close()
if __name__=="__main__":main()
