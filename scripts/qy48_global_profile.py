"""Global Qt source timing using only artificial documents and offscreen pixels."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import date,timedelta
from PySide6.QtCore import QObject,QUrl,Qt,QPoint,QPointF,QTimer,QEvent
from PySide6.QtGui import QImage,QWheelEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PIL import Image
import sys,time,json,os,random,statistics,cProfile,pstats,io,hashlib,math,subprocess
from contextlib import ExitStack
import journal, cloud_sync
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure
from scripts.qy46_source_profile import private_ws
from scripts.qy47_nav_profile import describe

def visible(w,name):
    def walk(x):
        if not x.isVisible():return None
        if x.objectName()==name:return x
        for child in x.childItems():
            q=walk(child)
            if q is not None:return q
        return None
    return walk(w.contentItem())

def click(w,name):
    x=visible(w,name);assert x is not None,name
    QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,x.mapToScene(QPointF(x.width()/2,x.height()/2)).toPoint())

def stage(name,fn,out,profile=False):
    p=cProfile.Profile() if profile else None
    start=time.perf_counter();cpu=time.process_time()
    if p:p.enable()
    value=fn()
    elapsed=(time.perf_counter()-start)*1000;cost=time.process_time()-cpu
    if p:
        p.disable();s=io.StringIO();pstats.Stats(p,stream=s).sort_stats("cumtime").print_stats(14);print("PROFILE",name,s.getvalue(),flush=True)
    out[name]=dict(ms=round(elapsed,3),cpu_s=round(cost,4))
    print(name,out[name],flush=True)
    return value

def wait_until(predicate,limit_ms=10000):
    until=time.perf_counter()+limit_ms/1000
    while not predicate() and time.perf_counter()<until:QTest.qWait(8)
    assert predicate(),"target UI/action timed out"

def seed(store,work):
    work.write("\n".join("合成长文本行%04d "%i+("内容测试 "*32) for i in range(600)))
    today=work.day
    older=[]
    for i in range(3000):
        older.append(dict(id=journal.identifier(),date=str(date.today()-timedelta(days=1+i%120)),time="12:00:00",text="历史合成记录%04d "%i+"过去工作 "*20,tags=[],position=i))
    tasks=[dict(journal.new_task("合成待办%04d"%i),position=i) for i in range(600)]
    clips=["第%03d条合成剪贴板 "%i+("测试文本 abcXYZ "*1800)+(" 唯一尾部命中42" if i==42 else " 结束") for i in range(200)]
    store.commit(dict(store.data,notes=store.data["notes"]+older,tasks=tasks,history=clips))

def native_clip_producer(folder, cleanup):
    """A real independent clipboard producer, only on disposable Windows CI."""
    if sys.platform!="win32":return None
    if os.getenv("RUNNER_ENVIRONMENT")!="github-hosted":
        raise RuntimeError("Native performance fixture is restricted to a disposable Windows runner")
    ready=folder/"synthetic-clipboard-writer.ready"
    code=r"""
import json, sys, threading
sys.stdin.reconfigure(encoding='utf-8')
from pathlib import Path
from PySide6.QtCore import QObject,Signal,Slot,Qt
from PySide6.QtWidgets import QApplication
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
class Bridge(QObject):
    incoming=Signal(str)
    @Slot(str)
    def put(self,text):
        app.clipboard().setText(text)
bridge=Bridge()
bridge.incoming.connect(bridge.put,Qt.QueuedConnection)
def consume():
    for line in sys.stdin:
        bridge.incoming.emit(json.loads(line))
