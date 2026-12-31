"""Paired same-host scroll/entry profile; all content synthetic, no external data."""
from pathlib import Path
import sys,time,json
from tempfile import TemporaryDirectory
ROOT=Path.cwd();sys.path.insert(0,str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure
from scripts.qy46_source_profile import find,point
from scripts.qy53_lean_profile import private_ws,stats,FrameProbe
def main():
 app=QApplication([]);app.setQuitOnLastWindowClosed(False)
 with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
  d=Path(tmp);store=Store(d/"profile.sqlite",d/"none");b=Controller(Workspace(store),d,configure(d));b.cloud.pair=None;b.poll.stop()
  b.tools.configure(dict(appearance="浅色",background="默认",reduce_motion=True,journal_gap=122,mini_gap=118,journal_space=12,mini_space=9))
  body="\n".join(f"合成内容 {i:04} "+("用于测试段落换行与长列表滚动 "* (9 if i%13==0 else 1)) for i in range(1200))
  b.editNote(body);b.flush()
  b.selectPage("@tasks")
  for i in range(120):b.saveTask("",f"合成待办 {i:03} "+("测试长文自动换行 "*(9 if i%9==0 else 1)),"","",0)
  b.selectPage("")
  e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b);b.desktop.install(e);b.desktopPins.install(e)
  e.load(QUrl.fromLocalFile(str(ROOT/"clipmini_qt/qml/Main.qml")));w=e.rootObjects()[0];w.resize(960,660);w.show();w.requestActivate();QTest.qWait(550)
  probe=FrameProbe();w.frameSwapped.connect(probe.presented,Qt.QueuedConnection)
  ed=find(w,"mainEditor");v=ed.property("viewport");extent=max(1,v.property("contentHeight")-v.property("height"))
  assert len(ed.property("offsets").toVariant())==1200
  cold=private_ws();started=time.process_time();t=time.perf_counter()
  calls=[];first=[];gaps=[];counts=[]
  for fraction in [.13,.47,.83,.26,.93,0,.64,.21,.99,.33,.55,0]*2:
   probe.frames.clear();before=time.perf_counter()
   v.setProperty("contentY",extent*fraction);calls.append((time.perf_counter()-before)*1000)
   QTest.qWait(90)
   if probe.frames:first.append((probe.frames[0]-before)*1000)
   gaps.extend((c-a)*1000 for a,c in zip(probe.frames,probe.frames[1:]))
   counts.append(len(ed.property("marks").toVariant()))
  assert b.noteText==body and max(counts)<80
  note_cpu=time.process_time()-started;note_wall=time.perf_counter()-t
  task_input=[];task_first=[]
  for i in range(6):
   probe.frames.clear();before=time.perf_counter()
   QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,point(find(w,"sideNav1")));task_input.append((time.perf_counter()-before)*1000)
   QTest.qWait(170);assert b.kind=="tasks"
   if probe.frames:task_first.append((probe.frames[0]-before)*1000)
   QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,point(find(w,"sideNav0")));QTest.qWait(170)
  assert b.noteText==body
  QTest.qWait(1800)
  result=dict(timeline=(ROOT/"clipmini_qt/qml/RecordTimeline.qml").exists(),renderer=str(w.rendererInterface().graphicsApi()),
              scroll_call=stats(calls),scroll_first_frame=stats(first),scroll_frame_gaps=stats(gaps),max_visible_marks=max(counts),
              note_cpu_s=note_cpu,note_wall_s=note_wall,task_input=stats(task_input),task_first_frame=stats(task_first),cold_mib=cold,settled_mib=private_ws())
  Path(sys.argv[1]).resolve().write_text(json.dumps(result,indent=2),encoding="utf8")
  print("TEXT_LAYOUT_PROFILE",json.dumps(result),flush=True)
  b.conversion.stop();b.services.stop();b.desktop.stop();b.desktopPins.beginShutdown();b.poll.stop();b.draftTimer.stop();b.stopCleanup()
  b.clipboard.dataChanged.disconnect(b.capture);e.deleteLater();QTest.qWait(50);store.close()
if __name__=="__main__":main()
