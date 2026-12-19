import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")

from PySide6.QtCore import Qt, QUrl, QObject, QMetaObject, QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.store import Store, Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.store=Store(self.folder/"store.sqlite",self.folder/"none")
        self.b=Controller(Workspace(self.store),self.folder,configure(self.folder))
        self.b.cloud.pair=None
        self.b.poll.stop()
        self.engine=None

    def tearDown(self):
        if self.engine:
            self.engine.deleteLater()
            QTest.qWait(50)
        self.b.clipboard.dataChanged.disconnect(self.b.capture)
        self.b.draftTimer.stop()
        self.b.stopCleanup()
        self.b.tools._temp.cleanup()
        self.store.close()
        for handler in self.b.log.handlers[:]:
            handler.close()
            self.b.log.removeHandler(handler)

    def load(self):
        self.engine=QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("backend",self.b)
        self.engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
        self.main=self.engine.rootObjects()[0]
        self.panel=self.main.findChild(QObject,"floatingWindow")
        QTest.qWait(120)

    def test_migration_partial_writes_and_rollback(self):
        path=self.folder/"old.sqlite"
        db=sqlite3.connect(path)
        raw=dict(self.store.data,history=["x"*100000],custom="preserve")
        db.execute("create table state(id integer primary key,body text)")
        db.execute("insert into state values(1,?)",(json.dumps(raw),))
        db.commit()
        db.close()
        store=Store(path,self.folder/"none")
        try:
            self.assertEqual(store.data,raw)
            store.db.execute("CREATE TRIGGER immutable BEFORE INSERT ON fields WHEN new.name='history' BEGIN SELECT RAISE(ABORT,'unchanged'); END")
            Workspace(store).write("only note")
            with self.assertRaises(sqlite3.IntegrityError):
                store.commit(dict(store.data,notes=[],history=[]))
            state=json.loads(store.db.execute("SELECT body FROM state").fetchone()[0])
            self.assertEqual(state,store.data)
            self.assertEqual(state["notes"][0]["text"],"only note")
        finally:store.close()

    def test_independent_undo(self):
        self.store.commit(dict(self.store.data,history=["one"]))
        self.b.selectPage("@tasks")
        self.b.saveTask("","开会","","",0)
        self.b.deleteClip("one")
        self.b.undoAction("tasks")
        self.assertFalse(self.b.tasks)
        self.assertFalse(self.b.clips)
        self.b.undoAction("clips")
        self.assertEqual(self.b.clips[0]["text"],"one")

    def test_theme_and_reversible_morph(self):
        self.b.tools.configure(dict(pinned=True,activation="仅点击",offset=99999))
        self.load()
        main_text=self.main.findChild(QObject,"mainEditor")
        light=main_text.property("color").lightness()
        self.b.tools.configure(dict(appearance="深色"))
        self.assertGreater(main_text.property("color").lightness(),light+100)
        self.assertEqual(main_text.property("color"),self.panel.findChild(QObject,"floatingEditor").property("color"))
        self.main.close()
        QTest.qWait(60)
        p=self.panel
        values=[]
        p.progressChanged.connect(lambda:values.append(p.property("progress")))
        QMetaObject.invokeMethod(p,"foldNow")
        QTest.qWait(330)
        self.assertEqual(p.width(),58)
        self.assertGreaterEqual(min(values),0)
        QMetaObject.invokeMethod(p,"showPanel")
        QTest.qWait(360)
        self.assertGreater(max(values),1)
        self.assertLessEqual(max(values),1.025)
        self.assertEqual(p.property("progress"),1)
        for _ in range(4):
            QMetaObject.invokeMethod(p,"foldNow")
            QTest.qWait(72)
            self.assertTrue(p.screen().availableGeometry().contains(p.geometry()))
            QMetaObject.invokeMethod(p,"showPanel")
            QTest.qWait(41)
        self.b.tools.configure(dict(reduce_motion=True))
        self.assertEqual(p.property("progress"),1)
        QMetaObject.invokeMethod(p,"foldNow")
        self.assertEqual(p.width(),58)
        QMetaObject.invokeMethod(p,"showPanel")
        self.assertEqual(p.width(),p.property("panelWidth"))

    @unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM")=="offscreen","synthetic global coordinates")
    def test_grab_and_release(self):
        self.b.tools.configure(dict(pinned=True,edge="right",offset=80,reduce_motion=True))
        self.load()
        self.main.close()
        QTest.qWait(90)
        panel=self.panel
        handle=panel.findChild(QObject,"dockHandle")
        start=handle.mapToScene(QPoint(8,12)).toPoint()
        before=panel.position()
        area=panel.screen().availableGeometry()
        dest=QPoint(area.x()+12,area.y()+90)
        QTest.mousePress(panel,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,start)
        QTest.mouseMove(panel,start+(dest-before),delay=10)
        QTest.qWait(50)
        self.assertEqual(panel.position(),dest)
        self.assertTrue(panel.property("moving"))
        QTest.mouseRelease(panel,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,start)
        QTest.qWait(50)
        self.assertFalse(panel.property("moving"))
        self.assertEqual(panel.property("edge"),"left")
        self.assertEqual(panel.x(),area.x())

    @unittest.skipUnless(os.name=="nt","requires Windows DPAPI")
    def test_encrypted_profile_restart(self):
        import subprocess
        import sys
        from clipmini_qt.assistant import Assistant
        ai=self.b.assistant
        token="unit-test-only-profile-token"
        self.assertEqual(ai.configure("https://example.invalid/v1","测试模型",token),"")
        self.assertTrue(ai.saved)
        path=ai.profile.path
        encrypted=path.read_bytes()
        self.assertNotIn(token.encode(),encrypted)
        self.assertNotIn(b"example.invalid",encrypted)
        self.assertNotIn(token,str(self.b.tools.payload()))
        self.assertNotIn(token,str(self.store.data))
        subprocess.run([sys.executable,"-c",
            "from clipmini_qt.ai_profile import Profile;import sys;"
            "assert Profile(sys.argv[1]).read()==('https://example.invalid/v1/chat/completions','测试模型','unit-test-only-profile-token')",
            str(self.folder)],check=True,timeout=20)
        again=Assistant(self.b)
        self.assertTrue(again.saved and again.configured)
        self.assertEqual(again.model,"测试模型")
        self.assertTrue(again.configure("https://other.invalid","new",""))
        self.assertEqual(path.read_bytes(),encrypted)
        with patch("clipmini_qt.ai_profile.os.replace",side_effect=OSError):
            self.assertTrue(again.configure(ai.endpoint,"changed","new-test-only-token"))
        self.assertEqual(again.model,"测试模型")
        self.assertEqual(path.read_bytes(),encrypted)
        self.assertEqual(again.configure(ai.endpoint,"changed","",False),"")
        self.assertFalse(path.exists())
        self.assertFalse(Assistant(self.b).configured)
        self.assertEqual(again.configure(ai.endpoint,"restored","",True),"")
        self.assertEqual(again.forget(),"")
        self.assertFalse(path.exists())
        self.assertFalse(Assistant(self.b).configured)

    def test_profile_failure_and_no_plaintext_fallback(self):
        from clipmini_qt.assistant import Assistant
        ai=self.b.assistant
        path=ai.profile.path
        path.write_bytes(b"damaged")
        with patch("clipmini_qt.ai_profile.Profile.read",side_effect=OSError):
            restored=Assistant(self.b)
        self.assertTrue(restored.warning)
        self.assertFalse(restored.configured)
        with patch.object(restored.profile,"save",side_effect=OSError):
            self.assertTrue(restored.configure(ai.endpoint,"test","sample-value",True))
        self.assertFalse(restored.configured)
        self.assertEqual(path.read_bytes(),b"damaged")
        with patch.object(restored.profile,"clear",side_effect=OSError):
            self.assertTrue(restored.forget())
        self.assertNotIn("sample-value",str(self.store.data))

    def test_writing_and_followup(self):
        ai=self.b.assistant
        self.assertFalse(ai.configure("https://example.invalid","test","test-only-secret",False))
        responses=[]
        ai.completed.connect(lambda *args:responses.append(args))
        ai.writeText("text","自定义","")
        ai.writeText("text test-only-secret","摘要","")
        self.assertTrue(all(x[0] for x in responses))
        self.assertIsNone(ai.network)
        self.load()
        self.main.close()
        QTest.qWait(270)
        find=lambda name:self.panel.findChild(QObject,name)
        QMetaObject.invokeMethod(find("aiEntry"),"clicked")
        QTest.qWait(50)
        sheet=find("floatAssistant")
        find("floatAiMode").setProperty("currentIndex",4)
        sheet.setProperty("waiting",True)
        ai.completed.emit("",[],"核对库存")
        QTest.qWait(60)
        self.assertTrue(sheet.property("preview"))
        button=next(x for x in sheet.findChildren(QObject) if x.property("text")=="拆待办" and hasattr(x,"clicked"))
        QMetaObject.invokeMethod(button,"clicked")
        self.assertEqual(find("floatAiSource").property("text"),"核对库存")
        self.assertEqual(find("floatAiMode").property("currentIndex"),0)
        self.assertFalse(self.store.data["tasks"])
        self.assertIsNone(ai.network)

    def test_api_request_and_review(self):
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from clipmini_qt.assistant import decode
        calls=[]
        class Stub(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append((self.path,self.headers.get("Authorization"),json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                body=json.dumps({"choices":[{"message":{"content":json.dumps({"tasks":[{"text":"shipment","due":"2028-01-01","clock":"12:00","lead":20}]})}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self,*args): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Stub)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Thread(target=server.serve_forever,daemon=True).start()
        class LocalOnly(QNetworkAccessManager):
            def post(self,req,body):
                self.url=req.url().toString()
                self.redirect=req.attribute(QNetworkRequest.Attribute.RedirectPolicyAttribute)
                req.setUrl(QUrl("http://127.0.0.1:%d%s"%(server.server_port,req.url().path())))
                return super().post(req,body)
        ai=self.b.assistant
        ai.network=LocalOnly(ai)
        output=[]
        ai.completed.connect(lambda *args:output.append(args))
        self.assertFalse(ai.configure("https://example.invalid/v1","unit-model","dummy-secret"))
        self.assertTrue(ai.configure("https://other.invalid","model",""))
        self.assertTrue(ai.configure("http://example.invalid","model","key"))
        self.assertTrue(ai.configure("https://example.invalid/?token=bad","model","key"))
        self.b.editNote("not selected")
        self.b.flush()
        ai.generate("selected","api",False)
        for _ in range(100):
            if output: break
            QTest.qWait(25)
        self.assertFalse(ai.busy)
        self.assertEqual(ai.network.url,"https://example.invalid/v1/chat/completions")
        self.assertEqual(ai.network.redirect,QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        self.assertEqual(calls[0][:2],("/v1/chat/completions","Bearer dummy-secret"))
        self.assertEqual(calls[0][2]["messages"][1]["content"],"selected")
        self.assertNotIn("not selected",str(calls))
        self.assertNotIn("dummy-secret",str(self.store.data))
        self.assertEqual(output[0][0],"")
        rows=output[0][1]
        self.assertFalse(self.store.data["tasks"])
        self.assertFalse(ai.add(rows+[dict(rows[0],clock="30:00")],"@tasks"))
        self.assertFalse(self.store.data["tasks"])
        self.assertTrue(ai.add(rows*2,"@tasks"))
        self.assertEqual(len(self.store.data["tasks"]),1)
        self.b.undoAction("tasks")
        self.assertFalse(self.store.data["tasks"])
        ai.generate("must not be sent","probe",True)
        for _ in range(100):
            if len(output)>1:break
            QTest.qWait(25)
        self.assertEqual(calls[1][2]["messages"],[dict(role="user",content="Reply OK.")])
        self.assertEqual(len(output),2)
        ai.writeText("material","西语","保留 SKU")
        for _ in range(100):
            if len(output)>2:break
            QTest.qWait(25)
        self.assertIn("智利",calls[2][2]["messages"][0]["content"])
        self.assertIn("保留 SKU",calls[2][2]["messages"][0]["content"])
        self.assertEqual(calls[2][2]["messages"][1]["content"],"material")
        self.assertTrue(output[2][2])
        ai.generate("cancel","api",True)
        ai.cancel()
        self.assertFalse(ai.busy)
        self.assertEqual(len(output),3)
        ai.forget()
        self.assertFalse(ai.configured)
        with self.assertRaises(ValueError):
            decode(b'{"choices":[{"message":{"content":"invalid"}}]}',False)
        self.assertTrue(ai.appendReport("reviewed","",self.b.day))
        self.assertEqual(self.b.noteText,"not selected\n\nreviewed")
        self.b.undoNote()
        self.assertEqual(self.b.noteText,"not selected")

    def test_assistant_sheet_and_agenda(self):
        self.b.assistant.configure("https://example.invalid/v1","unit-model","dummy")
        self.load()
        self.main.close()
        QTest.qWait(300)
        find=lambda name:self.panel.findChild(QObject,name)
        QMetaObject.invokeMethod(find("aiEntry"),"clicked")
        QTest.qWait(50)
        self.assertTrue(find("floatAssistant").property("visible"))
        find("floatAiMode").setProperty("currentIndex",2)
        find("floatAiSource").setProperty("text","明天下午3点 提前15分钟 核对库存\n后天 10:30 写日报")
        QMetaObject.invokeMethod(find("floatAiRun"),"clicked")
        QTest.qWait(80)
        self.assertFalse(self.store.data["tasks"])
        QMetaObject.invokeMethod(find("floatAiAdd"),"clicked")
        QTest.qWait(70)
        self.assertEqual([t["clock"] for t in self.b.agenda()],["15:00","10:30"])
        self.assertTrue(self.b.newPage("tasks","采购"))
        self.b.saveTask("","对账",self.b.dateOffset(-1),"",0)
        self.b.saveTask("","以后",self.b.dateOffset(8),"",0)
        self.assertEqual(len(self.b.agenda()),3)
        self.assertEqual(self.b.agenda()[0]["pageTitle"],"采购")
        self.assertTrue(self.b.agenda()[0]["late"])
        QMetaObject.invokeMethod(find("floatAgenda"),"clicked")
        QTest.qWait(80)
        self.assertTrue(find("floatAgenda").property("opened"))

    def test_padded_bmp_roundtrip(self):
        image=QImage(5,3,QImage.Format.Format_RGB32)
        image.fill(QColor("red"))
        image.setPixelColor(1,2,QColor("blue"))
        with patch.object(self.b,"clipboard") as clip:
            clip.mimeData.return_value.hasImage.return_value=True
            clip.image.return_value=image
            self.b.capture()
        path=next((self.folder/"clipmini-v3-images").glob("*.bmp"))
        self.assertEqual(path.stat().st_size,54+16*3)
        result=QImage(str(path))
        self.assertEqual(result.pixelColor(1,2),QColor("blue"))
        self.assertEqual(result.pixelColor(1,0),QColor("red"))

    def test_dock_profiles_switch_without_overwrite(self):
        tools=self.b.tools
        a=dict(name="A",x=0,y=0,w=1280,h=720,primary=True)
        b=dict(name="B",x=-1920,y=-120,w=1920,h=1080,primary=False)
        tools.displays.areas=[a,b]
        tools.configure(dict(screen="A",width=410,edge="left",offset=80))
        tools.configure(dict(screen="B",width=520,edge="bottom",offset=300))
        tools.displays.areas=[a]
        area=tools.screenAt(-99999,0)
        self.assertEqual((area["width"],area["offset"],area["edge"]),(410,80,"left"))
        tools.displays.areas=[a,b]
        area=tools.screenAt(-99999,0)
        self.assertEqual((area["width"],area["offset"],area["edge"]),(520,300,"bottom"))

    def test_cleanup_interleaves_with_edits(self):
        name="20000101-100000.bmp"
        key="[图片] "+name
        self.store.commit(dict(self.store.data,history=[key]))
        def scan(folder,days,protected,now):
            for _ in range(18): yield None
            yield None if protected(name) else name
            yield "20000101-110000.bmp"
        with patch("image_cache.scan",scan):
            self.b.clean_images()
            self.b.cleanupBatch()
            self.assertTrue(self.b.cleanupTimer.isActive())
            self.store.commit(dict(self.store.data,history=["new",key],pinned=[key]))
            while self.b._scan is not None: self.b.cleanupBatch()
            self.assertEqual(self.store.data["history"],["new",key])
            self.assertEqual(self.store.data["image_cleanup"]["count"],1)
            self.b.setRetention(3)
            self.b.clean_images()
            self.b.setRetention(0)
            self.b.cleanupBatch()
            self.assertFalse(self.b.cleanupTimer.isActive())
            self.assertIsNone(self.b._scan)

    def test_cloud_failure_does_not_block_reminders(self):
        self.b.selectPage("@tasks")
        self.b.saveTask("","meeting","2020-01-01","10:30",0)
        with patch.object(self.b.cloud,"tick",side_effect=OSError()) as tick:
            self.b.tick()
            self.b.tick()
            self.assertEqual(tick.call_count,1)
            self.assertEqual(len(self.b.inbox),1)
            self.b.saveTask("","second","2020-01-01","10:30",0)
            self.b.tick()
            self.assertEqual(len(self.b.inbox),2)

    def test_reminders(self):
        self.b.selectPage("@tasks")
        stamps=[]
        self.b.notification.connect(lambda *args:stamps.append(args))
        for title in ("会议","交货"):
            self.b.saveTask("",title,"2020-01-01","10:30",30)
        self.b.tick()
        self.b.tick()
        self.assertEqual(len(stamps),1)
        self.assertEqual(len(self.b.inbox),2)
        first,second=self.b.inbox
        self.b.acknowledge(first["id"],first["stamp"])
        self.assertEqual(self.b.inbox,[second])
        self.b.tools.snooze(second["id"],10)
        self.assertFalse(self.b.inbox)
        self.assertNotIn("dismissed",self.b.work.snapshot())
        time=self.b.dueIn(15)
        self.assertGreaterEqual(datetime.fromisoformat(time["day"]+"T"+time["clock"]),datetime.now()+timedelta(minutes=14,seconds=59))

    def test_cross_window_draft(self):
        self.load()
        self.b.selectPage("@tasks")
        self.main.findChild(QObject,"mainQuick").setProperty("text","核对报价")
        QMetaObject.invokeMethod(self.main.findChild(QObject,"mainNewTask"),"clicked")
        self.main.close()
        QTest.qWait(280)
        field=self.main.findChild(QObject,"floatingTaskTitle")
        self.assertEqual(field.property("text"),"核对报价")
        field.setProperty("text","核对新报价")
        QMetaObject.invokeMethod(self.panel,"showMain")
        QTest.qWait(100)
        self.assertEqual(self.main.findChild(QObject,"mainTaskTitle").property("text"),"核对新报价")
        self.assertTrue(self.b.flush())
        reopened=Store(self.store.path,self.folder/"none")
        try:
            self.assertEqual(reopened.read_draft("@tasks")["text"],"核对新报价")
            self.assertNotIn("核对新报价",json.dumps(self.b.tools.payload(),ensure_ascii=False))
        finally:reopened.close()
        QMetaObject.invokeMethod(self.main.findChild(QObject,"mainTaskSave"),"clicked")
        self.assertFalse(self.store.read_draft("@tasks"))

    def test_dock_start_and_repeated_expansion(self):
        self.b.tools.configure(dict(start_docked=True,reduce_motion=True,activation="仅点击"))
        self.load()
        self.assertFalse(self.main.isVisible())
        self.assertTrue(self.panel.isVisible())
        for i in range(20):
            self.assertEqual(self.panel.width(),58)
            self.assertTrue(QTest.qWaitForWindowExposed(self.panel,1000))
            QTest.qWait(40)
            QTest.mouseClick(self.panel,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(26,18))
            QTest.qWait(45)
            self.assertTrue(self.panel.property("expanded"),f"cycle {i}, progress {self.panel.property('progress')}")
            QMetaObject.invokeMethod(self.panel,"foldNow")
            QTest.qWait(45)
        self.assertTrue(self.panel.isVisible())
        self.assertTrue(self.panel.screen().availableGeometry().contains(self.panel.geometry()))
