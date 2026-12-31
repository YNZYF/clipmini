import os
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickWindow
from PySide6.QtCore import QObject,QUrl,QMetaObject
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.controller import Controller
from clipmini_qt.store import Workspace,Store
from clipmini_qt.diagnostics import configure
import journal

class PhaseTwo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.store=Store(root/"test.sqlite",root/"missing.json")
        self.b=Controller(Workspace(self.store),root,configure(root))
        self.b.poll.stop()
        self.b.cloud.pair=None
        self.f=self.b.tools

    def tearDown(self):
        self.b.clipboard.dataChanged.disconnect(self.b.capture)
        for h in self.b.log.handlers[:]:
            h.close()
            self.b.log.removeHandler(h)
        self.f._temp.cleanup()
        self.store.close()
        self.tmp.cleanup()

    def test_calendar_search_reports(self):
        self.b.editNote("项目会议")
        row=self.f.line(1)
        self.f.tag("note",row["id"],"项目,进度")
        self.assertEqual(self.f.search("#进度")[0]["title"],"项目会议")
        self.assertIn("#项目",self.f.report("周报"))
        self.assertTrue(any(x["count"] for x in self.f.calendar(journal.today())))
        self.f.transfer("tasks","处理订单")
        self.assertTrue(self.f.snippet("","问候","客服","你好"))
        self.assertEqual(self.f.search("你好")[0]["kind"],"常用")
        self.assertNotIn("snippets",self.b.work.snapshot())

    def test_advanced_tasks(self):
        self.b.selectPage("@tasks")
        self.assertTrue(self.b.saveTask("","周会",journal.today(),"9:00",30))
        key=self.b.tasks[0]["id"]
        self.assertTrue(self.f.details(key,"高","每周",[dict(id="x",text="准备",done=False)]))
        self.f.snooze(key,10)
        self.assertIn("snooze_until",self.b.tasks[0]["options"])
        self.b.toggleTask(key)
        self.assertEqual(len(self.b.tasks),2)
        self.b.undoAction()
        self.assertEqual(len(self.b.tasks),1)
        self.assertFalse(self.b.tasks[0]["completed"])

    def test_batch(self):
        self.b.selectPage("@tasks")
        for text in ["收货","核对库存"]:
            self.b.saveTask("",text,"","",0)
        ids=[t["id"] for t in self.b.tasks]
        for action in ["明天","完成","记入日报","记入日报","删除"]:
            self.assertTrue(self.f.batch(ids,action))
        self.assertEqual(len(self.store.data["notes"]),2)
        self.assertFalse(self.b.tasks)
        self.b.undoAction()
        self.assertEqual(len(self.b.tasks),2)

    def test_backup_merge(self):
        self.b.editNote("keep")
        self.b.flush()
        self.f.automatic()
        backup=next(self.f.folder.glob("*.json"))
        self.b.editNote("")
        self.b.flush()
        self.f.restore(QUrl.fromLocalFile(str(backup)))
        self.assertEqual(self.b.noteText,"keep")
        self.assertEqual(len(list(self.f.folder.glob("*.json"))),2)

    def test_surfaces(self):
        if os.getenv("CHECK_DESKTOP"):
            import faulthandler
            faulthandler.dump_traceback_later(75,exit=True)
            self.addCleanup(faulthandler.cancel_dump_traceback_later)
        engine=QQmlApplicationEngine()
        engine.rootContext().setContextProperty("backend",self.b)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
        main=engine.rootObjects()[0]
        try:
            QTest.qWait(400)
            if os.getenv("CHECK_LENS"):
                lens=main.findChild(QObject,"navigationLens")
                shader=lens.findChild(QObject,"lensShader")
                self.assertTrue(QTest.qWaitForWindowExposed(main,5000))
                self.assertFalse(main.grabWindow().isNull())
                print("Navigation",main.graphicsApi(),[(s.isVisible(),s.property("compiled"),s.property("fragmentShader").fileName(),s.property("log")) for s in main.findChildren(QObject,"lensShader")],flush=True)
                for _ in range(100):
                    if shader.property("compiled"):break
                    QTest.qWait(50)
                self.assertTrue(shader.property("compiled"))
                QTest.qWait(120)
                first=main.grabWindow()
                self.f.configure({"strength":1})
                QTest.qWait(300)
                self.assertNotEqual(first,main.grabWindow())
            self.f.snippet("","欢迎","回复","你好")
            self.f.join(["a","b"]," ")
            for section in ("settings","clips","工作报表","常用语","全局搜索","workspace"):
                main.setProperty("section",section)
                QTest.qWait(80)
                self.assertFalse(main.grabWindow().isNull())
                if section=="工作报表":
                    QTest.qWait(300)
                    self.assertEqual(main.property("section"),"workspace")
                    report=main.findChild(QObject,"workReports")
                    self.assertTrue(report.property("visible"));report.close();QTest.qWait(150)
                if os.getenv("SHOTS"):main.grabWindow().save("/tmp/"+section+".png")
            self.b.selectPage("@tasks")
            quick=main.findChild(QObject,"mainQuick")
            quick.setProperty("text","draft")
            self.b.selectPage("")
            self.b.selectPage("@tasks")
            self.assertEqual(quick.property("text"),"draft")
            button=main.findChild(QObject,"mainNewTask")
            QMetaObject.invokeMethod(button,"clicked")
            self.b.selectPage("")
            self.b.selectPage("@tasks")
            self.assertEqual(main.findChild(QObject,"mainTaskTitle").property("text"),"draft")
            self.b.selectPage("")
            main.close()
            floating=main.findChild(QObject,"floatingWindow")
            for edge in ["top","bottom","right","left"]:
                self.f.configure(dict(edge=edge,offset=99999))
                QMetaObject.invokeMethod(floating,"collapse")
                QTest.qWait(300)
                self.assertTrue(floating.isVisible())
                self.assertEqual(floating.width(),58)
                self.assertTrue(floating.screen().availableGeometry().contains(floating.geometry()))
                QMetaObject.invokeMethod(floating,"showPanel")
                QTest.qWait(300)
                self.assertTrue(floating.screen().availableGeometry().contains(floating.geometry()))
            floating.hide()
        finally:
            # Drain native hide notifications before tearing down the scene graph.
            main.hide()
            floating=main.findChild(QObject,"floatingWindow")
            floating.hide()
            QTest.qWait(100)
            for window in (floating,main):
                window.releaseResources()
                window.destroy()
            QTest.qWait(80)
            engine.deleteLater()
            QTest.qWait(30)
