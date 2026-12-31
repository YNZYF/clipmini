"""Real text and task surfaces, synthetic data only; exact selected B/C styles."""
import os,unittest
from pathlib import Path
from PySide6.QtCore import QObject,QPoint,Qt
from PySide6.QtTest import QTest
from clipmini_qt.store import Store
import test_qt_lean as lean

class TextLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):lean.LeanUI.setUpClass.__func__(cls)
    setUp=lean.LeanUI.setUp;tearDown=lean.LeanUI.tearDown;load=lean.LeanUI.load;visual=lean.LeanUI.visual;click=lean.LeanUI.click
    def shot(self,win,name):
        out=os.getenv("QY_TEXT_LAYOUT_PREVIEW")
        if out:
            p=Path(out);p.mkdir(parents=True,exist_ok=True)
            self.assertTrue(win.grabWindow().save(str(p/name)))

    def seed(self):
        b=self.b
        notes=["整理本周会议要点与资料归档","确认新版演示流程并安排团队讨论",
               "梳理下一阶段功能清单，核对交互细节、长文本换行与历史兼容，记录需要确认的问题，保持文字清楚完整",
               "更新合成项目说明及内部参考资料","汇总今天的设计反馈，准备明天的优先事项"]
        b.editNote("\n".join(notes));b.flush()
        b.selectPage("@tasks")
        for label in ["整理并核对会议资料","检查新版功能的交互一致性",
                      "准备项目发布前的核验清单，确认长文本布局和高 DPI 显示效果，保留既有操作",
                      "确认已完成事项的归档","同步明日待办及提醒"]:
            b.saveTask("",label,b.dateOffset(0),"",0)
        for row in list(b.tasks):
            if row["text"].startswith(("整理并","确认已")):b.toggleTask(row["id"])
        b.selectPage("")
        b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True,activation="仅点击",
                               appearance="浅色",background="默认",mini_width=390,mini_height=470))
        return notes

    def compare_track(self,win,field):
        marks=field.property("marks").toVariant()
        self.assertGreater(len(marks),1)
        for row in marks:
            item=field.findChild(QObject,"timelineMark"+str(row["num"]))
            if item is None:
                item=self.visual(win,"timelineMark"+str(row["num"]))
            self.assertAlmostEqual(item.property("y"),row["top"],delta=.1)
            self.assertAlmostEqual(item.property("height"),row["span"],delta=.1)
            self.assertTrue(item.findChild(QObject,"recordTrackDot").property("visible"))
        for i,row in enumerate(marks[:-1]):
            cur=self.visual(win,"timelineMark"+str(row["num"]))
            nxt=self.visual(win,"timelineMark"+str(marks[i+1]["num"]))
            self.assertAlmostEqual(cur.property("y")+cur.property("lineEnd"),nxt.property("y")+nxt.property("head"),delta=.25)
        return marks

    def test_timeline_geometry_main_mini_and_density(self):
        notes=self.seed();b=self.b
        self.load();self.main.resize(960,660);self.main.show();self.main.requestActivate();QTest.qWait(280)
        ed=self.visual(self.main,"mainEditor");ed.forceActiveFocus();ed.setProperty("cursorPosition",sum(map(len,notes[:2]))+7);QTest.qWait(150)
        rows=self.compare_track(self.main,ed);self.assertGreater(rows[2]["span"],rows[2]["h"])
        self.assertTrue(self.visual(self.main,"timelineMark3").property("current"))
        self.shot(self.main,"01-今日记录-时序轨道.png")
        before=b.noteText
        self.click("noteActionGrip1");self.assertTrue(self.visual(self.main,"note1Tray").property("visible"))
        QTest.keyClick(self.main,Qt.Key_Escape);QTest.qWait(180)
        self.assertEqual(b.noteText,before)
        self.main.openPanel();QTest.qWait(250);mini=self.visual(self.panel,"floatingEditor")
        mini.forceActiveFocus();mini.setProperty("cursorPosition",sum(map(len,notes[:2]))+7);QTest.qWait(120)
        self.compare_track(self.panel,mini);self.assertTrue(mini.property("indexStamp"))
        self.shot(self.panel,"02-迷你速记-时序轨道.png")
        b.tools.configure(dict(appearance="深色"));QTest.qWait(120);self.shot(self.panel,"03-迷你速记-时序轨道深色.png")
        self.main.restoreMain();b.tools.configure(dict(appearance="浅色",journal_gap=177,mini_gap=155,journal_space=18,mini_space=6));QTest.qWait(200)
        self.assertEqual(ed.property("gapPercent"),177);self.assertEqual(ed.property("entrySpace"),18)
        b.tools.configure(dict(journal_numbers=False,journal_rules=False));QTest.qWait(150)
        self.assertFalse(ed.property("showNumbers"));self.assertFalse(ed.property("showRules"))
        self.compare_track(self.main,ed)
        self.assertEqual(b.noteText,before)
        reopened=Store(self.store.path,self.folder/"none")
        try:self.assertEqual([reopened.data["floating"][k] for k in ("journal_gap","mini_gap","journal_space","mini_space")],[177,155,18,6])
        finally:reopened.close()

    def test_indexed_tasks_and_detached_notes(self):
        self.seed();b=self.b
        self.load();self.main.resize(960,660);self.main.show();QTest.qWait(220)
        self.click("sideNav1")
        task_id=b.tasks[0]["id"]
        def checkRows(win,prefix="taskPaperRow"):
            rows=b.tasks
            first=self.visual(win,prefix+rows[0]["id"])
            second=self.visual(win,prefix+rows[1]["id"])
            self.assertNotEqual(first.property("color"),second.property("color"))
            for row in rows[:4]:
                tile=self.visual(win,prefix+row["id"])
                self.assertEqual(tile.property("done"),bool(row["completed"]))
                self.assertEqual(tile.findChild(QObject,"taskIndexStrip").property("width"),3)
        checkRows(self.main);self.shot(self.main,"04-待办-索引纸页.png")
        b.tools.configure(dict(appearance="深色"));QTest.qWait(180);self.shot(self.main,"05-待办-索引纸页深色.png")
        b.tools.configure(dict(appearance="浅色"))
        self.main.openPanel();QTest.qWait(220);self.click("miniTasks",self.panel);QTest.qWait(120)
        # A compact screen need not expose every offscreen task delegate.
        row=b.tasks[0];tile=self.visual(self.panel,"taskPaperRow"+row["id"])
        self.assertEqual(tile.property("done"),bool(row["completed"]))
        self.shot(self.panel,"06-迷你待办-索引纸页.png")
        self.main.restoreMain();self.click("sideNav0");self.main.detachPage("");QTest.qWait(250)
        sheets=[w for w in self.app.topLevelWindows() if w.objectName()=="detachedSheet" and w.isVisible()]
        self.assertEqual(len(sheets),1);field=self.visual(sheets[0],"separateEditor");self.compare_track(sheets[0],field)
        self.shot(sheets[0],"07-独立记录窗口-时序轨道.png");sheets[0].close()
        # The legacy detached task view gets the same paper surface (not extra operations).
        self.main.detachPage("@tasks");QTest.qWait(220)
        sheets=[w for w in self.app.topLevelWindows() if w.objectName()=="detachedSheet" and w.isVisible()]
        self.assertEqual(len(sheets),1)
        tile=self.visual(sheets[0],"detachedTaskPaperRow"+task_id)
        self.assertTrue(tile.findChild(QObject,"taskIndexStrip").property("visible"))
        self.shot(sheets[0],"08-独立待办窗口-索引纸页.png");sheets[0].close()

    def test_track_is_viewport_bounded_for_long_list(self):
        b=self.b;body="\n".join(f"合成记录 {n:04}：正文用于长列表滚动验收" for n in range(1200))
        b.editNote(body);b.flush();b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.resize(780,600);self.main.show();QTest.qWait(260)
        ed=self.visual(self.main,"mainEditor")
        self.assertEqual(len(ed.property("offsets").toVariant()),1200)
        marks=self.compare_track(self.main,ed)
        self.assertLess(len(marks),70)
        # Use the real editor's end key, allowing the native viewport to
        # follow the cursor after its large relayout has settled.
        ed.forceActiveFocus();QTest.keyClick(self.main,Qt.Key_End,Qt.ControlModifier)
        QTest.qWait(350)
        v=ed.property("viewport")
        if ed.property("marks").toVariant()[-1]["num"]<1150:
            v.setProperty("contentY",max(0,v.property("contentHeight")-v.property("height")-10));QTest.qWait(350)
        tail=self.compare_track(self.main,ed)
        self.assertGreater(tail[-1]["num"],1150);self.assertLess(len(tail),70)
        self.assertEqual(b.noteText,body)
        print("TEXT_LAYOUT_BOUNDED",len(marks),len(tail),flush=True)
if __name__=="__main__":unittest.main()
