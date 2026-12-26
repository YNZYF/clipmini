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

    def test_connected_search_and_linked_tasks(self):
        b=self.b
        self.assertTrue(self.f.createSpace("采购"))
        b.editNote("轻延样品第一条\n轻延样品第二条")
        self.assertTrue(b.flush())
        a,c=[r["id"] for r in b.work.rows()]
        self.assertTrue(self.f.arrangeRow(a,"","pin"))
        self.assertTrue(self.f.arrangeRow(c,a,"move"))
        self.assertFalse(self.f.rowPinned(c))
        self.assertTrue(self.f.rowPinned(a))
        idea=b.notebook.put(dict(title="轻延样品",body="交接清单",tags="图样",
                         links=[dict(name="图纸.xls",url="file:///D:/01.xls",image=False)]))
        self.assertTrue(self.f.associate("记录",c,"灵机一动",idea,True))
        self.assertEqual(self.f.linked("记录",c)[0]["value"],idea)
        self.assertTrue(self.f.associate("灵机一动",idea,"记录",c,False))
        self.assertEqual(self.f.linked("记录",c),[])
        self.assertTrue(self.f.sendTo("灵机一动",idea,"备忘录"))
        self.assertTrue(self.f.sendTo("灵机一动",idea,"待办"))
        self.assertTrue(self.f.sendTo("灵机一动",idea,"待办"))
        self.assertEqual(len(b.work.data["tasks"]),1)
        task=b.work.data["tasks"][0]
        self.assertEqual(b.work.data["page_spaces"][task["page"]],"采购")
        self.assertTrue(self.f.sendTo("待办",task["id"],"记录"))
        self.assertIn("灵机一动",[r["kind"] for r in self.f.linked("待办",task["id"])])
        self.assertEqual(len(self.f.findAll("图纸.xls","备忘录")),1)
        b.notebook.put(dict(book=True,title="失效样本",trash=True))
        self.assertFalse(self.f.findAll("失效样本","全部"))
        self.store.capture("轻延样品收藏")
        self.assertTrue(b.memory.collect("轻延样品收藏"))
        self.store.capture("轻延样品剪贴板")
        self.assertEqual({r["kind"] for r in self.f.search("轻延样品")},
                         {"备忘录","灵机一动","记录","待办","剪贴板","记忆窗格"})
        self.assertNotIn("content_links",b.work.snapshot())
        self.assertTrue(self.f.movePaper(idea,"备忘录"))
        self.assertIn(["备忘录",idea],[ [r["kind"],r["value"]] for r in self.f.linked("待办",task["id"])])

    def test_order_undo_keeps_pin_state(self):
        self.b.editNote("第一行\n第二行\n第三行")
        a,c=self.f.lineKey(1),self.f.lineKey(3)
        self.assertTrue(self.f.arrangeRow(a,"","pin"))
        self.b.undoNote()
        self.assertFalse(self.f.rowPinned(a))
        self.assertTrue(self.f.arrangeRow(c,a,"move"))
        self.assertEqual(self.b.noteText,"第三行\n第一行\n第二行")
        self.b.undoNote()
        self.assertEqual(self.b.noteText,"第一行\n第二行\n第三行")
        self.assertTrue(self.f.arrangeRow(a,"","remove"))
        self.b.undoNote()
        self.assertEqual(self.b.noteText,"第一行\n第二行\n第三行")

    def test_profile_roundtrip_and_tampering(self):
        from clipmini_qt import archive
        from clipmini_qt.notebook import Notebook
        from zipfile import ZipFile
        b=self.b
        b.editNote("完整备份")
        self.assertTrue(b.flush())
        self.store.capture("长期保存")
        self.assertTrue(b.memory.collect("长期保存"))
        self.store.capture("短暂历史")
        self.f.storePlacement("test",dict(order=["a","b"]))
        folder=b.folder/"qingyan-notebook"
        folder.mkdir(exist_ok=True)
        photo=folder/("b"*32+".png")
        photo.write_bytes(b"test png")
        url=QUrl.fromLocalFile(str(photo)).toString()
        uid=b.notebook.put(dict(book=True,body="图片说明",links=[dict(name="图",image=True,url=url)]))
        (b.folder/"clipmini-ai.bin").write_bytes(b"SECRET")
        path,summary=archive.export(self.store.path,b.folder,False)
        self.assertEqual(summary["counts"]["备忘录"],1)
        _,token=archive.inspect(path)
        trusted=archive.schema(self.store.db)
        dest,_=archive.restore(path,b.folder,token,trusted)
        self.assertFalse((dest/"clipmini-ai.bin").exists())
        store=Store(dest/archive.DB,dest/"missing")
        try:
            self.assertEqual(Workspace(store).note_text(),"完整备份")
            self.assertEqual(store.data["privacy_mode"],"offline")
            self.assertFalse(store.data["history"])
            self.assertEqual(store.db.execute("SELECT count(*) FROM memory_entries").fetchone()[0],1)
            self.assertEqual(store.db.execute("SELECT count(*) FROM local_placement").fetchone()[0],1)
            host=QObject()
            host.folder=dest
            host.log=b.log
            new=Notebook(host)
            linked=Path(QUrl(new.items[uid]["links"][0]["url"]).toLocalFile())
            self.assertEqual(linked.parent.parent,dest)
            self.assertEqual(linked.read_bytes(),photo.read_bytes())
        finally:store.close()
        with ZipFile(path,"a") as z:z.writestr("../injected","bad")
        with self.assertRaises(ValueError):archive.restore(path,b.folder,token,trusted)
        self.assertFalse((b.folder/"injected").exists())
        self.assertEqual(self.store.data["history"][0],"短暂历史")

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