threading.Thread(target=consume,daemon=True).start()
Path(sys.argv[1]).touch()
app.exec()
"""
    proc=subprocess.Popen([sys.executable,"-u","-c",code,str(ready)],stdin=subprocess.PIPE,text=True,
                          encoding="utf-8",creationflags=subprocess.CREATE_NO_WINDOW)
    def close():
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
    cleanup.callback(close)
    wait_until(lambda:ready.exists(),12000)
    return proc

def main():
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    root=Path.cwd();out={};profile=bool(os.getenv("QY48_CPROFILE"))
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,ExitStack() as cleanup,patch("clipmini_qt.features.system_motion_enabled",return_value=True),patch("cloud_sync.exchange",side_effect=AssertionError("No external network allowed")):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);seed(store,work)
        b=stage("controller_init",lambda:Controller(work,d,configure(d)),out,profile)
        b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,pinned=True,display_mode=1,start_docked=True,activation="仅点击",dock_face="jelly-cat",text_bar=False,image_bar=False))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        stage("qml_create",lambda:e.load(QUrl.fromLocalFile(str(root/"clipmini_qt/qml/Main.qml"))),out,profile)
        assert e.rootObjects()
        w=e.rootObjects()[0];w.resize(960,660)
        stage("main_show_return",lambda:(w.show(),w.requestActivate()),out,profile)
        assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(450)
        first=visible(w,"mainEditor");assert first and first.property("text")==b.noteText
        out["cold_private_ws_mib"]=private_ws()
        # First real background tick: backup, reminder scan, cleanup coordination.
        backup_ticks=[];backup_timer=QTimer();backup_timer.setInterval(16)
        backup_timer.timeout.connect(lambda:backup_ticks.append(time.perf_counter()));backup_timer.start()
        stage("first_background_tick",b.tick,out,profile)
        wait_until(lambda:bool(list(b.tools.folder.glob("lenny-*.json"))) and not getattr(b.tools,"_automatic_busy",False),12000)
        QTest.qWait(160);backup_timer.stop()
        backup=json.loads(next(b.tools.folder.glob("lenny-*.json")).read_text("utf-8"))
        assert len(backup["journal"]["notes"])==3600 and "history" not in backup
        out["backup_heartbeat"]=describe([(y-x)*1000 for x,y in zip(backup_ticks,backup_ticks[1:])])
        # Real typing with long document, then durable flush.
        first.forceActiveFocus();QTest.keyClick(w,Qt.Key_End,Qt.ControlModifier)
        timings=[]
        for _ in range(20):
            t=time.perf_counter();QTest.keyClick(w,Qt.Key_X);timings.append((time.perf_counter()-t)*1000);QTest.qWait(12)
        assert b.noteText.endswith("x"*20)
        out["typing"]=describe(timings)
        stage("durable_note_flush",b.flush,out,profile);assert not b._pending
        stage("main_clips_open",lambda:click(w,"sideNav2"),out,profile)
        QTest.qWait(300);rows=visible(w,"historyRows");assert rows and rows.property("count")==200
        def wheel():
            p=rows.mapToScene(QPointF(rows.width()/2,rows.height()/2));g=w.mapToGlobal(p.toPoint())
            evt=QWheelEvent(p,QPointF(g),QPoint(),QPoint(0,-120),Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False)
            QApplication.sendEvent(w,evt)
        frames=[];w.frameSwapped.connect(lambda:frames.append(time.perf_counter()),Qt.DirectConnection)
        frames.clear();times=[]
        for _ in range(24):
            t=time.perf_counter();wheel();times.append((time.perf_counter()-t)*1000);QTest.qWait(27)
        QTest.qWait(200);assert rows.property("contentY")>0
        out["clipboard_scroll_input"]=describe(times)
        out["clipboard_scroll_frames"]=describe([(r-l)*1000 for l,r in zip(frames,frames[1:])])
        field=visible(w,"clipFilter");field.forceActiveFocus()
        stage("clipboard_search_tail_input",lambda:field.setProperty("text","唯一尾部命中42"),out,profile)
        wait_until(lambda:rows.property("count")==1)
        stage("clipboard_search_clear",lambda:field.setProperty("text",""),out,profile)
        wait_until(lambda:rows.property("count")==200)
        captured="合成新复制"+(" 新文本 "*22000)+"不可截断"
        producer=native_clip_producer(d,cleanup)
        def capture_to_model(value):
            if producer:
                # Actual OS copy notification from a different process.
                producer.stdin.write(json.dumps(value,ensure_ascii=False)+"\n")
                producer.stdin.flush()
            else:b.clipboard.setText(value)
            # Windows posts its clipboard notifications through the native
            # event loop. Measure all the way to the persisted model rather
            # than only the return from SetClipboardData/OLE.
            try:wait_until(lambda:b.work.data["history"] and b.work.data["history"][0]==value,10000)
            except AssertionError:
                print("synthetic capture diagnostic",len(b.clipboard.text()),len(value),b.paused,b._ignore_clip,flush=True)
                raise
        stage("clipboard_capture_visible",lambda:capture_to_model(captured),out,profile)
        assert b.clips[0]["text"]==captured
        QTest.qWait(150)
        stage("tasks_open",lambda:click(w,"sideNav1"),out,profile)
        tasks=visible(w,"mainTasks");assert tasks.property("count")==600
        stage("clipboard_capture_while_tasks",lambda:capture_to_model(captured+"二"),out,profile)
        assert b.clips[0]["text"].endswith("不可截断二") and tasks.property("count")==600
        firsttask=b.tasks[0]["id"]
        stage("task_toggle",lambda:b.toggleTask(firsttask),out,profile);assert any(r["id"]==firsttask and r["completed"] for r in b.tasks)
        QTest.qWait(160)
        stage("global_clip_panel_request",lambda:b.services.clipRequested.emit(),out,profile)
        panel=w.property("clipboardPanel");assert panel is not None
        QTest.qWait(260);quick=visible(panel,"quickClips");assert quick and quick.property("count")==200
        panel.dismiss();QTest.qWait(180);assert not panel.isVisible()
        click(w,"sideNav0");QTest.qWait(200)
        floating=w.findChild(QObject,"floatingWindow");assert floating is not None
        mini_frame=[];mini_start=time.perf_counter()
        def painted_mini():
            entry=visible(floating,"floatingEditor")
            if not mini_frame and entry is not None and floating.isVisible() and entry.property("text")==b.noteText and entry.property("lineCount")>=600 and entry.property("contentHeight")>2000:
                mini_frame.append(time.perf_counter())
        floating.frameSwapped.connect(painted_mini,Qt.DirectConnection)
        stage("mini_open_return",w.openPanel,out,profile)
        try:wait_until(lambda:bool(mini_frame),5000)
        except AssertionError:
            ed=visible(floating,"floatingEditor")
            print("mini diagnostic",ed is not None,ed.property("length") if ed else None,ed.property("lineCount") if ed else None,ed.property("contentHeight") if ed else None,ed.property("contentWidth") if ed else None,ed.property("text")==b.noteText if ed else None, flush=True)
            raise
        out["mini_first_populated_frame"]=dict(ms=round((mini_frame[0]-mini_start)*1000,3))
        QTest.qWait(330)
        floating.frameSwapped.disconnect(painted_mini)
        assert floating.isVisible()
        ed=visible(floating,"floatingEditor");assert ed.property("text")==b.noteText
        assert ed.property("lineCount")>=600 and ed.property("contentHeight")>2000
        print("mini full-document layout and first populated frame",out["mini_first_populated_frame"],"lines",ed.property("lineCount"),"height",ed.property("contentHeight"),flush=True)
        stage("mini_clips_open",lambda:click(floating,"miniClips"),out,profile);QTest.qWait(220)
        assert visible(floating,"historyRows").property("count")==200
        stage("mini_notes_return",lambda:click(floating,"miniNotes"),out,profile);QTest.qWait(200)
        assert visible(floating,"floatingEditor").property("text")==b.noteText
        stage("main_restore_return",floating.showMain,out,profile);QTest.qWait(240)
        stage("mini_warm_open_return",w.openPanel,out,profile);QTest.qWait(230)
        assert visible(floating,"floatingEditor").property("text")==b.noteText
        floating.showMain();QTest.qWait(180)
        # Frozen monitor annotation using synthetic, high entropy pixel bytes;
        # never read the user's desktop. The real render/preview path is measured.
        iw,ih=2560,1440
        pixels=random.Random(1).randbytes(iw*ih*4)
        image=QImage(pixels,iw,ih,iw*4,QImage.Format_RGB32).copy()
        pins=b.desktopPins;pins._frame=image;pins._logical=(iw,ih)
        marks=[dict(tool="rect",x1=12,y1=15,x2=500,y2=350,color="#dd2233"),dict(tool="ellipse",x1=600,y1=100,x2=900,y2=400,color="#0088ff"),dict(tool="mosaic",x1=100,y1=400,x2=300,y2=650,color="#ffffff")]
        box=[4,4,iw-12,ih-12]
        expect=pins.render(box,marks);assert not expect.isNull()
        url=stage("large_screenshot_annotation_preview",lambda:pins.preview(box,marks),out,profile);assert url
        if url.startswith("image://"):
            # Provider content is the exact current render, not a downscaled replacement.
            got=pins._preview_frame
        else:got=QImage(QUrl(url).toLocalFile())
        assert got==expect
        stage("screenshot_discard",pins.endCapture,out,profile)
        # Real conversion child process with a local synthetic PNG. Observe GUI
        # responsiveness while it executes, and verify exact source hash.
        source=d/"synthetic.png";Image.new("RGB",(1400,900),(100,150,200)).save(source)
        sha=hashlib.sha256(source.read_bytes()).hexdigest()
        click(w,"sideNav8");QTest.qWait(150)
        b.conversion.addUrls([QUrl.fromLocalFile(str(source)).toString()])
        actual_record=b.conversion._record
        record_timing=[]
        def record(*args,**kwargs):
            start=time.perf_counter()
            try:return actual_record(*args,**kwargs)
            finally:record_timing.append((time.perf_counter()-start)*1000)
        heart=[];timer=QTimer();timer.setInterval(16);timer.timeout.connect(lambda:heart.append(time.perf_counter()))
        with patch.object(b.conversion,"_record",side_effect=record):
            stage("conversion_submit",lambda:b.conversion.convert("webp","高清"),out,profile)
            assert b.conversion.active
            timer.start()
            stage("navigate_during_conversion",lambda:click(w,"sideNav0"),out,profile)
            wait_until(lambda:not b.conversion.active,18000);QTest.qWait(200);timer.stop()
        assert len(record_timing)==1
        out["conversion_record_persistence"]=dict(ms=round(record_timing[0],3))
        assert b.conversion.results[0]["ok"],b.conversion.results
        assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
        assert Image.open(d/"synthetic.webp").size==(1400,900)
        out["conversion_main_heartbeat"]=describe([(y-x)*1000 for x,y in zip(heart,heart[1:])])
        # Inactive dock with real idle timers; do not trigger a network endpoint.
        w.close();QTest.qWait(350);assert floating.isVisible() and not floating.property("expanded")
        b.poll.start();heart.clear();timer.start();wall=time.perf_counter();cpu=time.process_time();QTest.qWait(5000);timer.stop();b.poll.stop()
        out["dock_idle"]=dict(cpu_percent=100*(time.process_time()-cpu)/(time.perf_counter()-wall),private_ws_mib=private_ws(),heartbeat=describe([(y-x)*1000 for x,y in zip(heart,heart[1:])]))
        # Run the real SyncLoop against a wholly in-process fake remote.
        # No network or real account credential is used.
        pair=dict(url="https://synthetic.invalid/v1/notes",token="a"*64,encryption="b"*64);remote={"rev":0}
        def exchange(_pair, data=None):
            if data is None:return dict(remote)
            remote.update(rev=remote["rev"]+1,payload=data["payload"]);return dict(remote)
        b.cloud.pair=pair;b.cloud.due=0
        heart.clear();timer.start()
        with patch("cloud_sync.exchange",side_effect=exchange):
            stage("sync_start_snapshot",b.cloud.tick,out,profile)
            wait_until(lambda:not b.cloud.box.empty(),15000)
            stage("sync_apply_rebase",b.cloud.tick,out,profile)
        timer.stop();assert remote["rev"]==1
        out["sync_background_heartbeat"]=describe([(y-x)*1000 for x,y in zip(heart,heart[1:])])
        b.cloud.pause()
        out["final_private_ws_mib"]=private_ws()
        print("SUMMARY",json.dumps(out),flush=True)
        Path(sys.argv[-1]).write_text(json.dumps(out,indent=2),encoding="utf-8")
        b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();e.deleteLater();QTest.qWait(100);store.close()
if __name__=="__main__":main()
