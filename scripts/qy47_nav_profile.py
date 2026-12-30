"""Paired UI navigation, real QTest clicks, synthetic isolated data. No bundle."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,statistics,time,sys,os,cProfile,pstats,io,math
from PySide6.QtCore import QObject,QUrl,Qt,QPointF
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure
from scripts.qy46_source_profile import find,point,private_ws
import journal

ROUTES=("workspace","workspace","clips","每日回顾","全局搜索","灵机一动","备忘录","恢复中心","格式转换")
ANCHORS=("mainEditor","mainTasks","historyRows","dayEntries",None,"sparkWall","sparkWall","versionList","conversionPage")
COUNTS={1:600,2:200,3:1200,5:150,6:150,7:150}
def describe(values):
    values=sorted(values)
    if not values:return {"n":0}
    return dict(n=len(values),median_ms=round(statistics.median(values),3),p95_ms=round(values[max(0,math.ceil(.95*len(values))-1)],3),max_ms=round(values[-1],3),over40=sum(v>40 for v in values))

def seed(store,work,d):
    work.write("\n".join(("合成记录 %04d "%i)+("用于测试长内容与自然换行 "*(1+i%6)) for i in range(600)))
    tasks=[dict(journal.new_task("合成待办 %04d"%i,work.day),position=i) for i in range(600)]
    store.commit(dict(store.data,tasks=tasks,history=["合成剪贴板 %03d "%i+"项目说明 "*24 for i in range(200)]))
    # Simulate saved prior journal versions using valid rows and a real SQLite recovery schema.
    raw=json.dumps(store.data["notes"][:120],ensure_ascii=False)
    with store.db:
        store.db.executemany("INSERT INTO recovery(stamp,page,day,kind,body) VALUES(?,?,?,?,?)",
            [(int(time.time())-i,"",work.day,"记录版本",raw) for i in range(150)])
    p=d/"qingyan-notebook";p.mkdir()
    for i in range(300):
        uid="synthetic-%04d"%i
        row=dict(uid=uid,hue=-1,floats=[],rich="",book=i%2==0,star=False,trash=False,title="合成卡片 %03d"%i,body="合成内容 "*65,group="分组"+str(i%5),tags="",kind="文字",links=[],stamp=i)
        (p/(uid+".json")).write_text(json.dumps(row,ensure_ascii=False),encoding="utf-8")

def main():
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    root=Path.cwd()
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);seed(store,work,d)
        b=Controller(work,d,configure(d));b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,background="默认",glass=True,pinned=True,display_mode=1,start_docked=True,activation="仅点击"))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
        e.load(QUrl.fromLocalFile(str(root/"clipmini_qt/qml/Main.qml")));assert e.rootObjects()
        w=e.rootObjects()[0];w.resize(960,660);w.show();w.requestActivate();assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(600)
        renderer=str(w.rendererInterface().graphicsApi())
        if sys.platform=="win32":assert "Direct3D11" in renderer,renderer
        # Use stable screen coordinates and actual mouse clicks, not direct section assignment.
        positions=[point(find(w,"sideNav"+str(i))) for i in range(9)]
        frames=[];continuous=[];wanted=None;ready_at=None
        def content_ready(i):
            if w.property("section")!=ROUTES[i]:return False
            if i<2 and b.kind!=("notes" if i==0 else "tasks"):return False
            # Find the active visual item without traversing hidden pages.
            def walk(item):
                if not item.isVisible():return None
                if ANCHORS[i] and item.objectName()==ANCHORS[i]:return item
                if i==4 and item.metaObject().className().startswith("Organizer_QML"):return item
                for child in item.childItems():
                    got=walk(child)
                    if got is not None:return got
                return None
            item=walk(w.contentItem())
            if item is None:return False
            if i==0:return item.property("text")==b.noteText and item.property("length")>0
            if i in COUNTS:return item.property("count")==COUNTS[i]
            if i==4:
                rows=item.property("results")
                return len(rows.toVariant() if hasattr(rows,"toVariant") else rows)==200
            return item.property("totalFormats")>=53
        def frame():
            nonlocal ready_at
            now=time.perf_counter();frames.append(now);continuous.append(now)
            if wanted is not None and ready_at is None and content_ready(wanted):ready_at=now
        w.frameSwapped.connect(frame,Qt.DirectConnection)
        cold=private_ws()
        groups=[];profile=os.getenv("QY47_CPROFILE")
        def click(i,wait):
            nonlocal wanted,ready_at
            wanted=i;ready_at=None
            frames.clear();before=time.perf_counter();cpu=time.process_time()
            prof=cProfile.Profile() if profile else None
            if prof:prof.enable()
            QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,positions[i]);returned=time.perf_counter()
            assert w.property("section")==ROUTES[i],(i,w.property("section"))
            if i<2:assert b.kind==("notes" if i==0 else "tasks")
            QTest.qWait(wait)
            # Anchor confirms the target content, not merely the selected label.
            assert content_ready(i),(i,"requested page did not render all expected rows")
            assert ready_at is not None,(i,"no target content frame")
            wanted=None
            if prof:
                prof.disable()
                s=io.StringIO();pstats.Stats(prof,stream=s).sort_stats("cumtime").print_stats(18)
                print("PROFILE",i,s.getvalue(),flush=True)
            gaps=[(y-x)*1000 for x,y in zip(frames,frames[1:])]
            result=dict(route=i,input_ms=(returned-before)*1000,first_frame_ms=(ready_at-before)*1000,
                frames_ms=gaps,cpu_s=time.process_time()-cpu)
            return result
        for name,seq,wait in [("first",list(range(1,9))+[0],480),("warm",[1,2,3,4,5,6,7,8,0]*2,380),
                ("rapid",[1,7,8,2,5,6,3,4,0]*3,85),
                ("liquid",[1,2,3,4,5,6,7,8,0]*2,380)]:
            if name=="liquid":
                b.tools.configure(dict(background="液态",flow_strength=2,flow_effect=10));QTest.qWait(650)
            group=[];continuous.clear()
            for i in seq:
                group.append(click(i,wait))
                print(name,i,round(group[-1]["input_ms"],2),round(group[-1]["first_frame_ms"] or 0,2),describe(group[-1]["frames_ms"]),flush=True)
            groups.append(dict(name=name,clicks=group,input=describe([r["input_ms"] for r in group]),
                first_frame=describe([r["first_frame_ms"] for r in group if r["first_frame_ms"] is not None]),
                frames=describe([f for r in group for f in r["frames_ms"]]),
                continuous_frames=describe([(y-x)*1000 for x,y in zip(continuous,continuous[1:])]) if name in ("rapid","liquid") else None,
                cpu_s=sum(x["cpu_s"] for x in group)))
            QTest.qWait(500)
        # The conversion page's short revisit cache has expired by this time.
        b.tools.configure(dict(background="默认"));QTest.qWait(5200)
        warm=private_ws()
        result=dict(renderer=renderer,cold_private_ws_mib=cold,warm_private_ws_mib=warm,notes=600,tasks=600,clips=200,notebook=300,recovery=150,groups=groups)
        Path(sys.argv[-1]).write_text(json.dumps(result,indent=2),encoding="utf-8")
        print("SUMMARY",json.dumps([{k:v for k,v in g.items() if k!="clicks"} for g in groups]),flush=True)
        b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();e.deleteLater();QTest.qWait(100);store.close()

if __name__=="__main__":main()
