"""Same-host exact official / bookmark source comparison with synthetic data."""
from pathlib import Path
import sys,time,json,statistics,os
ROOT=Path.cwd();sys.path.insert(0,str(ROOT))
from PySide6.QtTest import QTest
from PySide6.QtCore import QObject
from test_qt_continuity import Continuity
from scripts.qy53_lean_profile import private_ws
def sample():return round(statistics.median([private_ws() for _ in range(3)]),3)
def main():
    x=Continuity();Continuity.setUpClass();x.setUp()
    try:
        b=x.b
        body="\n".join("合成笔记 %04d，编辑长文本与资料归档，测试独立窄窗口。"%n for n in range(1,1001))
        b.editNote(body);b.flush()
        b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True,mini_width=330,mini_height=410,
                               mini_size=15,mini_gap=118,mini_space=9,background="默认",appearance="浅色"))
        x.load();x.main.show()
        assert QTest.qWaitForWindowExposed(x.main,5000)
        QTest.qWait(350);idle=sample()
        renderer=str(x.main.rendererInterface().graphicsApi())
        if sys.platform=="win32" and os.environ.get("QT_QUICK_BACKEND")!="software":
            assert "Direct3D11" in renderer,renderer
        times=[];memory=[];count=[];width=None
        for i in range(7):
            t=time.perf_counter();x.main.openPanel()
            f=x.panel.findChild(QObject,"floatingEditor");deadline=t+4.0
            assert QTest.qWaitForWindowExposed(x.panel,3500)
            while (not f.isVisible() or not f.property("marks").toVariant()) and time.perf_counter()<deadline:QTest.qWait(2)
            im=x.panel.grabWindow()
            assert not im.isNull() and x.panel.isVisible() and f.property("marks").toVariant()
            times.append(round((time.perf_counter()-t)*1000,2))
            QTest.qWait(140);memory.append(sample());count.append(len(f.property("marks").toVariant()))
            width=f.width()-f.property("leftPadding")-f.property("rightPadding")
            x.main.restoreMain();QTest.qWait(120)
        QTest.qWait(1200)
        result=dict(renderer=renderer,bookmark=bool(f.property("bookmarkMode")),width=width,
                    idle_private_mib=idle,active_private_mib=round(statistics.median(memory[1:]),2),
                    settled_private_mib=sample(),first_open_ms=times[0],warm_open_ms=times[1:],
                    warm_median_ms=round(statistics.median(times[1:]),2),warm_max_ms=max(times[1:]),
                    retained_visible_marks=max(count))
        assert result["retained_visible_marks"]<65
        assert b.noteText==body
        print("BOOKMARK_BENCH",json.dumps(result,ensure_ascii=False),flush=True)
        Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    finally:
        x.tearDown();x.doCleanups()
if __name__=="__main__":main()
