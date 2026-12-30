"""Same-host Windows Qt frame/CPU timings for exact v44 and current source.
No screenshot/grabWindow in timed loop, no personal data, no physical GPU claim.
Run from the checkout being measured; output filename is supplied by CI.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,statistics,time,sys,os,faulthandler
from PySide6.QtCore import QObject,QUrl,Qt,QPoint,QPointF
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
import journal
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure

def find(w,name):
    def walk(x):
        if x.isVisible() and x.objectName()==name:return x
        for c in x.childItems():
            n=walk(c)
            if n:return n
    return walk(w.contentItem())
def center(o):return o.mapToScene(QPointF(o.width()/2,o.height()/2)).toPoint()
def click(w,o):QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,center(o))
def stats(x):
    x=sorted(x)
    return {'n':len(x),'median_ms':statistics.median(x) if x else None,'p95_ms':x[min(len(x)-1,int(.95*len(x)))] if x else None,'max_ms':max(x) if x else None,'over40':sum(v>40 for v in x)}
def main():
    faulthandler.dump_traceback_later(150,exit=True)
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    root=Path.cwd();version=(root/'VERSION').read_text().strip();new=version!='3.0.44'
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp,patch('clipmini_qt.features.system_motion_enabled',return_value=True):
        d=Path(temp);store=Store(d/'store.sqlite',d/'none')
        work=Workspace(store);work.write('\n'.join('合成记录 '+str(i)+' 测量导航和响应' for i in range(80)))
        state=dict(store.data);state['tasks']=[journal.new_task('合成待办 '+str(i),'') for i in range(1500)];store.commit(state)
        b=Controller(work,d,configure(d));b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,background='默认',glass=True,display_mode=1,pinned=True))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty('backend',b);b.desktop.install(e);b.desktopPins.install(e)
        e.load(QUrl.fromLocalFile(str(root/'clipmini_qt/qml/Main.qml')));assert e.rootObjects()
        w=e.rootObjects()[0];w.resize(980,660);w.show();w.requestActivate();assert QTest.qWaitForWindowExposed(w,5000);QTest.qWait(500)
        assert 'Direct3D11' in str(w.rendererInterface().graphicsApi()),str(w.rendererInterface().graphicsApi())
        def section(i):return find(w,'sideNav'+str(i))
        # Warm both actual modules and the cue component, then use exact same input cadence.
        for i in (2,0,2,0):click(w,section(i));QTest.qWait(300)
        QTest.qWait(1050)
        marks=[];render=[];start_render=[0.]
        def frame():marks.append(time.perf_counter())
        def before():start_render[0]=time.perf_counter()
        def after():
            if start_render[0]:render.append((time.perf_counter()-start_render[0])*1000)
        w.frameSwapped.connect(frame,Qt.DirectConnection);w.beforeRendering.connect(before,Qt.DirectConnection);w.afterRendering.connect(after,Qt.DirectConnection)
        def measure(workload):
            marks.clear();render.clear();cpu=time.process_time();wall=time.perf_counter();latencies=workload();elapsed=time.perf_counter()-wall
            frames=[(v-u)*1000 for u,v in zip(marks,marks[1:])]
            assert len(frames)>5,('insufficient actual rendered frames',len(frames))
            return {'frames':stats(frames),'render_cpu_span':stats(render),'cpu_seconds':time.process_time()-cpu,'wall_seconds':elapsed,'action_return':stats(latencies)}
        def nav():
            lat=[]
            for i in (2,0,2,0,2,0,2,0,2,0):
                start=time.perf_counter();click(w,section(i));lat.append((time.perf_counter()-start)*1000)
                assert w.property('section')==('clips' if i==2 else 'workspace')
                QTest.qWait(92)
            QTest.qWait(1020)
            return lat
        nav_trials=[]
        for _ in range(2):nav_trials.append(measure(nav));QTest.qWait(400)
        # Scroll a list of 1,500 real model rows, sort through actual handles.
        click(w,section(1));QTest.qWait(350)
        def drag():
            ids=[t['id'] for t in b.tasks[:4]];prefix='taskActionGrip' if new else 'taskGrip'
            a=center(find(w,prefix+ids[0]));z=center(find(w,prefix+ids[3]))
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,a);QTest.qWait(420)
            marks.clear();render.clear()
            ticks=[]
            for i in range(1,15):
                dest=QPoint(round(a.x()+(z.x()-a.x())*i/14),round(a.y()+(z.y()-a.y())*i/14))
                t=time.perf_counter();QTest.mouseMove(w,dest);ticks.append((time.perf_counter()-t)*1000);QTest.qWait(13)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,z);QTest.qWait(280)
            assert [t['id'] for t in b.tasks[:4]][3]==ids[0],('actual reorder failed',version)
            return ticks
        # Exclude intentional hold from frame intervals; begin sampling after
        # pointer is released from its hold and before actual movement.
        drag_trials=[]
        for _ in range(2):drag_trials.append(measure(drag));QTest.qWait(130)
        report={'version':version,'renderer':str(w.rendererInterface().graphicsApi()),'render_mode':'Windows D3D11 WARP; CPU renderer spans, no physical GPU metrics','rows':1500,'nav_trials':nav_trials,'drag_trials':drag_trials,'note_preserved':len(b.work.data['notes'])==80}
        print(json.dumps(report),flush=True);Path(sys.argv[-1]).write_text(json.dumps(report,indent=2),encoding='utf-8')
        assert report['note_preserved']
        w.frameSwapped.disconnect(frame);w.beforeRendering.disconnect(before);w.afterRendering.disconnect(after)
        b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();e.deleteLater();QTest.qWait(100);store.close()
    faulthandler.cancel_dump_traceback_later()
if __name__=='__main__':main()
