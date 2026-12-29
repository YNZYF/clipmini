"""Measure Qt frame swaps during actual Windows/QML animations on synthetic data.
The GitHub-hosted D3D11 WARP device is not a physical GPU. Report measured
intervals and graphics backend, never claim 60fps for all real hardware.
"""
import faulthandler,json,os,statistics,time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import QObject,QUrl,Qt,QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure

def measure():
    faulthandler.dump_traceback_later(100,exit=True)
    print('Start native WARP measurement',flush=True)
    app=QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    out=Path(os.environ.get("QY_UI_PREVIEW","motion-preview"));out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        folder=Path(tmp);db=Store(folder/"store.sqlite",folder/"none")
        b=Controller(Workspace(db),folder,configure(folder));b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,display_mode=1,pinned=True,background="默认",activation="仅点击"))
        b.editNote("原生动效 · 本地合成记录\n长文本用于实际窗口的帧间隔检测。");b.flush()
        e=QQmlApplicationEngine(); e.rootContext().setContextProperty("backend",b)
        b.desktop.install(e);b.desktopPins.install(e)
        print("Loading QML root",flush=True)
        e.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/"clipmini_qt/qml/Main.qml")))
        print("QML root loaded",flush=True)
        try:
            assert e.rootObjects(),"QML root missing"
            w=e.rootObjects()[0];w.show();assert QTest.qWaitForWindowExposed(w,5000)
            QTest.qWait(450)
            print("Window exposed",flush=True)
            lens=w.findChild(QObject,"navigationLens")
            for _ in range(100):
                if lens and lens.property("compiled"):break
                QTest.qWait(50)
            api=str(w.rendererInterface().graphicsApi())
            print("Native Qt backend",api,"compiled lens",lens.property("compiled"),flush=True)
            assert lens and lens.property("compiled"),"native lens didn't compile"
            assert w.grabWindow().save(str(out/"01-native-liquid-glass.png"))
            print("Captured lens",flush=True)
            b.tools.configure(dict(appearance="深色"));QTest.qWait(220);w.grabWindow().save(str(out/"02-native-dark.png"))
            w.openPanel();QTest.qWait(400)
            print("Mini open",flush=True)
            p=w.findChild(QObject,"floatingWindow")
            field=p.findChild(QObject,"floatingEditor")
            assert field and p.isVisible() and p.property("expanded")
            bbox=p.geometry();pos=field.mapToScene(QPoint(30,20))
            marks=[];intervals=[]
            def frame():marks.append(time.perf_counter())
            p.frameSwapped.connect(frame,Qt.DirectConnection)
            try:
                for repeat in range(6):
                    print("Reversal",repeat,flush=True)
                    marks.clear()
                    p.toggleMini();QTest.qWait(68)
                    assert p.geometry()==bbox and field.mapToScene(QPoint(30,20))==pos
                    before=p.property("miniPhase")
                    p.toggleMini()
                    assert abs(p.property("miniPhase")-before)<.08
                    QTest.qWait(340)
                    assert p.property("expanded") and abs(p.property("miniPhase")-1)<.001
                    intervals.extend((v-u)*1000 for u,v in zip(marks,marks[1:])
                                     if 0 < (v-u)*1000)
            finally:
                p.frameSwapped.disconnect(frame)
            assert len(intervals)>=12,("No meaningful frame samples",len(intervals))
            p.grabWindow().save(str(out/"03-native-mini-glass.png"))
            b.conversion.previewRing("图片","front");QTest.qWait(260)
            ring=w.findChild(QObject,"conversionRing")
            assert ring and ring.isVisible()
            ring.grabWindow().save(str(out/"04-native-ring.png"))
            b.conversion.close_ring()
            p.hide()
            w.restoreMain();QTest.qWait(300)
            b.tools.configure(dict(background="液态",flow_strength=2))
            QTest.qWait(300)
            liquid=w.findChild(QObject,"liquidBackground")
            b.tools.configure(dict(reduce_motion=True))
            assert liquid and not liquid.property("playing"),"reduced motion still animates"
            s=sorted(intervals)
            report={"renderer":api,"compiled_lens":True,"test_device":"GitHub hosted Windows D3D11 WARP (basic render loop) ",
                    "samples":len(s),"median_frame_ms":statistics.median(s),
                    "p95_frame_ms":s[min(len(s)-1,int(.95*len(s)))],
                    "max_frame_ms":max(s),"gaps_over_40ms":sum(v>40 for v in s),
                    "stable_hit_geometry":True,"rapid_reversal":True,"reduced_motion_stops_flow":True}
            (out/"motion-frame-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            print(json.dumps(report),flush=True)
        finally:
            b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture)
            b.stopCleanup();e.deleteLater();QTest.qWait(100);db.close()
if __name__=="__main__":
    measure()
    faulthandler.cancel_dump_traceback_later()
    print('Native motion measurement finished',flush=True)
