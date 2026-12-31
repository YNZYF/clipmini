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

from PySide6.QtCore import Qt, QUrl, QObject, QMetaObject, QPoint, QPointF, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor, QWheelEvent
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
        # Deterministically exercise the opt-in animations; OS preference
        # integration is tested separately by test_qt_motion.
        motion_setting=patch("clipmini_qt.features.system_motion_enabled",return_value=True)
        motion_setting.start();self.addCleanup(motion_setting.stop)
        self.b=Controller(Workspace(self.store),self.folder,configure(self.folder))
        self.b.cloud.pair=None
        self.b.poll.stop()
        self.engine=None

    def dispose_test_engine(self):
        # Mirror application shutdown: close the transient conversion ring and
        # release wrappers before a new engine; drain Qt deferred deletes.
        # The headless harness creates >100 native QML contexts in one app.
        from shiboken6 import isValid
        engine=self.engine;self.engine=None
        self.main=None;self.panel=None
        if engine is not None and isValid(engine):
            self.b.conversion.close_ring()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            QTest.qWait(60)
    def tearDown(self):
        # Stop potentially live services while their QML and store still exist.
        self.b.conversion.stop()
        self.b.services.stop()
        self.b.desktop.stop()
        self.b.desktopPins.beginShutdown()
        self.b.poll.stop()
        self.b.draftTimer.stop()
        self.b.stopCleanup()
        self.b.clipboard.dataChanged.disconnect(self.b.capture)
        Continuity.dispose_test_engine(self)  # Motion reuses this fixture without inheriting its tests.
        self.b.tools._temp.cleanup()
        self.store.close()
        for handler in self.b.log.handlers[:]:
            handler.close()
            self.b.log.removeHandler(handler)
        self.b.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        QTest.qWait(20)

    def load(self):
        self.engine=QQmlApplicationEngine()
        self.engine.warnings.connect(lambda errors:print(*[e.toString() for e in errors],flush=True))
        self.engine.rootContext().setContextProperty("backend",self.b)
        self.engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
        self.main=self.engine.rootObjects()[0]
        self.panel=self.main.findChild(QObject,"floatingWindow")
        QTest.qWait(120)

    def visual(self,window,name):
        def walk(item):
            if item.objectName()==name and item.isVisible():
                return item
            for child in item.childItems():
                result=walk(child)
                if result is not None:return result
        item=walk(window.contentItem())
        self.assertIsNotNone(item,name)
        return item

    def test_scene_selection_survives_reopen(self):
        self.load()
        self.main.setProperty("section","settings")
        picker=self.main.findChild(QObject,"backgroundEffect")
        for idx in range(5,13):
            picker.activated.emit(idx+1)
            QTest.qWait(25)
            self.assertEqual(self.b.tools.prefs["flow_effect"],idx)
            reopened=Store(self.folder/"store.sqlite",self.folder/"none")
            try:
                self.assertEqual(Workspace(reopened).data["floating"]["flow_effect"],idx)
            finally:
                reopened.close()
        picker.activated.emit(0)
        self.assertEqual(self.b.tools.prefs["background"],"默认")

    def test_join_strip_drag_and_confirmation(self):
        for name in ["first","second","third"]:self.store.capture(name,[])
        self.b.tools.configure(dict(clip_pinned=True))
        self.load()
        self.b.services.clipRequested.emit()
        panel=self.main.findChild(QObject,"clipPanel")
        QTest.qWait(230)
        panel.setProperty("joining",True)
        panel.setProperty("chosen",["third","second","first"])
        QTest.qWait(160)
        chip=self.visual(panel,"joinChip0")
        dest=self.visual(panel,"joinChip1")
        start=chip.mapToScene(QPoint(16,15)).toPoint()
        end=dest.mapToScene(QPoint(18,15)).toPoint()
        QTest.mousePress(panel,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(panel,end,delay=35)
        QTest.qWait(65)
        QTest.mouseRelease(panel,Qt.LeftButton,Qt.NoModifier,end)
        QTest.qWait(260)
        self.assertEqual(panel.property("chosen").toVariant(),["second","third","first"])
        panel.hide()
        self.main.setProperty("section","clips")
        QTest.qWait(200)
        button=self.visual(self.main,"historyCopy")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,button.mapToScene(QPoint(14,16)).toPoint())
        self.assertEqual(self.b.clipboard.text(),"third")
        self.assertTrue(button.property("confirmed"))
        QTest.qWait(940)
        self.assertFalse(button.property("confirmed"))

    def test_check_two_tasks_while_rows_collapse(self):
        self.b.selectPage("@tasks")
        for name in ["first","second","third"]:self.b.saveTask("",name,"","",0)
        self.load()
        keys=[row["id"] for row in self.b.tasks[:2]]
        for key in keys:
            button=self.visual(self.main,"completeTask"+key)
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,button.mapToScene(QPoint(12,12)).toPoint())
            QTest.qWait(60)
        self.assertEqual({t["id"] for t in self.b.tasks if t["completed"]},set(keys))
        QTest.qWait(780)
        rows=self.main.findChild(QObject,"mainTasks")
        self.assertEqual(rows.property("collapsing").toVariant(),[])
        self.assertEqual(rows.property("count"),3)
        self.b.undoAction("tasks")
        self.assertEqual(sum(bool(t["completed"]) for t in self.b.tasks),1)

    def test_clip_window_join_resize_and_shortcut(self):
        import ctypes
        from ctypes.wintypes import MSG
        import clipmini_qt.platform_services as platform
        b=self.b
        b.tools.configure(dict(reduce_motion=True,clip_pinned=True,mini_width=445,mini_height=363))
        for text in ("first","second"):self.store.capture(text,[])
        self.load()
        svc=b.services
        self.assertIsNone(self.main.findChild(QObject,"clipPanel"))
        self.assertEqual(svc.clipHotkey,"Alt+V")
        with patch.dict("sys.modules",winreg=unittest.mock.MagicMock()),patch.object(platform,"WIN",True),patch.object(ctypes,"windll",create=True) as native:
            self.assertFalse(svc.clipShortcut(svc.miniHotkey))
            self.assertFalse(svc.clipShortcut(svc.hotkey))
            self.assertFalse(svc.clipShortcut("Ctrl+V"))
            self.assertTrue(svc.clipShortcut("Ctrl+Shift+J"))
            msg=MSG()
            msg.message=0x312
            msg.wParam=svc.keys.clipIdent
            svc.keys.nativeEventFilter(None,ctypes.addressof(msg))
            svc.keys.stop()
        panel=self.main.findChild(QObject,"clipPanel")
        QTest.qWait(100)
        self.assertTrue(panel.isVisible())
        self.assertTrue(self.main.isVisible())
        def click(name):
            item=panel.findChild(QObject,name)
            QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,item.mapToScene(QPoint(15,15)).toPoint())
            QTest.qWait(50)
        click("clipTools")
        QTest.qWait(160)
        click("clipCombine")
        for n in (1,0):
            row=self.visual(panel,"quickClip"+str(n))
            QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,row.mapToScene(QPoint(80,20)).toPoint())
        self.assertEqual(panel.property("chosen").toVariant(),["first","second"])
        p=QPoint(panel.width()-12,panel.height()-12)
        QTest.mousePress(panel,Qt.LeftButton,Qt.NoModifier,p)
        QTest.mouseMove(panel,p-QPoint(35,43))
        QTest.mouseRelease(panel,Qt.LeftButton,Qt.NoModifier,p-QPoint(35,43))
        self.assertEqual(b.tools.prefs["clip_width"],357)
        svc.clipRequested.emit()
        self.assertFalse(panel.isVisible())
        svc.clipRequested.emit()
        self.assertEqual(panel.width(),357)
        self.assertEqual(panel.height(),429)
        panel.hide()
        svc.miniRequested.emit()
        QTest.qWait(80)
        self.assertEqual((self.panel.width(),self.panel.height()),(445,363))
        grip=self.panel.findChild(QObject,"resizeGrip")
        self.assertTrue(grip.isVisible())
        point=grip.mapToScene(QPoint(12,12)).toPoint()
        dx=10 if grip.property("leftGrip") else -10
        QTest.mousePress(self.panel,Qt.LeftButton,Qt.NoModifier,point)
        QTest.mouseMove(self.panel,point+QPoint(dx,-10))
        QTest.mouseRelease(self.panel,Qt.LeftButton,Qt.NoModifier,point+QPoint(0 if grip.property("leftGrip") else dx,-10))
        self.assertEqual((b.tools.prefs["mini_width"],b.tools.prefs["mini_height"]),(435,353))
        self.assertEqual(b.tools.prefs["clip_width"],357)

    def test_background_modes(self):
        b=self.b
        src=self.folder/"source.png"
        im=QImage(160,80,QImage.Format_RGB32)
        im.fill(QColor("red"))
        self.assertTrue(im.save(str(src)))
        self.assertTrue(b.tools.chooseWallpaper(QUrl.fromLocalFile(str(src))))
        src.unlink()
        self.assertTrue(Path(b.tools.wallpaperUrl.toLocalFile()).is_file())
        self.assertFalse(b.tools.chooseWallpaper(QUrl("https://example.invalid/photo.png")))
        self.load()
        self.assertEqual(self.main.findChild(QObject,"wallpaper").property("source"),b.tools.wallpaperUrl)
        b.tools.configure(dict(background="液态"))
        QTest.qWait(180)
        liquid=self.main.findChild(QObject,"liquidBackground")
        # The software renderer draws cached ornaments without a background timer.
        if liquid.property("gpu") and self.main.isActive():
            self.assertGreater(liquid.property("time"),0)
        else:
            self.assertFalse(liquid.property("playing"))
        b.tools.configure(dict(flow_strength=0))
        self.assertFalse(liquid.property("playing"))
        b.tools.configure(dict(flow_strength=2))
        self.assertEqual(liquid.property("level"),2)
        b.tools.configure(dict(reduce_motion=True))
        t=liquid.property("time")
        QTest.qWait(140)
        self.assertEqual(t,liquid.property("time"))
        b.tools.configure(dict(reduce_motion=False))
        self.main.hide()
        self.assertFalse(liquid.property("playing"))

    # Stage 15
    def test_clip_reversal_and_press_feedback(self):
        self.b.tools.configure(dict(reduce_motion=False,clip_pinned=True))
        self.load()
        toggle=self.b.services.clipRequested.emit
        toggle()
        w=self.main.findChild(QObject,"clipPanel")
        QTest.qWait(220)
        QMetaObject.invokeMethod(w.findChild(QObject,"clipTools"),"clicked")
        QTest.qWait(200)
        button=w.findChild(QObject,"clipCombine")
        point=button.mapToScene(QPoint(12,15)).toPoint()
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,point)
        self.assertLess(button.property("artScale"),1)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,point)
        self.assertTrue(w.property("joining"))
        QTest.qWait(275)
        self.assertEqual(button.property("artScale"),1)
        toggle()
        self.assertTrue(w.property("leaving"))
        self.assertFalse(button.isEnabled())
        toggle()
        QTest.qWait(230)
        self.assertTrue(w.isVisible() and button.isEnabled())
        self.assertTrue(w.property("joining"))
        toggle()
        self.b.tools.configure(dict(reduce_motion=True))
        self.assertFalse(w.isVisible())
        toggle()
        self.assertFalse(w.property("joining"))
        toggle()
        self.assertFalse(w.isVisible())

    def test_sheet_motion_keeps_original_size(self):
        self.b.tools.configure(dict(reduce_motion=False))
        self.load()
        self.main.detachPage("")
        QTest.qWait(120)
        w=next(w for w in self.app.topLevelWindows() if w.objectName()=="detachedSheet" and w.isVisible())
        original=w.size()
        w.fold()
        QTest.qWait(245)
        self.assertEqual((w.width(),w.height()),(175,48))
        w.fold()
        QTest.qWait(55)
        w.fold()
        QTest.qWait(40)
        w.fold()
        QTest.qWait(300)
        self.assertEqual(w.size(),original)
        w.close()

    def test_mode_menu_click_targets(self):
        self.b.tools.configure(dict(reduce_motion=True, display_mode=1, pinned=True,
                                    mini_width=330, mini_height=245))
        self.load()
        self.main.openPanel()
        w = self.panel

        def click(item):
            center = QPoint(int(item.width()/2), int(item.height()/2))
            QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, item.mapToScene(center).toPoint())
            QTest.qWait(180)

        QTest.qWait(150)
        self.assertIsNone(w.findChild(QObject,"focusMode"))
        self.assertIsNone(w.findChild(QObject,"timerMode"))
        for target, mode in (("pinMode",1),("miniMode",1),("normalMode",0)):
            click(w.findChild(QObject, "switchMode"))
            bottom = 0
            for name in ("pinMode","normalMode","miniMode"):
                item = w.findChild(QObject, name)
                self.assertTrue(item.isVisible(), name)
                self.assertGreaterEqual(item.width(), 160)
                pos = item.mapToScene(QPoint(0, 0))
                self.assertGreaterEqual(pos.x(), 0)
                self.assertLessEqual(pos.x() + item.width(), w.width())
                self.assertGreaterEqual(pos.y(), bottom)
                bottom = pos.y() + item.height()
                self.assertLessEqual(bottom, w.height())
            click(w.findChild(QObject, target))
            self.assertEqual(w.property("displayMode"), mode)

    @unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM")=="offscreen","synthetic drag")
    def test_mini_drop_keeps_last_position(self):
        self.b.tools.configure(dict(display_mode=1,pinned=True,edge="right",offset=85))
        self.load()
        self.b.services.miniRequested.emit()
        QTest.qWait(140)
        panel=self.panel
        handle=panel.findChild(QObject,"dockHandle")
        start=handle.mapToScene(QPoint(8,12)).toPoint()
        dest=panel.screen().availableGeometry().topLeft()+QPoint(14,115)
        QTest.mousePress(panel,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(panel,start+dest-panel.position(),delay=10)
        QTest.qWait(60)
        self.assertEqual(panel.position(),dest)
        moves=[]
        panel.xChanged.connect(lambda:moves.append(panel.x()))
        panel.yChanged.connect(lambda:moves.append(panel.y()))
        QTest.qWait(100)
        QTest.mouseRelease(panel,Qt.LeftButton,Qt.NoModifier,start)
        QTest.qWait(350)
        self.assertEqual(moves,[])
        self.assertEqual(panel.position(),dest)
        self.assertFalse(panel.property("moving"))

    def test_navigation_keeps_window_preferences_stable(self):
        self.b.tools.configure(dict(display_mode=1,pinned=True))
        self.load()
        changes=[]
        self.b.tools.prefsChanged.connect(lambda:changes.append(self.b.tools.prefs["appearance"]))
        for i in range(10):
            self.assertTrue(self.b.selectPage("@tasks" if i%2==0 else ""))
            self.assertEqual(self.b.kind,"tasks" if i%2==0 else "notes")
        self.assertEqual(changes,[])
        self.b.tools.configure(dict(appearance="深色"))
        self.assertEqual(changes,["深色"])
        self.b.tools.configure(dict(appearance="深色"))
        self.assertEqual(changes,["深色"])

    def test_main_shortcut_returns_to_tab(self):
        self.b.tools.configure(dict(start_docked=True,hotkey_panel=False,activation="仅点击"))
        self.load()
        toggle=self.b.services.showRequested.emit
        self.assertFalse(self.main.isVisible())
        toggle()
        QTest.qWait(150)
        self.assertTrue(self.main.isActive())
        self.assertFalse(self.panel.isVisible())
        self.b.editNote("快捷键收起前保存")
        with patch.object(self.b,"persistDrafts",return_value=False):
            toggle()
            self.assertTrue(self.main.isVisible())
        toggle()
        QTest.qWait(90)
        self.assertFalse(self.main.isVisible())
        self.assertTrue(self.panel.isVisible())
        self.assertFalse(self.panel.property("expanded"))
        self.assertEqual(self.b.work.note_text(),"快捷键收起前保存")
        toggle()
        QTest.qWait(100)
        self.assertTrue(self.main.isVisible())
        self.main.showMinimized()
        QTest.qWait(80)
        toggle()
        QTest.qWait(100)
        self.assertTrue(self.main.isVisible())
        self.assertFalse(self.main.windowState() & Qt.WindowMinimized)

    def test_quick_panel_single_resize_no_tail(self):
        self.b.tools.configure(dict(display_mode=1,pinned=True,activation="仅点击"))
        self.load()
        toggle=self.b.services.miniRequested.emit
        panel=self.panel
        def corners(win):
            shape=win.mask()
            self.assertTrue(shape.contains(QPoint(win.width()//2,win.height()//2)))
            for x in (1,win.width()-2):
                for y in (1,win.height()-2):
                    self.assertFalse(shape.contains(QPoint(x,y)),(x,y,shape))
        corners(self.main)
        toggle()
        self.assertLess(panel.property("miniPhase"),1)
        QTest.qWait(85)
        self.assertTrue(0<panel.property("miniPhase")<1)
        QTest.qWait(260)
        self.assertEqual(panel.property("miniPhase"),1)
        corners(panel)
        before=panel.geometry()
        widths=[]
        panel.widthChanged.connect(lambda:widths.append(panel.width()))
        # Reverse in flight. Neither direction may leave a pending native resize.
        for i in range(6):
            toggle()
            self.assertTrue(panel.property("miniClosing"))
            QTest.qWait(65)
            phase=panel.property("miniPhase")
            self.assertTrue(0<phase<1)
            toggle()
            self.assertFalse(panel.property("miniClosing"))
            self.assertAlmostEqual(panel.property("miniPhase"),phase,places=4)
            QTest.qWait(70)
            self.assertEqual(panel.geometry(),before)
            self.assertEqual(widths,[])
            corners(panel)
        QTest.qWait(320)
        self.assertEqual(panel.property("miniPhase"),1)
        self.b.tools.configure(dict(glass=False,appearance="深色"))
        QTest.qWait(160)
        self.assertEqual(panel.geometry(),before)
        corners(panel)
        self.b.editNote("保存前不能隐藏")
        with patch.object(self.b,"persistDrafts",return_value=False):
            toggle()
            self.assertTrue(panel.property("expanded"))
        toggle()
        self.assertEqual(self.b.work.note_text(),"保存前不能隐藏")
        QTest.qWait(230)
        self.assertEqual(panel.width(),58)
        self.assertEqual(widths,[58])
        self.b.tools.configure(dict(reduce_motion=True))
        toggle()
        self.assertEqual(panel.width(),before.width())
        self.assertEqual(panel.property("miniPhase"),1)
        QTest.qWait(24)  # Deliver the native position change after resizing the dock tab.
        self.assertEqual(panel.geometry(),before)
        toggle()
        self.assertEqual(panel.width(),58)

    @unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM")=="offscreen","synthetic pointer")
    def test_hover_cancel_and_reentry(self):
        from PySide6.QtGui import QCursor
        self.b.tools.configure(dict(display_mode=1,start_docked=True,hover_ms=110,mini_leave_ms=120))
        self.load()
        panel=self.panel
        def move(point):
            QCursor.setPos(panel.mapToGlobal(point))
            QTest.mouseMove(panel,point)
            QTest.qWait(24)
        outside=QPoint(-100,15)
        move(outside)
        move(QPoint(18,15))
        move(outside)
        QTest.qWait(160)
        self.assertFalse(panel.property("expanded"))
        move(QPoint(18,15))
        QTest.qWait(180)
        self.assertTrue(panel.property("expanded"))
        move(QPoint(108,75))
        move(outside)
        move(QPoint(108,75))
        QTest.qWait(180)
        self.assertTrue(panel.property("expanded"))
        move(outside)
        QTest.qWait(210)
        self.assertFalse(panel.property("expanded"))
        self.assertEqual(panel.width(),58)

    def test_mini_switch_drafts(self):
        b=self.b
        b.tools.configure(dict(reduce_motion=True,pinned=True))
        b.tools.createSpace("项目")
        note=b.pageId
        b.editNote("今日数据")
        self.load()
        self.main.openPanel()
        QMetaObject.invokeMethod(self.panel.findChild(QObject,"miniMode"),"triggered")
        def click(name):
            QTest.qWait(100)
            item=self.panel.findChild(QObject,name)
            self.assertTrue(item.isVisible())
            QTest.mouseClick(self.panel,Qt.LeftButton,Qt.NoModifier,item.mapToScene(QPoint(22,14)).toPoint())
            QTest.qWait(100)
            self.assertTrue(self.panel.property("mini"))
            self.assertEqual(b.tools.space,"项目")
        click("miniMemo")
        self.assertTrue(self.panel.property("writing"))
        click("newPaper")
        QTest.keyClick(self.panel,Qt.Key_M)
        QTest.qWait(550)
        self.assertTrue(any(r["book"] and r["body"].strip().lower()=="m" for r in b.notebook.rows))
        click("miniTasks")
        self.assertEqual(b.kind,"tasks")
        quick=self.panel.findChild(QObject,"floatingQuick")
        quick.setProperty("text","待办草稿")
        click("miniNotes")
        self.assertEqual(b.pageId,note)
        self.assertEqual(b.noteText,"今日数据")
        b.shiftDay(-1)
        click("miniTasks")
        self.assertEqual(quick.property("text"),"待办草稿")
        click("miniNotes")
        self.assertEqual(b.day,b.dateOffset(0))
        self.assertEqual(b.noteText,"今日数据")

    def test_provider_picker_and_isolation(self):
        from unittest.mock import MagicMock
        ai=self.b.assistant
        self.load()
        self.main.openDesk()
        QTest.qWait(120)
        sheet=self.main.findChild(QObject,"deskAssistant")
        for i,host,model in [(1,"api.deepseek.com","deepseek-flash"),(2,"api.grok.com","grok-4.7")]:
            sheet.preset(i)
            get=lambda key:sheet.findChild(QObject,key).property("text")
            self.assertEqual(get("apiModel"),model)
            self.assertEqual(QUrl(get("apiEndpoint")).host(),host)
            self.assertEqual(get("apiSecret"),"")
            sheet.findChild(QObject,"apiSecret").setProperty("text","dummy-key-"+str(i))
            sheet.findChild(QObject,"deskRemember").setProperty("checked",False)
            button=next(x for x in sheet.findChildren(QObject) if x.property("text")=="应用" and hasattr(x,"clicked"))
            QMetaObject.invokeMethod(button,"clicked")
            self.assertEqual(ai.model,model)
            sheet.configureApi()
        self.assertEqual(len(ai.models),2)
        sheet.close()
        ai.network=MagicMock()
        for i,host in enumerate(("api.deepseek.com","api.grok.com")):
            ai.compareText(i,"对比文本","对话","")
            req,body=ai.network.post.call_args.args
            self.assertEqual(req.url().host(),host)
            self.assertEqual(bytes(req.rawHeader("Authorization")),("Bearer dummy-key-"+str(i+1)).encode())
            self.assertEqual(json.loads(body)["messages"][-1]["content"],"对比文本")
            self.assertIsNone(ai.pending)
            ai.cancel()
        self.assertEqual(ai.modelIndex,1)
        self.assertNotIn("dummy-key",json.dumps(self.store.data))

    def test_mini_hotkey_record_toggle_restart(self):
        import ctypes, sys
        from ctypes.wintypes import MSG
        from unittest.mock import MagicMock
        import clipmini_qt.platform_services as platform
        svc=self.b.services
        self.assertEqual(svc.miniHotkey,"Ctrl+Alt+M")
        self.b.tools.configure(dict(reduce_motion=True,pinned=True))
        with patch.dict(sys.modules,winreg=MagicMock()),patch.object(platform,"WIN",True),patch.object(ctypes,"windll",create=True) as native:
            user=native.user32
            user.RegisterHotKey.return_value=True
            self.load()
            self.main.setProperty("section","settings")
            QMetaObject.invokeMethod(self.main.findChild(QObject,"group键盘快捷键"),"clicked")
            self.main.requestActivate()
            QTest.qWait(120)
            box=self.main.findChild(QObject,"miniShortcutRecorder")
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,box.mapToScene(QPoint(20,15)).toPoint())
            QTest.qWait(40)
            self.assertTrue(svc.recording)
            QTest.keyClick(self.main,Qt.Key_M,Qt.ControlModifier|Qt.ShiftModifier)
            QTest.keyClick(self.main,Qt.Key_Return)
            self.assertEqual(svc.miniHotkey,"Ctrl+Shift+M")
            user.RegisterHotKey.assert_called_once_with(None,0x4C15,0x4006,77)
            self.assertFalse(svc.miniShortcut(svc.hotkey))
            self.assertFalse(svc.shortcut(svc.miniHotkey))
            self.assertTrue(svc.shortcut("Ctrl+Alt+V"))
            self.assertTrue(svc.miniShortcut("Ctrl+Alt+F7"))
            self.assertEqual(svc.keys.ident,1)
            self.assertEqual(svc.keys.miniIdent,0x4C16)
            with patch.object(self.b.tools,"change",return_value=False):
                self.assertFalse(svc.miniShortcut("Ctrl+Shift+Y"))
            user.RegisterHotKey.return_value=False
            self.assertFalse(svc.miniShortcut("Ctrl+Shift+P"))
            self.assertEqual(svc.keys.miniIdent,0x4C16)
            msg=MSG()
            msg.message=0x312
            msg.wParam=svc.keys.miniIdent
            def toggle():
                self.assertTrue(svc.keys.nativeEventFilter(None,ctypes.addressof(msg))[0])
                QTest.qWait(30)
            toggle()
            self.assertFalse(self.main.isVisible())
            self.assertTrue(self.panel.isVisible())
            self.assertTrue(self.panel.property("mini"))
            self.b.editNote("切换保留记录")
            toggle()
            self.assertFalse(self.panel.property("expanded"))
            toggle()
            self.assertTrue(self.panel.property("expanded"))
            self.assertEqual(self.b.work.note_text(),"切换保留记录")
            svc.keys.stop()
        self.assertFalse(self.b.tools.saveMode(2))
        for mode in (1,0):
            self.panel.setMode(mode)
            self.dispose_test_engine()
            self.store.close()
            self.store=Store(self.folder/"store.sqlite",self.folder/"none")
            self.b.work.store=self.store
            self.assertEqual(svc.miniHotkey,"Ctrl+Alt+F7")
            self.load()
            self.assertEqual(self.panel.property("displayMode"),mode)

    def test_shortcut_record(self):
        import ctypes
        import clipmini_qt.platform_services as platform
        svc=self.b.services
        import sys
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,winreg=MagicMock()),patch.object(platform,"WIN",True),patch.object(ctypes,"windll",create=True) as native:
            user=native.user32
            user.RegisterHotKey.return_value=True
            self.load()
            self.main.setProperty("section","settings")
            QMetaObject.invokeMethod(self.main.findChild(QObject,"group键盘快捷键"),"clicked")
            self.main.requestActivate()
            QTest.qWait(100)
            box=self.main.findChild(QObject,"shortcutRecorder")
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,box.mapToScene(QPoint(20,15)).toPoint())
            QTest.qWait(40)
            self.assertTrue(svc.recording)
            QTest.keyClick(self.main,Qt.Key_B,Qt.ControlModifier|Qt.ShiftModifier)
            self.assertEqual(self.main.findChild(QObject,"shortcutValue").property("text"),"Ctrl+Shift+B")
            QTest.keyClick(self.main,Qt.Key_Return)
            self.assertEqual(self.store.data["hotkey"],"Ctrl+Shift+B")
            user.RegisterHotKey.assert_called_once_with(None,1,0x4006,66)
            self.assertFalse(svc.recording)
            self.assertTrue(svc.shortcut("Ctrl+Shift+B"))
            self.assertEqual(user.RegisterHotKey.call_count,1)
            user.RegisterHotKey.return_value=False
            self.assertFalse(svc.shortcut("Ctrl+Alt+Space"))
            self.assertEqual(svc.keys.ident,1)
            self.assertEqual(svc.hotkey,"Ctrl+Shift+B")
            user.RegisterHotKey.return_value=True
            with patch.object(self.b.tools,"change",return_value=False):
                self.assertFalse(svc.shortcut("Ctrl+Alt+F5"))
                user.UnregisterHotKey.assert_called_once_with(None,2)
                self.assertEqual(svc.keys.ident,1)
            self.assertTrue(svc.shortcut("Ctrl+Alt+Space"))
            self.assertEqual(svc.keys.ident,2)
            self.assertEqual(svc.hotkey,"Ctrl+Alt+Space")
            self.assertFalse(svc.shortcut("Alt+F4"))
            self.assertFalse(svc.shortcut("Ctrl+Alt+K"))
            self.assertFalse(svc.shortcut("K"))
            svc.keys.stop()

    @unittest.skipUnless(os.name=="nt","Windows RegisterHotKey")
    def test_windows_shortcut_registration(self):
        svc=self.b.services
        try:
            self.assertTrue(svc.shortcut("Ctrl+Shift+F9"))
            self.assertTrue(svc.shortcut("Ctrl+Shift+F10"))
            self.assertTrue(svc.keys.ident)
            self.assertTrue(svc.miniShortcut("Ctrl+Shift+F8"))
            self.assertTrue(svc.miniShortcut("Ctrl+Shift+F7"))
            self.assertNotEqual(svc.keys.ident,svc.keys.miniIdent)
            self.assertFalse(svc.shortcut(svc.miniHotkey))
        finally:svc.keys.stop()

    def test_close_returns_to_dock(self):
        self.b.tools.configure(dict(enabled=False,start_docked=False))
        self.load()
        for _ in range(3):
            self.main.close()
            self.assertFalse(self.main.isVisible())
            self.assertTrue(self.panel.isVisible())
            self.assertFalse(self.panel.property("expanded"))
            self.assertEqual(self.panel.property("progress"),0)
            self.assertIsNone(self.panel.transientParent())
            self.panel.foldNow()
            self.main.restoreMain()
            QTest.qWait(30)
        with patch.object(self.b,"persistDrafts",return_value=False):
            self.main.close()
            self.assertTrue(self.main.isVisible())

    def test_privacy_and_latest_installer(self):
        from unittest.mock import MagicMock
        b=self.b
        self.assertEqual(b.privacyMode,"local")
        self.assertTrue(b.installerUrl.endswith(".workers.dev/download"))
        with patch("clipmini_qt.controller.QDesktopServices.openUrl",return_value=True) as opened:
            self.assertTrue(b.downloadInstaller())
            opened.assert_called_once_with(QUrl(b.installerUrl))
            self.assertTrue(b.setPrivacyMode("offline"))
            self.assertFalse(b.downloadInstaller())
            self.assertEqual(opened.call_count,1)
        self.assertFalse(b.services.autoUpdate)
        b.services.check()
        self.assertFalse(b.services.busy)
        self.assertFalse(b.pairFile(QUrl()))
        with patch.object(b.cloud,"tick") as tick:
            b.tick()
            tick.assert_not_called()
        b.syncNow()
        self.assertIsNone(b.cloud.pair)
        self.assertEqual(b.assistant.configure("https://example.invalid","demo","test-only",False),"")
        b.assistant.network=MagicMock()
        b.assistant.run("private","api","对话","")
        b.assistant.network.post.assert_not_called()
        self.assertNotIn("privacy_mode",b.work.snapshot())
        self.assertEqual(self.store.data["privacy_mode"],"offline")
        self.load()
        self.main.setProperty("section","settings")
        QTest.qWait(80)
        self.assertFalse(self.main.findChild(QObject,"manualDownload").property("enabled"))
        QMetaObject.invokeMethod(self.main.findChild(QObject,"modeSync"),"clicked")
        QTest.qWait(70)
        self.assertTrue(self.main.findChild(QObject,"syncConsent").property("visible"))
        self.assertTrue(b.offline)
        self.assertTrue(b.setPrivacyMode("local"))
        self.assertTrue(self.main.findChild(QObject,"manualDownload").property("enabled"))

    def test_pause_blocks_followup_upload(self):
        import cloud_sync
        from unittest.mock import patch
        loop=self.b.cloud
        old=loop.box
        def receive(*args):
            loop.pause()
            return {"rev":0}
        with patch("cloud_sync.exchange",side_effect=receive) as api, patch("cloud_sync.seal",return_value="test"):
            local=self.b.work.snapshot()
            with patch("cloud_sync.merge",return_value=({"notes":["dummy"]},[])):
                loop.run({},local,{},old,loop.cancelled)
            self.assertEqual(api.call_count,1)
            self.assertTrue(loop.box.empty())
            self.assertIsNone(loop.pair)

    def test_pair_guard_and_scope(self):
        b=self.b
        t=b.tools
        original=dict(url="https://example.workers.dev/v1/notes",token="a"*64,encryption="b"*64)
        t.configure({"sensitive_filter":False})
        b.clipboard.setText(json.dumps(original))
        self.assertFalse(b.clips)
        self.assertTrue(b.assistant.containsKey(json.dumps(original)))
        self.assertFalse(b.assistant.containsKey("ordinary note"))
        file=self.folder/"test.json"
        file.write_text(json.dumps(original))
        with patch("cloud_sync.store_pair") as write:
            self.assertFalse(b.pairFile(QUrl.fromLocalFile(str(file))))
            self.assertTrue(b.setPrivacyMode("sync"))
            self.assertTrue(b.pairFile(QUrl.fromLocalFile(str(file))))
            write.assert_called_once_with(original)
            self.assertTrue(b.pair_matches())
            self.assertTrue(b.assistant.containsKey("test "+original["token"]))
            self.assertTrue(b.assistant.containsKey(original["encryption"]))
            self.assertNotIn(original["token"],json.dumps(self.store.data))
            self.assertNotIn(original["encryption"],json.dumps(self.store.data))
            self.assertNotIn("qt_pair_id",b.work.snapshot())
            self.assertTrue(b.setPrivacyMode("offline"))
            self.assertIsNone(b.cloud.pair)
            self.assertFalse(b.work.data["qt_sync_enabled"])
            b.syncNow()
            self.assertIsNone(b.cloud.pair)
            self.assertTrue(b.setPrivacyMode("sync"))
            self.assertEqual(b.cloud.pair,original)
            b.cloud.pair=None
            b.saved_pair=dict(original,url="https://other.workers.dev/v1/notes")
            b.syncNow()
            self.assertIsNone(b.cloud.pair)
            b.saved_pair=dict(original,encryption="c"*64)
            self.assertFalse(b.pair_matches())
            file.write_text(" "*16384+json.dumps(original))
            self.assertFalse(b.pairFile(QUrl.fromLocalFile(str(file))))
            self.assertEqual(write.call_count,1)

    def test_spaces_and_knowledge(self):
        b=self.b
        t=b.tools
        b.editNote("报价 私人")
        self.assertTrue(t.createSpace("工作"))
        self.assertFalse(t.createSpace("工作"))
        b.editNote("报价 订单")
        b.flush()
        self.assertTrue(b.newPage("notes","客户"))
        self.assertEqual(len(t.spacePages),3)
        self.assertTrue(t.switchSpace("工作","tasks"))
        self.assertEqual(b.kind,"tasks")
        self.assertEqual([r["body"] for r in t.references("报价",7)],["报价 订单"])
        self.assertTrue(t.switchSpace("","notes"))
        self.assertEqual(b.noteText,"报价 私人")
        self.assertNotIn("page_spaces",b.work.snapshot())
        self.assertEqual(len(t.spacePages),2)
        self.assertEqual(t.dateGrid("2028-02-02",True,0)[0],"2028-01-31")
        self.assertIn("2028-02-29",t.dateGrid("2028-02-02",True,0))
        self.assertEqual(t.dateGrid("2026-12-31",False,1)[0],"2027-01-04")

    def test_fold_restore_and_refresh(self):
        self.load()
        self.main.detachPage("")
        QTest.qWait(100)
        w=next(w for w in self.app.topLevelWindows() if w.objectName()=="detachedSheet" and w.isVisible())
        w.setPosition(84,97)
        w.fold()
        self.assertTrue(w.property("folded"))
        w.fold()
        with patch.object(self.b.tools,"sheet",wraps=self.b.tools.sheet) as read:
            self.b.changed.emit()
            self.assertEqual(read.call_count,0)
        w.close()
        QTest.qWait(80)
        self.assertEqual(self.b.tools.sheetBounds("")["x"],84)
        self.assertEqual(self.b.tools.sheetBounds("")["w"],402)

    def test_calendar_drag(self):
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        def find(label):
            return next(n for n in items(self.main.contentItem()) if n.isVisible() and
                        (n.objectName()==label or (n.property("text")==label and n.inherits("QQuickAbstractButton"))))
        b=self.b
        b.selectPage("@tasks")
        b.saveTask("","复核",b.dateOffset(0),"16:30",15)
        self.load()
        for name in ("mainTaskTools","看板","日历","月"):
            QMetaObject.invokeMethod(find(name),"clicked")
            QTest.qWait(110)
        day=b.dateOffset(-1 if b.day.endswith("-28") else 1)
        if day not in b.tools.dateGrid(b.dateOffset(0),True,0):day=b.dateOffset(-1)
        start=find("planGrip"+b.tasks[0]["id"]).mapToScene(QPoint(6,9)).toPoint()
        dest=find("due"+day).mapToScene(QPoint(20,15)).toPoint()
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,start)
        QTest.qWait(420)
        QTest.mouseMove(self.main,dest,delay=30)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,dest)
        QTest.qWait(80)
        self.assertEqual(b.tasks[0]["due"],day)
        self.assertEqual(b.tasks[0]["clock"],"16:30")
        self.assertEqual(b.tasks[0]["lead"],15)
        b.undoAction("tasks")
        self.assertEqual(b.tasks[0]["due"],b.dateOffset(0))

    def test_pending_update_requires_click_and_clean_windows(self):
        svc=self.b.services
        svc.pending=(unittest.mock.Mock(),self.folder/"stage")
        try:
            with patch("clipmini_qt.platform_services.updater.handoff") as handoff, patch("clipmini_qt.platform_services.QGuiApplication"):
                svc.checkAutomatically()
                handoff.assert_not_called()
                svc.flushSheets=lambda:False
                svc.check()
                handoff.assert_not_called()
                svc.flushSheets=lambda:True
                svc.check()
                handoff.assert_called_once()
        finally:
            svc.pending=None

    def test_focus_cycle_with_relaunch_and_idle_gap(self):
        from clipmini_qt.focus import Focus
        f=self.b.focusClock
        start=datetime.now().replace(hour=10).timestamp()
        with patch("clipmini_qt.focus.time.time",return_value=start) as timer:
            self.assertFalse(f.configure(dict(work=0)))
            self.assertTrue(f.configure(dict(work=2,short=1,long=3,cycle=2,goal=5,autoWork=True)))
            self.assertTrue(f.beginPhase("","work"))
            timer.return_value+=120
            f.tick()
            self.assertEqual(f.program["stage"],"short")
            f=Focus(self.b)
            self.assertTrue(f.state["rest"])
            self.assertEqual(f.program["goal"],5)
            timer.return_value+=60
            f.tick()
            self.assertEqual(f.program["stage"],"work")
            timer.return_value+=120
            f.tick()
            self.assertEqual(f.program["stage"],"long")
            self.assertEqual(f.state["display"],"03:00")
            timer.return_value+=3600
            f.tick()
            self.assertFalse(f.state["active"])
            self.assertEqual(f.stats(1)["minutes"],4)
            self.assertEqual(f.stats(7)["rounds"],2)
            self.assertEqual(len(f.stats(7)["trend"]),7)

    def test_navigation_drag_and_clipboard_pins(self):
        b=self.b
        for label in ["A","B","C"]:self.store.capture(label,[])
        b.pinClip("A")
        b.tools.sortClips("A","B")
        self.assertEqual([r["text"] for r in b.clips],["C","B","A"])
        self.assertEqual(b.work.data["pinned"],["A"])
        b.tools.configure(dict(pinned=True,display_mode=1))
        self.load()
        self.main.show()
        QTest.qWait(260)
        def move(w,source,target):
            a=self.visual(w,source).mapToScene(QPoint(15,12)).toPoint()
            dest=self.visual(w,target).mapToScene(QPoint(15,12)).toPoint()
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,a)
            QTest.mouseMove(w,dest,delay=40)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,dest)
            QTest.qWait(220)
        move(self.main,"sideNav2","sideNav0")
        self.assertEqual(b.tools.prefs["sidebar_order"][0],"剪贴板")
        self.main.openPanel()
        QTest.qWait(350)
        move(self.panel,"miniClips","miniNotes")
        self.assertEqual(b.tools.prefs["quick_order"][0],"剪贴板")
        tab=self.visual(self.panel,"miniClips")
        QTest.mouseClick(self.panel,Qt.LeftButton,Qt.NoModifier,tab.mapToScene(QPoint(15,12)).toPoint())
        QTest.qWait(140)
        self.assertTrue(self.panel.property("showingClips"))
        self.assertEqual(self.visual(self.panel,"historyRows").property("count"),3)

    def test_swipe_rows_are_exclusive_and_centered(self):
        self.b.editNote("第一条\n第二条\n第三条")
        self.b.flush()
        self.b.tools.configure(dict(journal_space=32,journal_gap=190,reduce_motion=True))
        self.load()
        self.main.show()
        QTest.qWait(300)
        editor=self.visual(self.main,"mainEditor")
        marks=editor.property("marks").toVariant()
        for i,row in enumerate(marks):
            middle=int(row["top"]+row["span"]/2)
            center=editor.mapToScene(QPoint(184,middle)).toPoint()
            grip=self.visual(self.main,"noteActionGrip%d"%(i+1))
            a=grip.mapToScene(QPoint(int(grip.width()/2),int(grip.height()/2))).toPoint()
            QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,a)
            for dx in (12,35,60,78):QTest.mouseMove(self.main,a-QPoint(dx,0),delay=20)
            QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,a-QPoint(78,0))
            QTest.qWait(110)
            tray=self.visual(self.main,"note%dTray"%(i+1))
            self.assertAlmostEqual(tray.mapToScene(QPoint(2,int(tray.height()/2))).y(),center.y(),delta=2)
            self.assertAlmostEqual(tray.width(),editor.width(),delta=.01)
            self.assertAlmostEqual(tray.x(),0.,delta=.5)
            if i:self.assertFalse(previous.isVisible())
            previous=tray
        self.assertEqual(len(marks),3)
        copy=self.visual(self.main,"note3Action1")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,copy.mapToScene(QPoint(12,10)).toPoint())
        QTest.qWait(100)
        self.assertEqual(self.b.clipboard.text(),"第三条")
        self.assertEqual(self.b.noteText,"第一条\n第二条\n第三条")

    def test_section_zoom_and_right_click(self):
        content="长文本用于检查缩放后实际可视行和换行 "*20+"\n"+"\n".join(f"第{i}条缩放测试内容" for i in range(60))
        self.b.editNote(content);self.b.flush()
        self.b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True))
        self.load();self.main.show();QTest.qWait(200)
        def wheel(window,point,delta,ctrl=True):
            event=QWheelEvent(QPointF(point),QPointF(window.mapToGlobal(point)),QPoint(),QPoint(0,delta),
                              Qt.NoButton,Qt.ControlModifier if ctrl else Qt.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
            QCoreApplication.sendEvent(window,event);QTest.qWait(90)
        def point(pane):
            return pane.mapToScene(QPoint(int(pane.width()*.45),int(pane.height()*.52))).toPoint()
        pane=self.visual(self.main,"mainSectionZoom")
        maineditor=self.visual(self.main,"mainEditor")
        self.assertGreater(pane.height(),150)
        self.assertEqual(pane.property("percent"),100)
        basewidth=maineditor.width()
        firstmarks=maineditor.property("marks").toVariant()
        wheel(self.main,point(pane),-120)
        self.assertEqual(pane.property("percent"),90)
        self.assertGreater(maineditor.width(),basewidth)
        self.assertEqual(self.b.tools.sectionZooms.get("notes"),90)
        self.assertEqual(self.b.noteText,content)
        # Plain scrolling still changes the inner scroll position, not scale.
        view=maineditor.property("viewport")
        y0=view.property("contentY")
        wheel(self.main,point(pane),-120,False);QTest.qWait(150)
        self.assertGreater(view.property("contentY"),y0)
        self.assertEqual(pane.property("percent"),90)
        view.setProperty("contentY",0);QTest.qWait(100)
        mark=maineditor.property("marks").toVariant()[0]
        pos=maineditor.mapToScene(QPoint(126,int(mark["top"]+min(10,mark["h"]/2)))).toPoint()
        QTest.mouseClick(self.main,Qt.RightButton,Qt.NoModifier,pos);QTest.qWait(100)
        self.assertTrue(self.visual(self.main,"note1Tray").isVisible())
        self.assertEqual(self.b.noteText,content)
        # Arbitrary section scale is independent and survives switching.
        self.main.setProperty("section","clips");QTest.qWait(150)
        self.assertEqual(pane.property("percent"),100)
        wheel(self.main,point(pane),120)
        self.assertEqual(pane.property("percent"),110)
        self.main.setProperty("section","workspace");QTest.qWait(150)
        self.assertEqual(pane.property("percent"),90)
        self.main.openPanel();QTest.qWait(180)
        mini=self.visual(self.panel,"miniSectionZoom")
        meditor=self.visual(self.panel,"floatingEditor")
        width=meditor.width()
        self.assertEqual(mini.property("percent"),100)
        for _ in range(4):wheel(self.panel,point(mini),-120)
        self.assertEqual(mini.property("percent"),70)
        self.assertGreater(meditor.width(),width)
        self.assertEqual(self.b.tools.sectionZooms["mini-notes"],70)
        self.assertEqual(self.b.tools.sectionZooms["notes"],90)
        self.assertEqual(self.b.tools.sectionZooms["clips"],110)
        self.assertEqual(self.b.noteText,content)
        self.assertEqual(self.b.tools.setSectionZoom("mini-notes",500),150)
        self.assertEqual(self.b.tools.setSectionZoom("mini-notes",70),70)
        reopened=Store(self.folder/"store.sqlite",self.folder/"none")
        try:
            data=reopened.db.execute("SELECT layout FROM local_placement WHERE scope=?",(self.b.tools.layoutId("ui:section-zoom"),)).fetchone()
            self.assertEqual(json.loads(data[0]),{"notes":90,"clips":110,"mini-notes":70})
        finally:reopened.close()
        self.assertEqual(self.b.noteText,content)
        if os.environ.get("QY_UI_PREVIEW"):
            out=Path(os.environ["QY_UI_PREVIEW"]);out.mkdir(parents=True,exist_ok=True)
            self.panel.grabWindow().save(str(out/"mini-70-percent.png"))
            self.main.restoreMain();QTest.qWait(180)
            self.main.grabWindow().save(str(out/"main-90-percent.png"))

    def test_unified_record_edit_context(self):
        content="原始文本第一行\n第二行不应改变"
        self.b.editNote(content);self.b.flush()
        self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(160)
        editor=self.visual(self.main,"mainEditor")
        at=editor.mapToScene(QPoint(160,int(editor.property("marks").toVariant()[0]["top"]+8))).toPoint()
        QTest.mouseClick(self.main,Qt.RightButton,Qt.NoModifier,at);QTest.qWait(110)
        self.assertTrue(self.visual(self.main,"note1Tray").isVisible())
        more=self.visual(self.main,"note1Action4")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,more.mapToScene(QPoint(12,10)).toPoint());QTest.qWait(150)
        action=self.visual(self.main,"note1Overflow-文字编辑")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,action.mapToScene(QPoint(32,16)).toPoint());QTest.qWait(170)
        menu=editor.findChild(QObject,"recordEditContext")
        self.assertTrue(menu.property("opened"))
        select=self.visual(self.main,"recordMenuSelectAll")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,select.mapToScene(QPoint(25,15)).toPoint());QTest.qWait(100)
        self.assertEqual(editor.property("selectedText"),content)
        self.assertEqual(self.b.noteText,content)
        self.assertFalse(menu.property("opened"))

    def test_all_main_section_scales_and_card_handles(self):
        b=self.b;b.editNote("合成记录");b.flush()
        b.selectPage("@tasks");self.assertTrue(b.saveTask("","合成待办","","",0));task=b.tasks[0]["id"]
        b.selectPage("");self.store.capture("合成剪贴板",[])
        b.tools.configure(dict(reduce_motion=True,clip_pinned=True))
        self.load();self.main.show();QTest.qWait(180)
        pane=self.visual(self.main,"mainSectionZoom")
        def wheel():
            pos=pane.mapToScene(QPoint(int(pane.width()*.48),int(pane.height()*.50))).toPoint()
            event=QWheelEvent(QPointF(pos),QPointF(self.main.mapToGlobal(pos)),QPoint(),QPoint(0,120),
                              Qt.NoButton,Qt.ControlModifier,Qt.ScrollPhase.NoScrollPhase,False)
            QCoreApplication.sendEvent(self.main,event);QTest.qWait(80)
        def swipe(w,item):
            at=item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint()
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,at)
            for dx in (16,39,65,90):QTest.mouseMove(w,at-QPoint(dx,0),delay=15)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,at-QPoint(90,0));QTest.qWait(130)
        for section,key in (("workspace","notes"),("clips","clips"),("每日回顾","review"),
                            ("全局搜索","search"),("灵机一动","spark"),("备忘录","memo"),
                            ("恢复中心","recovery"),("格式转换","conversion")):
            self.main.setProperty("section",section);QTest.qWait(90)
            self.assertEqual(pane.property("percent"),100,section)
            wheel();self.assertEqual(pane.property("percent"),110,section)
            self.assertEqual(b.tools.sectionZooms[key],110)
        self.main.setProperty("section","settings");QTest.qWait(90)
        wheel();self.assertEqual(pane.property("percent"),100)
        self.main.setProperty("section","workspace");b.selectPage("@tasks");QTest.qWait(150)
        self.assertEqual(pane.property("percent"),100)
        wheel();self.assertEqual(b.tools.sectionZooms["tasks"],110)
        # Task body has no broad swipe; dedicated handle retains action bar.
        g=self.visual(self.main,"taskActionGrip"+task)
        at=g.mapToScene(QPoint(10,12)).toPoint()
        body=at-QPoint(120,0)
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,body)
        QTest.mouseMove(self.main,body-QPoint(75,0),delay=30)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,body-QPoint(75,0));QTest.qWait(120)
        grip=self.visual(self.main,"taskActionGrip"+task)
        self.assertTrue(grip.isVisible())
        swipe(self.main,grip);self.assertTrue(self.visual(self.main,"task"+task+"Tray").isVisible())
        self.assertEqual(b.tasks[0]["text"],"合成待办")
        b.selectPage("");self.main.setProperty("section","clips");QTest.qWait(130)
        g=self.visual(self.main,"historyActionGrip0")
        swipe(self.main,g);self.assertTrue(self.visual(self.main,"clipTray").isVisible())
        self.assertIn("合成剪贴板",self.store.data["history"])
        b.services.clipRequested.emit();QTest.qWait(160)
        panel=self.main.findChild(QObject,"clipPanel")
        g=self.visual(panel,"quickActionGrip0")
        swipe(panel,g);self.assertTrue(self.visual(panel,"clipTray").isVisible())
        self.assertFalse(panel.property("inserting"),"action grip must never paste a clipboard row")
        panel.hide()
        self.assertEqual(b.noteText,"合成记录")

    def test_focus_resume_and_break(self):
        from clipmini_qt.focus import Focus
        f=self.b.focusClock
        self.assertTrue(self.b.tools.sheetTask("@tasks","测试"))
        key=self.store.data["tasks"][0]["id"]
        now=datetime.now().replace(hour=11).timestamp()
        with patch("clipmini_qt.focus.time.time",return_value=now) as timer:
            self.assertTrue(f.start(key,2,False))
            timer.return_value+=20
            self.assertTrue(f.toggle())
            timer.return_value+=200
            resumed=Focus(self.b)
            self.assertEqual(resumed.state["display"],"01:40")
            self.assertTrue(resumed.toggle())
            timer.return_value+=120
            resumed.tick()
            resumed.tick()
            self.assertTrue(resumed.start("",1,True))
            timer.return_value+=90
            resumed.tick()
            self.assertEqual(resumed.stats(1)["minutes"],2)
            self.assertEqual(resumed.stats(7)["rounds"],1)

    def test_rules_and_shorthand_keys(self):
        t=self.b.tools
        self.assertTrue(t.rule("SKU","商品","添加标签"))
        self.assertTrue(t.rule("私密","","忽略"))
        self.assertIsNone(t.classifyClip("sku 私密"))
        self.assertEqual(t.classifyClip("sku 编号"),["商品"])
        self.b.work.store.capture("sku 编号",["商品"])
        self.assertEqual(self.b.clips[0]["tags"],["商品"])
        self.assertTrue(t.snippet("","报价","","报价单","bj"))
        self.assertFalse(t.snippet("","重复","","重复","BJ"))
        self.load()
        field=self.main.findChild(QObject,"mainEditor")
        self.main.requestActivate()
        field.forceActiveFocus()
        field.setProperty("text","/bj")
        field.setProperty("cursorPosition",3)
        QTest.qWait(50)
        QTest.keyClick(self.main,Qt.Key_Space)
        self.assertEqual(field.property("text"),"报价单")

    def test_sheet_window_and_stale_edits(self):
        self.load()
        self.main.detachPage("")
        self.main.detachPage("")
        QTest.qWait(50)
        sheets=[w for w in self.app.topLevelWindows() if w.objectName()=="detachedSheet" and w.isVisible()]
        self.assertEqual(len(sheets),1)
        w=sheets[0]
        note=w.findChild(QObject,"separateEditor")
        note.setProperty("text","独立窗口")
        self.assertTrue(w.save())
        self.assertEqual(self.b.noteText,"独立窗口")
        note.setProperty("text","草稿")
        self.b.editNote("主窗口")
        self.assertFalse(w.save())
        self.assertEqual(self.b.noteText,"主窗口")
        self.assertEqual(note.property("text"),"草稿")
        w.setProperty("dirty",False)
        w.close()
        QTest.qWait(30)

    def test_conflicts_review_and_backup(self):
        import journal
        from copy import deepcopy
        self.b.editNote("本机")
        self.b.flush()
        local=self.b.work.snapshot()
        remote=deepcopy(local)
        remote["notes"][0]["text"]="云端"
        merged,n=journal.merge({},local,remote)
        self.b.apply_cloud(merged,True,n)
        t=self.b.tools
        pair=t.diagnostics()["pairs"][0]
        self.assertTrue(pair["safe"])
        self.assertIn("本机",pair["local"])
        self.assertTrue(t.resolveConflict(pair["key"],"remote"))
        self.assertEqual(self.b.noteText,"云端")
        self.assertNotIn("sync_pairs",self.b.work.snapshot())
        merged,n=journal.merge({},remote,local)
        self.b.apply_cloud(merged,True,n)
        key=t.diagnostics()["pairs"][0]["key"]
        t.change("edit",lambda d:d["notes"][0].update(text="新修改"))
        self.assertFalse(t.resolveConflict(key,"local"))
        self.assertTrue(t.resolveConflict(key,"both"))
        self.assertEqual(len(self.b.work.snapshot()["notes"]),2)

    def test_daily_preview_and_region(self):
        from PySide6.QtCore import QSize
        t=self.b.tools
        previews=[]
        self.b.dailyReady.connect(previews.append)
        self.b.editNote("预览")
        self.b.tick()
        self.assertFalse(previews)
        t.configure({"report_time":"00:00"})
        self.b.tick()
        self.b.tick()
        self.assertEqual(len(previews),1)
        self.assertIn("预览",previews[0])
        self.assertFalse(self.b.assistant.busy)
        with patch("clipmini_qt.features.QGuiApplication") as gui,patch.object(self.b.assistant.vision,"load") as load:
            screen=gui.primaryScreen()
            gui.screens.return_value=[screen]
            screen.name.return_value="unit"
            screen.size.return_value=QSize(500,500)
            screen.devicePixelRatio.return_value=2
            screen.grabWindow.return_value.toImage.return_value=QImage(60,60,QImage.Format_RGB32)
            self.assertFalse(t.readRegion(["unit",480,480,30,30]))
            self.assertTrue(t.readRegion(["unit",10,20,30,30]))
            screen.grabWindow.assert_called_once_with(0,10,20,30,30)
            load.assert_called_once()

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
        self.main.openPanel()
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
        self.main.openPanel()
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

    @unittest.skipUnless(os.name=="nt","requires Windows DPAPI")
    def test_account_profile_upgrade(self):
        from clipmini_qt.assistant import Assistant
        from clipmini_qt.ai_profile import Profile
        legacy=self.folder/"portable"
        legacy.mkdir()
        token="dummy-key-for-upgrade"
        url="https://example.invalid/v1/chat/completions"
        Profile(legacy).save(url,"old",token,[(url,"second","second-demo")])
        with patch.dict(os.environ,{"LOCALAPPDATA":str(self.folder)}), patch("clipmini_qt.ai_profile.previous_folder",return_value=legacy):
            ai=Assistant(self.b,account_api=True)
            self.assertTrue(ai.saved)
            self.assertEqual(len(ai.models),2)
            self.assertNotIn(token.encode(),ai.profile.path.read_bytes())
            moved=Profile(self.folder/"new",account=True)
            self.assertEqual(moved.read(),(url,"old",token))
            self.assertEqual(ai.switchModel(1),"")
            self.assertEqual(moved.read()[1],"second")
            self.assertEqual(ai.forget(),"")
            self.assertIsNone(Profile(legacy,account=True).read())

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
        self.main.openPanel()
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

    def test_profiles_and_prompt_library(self):
        ai=self.b.assistant
        self.assertEqual(ai.configure("https://a.invalid/v1","text","first-secret",False),"")
        self.assertTrue(ai.addModel("https://b.invalid","vision","",False))
        self.assertEqual(ai.addModel("https://b.invalid","vision","second-secret",False),"")
        self.assertEqual(ai.model,"vision")
        self.assertNotIn("secret",str(ai.models))
        self.assertTrue(ai.containsKey("first-secret"))
        self.assertEqual(ai.switchModel(0),"")
        self.assertEqual(ai.endpoint,"https://a.invalid/v1/chat/completions")
        self.assertEqual(ai.removeModel(),"")
        self.assertEqual(ai.model,"vision")
        self.assertEqual(ai.savePrompt("回复","礼貌回复并保留订单号"),"")
        self.assertEqual(ai.savePrompt("回复","翻译成西班牙语"),"")
        self.assertEqual(ai.prompts,[dict(name="回复",body="翻译成西班牙语")])
        self.assertTrue(ai.savePrompt("密钥","second-secret"))
        self.assertNotIn("ai_prompts",self.b.work.snapshot())
        self.assertEqual(ai.deletePrompt("回复"),"")
        self.assertFalse(ai.prompts)

    @unittest.skipUnless(os.name=="nt","requires Windows DPAPI")
    def test_profile_upgrade_and_session_isolation(self):
        from clipmini_qt.assistant import Assistant
        from cloud_sync import protect
        ai=self.b.assistant
        record=dict(format="clipmini.ai.1",endpoint="https://a.invalid/v1",model="legacy",key="old-testing-key")
        ai.profile.path.write_bytes(protect(json.dumps(record).encode()))
        restored=Assistant(self.b)
        self.assertEqual(restored.model,"legacy")
        self.assertEqual(restored.addModel("https://b.invalid","vision","second-testing-key",True),"")
        self.assertEqual(restored.addModel("https://c.invalid","temp","session-testing-key",False),"")
        self.assertNotIn(b"session-testing-key",protect(ai.profile.path.read_bytes(),True))
        self.assertEqual(restored.switchModel(1),"")
        again=Assistant(self.b)
        self.assertEqual(len(again.models),2)
        self.assertEqual(again.model,"vision")
        self.assertNotIn(b"second-testing-key",ai.profile.path.read_bytes())
        self.assertEqual(again.removeModel(),"")
        self.assertEqual(Assistant(self.b).model,"legacy")
        self.assertNotIn(b"second-testing-key",protect(ai.profile.path.read_bytes(),True))

    def test_vision_input_and_quick_menu(self):
        from clipmini_qt.vision import prepare
        ai=self.b.assistant
        ai.configure("https://example.invalid/v1","vision","test-only-key",False)
        image=QImage(3000,300,QImage.Format_RGB32)
        image.fill(QColor("red"))
        image.setText("Comment","private marker")
        path=self.folder/"preview.png"
        self.assertTrue(image.save(str(path)))
        data,preview,size=prepare(path)
        self.assertEqual(size,"2560 × 256")
        import base64
        raw=base64.b64decode(data.split(",")[1])
        self.assertNotIn(b"private marker",raw)
        self.assertEqual(QImage.fromData(raw).pixelColor(20,20),QColor("red"))
        ai.vision.file(QUrl.fromLocalFile(str(path)))
        ai.vision.clear()
        for _ in range(8):QTest.qWait(15)
        self.assertFalse(ai.vision.data)
        self.assertFalse(ai.vision.preview)
        self.b.tools.configure(dict(reduce_motion=True,activation="仅点击",pinned=True))
        self.load()
        self.main.openPanel()
        QTest.qWait(150)
        QMetaObject.invokeMethod(self.panel,"foldNow")
        QTest.qWait(80)
        QTest.mouseClick(self.panel,Qt.MouseButton.RightButton,Qt.KeyboardModifier.NoModifier,QPoint(24,15))
        QTest.qWait(170)
        quick=self.panel.findChild(QObject,"aiQuickMenu")
        self.assertTrue(quick.property("visible"))
        QMetaObject.invokeMethod(quick,"close")
        QMetaObject.invokeMethod(self.panel.findChild(QObject,"aiEntry"),"clicked")
        QTest.qWait(60)
        self.panel.findChild(QObject,"floatAiMode").setProperty("currentIndex",11)
        ai.vision.file(QUrl.fromLocalFile(str(path)))
        for _ in range(150):
            if not ai.vision.busy:break
            QTest.qWait(20)
        self.assertTrue(ai.vision.preview)
        self.assertIsNone(ai.network)
        QMetaObject.invokeMethod(self.panel.findChild(QObject,"floatAssistant"),"close")
        QTest.qWait(70)
        self.assertFalse(ai.vision.data)

    def test_stream_decoder_boundaries(self):
        from clipmini_qt.dialogue import Stream
        stream=Stream()
        event=lambda text:("data: "+json.dumps({"choices":[{"delta":{"content":text}}]},ensure_ascii=False)+"\r\n\r\n").encode()
        for byte in b": keep-alive\r\n\r\n"+event("你好")+event("，轻记")+b"data: [DONE]\n\n":
            stream.feed(bytes([byte]))
        stream.feed(b"",True)
        self.assertEqual(stream.answer,"你好，轻记")
        with self.assertRaises(ValueError):Stream().feed(event("断开"),True)
        with self.assertRaises(ValueError):Stream().feed(b"data: bad\n\n",True)
        with self.assertRaises(ValueError):Stream().feed(event("x"*16001),True)

    def test_stream_and_followup(self):
        from PySide6.QtNetwork import QNetworkAccessManager,QNetworkRequest
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        from threading import Thread,Event
        gate=Event()
        calls=[]
        class Server(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.send_header("Content-Type","text/event-stream")
                self.end_headers()
                try:
                    for i,text in enumerate(("你好","，世界")):
                        delta=json.dumps({"choices":[{"delta":{"content":text}}]},ensure_ascii=False)
                        self.wfile.write(("data: "+delta+"\n\n").encode())
                        self.wfile.flush()
                        if i==0:gate.wait(5)
                    self.wfile.write(b'data: {"choices":[],"usage":{"total_tokens":17}}\n\n')
                    self.wfile.write(b"data: [DONE]\n\n")
                except OSError:pass
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(gate.set)
        Thread(target=server.serve_forever,daemon=True).start()
        class Local(QNetworkAccessManager):
            def post(self,req,body):
                req.setUrl(QUrl("http://127.0.0.1:%d/"%server.server_port))
                return super().post(req,body)
        ai=self.b.assistant
        ai.network=Local(ai)
        ai.configure("https://example.invalid","test","dummy-token",False)
        parts=[];result=[]
        ai.partial.connect(parts.append)
        ai.completed.connect(lambda *args:result.append(args))
        def until(check):
            for _ in range(180):
                QTest.qWait(15)
                if check():return
            self.fail("timeout")
        ai.writeText("原始材料","润色","")
        until(lambda:parts)
        self.assertEqual(parts,["你好"])
        self.assertFalse(result)
        self.assertTrue(calls[0]["stream"])
        gate.set()
        until(lambda:result)
        self.assertEqual(result[0][2],"你好，世界")
        self.assertEqual(len(ai.chat.search("原始材料")),1)
        ai.follow("再简短些","手动修订")
        until(lambda:len(result)==2)
        self.assertEqual(calls[1]["messages"][-2:],[
            dict(role="assistant",content="手动修订"),dict(role="user",content="再简短些")])
        self.assertEqual(ai.usage.summary(7)[0]["tokens"],"34")
        records=ai.chat.search("简短")
        self.assertEqual(len(records),1)
        ai.chat.reset()
        self.assertTrue(ai.chat.restore(records[0]["key"]))
        self.assertEqual(len(ai.chat.messages),4)
        self.assertEqual(ai.chat.messages[1]["content"],"手动修订")
        self.assertNotIn("原始材料",str(self.b.tools.payload()))
        self.assertTrue(ai.chat.remove(records[0]["key"]))
        self.assertFalse(ai.chat.search(""))
        gate.clear();parts.clear()
        ai.writeText("停止","摘要","")
        until(lambda:parts)
        ai.cancel();gate.set()
        QTest.qWait(90)
        self.assertFalse(ai.chat.search(""))
        self.assertFalse(ai.busy)
        self.assertEqual(len(result),2)

    @unittest.skipUnless(os.name=="nt","Windows UI Automation")
    def test_uia_client(self):
        from clipmini_qt.selection import automation
        client,api=automation()
        self.assertTrue(client.GetRootElement())
        self.assertTrue(api.IUIAutomationTextPattern)

    @unittest.skipUnless(os.name=="nt","DPAPI")
    def test_encrypted_history_migration(self):
        from clipmini_qt.dialogue import Dialogue
        db=self.store.db
        turns=[dict(role="user",content="private-data"),dict(role="assistant",content="answer")]
        with db:db.execute("INSERT INTO ai_history VALUES(?,?,?,?,?)",("old","2026","摘要","model",json.dumps(turns)))
        chat=Dialogue(self.b)
        kind,model,blob=db.execute("SELECT kind,model,turns FROM ai_history").fetchone()
        self.assertEqual((kind,model),("",""))
        self.assertIsInstance(blob,bytes)
        self.assertNotIn(b"private-data",blob)
        self.assertTrue(chat.restore("old"))
        self.assertEqual(chat.messages,turns)
        with patch("clipmini_qt.dialogue.protect",side_effect=OSError):
            chat.record("对话","model",[],"sensitive","reply")
        self.assertTrue(chat.warning)
        self.assertEqual(len(chat.search("")),1)

    def test_selection_desk_and_usage(self):
        from types import SimpleNamespace
        from clipmini_qt.selection import selected_text
        element=SimpleNamespace(CurrentIsPassword=True,CurrentProcessId=41)
        self.assertFalse(selected_text(element,None,41))
        self.assertFalse(selected_text(element,None,42))
        usage=self.b.assistant.usage
        usage.add("test",None)
        usage.add("test",dict(prompt_tokens=12,completion_tokens=7))
        self.assertEqual(usage.summary(1),[dict(model="test",calls=2,missing=1,tokens="19")])
        self.assertTrue(usage.clear())
        self.assertFalse(usage.summary(0))
        self.b.assistant.configure("https://api.example.invalid","vision","dummy-secret",False)
        self.load()
        self.b.services.selectionReady.emit("Buenos días")
        QTest.qWait(150)
        desk=self.main.findChild(QObject,"deskChat")
        self.assertTrue(desk.isVisible())
        self.assertEqual(self.main.findChild(QObject,"deskAiSource").property("text"),"Buenos días")
        self.assertEqual(self.main.findChild(QObject,"deskAiMode").property("currentIndex"),8)
        self.assertFalse(self.b.assistant.busy)
        desk.close()
        QTest.qWait(100)
        self.assertFalse(self.b.assistant.panelOpen)

    def test_capture_pause_deadline(self):
        self.b.pauseFor(5)
        self.assertTrue(self.b.paused)
        self.assertTrue(self.b.resumeTime)
        reopened=Store(self.store.path,self.folder/"none")
        try:deadline=reopened.data["capture_resume"]
        finally:reopened.close()
        self.b.clipboard.setText("temporary")
        with patch("clipmini_qt.controller.time.time",return_value=deadline):
            self.b.tick()
        self.assertFalse(self.b.paused)
        self.assertNotIn("temporary",self.store.data["history"])
        self.b.clipboard.setText("next")
        self.assertIn("next",self.store.data["history"])
        self.b.pauseCapture()
        self.b.tick()
        self.assertTrue(self.b.paused)
        self.assertFalse(self.b.resumeTime)

    def test_clip_batch_and_find(self):
        values=["SKU A","sku  a","打电话","[图片] x.bmp"]
        self.store.commit(dict(self.store.data,history=values))
        self.assertTrue(self.b.tools.clipsToTasks(values+["stale"]))
        self.assertEqual([t["text"] for t in self.store.data["tasks"]],["SKU A","打电话"])
        self.assertFalse(self.b.tools.clipsToTasks(values))
        self.b.undoAction("tasks")
        self.assertFalse(self.store.data["tasks"])
        self.assertEqual(self.store.data["history"],values)
        self.load()
        field=self.main.findChild(QObject,"mainFind")
        editor=self.main.findChild(QObject,"mainEditor")
        editor.forceActiveFocus()
        editor.setProperty("text","一.[a] 二.[A]")
        QTest.keyClick(self.main,Qt.Key_F,Qt.ControlModifier)
        QTest.qWait(50)
        self.assertTrue(field.property("visible"))
        field.setProperty("text",".[a]")
        self.assertEqual(editor.property("selectedText"),".[a]")
        QTest.keyClick(self.main,Qt.Key_Return)
        self.assertEqual(editor.property("selectedText"),".[A]")
        QTest.keyClick(self.main,Qt.Key_Escape)
        self.assertFalse(field.property("visible"))
        self.b.selectPage("@tasks")
        self.main.findChild(QObject,"mainQuick").setProperty("text","核对报价")
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        button=next(n for n in items(self.main.contentItem()) if n.objectName()=="mainQuickDue2")
        QMetaObject.invokeMethod(button,"clicked")
        self.assertTrue(self.b.tasks[0]["clock"])
        QTest.keyClick(self.main,Qt.Key_F,Qt.ControlModifier)
        field.setProperty("text","其他")
        self.assertEqual(self.main.findChild(QObject,"mainTasks").property("count"),0)
        field.setProperty("text","核对 报价")
        self.assertEqual(self.main.findChild(QObject,"mainTasks").property("count"),1)

    def test_archive_restart_undo_and_deleted_task(self):
        b=self.b
        b.editNote("重要版本\n尺寸")
        self.assertTrue(b.flush())
        b.editNote("")
        self.assertTrue(b.flush())
        item=b.tools.versions("重要")[0]
        self.assertEqual(item["kind"],"已清空记录")
        db=Store(self.store.path,self.folder/"none")
        try:self.assertEqual(db.db.execute("SELECT count(*) FROM recovery").fetchone()[0],1)
        finally:db.close()
        b.editNote("现有内容")
        self.assertTrue(b.tools.recover(item["uid"]))
        self.assertEqual(b.noteText,"现有内容\n重要版本\n尺寸")
        self.assertTrue(b.tools.purgeVersion(item["uid"]))
        self.assertFalse(b.tools.versionText(item["uid"]))
        b.selectPage("@tasks")
        b.saveTask("","回收测试","2030-04-01","09:30",15)
        old=b.tasks[0]["id"]
        b.deleteTask(old)
        self.assertTrue(b.tools.recover(b.tools.versions("回收测试")[0]["uid"]))
        self.assertNotEqual(b.tasks[0]["id"],old)
        self.assertEqual(b.tasks[0]["lead"],15)
        self.assertNotIn("recovery",b.work.snapshot())

    def test_archive_rollback_and_conflict_backup(self):
        self.b.work.write("前一版")
        self.store.db.execute("CREATE TRIGGER refuse BEFORE INSERT ON fields WHEN new.name='notes' BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.b.work.write("")
        self.assertFalse(self.b.tools.versions(""))
        self.store.db.execute("DROP TRIGGER refuse")
        self.b.apply_cloud(dict(notes=[],tasks=[]),True,1)
        self.assertEqual(len(list(self.b.tools.folder.glob("lenny-*.json"))),1)
        self.assertTrue(self.b.tools.versions("前一版"))

    def test_repeat_until_read(self):
        self.b.selectPage("@tasks")
        self.b.tools.configure({"nag_minutes":5})
        self.b.saveTask("","核价","2020-01-01","11:00",0)
        calls=[]
        self.b.notification.connect(lambda *args:calls.append(args))
        self.b.tick()
        row=self.b.inbox[0]
        with patch("clipmini_qt.controller.datetime",wraps=datetime) as clock:
            for minutes in [1,4,5,6]:
                clock.now.return_value=datetime.now()+timedelta(minutes=minutes)
                self.b.tick()
            self.assertEqual(len(calls),2)
            self.b.acknowledge(row["id"],row["stamp"])
            clock.now.return_value=datetime.now()+timedelta(minutes=20)
            self.b.tick()
            self.assertEqual(len(calls),2)

    def test_clip_classification_and_markdown(self):
        from clipmini_qt.clip_rules import classify,sensitive
        self.assertEqual(classify("a@example.com"),"邮箱")
        self.assertEqual(classify("+56 912345678"),"电话")
        self.assertEqual(classify("#abc123"),"色值")
        self.assertTrue(sensitive("密码：fake-pass"))
        self.assertFalse(sensitive("库存 123456 件"))
        self.b.clipboard.setText("验证码为 146832")
        self.assertNotIn("验证码为 146832",self.store.data["history"])
        self.b.clipboard.setText("a@example.com")
        self.b.pinClip("a@example.com")
        self.b.tools.tag("clip","a@example.com","客户,智利")
        self.load()
        self.main.setProperty("section","clips")
        choices=self.main.findChild(QObject,"clipKind")
        self.assertEqual(choices.property("count"),11)
        choices.setProperty("currentIndex",9)
        self.assertEqual(choices.property("currentText"),"置顶 · 客户")
        html=self.b.tools.markdown("# 标题\n![fake](https://example.invalid/x)\n<img src='x'>")
        self.assertNotIn("<img",html)
        self.assertIn("标题",html)

    def test_queue_shortcut_and_change_of_focus(self):
        from unittest.mock import MagicMock
        s=self.b.services
        user=MagicMock()
        user.GetAsyncKeyState.return_value=0
        self.store.commit(dict(self.store.data,history=["alpha","beta"]))
        with patch("clipmini_qt.platform_services.WIN",True),patch.object(s,"started",True), \
             patch("clipmini_qt.platform_services.ctypes.windll",create=True) as dll, \
             patch("clipmini_qt.selection.foreground") as foreground:
            dll.user32=user
            try:
                self.assertFalse(s.startQueue(["stale"]))
                self.assertTrue(s.startQueue(["beta","alpha"]))
                foreground.return_value=(9876,4567)
                s.advanceQueue()
                foreground.return_value=(9797,4567)
                s.sendNext()
                self.assertEqual(s.queueSize,2)
                user.keybd_event.assert_not_called()
                s.advanceQueue()
                s.sendNext()
                self.assertEqual(self.b.clipboard.text(),"beta")
                self.assertEqual(s.queueSize,1)
                self.assertEqual(user.keybd_event.call_count,4)
                s.advanceQueue()
                s.sendNext()
                self.assertEqual(self.b.clipboard.text(),"alpha")
                self.assertEqual(s.queueSize,0)
                user.UnregisterHotKey.assert_called_once()
            finally:s.stopQueue()

    def test_quick_time_and_commands(self):
        from clipmini_qt.quick_time import parse
        now=datetime(2026,12,31,23,45)
        self.assertEqual(parse("明天下午三点提醒我开会，提前十分钟",now),
                         dict(text="开会",due="2027-01-01",clock="15:00",lead=10))
        self.assertEqual(parse("半小时后发货",now)["clock"],"00:15")
        self.assertEqual(parse("下周一早上九点半签收",now)["due"],"2027-01-04")
        for text in ("明天25:50开会","2026-02-30 12:00测试","三点建议","核对数量"):
            self.assertFalse(parse(text,now))
        self.load()
        self.b.services.commandRequested.emit()
        QTest.qWait(160)
        self.assertTrue(self.main.findChild(QObject,"commands").property("visible"))
        QTest.keyClick(self.main,Qt.Key_Down)
        QTest.keyClick(self.main,Qt.Key_Return)
        QTest.qWait(120)
        self.assertEqual(self.b.pageId,"@tasks")
        quick=self.main.findChild(QObject,"mainQuick")
        quick.setProperty("text","明天下午三点提醒我开会，提前十分钟")
        self.assertTrue(self.main.findChild(QObject,"mainSmart").property("visible"))
        QMetaObject.invokeMethod(quick,"accepted")
        row=self.b.tasks[0]
        self.assertEqual((row["text"],row["clock"],row["lead"]),("开会","15:00",10))

    def test_link_navigation_and_tags(self):
        b=self.b
        b.editNote("📌 第一行\n第二行");b.flush()
        first,second=b.work.rows()
        self.assertEqual(b.tools.noteOffset(second["id"]),7)
        b.tools.tag("note",second["id"],"#报价，报价, 智利")
        self.assertEqual(b.work.rows()[1]["tags"],["报价","智利"])
        b.newPage("notes","物流")
        b.editNote("跟单");b.flush()
        key=b.work.rows()[0]["id"]
        self.assertTrue(b.tools.linkNotes(key,second["id"],True))
        self.assertEqual(b.tools.relations(key,False,"#智利")[0]["id"],second["id"])
        self.assertEqual(b.tools.relations(second["id"],False,"物流")[0]["id"],key)
        self.assertNotIn("note_links",b.work.snapshot())
        self.assertTrue(b.tools.linkNotes(second["id"],key,False))
        self.assertFalse(b.tools.relations(key,False,""))

    def test_image_crop_annotation_and_copy(self):
        image=QImage(400,240,QImage.Format_RGB32)
        image.fill(QColor("white"))
        self.b.clipboard.setImage(image)
        key=self.b.clips[0]["text"]
        target=self.folder/"proof.png"
        marks=[dict(tool="方框",color="#ff0000",pen=.01,x1=.3,y1=.3,x2=.6,y2=.6),
               dict(tool="箭头",color="#ff0000",pen=.01,x1=.35,y1=.35,x2=.45,y2=.45),
               dict(tool="裁剪",x1=.75,y1=.75,x2=.25,y2=.25)]
        self.assertIn("PNG",self.b.tools.editPicture(key,marks,QUrl.fromLocalFile(str(target))))
        result=QImage(str(target))
        self.assertEqual((result.width(),result.height()),(200,120))
        self.assertEqual(result.pixelColor(20,35).name(),"#ff0000")
        self.assertEqual(QImage(str(self.b.image_path(key))).pixelColor(120,95).name(),"#ffffff")
        self.assertIn("已复制",self.b.tools.editPicture(key,marks,QUrl()))
        self.assertEqual(self.b.clipboard.image().size(),result.size())

    @unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM")=="offscreen","synthetic desktop")
    def test_free_drag_then_fold(self):
        self.b.tools.configure(dict(pinned=True,reduce_motion=True,edge="right",width=380,height=510))
        self.load()
        self.main.openPanel()
        QTest.qWait(120)
        w=self.panel
        dest=w.screen().availableGeometry().center()-QPoint(w.width()//2,w.height()//2)
        handle=w.findChild(QObject,"dockHandle")
        start=handle.mapToScene(QPoint(9,12)).toPoint()
        delta=dest-w.position()
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(w,start+delta,delay=30)
        QTest.qWait(60)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,start)
        QTest.qWait(50)
        self.assertTrue(w.property("free"))
        self.assertEqual(w.position(),dest)
        grip=w.findChild(QObject,"resizeGrip")
        point=grip.mapToScene(QPoint(12,12)).toPoint()
        mouse=w.findChild(QObject,"resizeArea")
        QTest.qWait(520)
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,point)
        self.assertTrue(mouse.property("active"),(point,w.size(),grip.property("visible")))
        for dx in (6,12,18,24):
            QTest.mouseMove(w,point+QPoint(dx,round(dx*13/24)),delay=30)
            QTest.qWait(25)
        QTest.qWait(60)
        self.assertEqual(w.width(),404,(w.position(),w.size(),mouse.property("active"),mouse.property("previewW")))
        self.assertEqual(w.height(),523)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,point+QPoint(24,13))
        self.assertEqual(w.width(),404)
        QMetaObject.invokeMethod(w,"foldNow")
        self.assertFalse(w.property("free"))
        self.assertEqual(w.width(),58)

    def test_lane_repeat_and_timeline(self):
        b=self.b
        b.editNote("当天记录")
        b.selectPage("@tasks")
        day=b.dateOffset(0)
        b.saveTask("","每日校对",day,"16:30",20)
        key=b.tasks[0]["id"]
        b.tools.details(key,"高","每天",[dict(id="step",text="核验",done=False)])
        self.assertTrue(b.tools.moveLane(key,1))
        self.assertEqual((b.tasks[0]["due"],b.tasks[0]["lead"]),(b.dateOffset(1),20))
        self.assertTrue(b.tools.moveLane(key,0))
        self.assertTrue(b.tools.moveLane(key,2))
        self.assertEqual(len(b.tasks),2)
        self.assertEqual({r["kind"] for r in b.tools.timeline(day)},{"记录","已完成"})
        b.undoAction("tasks")
        self.assertEqual(len(b.tasks),1)
        self.assertFalse(b.tasks[0]["completed"])
        self.assertEqual({r["kind"] for r in b.tools.timeline(day)},{"记录","待办"})

    def test_capture_transaction_isolated(self):
        b=self.b
        b.editNote("待保存")
        self.store.commit(dict(self.store.data,history=[str(i) for i in range(200)],clip_tags={"199":["old"]}))
        self.store.db.execute("CREATE TRIGGER stop_tags BEFORE INSERT ON fields WHEN new.name='clip_tags' BEGIN SELECT RAISE(ABORT,'stop'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.capture("new")
        self.assertEqual(self.store.data["history"][0],"0")
        self.assertEqual(json.loads(self.store.db.execute("SELECT body FROM fields WHERE name='history'").fetchone()[0])[0],"0")
        self.store.db.execute("DROP TRIGGER stop_tags")
        with patch("clipmini_qt.store.validate",side_effect=AssertionError()):
            self.assertTrue(self.store.capture("new"))
        self.assertTrue(b.flush())
        self.assertEqual(len(self.store.data["history"]),200)
        self.assertEqual(self.store.data["clip_tags"],{})
        self.assertEqual(b.work.note_text(),"待保存")

    def test_native_clip_sequence_only_suppresses_our_own_notification(self):
        from unittest.mock import patch
        b=self.b
        b.ignoreNativeClipboard(87)
        with patch("clipmini_qt.clip_target.clipboard_sequence",return_value=87):
            b.clipboard.setText("仅合成自身写入")
        self.assertNotIn("仅合成自身写入",b.work.data["history"])
        with patch("clipmini_qt.clip_target.clipboard_sequence",return_value=88):
            b.clipboard.setText("合成外部新复制")
        self.assertEqual(b.work.data["history"][0],"合成外部新复制")
        self.assertIsNone(b._native_clip_sequence)

    def test_large_clip_projection_keeps_full_value_without_unrelated_model_reset(self):
        from PySide6.QtTest import QSignalSpy
        b=self.b
        value="中文合成 " * 2400+"不可隐藏尾部标记"
        b.clipboard.setText(value)
        b.selectPage("@tasks");b.saveTask("","任务","","",0)
        clips=QSignalSpy(b.clipsChanged);tasks=QSignalSpy(b.tasksChanged)
        b.clipboard.setText("第二条合成内容")
        self.assertEqual(clips.count(),1);self.assertEqual(tasks.count(),0)
        # Search the exact tail beyond the UI's short visual summary.
        self.assertEqual(b.searchClipPositions("不可隐藏尾部标记"),[1])
        self.assertEqual(b.clips[1]["text"],value)
        b.toggleTask(b.tasks[0]["id"])
        self.assertEqual(clips.count(),1);self.assertEqual(tasks.count(),1)

    def test_quick_panel_actual_row_click_retries_native_lock_and_dispatches_once(self):
        # Exercise the genuine QML row, timer, no-activate transaction and
        # close/feedback lifecycle on the available Qt host. Only Win32
        # boundary functions are mocked on non-Windows test hosts.
        from unittest.mock import patch,MagicMock
        from clipmini_qt import clip_target as native,clip_paste,platform_services as platform
        from contextlib import ExitStack
        b=self.b
        value="合成中文\t列2\n第二行🙂"
        b.clipboard.setText(value)
        b.tools.configure(dict(clip_pinned=False,reduce_motion=True))
        self.load();self.main.show();QTest.qWait(80)
        b.services.clipRequested.emit();QTest.qWait(120)
        panel=self.main.property("clipboardPanel")
        self.assertTrue(panel.isVisible())
        b.services.clipOrigin=native.Target(901,902,903,904)
        seq=[10];attempts=[0]
        def put(v,owner,expected):
            self.assertEqual(v,value);self.assertEqual(expected,10)
            attempts[0]+=1
            if attempts[0]<3:return "busy",None
            seq[0]=12;return "ready",12
        with ExitStack() as stack:
            stack.enter_context(patch.object(platform,"WIN",True))
            dll=MagicMock();dll.user32.GetAsyncKeyState.return_value=0
            stack.enter_context(patch.object(platform.ctypes,"windll",dll,create=True))
            stack.enter_context(patch.object(platform.QGuiApplication,"platformName",return_value="windows"))
            stack.enter_context(patch.object(native,"target_state",return_value="ready"))
            stack.enter_context(patch.object(native,"physical_keys_held",return_value=False))
            stack.enter_context(patch.object(native,"clipboard_sequence",side_effect=lambda:seq[0]))
            stack.enter_context(patch.object(native,"clipboard_owner",return_value=b.services.clipHandle))
            stack.enter_context(patch.object(native,"put_unicode_text",side_effect=put))
            stack.enter_context(patch.object(native,"probe_unicode_text",side_effect=["busy","ready"]))
            dispatched=stack.enter_context(patch.object(clip_paste,"paste_keys",return_value=True))
            row=self.visual(panel,"quickClip0")
            QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,row.mapToScene(QPoint(85,round(row.height()/2))).toPoint())
            QTest.qWait(300)
            self.assertFalse(panel.isVisible(),panel.property("feedback"))
            self.assertEqual(attempts[0],3);dispatched.assert_called_once_with("standard")
        b._native_clip_sequence=None;b._native_clip_owner=None

    def test_automatic_backup_worker_preserves_snapshot_and_does_not_block_ui(self):
        import threading
        from unittest.mock import patch
        from pathlib import Path
        import productivity
        b=self.b;b.editNote("原合成记录");b.flush()
        started=threading.Event();release=threading.Event()
        real=productivity.write_backup
        def slow(folder,data,*args,**kwargs):
            started.set()
            if not release.wait(3):raise TimeoutError()
            return real(folder,data,*args,**kwargs)
        with patch("productivity.write_backup",side_effect=slow):
            try:
                b.tools.scheduleAutomatic()
                self.assertTrue(started.wait(1))
                self.assertTrue(b.tools._automatic_busy)
                b.editNote("新合成记录");b.flush()
                self.assertEqual(b.noteText,"新合成记录")
            finally:release.set()
            for _ in range(100):
                if not b.tools._automatic_busy:break
                QTest.qWait(20)
            self.assertFalse(b.tools._automatic_busy)
        path=next(b.tools.folder.glob("lenny-*.json"))
        result=productivity.read_backup(path)
        self.assertEqual(result["journal"]["notes"][0]["text"],"原合成记录")
        self.assertNotIn("history",result)

    def test_retry_note_undo_after_disk_failure(self):
        self.b.work.write("初稿")
        self.b.work.write("修订")
        with patch.object(self.store,"commit",side_effect=sqlite3.OperationalError()):
            with self.assertRaises(sqlite3.OperationalError):self.b.work.undo()
        self.assertEqual(self.b.work.note_text(),"修订")
        self.b.work.undo()
        self.assertEqual(self.b.work.note_text(),"初稿")

    def test_modes_and_frame_close(self):
        self.b.tools.configure(dict(reduce_motion=True,pinned=False))
        self.load()
        self.assertTrue(self.main.flags() & Qt.FramelessWindowHint)
        self.b.editNote("切换时保留")
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        by_name={x.objectName():x for x in items(self.main.contentItem()) if x.objectName()}
        close,mini,maximize=(by_name["windowControl"+str(i)] for i in range(3))
        picker=by_name["mainSpacePicker"]
        drag=by_name["mainTitleDrag"]
        def left(item):
            return item.mapToScene(QPoint(0,0)).x()
        self.assertLess(left(picker), 25)
        self.assertLessEqual(left(picker)+picker.width(),left(drag))
        self.assertLessEqual(left(drag)+drag.width(),left(mini))
        self.assertLess(left(mini),left(maximize))
        self.assertLess(left(maximize),left(close))
        self.assertLess(self.main.width()-left(close),45)
        for button,state in ((maximize,Qt.WindowMaximized),(maximize,Qt.WindowNoState),(mini,Qt.WindowMinimized)):
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,button.mapToScene(QPoint(8,9)).toPoint())
            QTest.qWait(80)
            self.assertEqual(self.main.windowState(),state)
        self.main.showNormal()
        QTest.qWait(100)
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,close.mapToScene(QPoint(8,9)).toPoint())
        QTest.qWait(130)
        w=self.panel
        self.assertTrue(w.isVisible())
        self.assertFalse(w.property("expanded"))
        w.showPanel()
        for mode in ("miniMode","normalMode"):
            QMetaObject.invokeMethod(w.findChild(QObject,mode),"triggered")
            QTest.qWait(50)
            self.assertEqual(w.property("mini"),mode=="miniMode")
            self.assertFalse(w.property("pinned"))
            self.assertEqual(self.b.work.note_text(),"切换时保留")
            if mode=="miniMode":self.assertEqual(w.height(),302)
        QMetaObject.invokeMethod(w.findChild(QObject,"pinMode"),"triggered")
        self.assertTrue(w.property("pinned"));self.assertTrue(self.b.tools.prefs["pinned"])
        QMetaObject.invokeMethod(w.findChild(QObject,"pinMode"),"triggered")
        self.assertFalse(self.b.tools.prefs["pinned"])

    def test_drag_note_gutter_to_exact_slot(self):
        self.b.editNote("第一条\n第二条\n第三条")
        self.b.flush()
        self.load()
        self.main.show()
        QTest.qWait(280)
        field=self.visual(self.main,"mainEditor")
        marks=field.property("marks").toVariant()
        def gutter(i):
            return field.mapToScene(QPoint(12,int(marks[i]["top"]+6))).toPoint()
        # A gutter or body drag no longer takes over native text selection.
        p,q=gutter(0),gutter(2)
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p)
        QTest.qWait(400);QTest.mouseMove(self.main,q,delay=25)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,q);QTest.qWait(150)
        self.assertEqual(self.b.noteText,"第一条\n第二条\n第三条")
        def handle(i):
            g=self.visual(self.main,"noteActionGrip%d"%(i+1));return g.mapToScene(QPoint(12,int(g.height()/2))).toPoint()
        p,q=handle(0),handle(2)
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p)
        QTest.qWait(420)
        self.assertTrue(field.property("arranging"))
        QTest.mouseMove(self.main,p+QPoint(0,9),delay=18)
        QTest.mouseMove(self.main,q,delay=22)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,q)
        QTest.qWait(280)
        self.assertEqual(self.b.noteText,"第二条\n第三条\n第一条")
        self.assertEqual(self.b.tools.placementNotes()[-1]["title"],"第一条")

    def test_direct_task_grips_both_windows(self):
        b=self.b
        b.selectPage("@tasks")
        for name in ("上午","中午","晚上"):self.assertTrue(b.saveTask("",name,"","",0))
        b.tools.configure(dict(pinned=True,display_mode=1))
        self.load()
        self.main.show()
        QTest.qWait(320)
        def move(w,prefix):
            first,second=[t["id"] for t in b.tasks[:2]]
            start=self.visual(w,prefix+first).mapToScene(QPoint(12,14)).toPoint()
            end=self.visual(w,prefix+second).mapToScene(QPoint(12,14)).toPoint()
            # No accidental reorder when moving before the hold threshold.
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start)
            QTest.mouseMove(w,end,delay=25);QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end);QTest.qWait(160)
            self.assertEqual(b.tasks[0]["id"],first)
            QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,start);QTest.qWait(220)
            tray=self.visual(w,"task"+first+"Tray")
            card=tray.parentItem();self.assertAlmostEqual(tray.width(),card.width(),delta=.01)
            self.assertAlmostEqual(tray.x(),0.,delta=.5)
            close=self.visual(w,"task"+first+"Close")
            QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,close.mapToScene(QPoint(12,10)).toPoint());QTest.qWait(220)
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start)
            QTest.qWait(420)
            self.assertFalse(b.desktopPins.dragging)
            QTest.mouseMove(w,end,delay=25)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end)
            QTest.qWait(270)
            self.assertEqual(b.tasks[0]["id"],second)
            self.assertFalse(b.desktopPins.cards)
            self.assertTrue(all(not t["completed"] for t in b.tasks))
        move(self.main,"taskActionGrip")
        self.main.openPanel()
        QTest.qWait(350)
        move(self.panel,"miniTaskActionGrip")
        self.assertEqual([r["text"] for r in b.tasks],["上午","中午","晚上"])

    def test_note_grips_kept_across_navigation(self):
        self.b.editNote("保留测试第一条\n第二条\n第三条");self.b.flush()
        self.b.tools.configure(dict(reduce_motion=True));self.load();self.main.show();QTest.qWait(180)
        first=self.visual(self.main,"noteActionGrip1")
        for _ in range(3):
            self.main.setProperty("section","clips");QTest.qWait(60)
            self.main.setProperty("section","workspace");QTest.qWait(130)
            self.assertIs(self.visual(self.main,"noteActionGrip1"),first,"stable unchanged visible note delegate")
        self.assertEqual(self.b.noteText,"保留测试第一条\n第二条\n第三条")

    def test_minibulk_document_real_layout_edit_and_reopen(self):
        # A shortcut must not appear fast merely because the document was
        # left in a disabled Qt layout. Validate actual wrap geometry, tail,
        # native keyboard edits and the shared main/mini persisted document.
        b=self.b
        text="\n".join("长文合成 %03d "%i+"清晰换行和正文完整 "*30 for i in range(180))
        self.assertGreater(len(text),12000)
        b.editNote(text);b.flush()
        b.tools.configure(dict(reduce_motion=True,pinned=True,display_mode=1))
        self.load();self.main.show();QTest.qWait(150)
        self.main.openPanel();QTest.qWait(450)
        self.assertTrue(self.panel.isVisible())
        ed=self.visual(self.panel,"floatingEditor")
        self.assertEqual(ed.property("text"),text)
        self.assertGreater(ed.property("lineCount"),180)
        first=ed.positionToRectangle(0)
        last=ed.positionToRectangle(len(text)-1)
        self.assertGreater(last.y(),first.y()+180*12)
        self.assertGreater(ed.property("contentHeight"),last.y())
        ed.forceActiveFocus()
        QTest.keyClick(self.panel,Qt.Key_End,Qt.ControlModifier)
        QTest.keyClick(self.panel,Qt.Key_X)
        QTest.qWait(130)
        self.assertEqual(b.noteText,text+"x")
        b.flush()
        self.main.restoreMain();QTest.qWait(180)
        self.assertEqual(self.visual(self.main,"mainEditor").property("text"),text+"x")
        self.main.openPanel();QTest.qWait(150)
        ed=self.visual(self.panel,"floatingEditor")
        self.assertEqual(ed.property("text"),text+"x")
        self.assertGreater(ed.property("lineCount"),180)
        b.tools.configure(dict(mini_size=min(28,b.tools.prefs["mini_size"]+2)))
        QTest.qWait(200)
        self.assertGreater(ed.positionToRectangle(len(text)).y(),first.y()+180*12)
        self.assertEqual(ed.property("text"),text+"x")

    def test_navigation_hidden_focus_and_note_retention(self):
        b=self.b
        text="\n".join("合成长行 %03d "%i+"不会消失的记录 "*12 for i in range(80))
        b.editNote(text);b.flush()
        b.selectPage("@tasks")
        for i in range(8):self.assertTrue(b.saveTask("","合成待办 "+str(i),"","",0))
        b.selectPage("")
        b.tools.configure(dict(pinned=True,display_mode=1,reduce_motion=True))
        self.load();self.main.show();QTest.qWait(120)
        field=self.visual(self.main,"mainEditor")
        self.assertFalse(self.main.findChildren(QObject,"focusPanel"),"closed optional focus screens must not be allocated")
        def count(p):return len(p.property("taskOptions").toVariant())
        def side(n):
            v=self.visual(self.main,"sideNav"+str(n))
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,v.mapToScene(QPointF(v.width()/2,v.height()/2)).toPoint())
            QTest.qWait(100)
        field.setProperty("cursorPosition",12)
        side(1);self.assertEqual(b.kind,"tasks")
        self.assertEqual(field.property("text"),text)
        self.assertFalse(self.main.findChildren(QObject,"focusPanel"))
        side(0);self.assertEqual(b.noteText,text)
        self.assertEqual(field.property("text"),text)
        self.assertEqual(field.property("cursorPosition"),12)
        # Actual focus entry is now lazy: call the same begin() endpoint as
        # the row's focus action, not a precreated hidden FocusPanel.
        surface=self.main.findChild(QObject,"mainFocusSurface")
        surface.begin(b.work.data["tasks"][0]["id"]);QTest.qWait(80)
        panel=self.main.findChild(QObject,"focusPanel")
        self.assertIsNotNone(panel);self.assertEqual(count(panel),9)
        self.assertTrue(b.selectPage("@tasks"))
        self.assertTrue(b.saveTask("","新加入的待办","","",0));QTest.qWait(60)
        self.assertEqual(count(panel),10)
        panel.close();QTest.qWait(100)
        self.assertEqual(count(panel),1)
        side(0);self.assertEqual(field.property("text"),text)
        self.main.openPanel();QTest.qWait(180)
        mini=self.visual(self.panel,"floatingEditor")
        mini.forceActiveFocus();mini.setProperty("text",text+"\n迷你同步");b.flush()
        self.main.restoreMain();QTest.qWait(180)
        self.assertEqual(self.visual(self.main,"mainEditor").property("text"),text+"\n迷你同步")

    def test_recovery_excerpt_cache_remains_fresh(self):
        b=self.b
        b.editNote("首个历史版本 需要完整查询的结尾");b.flush()
        b.editNote("第二个版本");b.flush()
        first=b.tools.versions("")
        self.assertTrue(first)
        self.assertEqual(first,b.tools.versions(""))
        uid=first[0]["uid"]
        self.assertIn(uid,[r["uid"] for r in b.tools.versions("完整查询")])
        self.assertTrue(b.tools.purgeVersion(uid))
        self.assertNotIn(uid,[r["uid"] for r in b.tools.versions("")])
        self.assertNotIn(uid,b.tools._recovery_excerpts)
        b.editNote("第三");b.flush()
        self.assertTrue(b.tools.versions(""))
        self.assertTrue(all(r["excerpt"] for r in b.tools.versions("")))

    def test_rail_exact_full_width_across_sizing(self):
        b=self.b;b.selectPage("@tasks")
        for title in ("主窗和迷你等宽验收","第二条合成任务","第三条合成任务"):
            self.assertTrue(b.saveTask("",title,"","",0))
        first=b.tasks[0]["id"]
        b.tools.configure(dict(reduce_motion=True,pinned=True,display_mode=1))
        self.load();self.main.show();QTest.qWait(160)
        def verify(window,prefix):
            grip=self.visual(window,prefix+first)
            QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,grip.mapToScene(QPoint(12,14)).toPoint());QTest.qWait(90)
            tray=self.visual(window,"task"+first+"Tray");rail=tray.parentItem();card=rail.parentItem()
            self.assertAlmostEqual(tray.width(),card.width(),delta=.01)
            self.assertAlmostEqual(tray.x(),0,delta=.01)
            self.assertAlmostEqual(tray.mapToScene(QPoint(0,0)).x(),card.mapToScene(QPoint(0,0)).x(),delta=.01)
            self.assertAlmostEqual(tray.mapToScene(QPointF(tray.width(),0)).x(),card.mapToScene(QPointF(card.width(),0)).x(),delta=.01)
            return tray
        for theme,zoom,width in (("浅色",70,650),("深色",110,830),("杏茶",140,1000)):
            b.tools.configure(dict(appearance=theme));b.tools.setSectionZoom("tasks",zoom);self.main.resize(width,660);QTest.qWait(150)
            tray=verify(self.main,"taskActionGrip")
            self.main.resize(width+30,660);QTest.qWait(90)
            self.assertAlmostEqual(tray.width(),tray.parentItem().parentItem().width(),delta=.01)
            self.assertAlmostEqual(tray.x(),0,delta=.01)
            close=self.visual(self.main,"task"+first+"Close")
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,close.mapToScene(QPoint(12,10)).toPoint());QTest.qWait(100)
        b.tools.setSectionZoom("tasks",100);self.main.openPanel();QTest.qWait(220)
        for zoom in (70,100,130):
            b.tools.setSectionZoom("mini-tasks",zoom);QTest.qWait(100)
            tray=verify(self.panel,"miniTaskActionGrip")
            close=self.visual(self.panel,"task"+first+"Close")
            QTest.mouseClick(self.panel,Qt.LeftButton,Qt.NoModifier,close.mapToScene(QPoint(12,10)).toPoint());QTest.qWait(100)
        self.assertTrue(all(not t["completed"] for t in b.tasks))

    def test_content_board_coordinates_and_pages(self):
        self.b.tools.configure(dict(pinned=True,display_mode=1))
        self.b.editNote("第一条文本内容\n另一条")
        self.b.flush()
        self.store.capture("剪贴内容",[])
        self.b.notebook.put(dict(title="灵感",body="创意"))
        self.b.notebook.put(dict(title="笔记",body="备忘",book=True))
        self.load()
        self.main.show()
        QTest.qWait(250)
        def click(w,key):
            obj=self.visual(w,key)
            QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,obj.mapToScene(QPoint(12,12)).toPoint())
            QTest.qWait(170)
        def open_layout(w,key):
            click(w,"mainTools" if key=="layoutMain" else "switchMode")
            click(w,key)
        def drag(w,key):
            open_layout(w,key)
            tile=self.visual(w,"placedCard0")
            x,y=tile.x(),tile.y()
            p=tile.mapToScene(QPoint(28,28)).toPoint()
            dest=p+QPoint(62,47)
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,p)
            QTest.mouseMove(w,dest,delay=40)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,dest)
            QTest.qWait(120)
            self.assertAlmostEqual(tile.x(),x+62,delta=3)
            self.assertAlmostEqual(tile.y(),y+47,delta=3)
            click(w,"returnBoard")
            open_layout(w,key)
            tile=self.visual(w,"placedCard0")
            self.assertAlmostEqual(tile.x(),x+62,delta=3)
            self.assertAlmostEqual(tile.y(),y+47,delta=3)
            click(w,"returnBoard")
        drag(self.main,"layoutMain")
        self.assertEqual(self.b.noteText,"第一条文本内容\n另一条")
        for section in ("clips","每日回顾","灵机一动","备忘录"):
            self.main.setProperty("section",section)
            QTest.qWait(180)
            open_layout(self.main,"layoutMain")
            self.visual(self.main,"placedCard0")
            click(self.main,"returnBoard")
        self.main.setProperty("section","workspace")
        self.main.openPanel()
        QTest.qWait(340)
        drag(self.panel,"layoutMini")
        self.assertEqual(self.b.noteText,"第一条文本内容\n另一条")
        from sqlite3 import connect
        from contextlib import closing
        with closing(connect(self.folder/"store.sqlite")) as db:
            locations=db.execute("select scope,layout from local_placement").fetchall()
        self.assertGreaterEqual(len(locations),2)
        self.assertNotIn("第一条文本内容",str(locations))

    def test_task_hold_sort(self):
        self.b.selectPage("@tasks")
        for name in ("甲","乙","丙"):self.b.saveTask("",name,"","",0)
        self.load()
        self.main.show()
        QTest.qWait(350)
        items=self.visual(self.main,"mainTasks")
        first,second=[t["id"] for t in self.b.tasks[:2]]
        def center(key):
            return self.visual(self.main,"completeTask"+key).mapToScene(QPoint(110,14)).toPoint()
        p,q=center(first),center(second)
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p)
        QTest.qWait(450)
        QTest.mouseMove(self.main,q,delay=25)
        QTest.qWait(190)
        self.assertEqual(center(second).y(),q.y())
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,q);QTest.qWait(150)
        self.assertEqual(self.b.tasks[0]["id"],first)
        def grip(key):return self.visual(self.main,"taskActionGrip"+key).mapToScene(QPoint(12,14)).toPoint()
        p,q=grip(first),grip(second)
        before=center(second).y()
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p);QTest.qWait(420)
        QTest.mouseMove(self.main,q,delay=25);QTest.qWait(190)
        self.assertLess(center(second).y(),before-10)
        self.assertEqual(self.b.tasks[0]["id"],first)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,q)
        QTest.qWait(300)
        self.assertEqual(self.b.tasks[0]["id"],second)

    def test_full_record_swipe_and_lift(self):
        body="整条记录支持正文选择和独立操作把手"*3+"\n第二条\n第三条"
        self.b.editNote(body)
        self.b.flush()
        self.b.tools.configure(dict(display_mode=1,pinned=True,mini_numbers=False))
        self.load()
        self.main.openPanel()
        QTest.qWait(300)
        w=self.panel
        editor=w.findChild(QObject,"floatingEditor")
        marks=editor.property("marks").toVariant()
        a,b=marks[:2]
        self.assertGreater(a["span"],a["h"])
        start=editor.mapToScene(QPoint(156,int(a["top"]+a["span"]-7))).toPoint()
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start)
        for dx in (10,28,54,87):
            QTest.mouseMove(w,start-QPoint(dx,0),delay=18)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,start-QPoint(87,0))
        QTest.qWait(220)
        self.assertIsNone(editor.property("activeRail"),"body drag must not reveal row actions")
        self.assertTrue(editor.property("selectedText"),"normal long-text selection is preserved")
        grip=self.visual(w,"noteActionGrip1")
        at=grip.mapToScene(QPoint(int(grip.width()/2),int(grip.height()/2))).toPoint()
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,at)
        for dx in (15,38,62,88):QTest.mouseMove(w,at-QPoint(dx,0),delay=20)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,at-QPoint(88,0))
        QTest.qWait(300)
        # Approved A: a quick swipe on the left bookmark must not sort or
        # reveal; single-click opens the full menu, then hold-to-sort remains.
        self.assertIsNone(editor.property("activeRail"))
        QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,at);QTest.qWait(160)
        self.assertTrue(grip.parentItem().property("menuOpen"))
        QTest.keyClick(w,Qt.Key_Escape);QTest.qWait(140)
        self.assertEqual(self.b.noteText,body)
        g=self.visual(w,"noteActionGrip2");p=g.mapToScene(QPoint(12,int(g.height()/2))).toPoint()
        dest=p-QPoint(0,int(b["top"]-a["top"]))
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,p)
        QTest.qWait(430)
        self.assertTrue(editor.property('arranging'))
        QTest.mouseMove(w,p-QPoint(0,12),delay=20)
        QTest.mouseMove(w,dest,delay=30)
        QTest.qWait(180)
        self.assertTrue(editor.property("arranging"))
        self.assertEqual(editor.property("sortTo"),0)
        self.assertGreater(self.visual(w,"dragRow0").y(),a["top"])
        self.assertEqual(self.b.noteText,body)
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,dest)
        QTest.qWait(300)
        self.assertEqual(self.b.noteText,"第二条\n"+body.split("\n")[0]+"\n第三条")

    def test_record_rail_copy_and_wrap(self):
        body="店铺更新 📝 "+("多行折返文字"*11)+"\n第二条\n\n第四行"
        self.b.editNote(body)
        self.b.flush()
        self.b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True))
        self.load()
        self.main.openPanel()
        QTest.qWait(100)
        editor=self.panel.findChild(QObject,"floatingEditor")
        marks=editor.property("marks").toVariant()
        self.assertEqual(len(marks),3)
        self.assertGreater(marks[0]["span"],marks[0]["h"])
        editor.forceActiveFocus()
        editor.selectAll()
        QTest.keyClick(self.panel,Qt.Key_C,Qt.ControlModifier)
        self.assertEqual(self.b.clipboard.text(),body)
        self.assertFalse(self.b.clipboard.mimeData().hasHtml())
        self.assertEqual(self.b.noteText,body)
        editor.deselect()
        mark=next(child for child in editor.childItems() if child.objectName()=="entryMark2")
        QTest.mouseClick(self.panel,Qt.LeftButton,Qt.NoModifier,mark.mapToScene(QPoint(13,7)).toPoint())
        QTest.qWait(160)
        # The left ordinal now opens the approved menu; selecting the row is
        # still a first-class action, and cannot overwrite clipboard text.
        action=self.visual(self.panel,"note2Bookmark-选中")
        QTest.mouseClick(self.panel,Qt.LeftButton,Qt.NoModifier,action.mapToScene(QPointF(action.width()/2,action.height()/2)).toPoint())
        QTest.qWait(100)
        self.assertEqual(editor.property("selectedText"),"第二条")

    def test_memory_retention_and_restart(self):
        from clipmini_qt.memory import Memory
        image=QImage(60,40,QImage.Format_RGB32)
        image.fill(QColor("red"))
        self.b.clipboard.setImage(image)
        src=self.b.image_path(self.b.clips[0]["text"])
        old=src.with_name("20200101-163000.bmp")
        src.rename(old)
        os.utime(old,(1600000000,1600000000))
        key="[图片] "+old.name
        self.store.capture(key)
        vault=self.b.memory
        self.assertTrue(vault.collect(key))
        self.assertTrue(vault.collect(key))
        self.assertEqual(len(vault.entries),1)
        uid=vault.entries[0]["uid"]
        self.assertEqual(old.read_bytes(),vault.path(uid).read_bytes())
        self.assertNotIn(key,self.store.data["pinned"])
        self.b.clean_images()
        while self.b._scan is not None:self.b.cleanupBatch()
        self.assertFalse(old.exists())
        self.assertNotIn(key,self.store.data["history"])
        exported=self.folder/"saved.png"
        self.assertEqual(self.b.tools.editMemory(uid,[],QUrl.fromLocalFile(str(exported))),"已另存 PNG")
        self.assertEqual(QImage(str(exported)).pixelColor(0,0),QColor("red"))
        self.assertTrue(vault.copy(uid))
        self.assertEqual(self.b.clipboard.image().pixelColor(0,0),QColor("red"))
        text="  保留原文\n第二行\n"
        self.store.capture(text)
        self.assertTrue(vault.collect(text))
        self.b.deleteClip(text)
        self.assertNotIn(text,self.store.data["history"])
        self.assertEqual(len(Memory(self.b).entries),2)
        self.assertTrue(vault.copy(vault.entries[0]["uid"]))
        self.assertEqual(self.b.clipboard.text(),text)
        self.assertTrue(vault.remove(uid))
        self.assertFalse(vault.path(uid).exists())
        self.assertEqual(len(vault.entries),1)
        self.assertFalse(vault.remove("../.."))

    def test_old_album_import_only_once(self):
        from clipmini_qt.memory import Memory
        image=QImage(16,12,QImage.Format_RGB32)
        image.fill(QColor("green"))
        self.b.clipboard.setImage(image)
        key=self.b.clips[0]["text"]
        self.b.pinClip(key)
        self.assertFalse(self.b.memory.entries)
        self.store.db.execute("DROP TABLE album_import")
        old=Memory(self.b)
        QTest.qWait(140)
        self.assertEqual(len(old.entries),1)
        self.assertTrue(old.remove(old.entries[0]["uid"]))
        again=Memory(self.b)
        self.assertFalse(again.legacy)
        self.assertFalse(again.entries)
        self.assertIn(key,self.store.data["pinned"])

    def test_memory_controls_and_fold_pins(self):
        self.store.capture("customer",[])
        self.b.pinClip("customer")
        self.store.capture("shipment",[])
        self.load()
        self.main.setProperty("section","clips")
        QTest.qWait(130)
        def click(button):
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,button.mapToScene(QPoint(12,14)).toPoint())
            QTest.qWait(110)
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        history=self.main.findChild(QObject,"historyRows")
        self.assertEqual(history.property("count"),2)
        click(self.main.findChild(QObject,"foldPinned"))
        self.assertEqual(history.property("count"),1)
        keep=next(n for n in items(history) if n.objectName()=="keepClip" and n.property("value")=="shipment")
        click(keep)
        self.assertTrue(keep.property("stored"))
        self.assertEqual(self.store.data["pinned"],["customer"])
        click(self.main.findChild(QObject,"albumToggle"))
        click(self.main.findChild(QObject,"memoryTexts"))
        listing=self.main.findChild(QObject,"memoryTextList")
        self.assertEqual(listing.property("count"),1)
        search=self.main.findChild(QObject,"memorySearch")
        search.setProperty("text","unknown")
        self.assertEqual(listing.property("count"),0)
        search.setProperty("text","ship")
        QTest.qWait(110)
        click(self.visual(self.main,"memoryActionGrip0"))
        QTest.qWait(130)
        tray=self.visual(self.main,"memoryTray")
        self.assertAlmostEqual(tray.width(),tray.parentItem().width(),delta=.01)
        delete=next(n for n in items(listing) if n.isVisible() and n.inherits("QQuickAbstractButton") and n.property("text")=="移除")
        click(delete)
        self.assertTrue(self.main.findChild(QObject,"memoryDelete").property("visible"))
        self.assertTrue(self.b.memory.entries)
        QMetaObject.invokeMethod(self.main.findChild(QObject,"memoryDelete"),"accept")
        self.assertFalse(self.b.memory.entries)
        self.assertIn("shipment",self.store.data["history"])

    def test_screenshot_shortcut_record_and_rollback(self):
        import ctypes, sys
        from ctypes.wintypes import MSG
        from unittest.mock import MagicMock
        import clipmini_qt.platform_services as platform
        svc=self.b.services
        self.assertEqual(svc.screenshotHotkey,"Ctrl+Alt+S")
        with patch.dict(sys.modules,winreg=MagicMock()),patch.object(platform,"WIN",True),patch.object(ctypes,"windll",create=True) as native:
            user=native.user32
            user.RegisterHotKey.return_value=True
            self.load()
            self.main.setProperty("section","settings")
            QMetaObject.invokeMethod(self.main.findChild(QObject,"group键盘快捷键"),"clicked")
            self.main.requestActivate()
            QTest.qWait(120)
            box=self.main.findChild(QObject,"screenshotShortcutRecorder")
            self.assertIsNotNone(box)
            box.forceActiveFocus()
            QTest.qWait(40)
            self.assertTrue(svc.recording)
            QTest.keyClick(self.main,Qt.Key_S,Qt.ControlModifier|Qt.ShiftModifier)
            QTest.keyClick(self.main,Qt.Key_Return)
            self.assertEqual(svc.screenshotHotkey,"Ctrl+Shift+S")
            self.assertEqual(svc.keys.screenshotIdent,0x4C19)
            user.RegisterHotKey.assert_called_once_with(None,0x4C19,0x4006,83)
            for value in (svc.hotkey,svc.miniHotkey,svc.clipHotkey,"Ctrl+V","Ctrl+Alt+X"):
                self.assertFalse(svc.screenshotShortcut(value))
            self.assertFalse(svc.miniShortcut(svc.screenshotHotkey))
            self.assertFalse(svc.shortcut(svc.screenshotHotkey))
            self.assertFalse(svc.clipShortcut(svc.screenshotHotkey))
            self.assertTrue(svc.screenshotShortcut("Ctrl+Shift+S"))
            self.assertEqual(user.RegisterHotKey.call_count,1)
            with patch.object(self.b.tools,"change",return_value=False):
                self.assertFalse(svc.screenshotShortcut("Ctrl+Shift+R"))
            user.UnregisterHotKey.assert_called_once_with(None,0x4C1A)
            user.RegisterHotKey.return_value=False
            self.assertFalse(svc.screenshotShortcut("Ctrl+Alt+F8"))
            self.assertEqual(svc.keys.screenshotIdent,0x4C19)
            self.assertEqual(svc.screenshotHotkey,"Ctrl+Shift+S")
            user.RegisterHotKey.return_value=True
            self.assertTrue(svc.screenshotShortcut("Ctrl+Alt+F8"))
            self.assertEqual(svc.keys.screenshotIdent,0x4C1A)
            msg=MSG()
            msg.message=0x312
            msg.wParam=0x4C19
            self.assertFalse(svc.keys.nativeEventFilter(None,ctypes.addressof(msg))[0])
            recorded=[]
            svc.recorded.connect(recorded.append)
            svc.setRecording(True)
            msg.wParam=svc.keys.screenshotIdent
            self.assertTrue(svc.keys.nativeEventFilter(None,ctypes.addressof(msg))[0])
            self.assertEqual(recorded,["Ctrl+Alt+F8"])
            svc.setRecording(False)
            calls=[]
            svc.screenshotRequested.connect(lambda:calls.append(True))
            with patch.object(self.b.desktopPins,"beginCapture",return_value={}):
                self.assertTrue(svc.keys.nativeEventFilter(None,ctypes.addressof(msg))[0])
            self.assertEqual(calls,[True])
            svc.keys.stop()
            self.assertEqual(svc.keys.screenshotIdent,0)
        reopened=Store(self.folder/"store.sqlite",self.folder/"none")
        try:
            self.assertEqual(Workspace(reopened).data["floating"]["screenshot_hotkey"],"Ctrl+Alt+F8")
        finally:
            reopened.close()

    def test_auto_collect_selection(self):
        import ctypes
        db=self.b.notebook
        self.b.clipboard.setText("old clipboard")
        with patch("clipmini_qt.selection.foreground",return_value=(100,100)), patch.object(ctypes,"windll",create=True) as native:
            user=native.user32
            user.GetAsyncKeyState.return_value=0
            user.GetClipboardOwner.return_value=0
            user.GetClipboardSequenceNumber.side_effect=[1,2]
            def copy(key,scan,flag,extra):
                if key==67 and not flag:self.b.clipboard.setText("new selection")
            user.keybd_event.side_effect=copy
            db.start()
            QTest.qWait(250)
            self.assertEqual([r["body"] for r in db.rows],["new selection"])
            user.GetClipboardSequenceNumber.side_effect=None
            user.GetClipboardSequenceNumber.return_value=3
            user.keybd_event.side_effect=None
            with patch("clipmini_qt.selection.read_selection",return_value="fallback selection"):
                db.start()
                for _ in range(80):
                    if not db.busy:break
                    QTest.qWait(50)
                self.assertEqual([r["body"] for r in db.rows],["fallback selection","new selection"])

    def test_spark_and_book(self):
        from clipmini_qt.notebook import Notebook
        import ctypes
        import clipmini_qt.platform_services as platform
        svc=self.b.services
        self.assertEqual(svc.sparkHotkey,"Ctrl+Alt+I")
        with patch.object(platform,"WIN",True), patch.object(ctypes,"windll",create=True) as native:
            native.user32.RegisterHotKey.return_value=True
            self.assertTrue(svc.sparkShortcut("Ctrl+Shift+Y"))
            self.assertFalse(svc.sparkShortcut("Ctrl+Alt+S"))
            native.user32.RegisterHotKey.return_value=False
            self.assertFalse(svc.sparkShortcut("Ctrl+Shift+U"))
            self.assertEqual(svc.sparkHotkey,"Ctrl+Shift+Y")
            svc.keys.stop()
        db=self.b.notebook
        self.b.clipboard.setText("https://example.com/a")
        self.assertTrue(db.collect())
        self.assertEqual(db.rows[0]["kind"],"链接")
        self.assertTrue(db.files([QUrl.fromLocalFile(str(self.folder))]))
        self.b.clipboard.setImage(QImage(24,24,QImage.Format_RGB32))
        self.assertTrue(db.collect())
        self.assertTrue(any(r["kind"]=="图片" for r in db.rows))
        self.assertTrue(db.put(dict(book=True,body="初稿")))
        self.load()
        self.main.show()
        self.main.requestActivate()
        self.main.setProperty("section","灵机一动")
        QTest.qWait(220)
        def click(name):
            item=self.visual(self.main,name)
            pt=item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint()
            node=item
            geometry=[]
            while node is not None:
                geometry.append((node.metaObject().className(),int(node.x()),int(node.y()),int(node.width()),int(node.height())))
                node=node.parentItem()
            print("paper geometry",name,geometry)
            self.assertTrue(self.main.contentItem().contains(pt), (name,pt,self.main.size()))
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,pt)
            QTest.qWait(150)
        def snapshot(name):
            if os.getenv("QINGYAN_PREVIEW"):
                QTest.qWait(180)
                self.main.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/(name+".png")))
        hit=self.visual(self.main,"sparkHit")
        with patch("clipmini_qt.notebook.QDesktopServices.openUrl",return_value=True) as op:
            QTest.mouseDClick(self.main,Qt.LeftButton,Qt.NoModifier,hit.mapToScene(QPoint(60,80)).toPoint())
            QTest.qWait(100)
            op.assert_called_once()
        click("editSpark")
        click("paperBody")
        QTest.keyClick(self.main,Qt.Key_K)
        QTest.qWait(600)
        self.assertTrue(any("k" in r["body"].lower() for r in Notebook(self.b).rows if not r["book"]))
        click("closePaper")
        self.visual(self.main,"sparkWall")
        click("newPaper")
        QTest.keyClick(self.main,Qt.Key_Z)
        QTest.qWait(600)
        self.assertTrue(any(r["body"].lower()=="z" for r in Notebook(self.b).rows if not r["book"]))
        self.main.setProperty("section","备忘录")
        QTest.qWait(100)
        self.assertTrue(self.visual(self.main,"homeNotes").isVisible())
        click("mainTools")
        self.assertIsNone(self.main.findChild(QObject,"focusEntry"))
        QTest.keyClick(self.main,Qt.Key_Escape)
        QTest.qWait(180)
        click("editSpark")
        editor=self.visual(self.main,"paperBody")
        self.assertIn("初稿",editor.property("text"))
        click("paperBody")
        QTest.keyClick(self.main,Qt.Key_A,Qt.ControlModifier)
        QTest.keyClick(self.main,Qt.Key_Q)
        QTest.qWait(600)
        self.assertTrue(any(r["body"].lower()=="q" for r in Notebook(self.b).rows if r["book"]))
        editor.setProperty("text","已编辑")
        QTest.qWait(600)
        self.assertTrue(any(r["body"]=="已编辑" for r in Notebook(self.b).rows))
        click("formatTools")
        QMetaObject.invokeMethod(self.visual(self.main,"format粗体"),"clicked")
        QTest.qWait(600)
        row=next(r for r in Notebook(self.b).rows if r["book"])
        self.assertIn("font-weight:700",row["rich"].replace(" ",""))
        self.main.setProperty("section","灵机一动")
        QTest.qWait(120)
        self.assertGreaterEqual(self.visual(self.main,"sparkWall").property("count"),2)
        self.assertTrue(db.iconFor(QUrl.fromLocalFile(str(self.folder)).toString()).startswith("data:image/png"))
        self.main.setProperty("section","备忘录")
        QTest.qWait(120)
        click("editSpark")
        self.assertIn("font-weight:700",editor.property("text").replace(" ",""))
        click("formatTools")
        QMetaObject.invokeMethod(self.visual(self.main,"format表格"),"clicked")
        QTest.qWait(600)
        self.assertIn("<table",next(r for r in Notebook(self.b).rows if r["book"])["rich"])
        click("newPaper")
        QTest.qWait(200)
        img=QImage(200,100,QImage.Format_RGB32)
        img.fill(QColor("#74a6ba"))
        self.b.clipboard.setImage(img)
        self.main.requestActivate()
        QTest.qWait(150)
        click("paperBody")
        self.assertTrue(editor.hasActiveFocus(),str(self.main.activeFocusItem()))
        self.assertTrue(db.clipboardPhoto())
        QTest.keyClick(self.main,Qt.Key_V,Qt.ControlModifier)
        QTest.qWait(680)
        self.assertIn("<img",editor.property("text"))
        frame=self.visual(self.main,"inlineFrame")
        self.assertAlmostEqual(frame.width(),200,delta=2)
        click("movePhoto")
        def drag(name,target):
            item=self.visual(self.main,name)
            start=item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint()
            end=target(start)
            QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,start)
            QTest.mouseMove(self.main,(start+end)/2,delay=40)
            QTest.mouseMove(self.main,end,delay=40)
            QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,end)
            QTest.qWait(600)
        drag("sizePhoto",lambda p:p-QPoint(60,30))
        self.assertAlmostEqual(self.visual(self.main,"inlineFrame").width(),140,delta=4)
        QTest.keyClick(self.main,Qt.Key_End,Qt.ControlModifier)
        QTest.keyClick(self.main,Qt.Key_Return)
        QTest.keyClick(self.main,Qt.Key_W)
        QTest.qWait(120)
        drag("movePhoto",lambda p:editor.mapToScene(QPoint(150,135)).toPoint())
        self.assertTrue(db.rows[0]['body'].strip().lower().startswith('w'),repr(db.rows[0]['body']))
        click("showSparks")
        drag("railCard",lambda p:editor.mapToScene(QPoint(65,30)).toPoint())
        self.assertIn("z",db.rows[0]["body"].lower())
        photo=Notebook(self.b).rows[0]["floats"][0]
        self.assertTrue(photo["wrap"])
        self.assertAlmostEqual(photo["x"],68,delta=5)
        self.assertAlmostEqual(photo["y"],88,delta=5)
        click("showSparks")
        snapshot("memo")
        click("finishPaper")
        self.assertFalse(editor.isVisible())
        self.assertIn("旧笔记",db.legacy("## 旧笔记"))
        self.main.setProperty("section","灵机一动")
        QTest.qWait(200)
        for title,body in [("设计参考","保留图片原比例，试试暖色背景。"),("周五的选品会","记得带上两款背包样品"),("下次出发","坐早班车去海边看日出。"),("春日计划","把露台种满薄荷。"),("读书笔记","今天读到的一句话。")]:
            db.put(dict(title=title,body=body))
            QTest.qWait(15)
        QTest.qWait(300)
        snapshot("cards")
        grip=self.visual(self.main,"paperActionGrip0")
        QTest.mouseMove(self.main,grip.mapToScene(QPoint(int(grip.width()/2),int(grip.height()/2))).toPoint())
        QTest.qWait(80);click("paperActionGrip0")
        rail=self.visual(self.main,"paperRail0")
        self.assertGreater(rail.property("reveal"),0,"single click on the shared grip must open its real action tray")
        shown=rail.property("shown")
        shown=shown.toVariant() if hasattr(shown,"toVariant") else shown
        if "改色" in shown:click("paperAction"+str(shown.index("改色")))
        else:
            click("paperAction"+str(shown.index("更多")));click("paperOverflow-改色")
        click("hue3")
        self.assertEqual(Notebook(self.b).rows[0]["hue"],3)
        n=self.visual(self.main,"sparkWall").property("count")
        grip=self.visual(self.main,"paperActionGrip0")
        p=grip.mapToScene(QPoint(int(grip.width()/2),int(grip.height()/2))).toPoint()
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p)
        for dx in (18,42,68,94):
            QTest.mouseMove(self.main,p-QPoint(dx,0),delay=25)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,p-QPoint(94,0))
        QTest.qWait(300)
        click("paperRemove")
        self.assertEqual(self.visual(self.main,"sparkWall").property("count"),n)
        click("paperRemove")
        self.assertEqual(self.visual(self.main,"sparkWall").property("count"),n-1)
        self.main.setProperty("section","备忘录")
        QTest.qWait(240)
        click("editSpark")
        self.assertAlmostEqual(self.visual(self.main,"inlineFrame").width(),140,delta=4)
        paragraph="图文排版测试abcdef"*100
        editor.setProperty("text",paragraph)
        QTest.qWait(740)
        live=editor.property("text")
        self.assertIn("<img",live)
        self.assertNotIn("<img",Notebook(self.b).rows[0]["rich"])
        self.assertEqual(Notebook(self.b).rows[0]["body"],paragraph)
        quick=editor.property("textDocument")
        doc=quick.textDocument()
        runs=db._runs(doc)
        self.assertGreaterEqual(len(runs),3)
        block=doc.begin()
        self.assertEqual(doc.blockCount(),1)
        line=block.layout().lineForTextPosition(runs[1][0])
        self.assertGreater(runs[1][0],line.textStart())
        self.assertLess(runs[1][0]+1,line.textStart()+line.textLength())
        self.assertGreater(block.layout().lineCount(),line.lineNumber()+3)
        hit=self.visual(self.main,"movePhoto")
        pt=hit.mapToScene(QPoint(70,35)).toPoint()
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,pt)
        QTest.mouseMove(self.main,pt+QPoint(80,15),delay=40)
        QTest.qWait(160)
        self.assertNotEqual(runs,db._runs(doc))
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,pt+QPoint(80,15))
        QTest.qWait(550)
        self.assertTrue(db.copyRange(quick,0,doc.characterCount()-1))
        self.assertEqual(self.b.clipboard.text(),paragraph)
        self.b.clipboard.clear()
        click("movePhoto")
        click("wrapPhoto")
        QTest.qWait(600)
        self.assertFalse(Notebook(self.b).rows[0]["floats"][0]["wrap"])
        self.assertNotIn("<img",editor.property("text"))
        boxes=[dict(x=x,y=36,w=84,h=98,wrap=True) for x in (65,267)]
        db.flow(quick,boxes,440)
        positions=[block.layout().lineForTextPosition(pos).lineNumber() for pos,_,_ in db._runs(doc)]
        self.assertTrue(any(positions.count(i)==2 for i in positions))
        self.assertEqual(db.plain(quick),paragraph)
        db.flow(quick,[],440)
        for theme in ("松烟","杏茶","暮紫"):
            self.b.tools.configure(dict(appearance=theme))
            self.assertEqual(self.b.tools.prefs["appearance"],theme)

    def test_zone_and_text_edit(self):
        p=self.b.desktopPins
        self.assertTrue(p.zone("资料"))
        key=p.cards[0]["id"]
        url=QUrl.fromLocalFile(str(self.folder))
        self.assertTrue(p.addLinks(key,[url]))
        self.assertFalse(p.addLinks(key,[url]))
        self.assertTrue(p.renameZone(key,"工作"))
        doc=self.folder/"example.txt"
        doc.write_text("test")
        self.assertTrue(p.addLinks(key,[QUrl.fromLocalFile(str(doc))]))
        self.assertTrue(p.reorder(key,1,0))
        self.assertEqual(p.cards[0]["links"][0]["name"],"example.txt")
        self.assertTrue(p.zoneStyle(key,0))
        with patch("clipmini_qt.desktop_pins.QDesktopServices.openUrl",return_value=True) as opening:
            self.assertTrue(p.openLink(key,0))
            opening.assert_called_once_with(QUrl.fromLocalFile(str(doc)))
        self.assertFalse(p.reorder(key,-1,0))
        self.assertTrue(p.pinClip("原文","",200,200))
        self.load()
        QTest.qWait(120)
        win=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard" and w.property("row")["id"]==key)
        grid=self.visual(win,"zoneGrid")
        origin=grid.mapToScene(QPoint(30,30)).toPoint()
        end=origin+QPoint(int(grid.property("cellWidth")),0)
        with patch("clipmini_qt.desktop_pins.QDesktopServices.openUrl",return_value=True) as op:
            QTest.mouseDClick(win,Qt.LeftButton,Qt.NoModifier,origin)
            QTest.qWait(50)
            op.assert_called_once_with(QUrl.fromLocalFile(str(doc)))
        QTest.mousePress(win,Qt.LeftButton,Qt.NoModifier,origin)
        QTest.mouseMove(win,end,delay=35)
        QTest.mouseRelease(win,Qt.LeftButton,Qt.NoModifier,end)
        QTest.qWait(80)
        self.assertEqual(p.cards[0]["links"][1]["name"],"example.txt")
        card=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard" and w.property("row")["id"]==p.cards[1]["id"])
        editor=card.findChild(QObject,"pinEditor")
        self.assertFalse(editor.property("readOnly"))
        editor.setProperty("text","新版")
        QTest.qWait(800)
        self.assertEqual(p.cards[1]["text"],"新版")
        self.b.tools.configure(dict(appearance="深色"))
        QTest.qWait(100)
        self.assertEqual(p.cards[1]["text"],"新版")
        self.assertTrue(card.isVisible())
        self.assertEqual(editor.property("text"),"新版")
        self.assertTrue(p.favoriteText(p.cards[1]["id"]))
        self.assertTrue(p.linkAction(key,0,True))
        self.assertTrue(self.folder.exists())
        self.assertTrue(p.remove(key))
        self.assertTrue(p.remove(p.cards[0]["id"]))

    def test_pin_manager_filter_and_visibility(self):
        pins=self.b.desktopPins
        self.assertTrue(pins.pinClip("客户报价","",200,200))
        self.assertTrue(pins.pinClip("采购记录","",400,300))
        self.assertTrue(self.b.tools.switchSpace(self.b.tools.space,"tasks"))
        self.assertTrue(self.b.saveTask("","确认样品","2030-01-01","12:00",0))
        self.assertTrue(pins.pinTask(self.b.tasks[0]["id"],500,450))
        self.b.tools.configure(dict(reduce_motion=True))
        self.load()
        manager=self.main.findChild(QObject,"pinManager")
        self.assertEqual(manager.property("shownCount"),3)
        QMetaObject.invokeMethod(manager,"open")
        QTest.qWait(160)
        search=self.main.findChild(QObject,"pinSearch")
        filter_box=self.main.findChild(QObject,"pinFilter")
        listing=self.main.findChild(QObject,"pinList")
        self.assertEqual(listing.property("count"),3)
        search.setProperty("text","报价")
        QTest.qWait(80)
        self.assertEqual(listing.property("count"),1)
        first=pins.cards[0]["id"]
        toggle=self.visual(self.main,"pinVisibility"+first)
        QMetaObject.invokeMethod(toggle,"clicked")
        QTest.qWait(80)
        self.assertEqual(manager.property("shownCount"),2)
        QMetaObject.invokeMethod(toggle,"clicked")
        QTest.qWait(80)
        self.assertEqual(manager.property("shownCount"),3)
        search.setProperty("text","")
        filter_box.setProperty("currentIndex",3)
        QTest.qWait(80)
        self.assertEqual(listing.property("count"),1)
        QMetaObject.invokeMethod(manager,"toggle")
        QTest.qWait(80)
        self.assertEqual(manager.property("shownCount"),0)
        self.assertEqual(len(pins.cards),3)
        QMetaObject.invokeMethod(manager,"toggle")
        QTest.qWait(80)
        self.assertEqual(manager.property("shownCount"),3)
        card=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard" and w.property("row")["id"]==first)
        QMetaObject.invokeMethod(card.findChild(QObject,"pinCopy"),"clicked")
        self.assertEqual(self.b.clipboard.text(),"客户报价")
        QMetaObject.invokeMethod(card.findChild(QObject,"pinTop"),"clicked")
        self.assertFalse(card.property("alwaysTop"))
        self.assertFalse(pins.cards[0]["top"])
        if os.getenv("QINGYAN_PREVIEW"):
            card.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/"pin-text-light.png"))
            self.b.tools.configure(dict(appearance="深色"))
            QTest.qWait(80)
            card.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/"pin-text-dark.png"))
        QMetaObject.invokeMethod(card.findChild(QObject,"pinClose"),"clicked")
        QTest.qWait(80)
        self.assertFalse(card.isVisible())
        self.assertEqual(len(pins.cards),3)
        self.assertTrue(pins.cards[0]["hidden"])
        self.assertTrue(pins.visibility(first,True))
        card.show()
        QMetaObject.invokeMethod(card.findChild(QObject,"pinDelete"),"clicked")
        QMetaObject.invokeMethod(card.findChild(QObject,"confirmDelete"),"accept")
        QTest.qWait(80)
        self.assertEqual(len(pins.cards),2)

    def test_desktop_pin_limit_persistence_and_task(self):
        from clipmini_qt.desktop_pins import DesktopPins
        pins=self.b.desktopPins
        self.assertTrue(self.b.tools.switchSpace(self.b.tools.space,"tasks"))
        self.assertTrue(self.b.saveTask("","贴签待办","2030-01-01","12:00",0))
        task=self.b.tasks[0]["id"]
        self.assertTrue(pins.pinTask(task,200,200))
        for i in range(19):
            self.assertTrue(pins.pinClip("文字 "+str(i),"",200,200))
        self.assertFalse(pins.pinClip("超限","",200,200))
        self.assertEqual(len(pins.cards),20)
        self.assertTrue(self.b.toggleTask(task))
        self.assertTrue(pins.cards[0]["completed"])
        task_card=pins.cards[0]["id"]
        pins.geometry(task_card,40,50,300,160,False)
        reopened=DesktopPins(self.b)
        self.assertEqual(len(reopened.cards),20)
        self.assertEqual(reopened.cards[0]["x"],40)
        self.assertFalse(reopened.cards[0]["top"])
        self.assertTrue(reopened.cards[0]["completed"])
        reopened.deleteLater()
        for row in pins.cards[1:]:
            self.assertTrue(pins.remove(row["id"]))
        self.load()
        QTest.qWait(160)
        card=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard" and w.property("row")["id"]==task_card)
        self.assertTrue(card.isVisible())
        self.assertEqual(card.width(),300)
        check=card.findChild(QObject,"pinnedTaskCheck")
        self.assertTrue(check.property("checked"))
        self.assertTrue(self.b.toggleTask(task))
        QTest.qWait(80)
        self.assertFalse(check.property("checked"))
        card.close()
        QTest.qWait(80)
        self.assertTrue(pins.cards[0]["hidden"])
        self.assertTrue(pins.remove(task_card))
        self.assertEqual(len(pins.cards),0)
        self.assertTrue(any(t["id"]==task for t in self.b.work.data["tasks"]))

    def test_desktop_pin_drag_from_clipboard(self):
        self.b.clipboard.setText("desktop card drag fixture")
        self.load()
        self.main.setProperty("section","clips")
        QTest.qWait(160)
        handle=self.visual(self.main,"historyDesktopPin")
        pos=handle.mapToScene(QPoint(12,12)).toPoint()
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,pos)
        self.assertTrue(self.b.desktopPins.dragging)
        QTest.mouseMove(self.main,pos+QPoint(130,40),delay=35)
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,pos+QPoint(130,40))
        QTest.qWait(150)
        self.assertFalse(self.b.desktopPins.dragging)
        self.assertEqual(len(self.b.desktopPins.cards),1)
        row=self.b.desktopPins.cards[0]
        self.assertEqual(row["text"],"desktop card drag fixture")
        self.assertTrue(self.b.desktopPins.copy(row["id"]))
        self.assertTrue(self.b.desktopPins.remove(row["id"]))

    def test_screenshot_ui_annotation_and_pin(self):
        pins=self.b.desktopPins
        pins._frame=QImage(960,660,QImage.Format_RGB32)
        pins._frame.fill(QColor("#c6dfef"))
        pins._logical=(960,660)
        self.load()
        self.assertIsNone(self.main.findChild(QObject,"screenshotWindow"))
        self.main.findChild(QObject,"screenshotSurface").ensure()
        shot=self.main.findChild(QObject,"screenshotWindow")
        source=self.folder/"fixture-ui.png"
        pins._frame.save(str(source))
        shot.setProperty("source",QUrl.fromLocalFile(str(source)).toString())
        shot.setGeometry(0,0,960,660)
        shot.show()
        QTest.qWait(120)
        QTest.mousePress(shot,Qt.LeftButton,Qt.NoModifier,QPoint(40,40))
        QTest.mouseMove(shot,QPoint(540,320),delay=35)
        QTest.mouseRelease(shot,Qt.LeftButton,Qt.NoModifier,QPoint(540,320))
        self.assertTrue(shot.property("selected"))
        shot.setProperty("tool","text")
        QTest.mouseClick(shot,Qt.LeftButton,Qt.NoModifier,QPoint(114,105))
        self.assertTrue(shot.property("typing"))
        caption=shot.findChild(QObject,"inlineCaption")
        caption.setProperty("text","ABC")
        QTest.keyClick(shot,Qt.Key_Return)
        self.assertFalse(shot.property("typing"))
        self.assertTrue(shot.property("rendered"))
        with patch.object(self.b.assistant.vision,"load") as load_image:
            for action in ("ocr","ai"):
                self.assertTrue(pins.finish([40,40,500,280],[],action,QUrl()))
                image=load_image.call_args.args[0]
                self.assertEqual((image.width(),image.height()),(500,280))
        shot.setProperty("tool","rect")
        QTest.mousePress(shot,Qt.LeftButton,Qt.NoModifier,QPoint(70,65))
        QTest.mouseMove(shot,QPoint(230,150),delay=35)
        QTest.mouseRelease(shot,Qt.LeftButton,Qt.NoModifier,QPoint(230,150))
        QTest.qWait(100)
        self.assertTrue(shot.property("rendered"))
        if os.getenv("QINGYAN_PREVIEW"):
            shot.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/"screenshot-ui.png"))
        QMetaObject.invokeMethod(shot.findChild(QObject,"screenshotPin"),"clicked")
        QTest.qWait(180)
        self.assertFalse(shot.isVisible())
        self.assertEqual(len(pins.cards),1)
        card=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard" and w.isVisible())
        if os.getenv("QINGYAN_PREVIEW"):
            card.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/"desktop-pin.png"))
        pins.beginShutdown()
        card.close()
        QTest.qWait(100)
        self.assertEqual(len(pins.cards),1)
        self.assertTrue(pins.remove(pins.cards[0]["id"]))

    def test_screenshot_crop_marks_outputs(self):
        from PySide6.QtCore import QPointF
        pins=self.b.desktopPins
        frame=QImage(640,440,QImage.Format_RGB32)
        frame.fill(QColor("#c6dfef"))
        pins._frame=frame
        pins._logical=(320,220)
        self.load()
        self.main.findChild(QObject,"screenshotSurface").ensure()
        shot=self.main.findChild(QObject,"screenshotWindow")
        source=self.folder/"fixture.png"
        frame.save(str(source))
        shot.setProperty("source",QUrl.fromLocalFile(str(source)).toString())
        shot.setGeometry(0,0,320,220)
        shot.show()
        QTest.qWait(120)
        QTest.mousePress(shot,Qt.LeftButton,Qt.NoModifier,QPoint(20,20))
        QTest.mouseMove(shot,QPoint(215,140),delay=35)
        QTest.mouseRelease(shot,Qt.LeftButton,Qt.NoModifier,QPoint(215,140))
        self.assertTrue(shot.property("selected"))
        box=[20,20,195,120]
        self.assertEqual(shot.property("sw"),195)
        marks=[dict(tool="rect",x1=6,y1=6,x2=55,y2=44,color="#ff0000"),
               dict(tool="arrow",x1=90,y1=18,x2=125,y2=30,color="#0a84ff"),
               dict(tool="pen",x1=15,y1=65,x2=45,y2=75,color="#00ff00",points=[[15,65],[25,70],[45,75]]),
               dict(tool="text",x1=80,y1=75,x2=80,y2=75,text="测试",color="#222222"),
               dict(tool="mosaic",x1=150,y1=30,x2=190,y2=55,color="#ffffff")]
        image=pins.render(box,marks)
        self.assertEqual((image.width(),image.height()),(390,240))
        self.assertGreater(image.pixelColor(12,12).red(),image.pixelColor(12,12).blue())
        self.assertTrue(pins.preview(box,marks))
        self.assertTrue(pins.finish(box,marks,"save",QUrl.fromLocalFile(str(self.folder/"test-shot.png"))))
        self.assertTrue(pins.finish(box,marks,"pin",QUrl()))
        row=pins.cards[0]
        self.assertEqual(row["kind"],"image")
        self.assertTrue(pins.finish(box,marks,"copy",QUrl()))
        self.assertTrue(self.b.clipboard.mimeData().hasImage())
        self.assertTrue(pins.copy(row["id"]))
        QMetaObject.invokeMethod(shot,"cancel")
        QTest.qWait(100)
        self.assertFalse(shot.isVisible())
        self.assertTrue(pins.remove(row["id"]))

    def test_album_and_sticker(self):
        image=QImage(240,160,QImage.Format_RGB32)
        image.fill(QColor("green"))
        self.b.clipboard.setImage(image)
        self.b.pinClip(self.b.clips[0]["text"])
        self.assertFalse(self.b.memory.entries)
        self.assertTrue(self.b.memory.collect(self.b.clips[0]["text"]))
        self.load()
        self.main.setProperty("section","clips")
        QMetaObject.invokeMethod(self.main.findChild(QObject,"albumToggle"),"clicked")
        QTest.qWait(160)
        grid=self.main.findChild(QObject,"photoGrid")
        self.assertEqual(grid.property("count"),1)
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        post=next(n for n in items(grid) if n.inherits("QQuickAbstractButton") and n.property("text")=="贴图")
        QMetaObject.invokeMethod(post,"clicked")
        QTest.qWait(120)
        sticker=next(w for w in self.app.topLevelWindows() if w.objectName()=="desktopCard")
        self.assertTrue(sticker.isVisible())
        sticker.close()
        QTest.qWait(100)
        self.assertEqual(grid.property("count"),1)
        self.assertTrue(self.b.clips[0]["pinned"])

    def test_board_and_page_drag(self):
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        def drag(window,name,delta):
            QTest.qWait(120)
            item=next(n for n in items(window.contentItem()) if n.objectName()==name and n.isVisible())
            pos=item.mapToScene(QPoint(6,9)).toPoint()
            QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,pos)
            if name.startswith("planGrip"):QTest.qWait(420)
            QTest.mouseMove(window,pos+delta,delay=30)
            QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,pos+delta)
            QTest.qWait(100)
        b=self.b
        b.selectPage("@tasks")
        for title in ("第一项","第二项"):b.saveTask("",title,b.dateOffset(0),"",0)
        a,c=[t["id"] for t in b.tasks]
        b.tools.details(c,"普通","不重复",[dict(id="one",text="校对",done=True)])
        self.load()
        self.main.resize(945,650)
        QMetaObject.invokeMethod(self.main.findChild(QObject,"mainTaskTools"),"clicked")
        QTest.qWait(170)
        board=next(n for n in items(self.main.contentItem()) if n.property("text")=="看板" and n.isVisible() and n.inherits("QQuickAbstractButton"))
        QMetaObject.invokeMethod(board,"clicked")
        drag(self.main,"planGrip"+a,QPoint(0,117))
        self.assertEqual(b.work.rows()[0]["id"],c)
        b.undoAction("tasks")
        self.assertEqual(b.work.rows()[0]["id"],a)
        drag(self.main,"planGrip"+a,QPoint(155,0))
        self.assertEqual(next(t for t in b.tasks if t["id"]==a)["due"],b.dateOffset(1))
        drag(self.main,"planGrip"+a,QPoint(155,0))
        self.assertTrue(next(t for t in b.tasks if t["id"]==a)["completed"])
        b.undoAction("tasks")
        self.assertFalse(next(t for t in b.tasks if t["id"]==a)["completed"])
        QTest.keyClick(self.main,Qt.Key_Escape)
        b.newPage("notes","页面一")
        b.newPage("tasks","页面二")
        b.tools.configure(dict(width=530,reduce_motion=True))
        self.main.openPanel()
        QTest.qWait(170)
        drag(self.panel,"pageGrip3",QPoint(-113,0))
        self.assertEqual(b.pages[2]["title"],"页面二")
        self.assertEqual(b.pageId,b.pages[2]["id"])

    def test_history_retention(self):
        chat=self.b.assistant.chat
        for i in range(103):
            chat.record("摘要","test",[],"第%d条"%i,"结果")
        self.assertEqual(len(chat.search("")),100)
        self.assertFalse(chat.search("第0条"))
        self.assertTrue(chat.remove(""))
        self.b.tools.configure(dict(ai_history=False))
        chat.record("摘要","test",[],"不留存","回复")
        self.assertFalse(chat.search(""))
        self.assertEqual(len(chat.messages),2)

    def test_select_translate_and_capture_toolbar(self):
        self.b.assistant.configure("https://example.invalid","unit","dummy",False)
        self.b.tools.configure(dict(reduce_motion=True,pinned=True))
        self.load()
        self.b.editNote("第一行\nBuenos días\n第三行")
        self.b.flush()
        field=self.main.findChild(QObject,"mainEditor")
        field.forceActiveFocus()
        field.select(4,15)
        QTest.qWait(300)
        sel=self.main.findChild(QObject,"mainSelection")
        self.assertTrue(sel.isVisible())
        button=next(x for x in sel.findChildren(QObject) if x.property("text")=="译中文" and hasattr(x,"clicked"))
        QMetaObject.invokeMethod(button,"clicked")
        QTest.qWait(80)
        self.assertEqual(self.main.findChild(QObject,"mainAiSource").property("text"),"Buenos días")
        self.assertEqual(self.main.findChild(QObject,"mainAiMode").property("currentIndex"),8)
        self.main.openPanel()
        QTest.qWait(100)
        QMetaObject.invokeMethod(self.panel,"foldNow")
        image=QImage(240,140,QImage.Format_RGB32)
        image.fill(QColor("red"))
        bar=self.main.findChild(QObject,"captureBar")
        with patch.object(self.b,"clipboard") as clip:
            clip.mimeData.return_value.hasImage.return_value=True
            clip.image.return_value=image
            self.b.capture()
            QTest.qWait(70)
            self.assertTrue(bar.isVisible())
            self.assertFalse(self.panel.property("expanded"))
            QMetaObject.invokeMethod(bar.findChild(QObject,"capturePrimary"),"clicked")
            for _ in range(100):
                QTest.qWait(20)
                if self.b.assistant.vision.preview:break
            self.assertTrue(self.b.assistant.vision.preview)
            self.assertFalse(bar.isVisible())
            self.assertTrue(self.panel.property("expanded"))
            self.assertEqual(self.panel.findChild(QObject,"floatAiMode").property("currentIndex"),11)
            self.assertIsNone(self.b.assistant.network)
            QMetaObject.invokeMethod(self.panel.findChild(QObject,"floatAssistant"),"close")
            QTest.qWait(50)
            self.b.tools.configure(dict(image_bar=False))
            self.b.capture()
            self.assertFalse(bar.isVisible())

    def test_api_request_and_review(self):
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkProxy
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from clipmini_qt.assistant import decode
        calls=[]
        class Stub(BaseHTTPRequestHandler):
            protocol_version="HTTP/1.1"
            def do_POST(self):
                calls.append((self.path,self.headers.get("Authorization"),json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                body=json.dumps({"choices":[{"message":{"content":json.dumps({"tasks":[{"text":"shipment","due":"2028-01-01","clock":"12:00","lead":20}]})}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type","application/json")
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
        ai.network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        output=[]
        ai.completed.connect(lambda *args:output.append(args))
        self.assertFalse(ai.configure("https://example.invalid/v1","unit-model","dummy-secret"))
        self.assertTrue(ai.configure("https://other.invalid","model",""))
        self.assertTrue(ai.configure("http://example.invalid","model","key"))
        self.assertTrue(ai.configure("https://example.invalid/?token=bad","model","key"))
        self.b.editNote("not selected")
        self.b.flush()
        def wait_reply(n):
            # The loopback server runs on a Python thread. Yield the GIL
            # between event pumps even on Windows with coarse timer ticks.
            from time import monotonic,sleep
            limit=monotonic()+6
            while len(output)<n and monotonic()<limit:
                self.app.processEvents()
                sleep(.005)
            self.assertEqual(len(output),n)
            self.assertEqual(output[-1][0],"")
            self.assertEqual(len(calls),n)
        ai.generate("selected","api",False)
        wait_reply(1)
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
        wait_reply(2)
        self.assertEqual(calls[1][2]["messages"],[dict(role="user",content="Reply OK.")])
        self.assertEqual(len(output),2)
        ai.writeText("material","西语","保留 SKU")
        wait_reply(3)
        self.assertIn("智利",calls[2][2]["messages"][0]["content"])
        self.assertIn("保留 SKU",calls[2][2]["messages"][0]["content"])
        self.assertEqual(calls[2][2]["messages"][1]["content"],"material")
        self.assertTrue(output[2][2])
        self.assertFalse(ai.addModel("https://vision.invalid/v1","vision","vision-test-key",False))
        from clipmini_qt.vision import prepare
        image=QImage(60,40,QImage.Format_RGB32)
        image.fill(QColor("blue"))
        ai.vision.data,ai.vision._preview,ai.vision._status=prepare(image)
        self.assertEqual(len(calls),3)
        ai.inspectImage("提取文字","保留换行")
        wait_reply(4)
        self.assertEqual(len(output),4)
        self.assertEqual(output[3][0],"")
        self.assertTrue(ai.chat.messages)
        self.assertEqual(calls[3][1],"Bearer vision-test-key")
        self.assertEqual(calls[3][2]["model"],"vision")
        self.assertIn("转录",calls[3][2]["messages"][0]["content"])
        self.assertEqual(calls[3][2]["messages"][1]["content"][1]["image_url"]["url"],ai.vision.data)
        ai.follow("再看数字","已校对",True)
        wait_reply(5)
        self.assertEqual(len(output),5)
        self.assertEqual(output[4][0],"")
        self.assertEqual(len(calls),5)
        msgs=calls[4][2]["messages"]
        self.assertEqual(msgs[-2]["content"],"已校对")
        self.assertEqual(msgs[-1]["content"][1]["image_url"]["url"],ai.vision.data)
        self.assertNotIn("base64",str(ai.chat.messages))
        ai.switchModel(0)
        ai.writeText("plain","摘要","")
        wait_reply(6)
        self.assertEqual(calls[5][1],"Bearer dummy-secret")
        self.assertEqual(calls[5][2]["messages"][1]["content"],"plain")
        ai.generate("cancel","api",True)
        ai.cancel()
        self.assertFalse(ai.busy)
        self.assertEqual(len(output),6)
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
        self.main.openPanel()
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
        self.assertTrue(self.b.setPrivacyMode("sync"))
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

    def test_alarm_second_precision_and_card(self):
        import productivity as prod
        self.b.selectPage("@tasks")
        b=self.b
        self.load()
        card=self.main.findChild(QObject,"alarmWindow")
        self.assertFalse(card.isVisible())
        now=datetime(2026,12,31,23,58,43)
        with patch("clipmini_qt.controller.datetime",wraps=datetime) as clock:
            clock.now.return_value=now
            self.assertEqual(b.dueIn(5),dict(day="2027-01-01",clock="00:03:43"))
        self.assertFalse(b.saveTask("","错","2026-12-31","23:59:60",0))
        self.assertTrue(b.saveTask("","检查","2026-12-31","23:58:45",0))
        calls=[]
        b.notification.connect(lambda *args:calls.append(args))
        with patch("clipmini_qt.controller.datetime",wraps=datetime) as clock:
            for offset in [0,1,2,3,22]:
                clock.now.return_value=now+timedelta(seconds=offset)
                b.tick()
                QTest.qWait(20)
                self.assertEqual(card.isVisible(),offset>=2)
            self.assertEqual(len(calls),1)
            self.assertEqual(b.inbox[0]["stamp"],"2026-12-31T23:58:45")
            t=b.inbox[0]
            b.acknowledge(t["id"],t["stamp"])
            self.assertFalse(card.isVisible())
        self.assertEqual(prod.snooze(prod.option(reminder="10:00"),now,5,precise=True)["snooze_until"],"2027-01-01T00:03:43")

    def test_time_picker_and_five_minutes(self):
        self.b.selectPage("@tasks")
        self.load()
        def items(node):
            yield node
            for child in node.childItems():yield from items(child)
        def hit(name):
            obj=next(n for n in items(self.main.contentItem()) if n.objectName()==name)
            QMetaObject.invokeMethod(obj,"clicked")
            QTest.qWait(50)
        hit("mainNewTask")
        self.main.findChild(QObject,"mainTaskTitle").setProperty("text","取货")
        hit("mainPreset5")
        start=datetime.now()
        hit("mainTaskSave")
        t=self.b.tasks[0]
        delta=(datetime.fromisoformat(t["due"]+"T"+t["clock"])-start).total_seconds()
        self.assertTrue(299<=delta<=302)
        self.assertEqual(t["lead"],0)
        hit("mainNewTask")
        self.main.findChild(QObject,"mainTaskTitle").setProperty("text","二次核对")
        hit("mainChooseTime")
        QTest.qWait(300)
        for i,value in enumerate([13,24,37]):
            wheel=next(n for n in items(self.main.contentItem()) if n.objectName()=="mainWheel"+str(i))
            wheel.setProperty("currentIndex",value)
        QTest.qWait(450)
        self.main.findChild(QObject,"mainTimePicker").confirm()
        hit("mainTaskSave")
        self.assertIn("13:24:37",[row["clock"] for row in self.b.tasks])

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
        self.main.openPanel()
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

    def test_dock_face_choices(self):
        self.b.tools.configure(dict(start_docked=True,reduce_motion=True,activation="仅点击"))
        self.load()
        panel=self.panel
        self.assertTrue(QTest.qWaitForWindowExposed(panel,1500))
        self.assertEqual(self.b.tools.prefs["dock_face"],"cloud")
        face=panel.findChild(QObject,"dockFace")
        self.main.show()
        self.main.setProperty("section","settings");QTest.qWait(120)
        QMetaObject.invokeMethod(self.main.findChild(QObject,"group浮标与透明度"),"clicked");QTest.qWait(100)
        picker=self.main.findChild(QObject,"dockChoicePanel")
        self.assertFalse(picker.property("opened"))
        self.assertEqual(picker.property("total"),18)
        self.assertEqual(picker.property("optionCount"),0)
        QMetaObject.invokeMethod(self.visual(self.main,"dockChoiceToggle"),"clicked");QTest.qWait(80)
        previews=set()
        groups=(("cloud","star","ghost","peach","text"),("cat","bunny","panda","frog","penguin"),
                ("jelly-cat","jelly-shiba","jelly-rabbit","jelly-panda","jelly-fox","jelly-penguin","jelly-bear","jelly-seal"))
        for category,styles in enumerate(groups):
            QMetaObject.invokeMethod(self.visual(self.main,"dockCategory_"+str(category)),"clicked");QTest.qWait(80)
            self.assertEqual(picker.property("optionCount"),len(styles))
            for style in styles:
                choice=self.visual(self.main,"dockChoice_"+style)
                QMetaObject.invokeMethod(choice,"clicked")
                QTest.qWait(120)
                self.assertTrue(choice.property("chosen"))
                self.assertEqual(self.store.data["floating"]["dock_face"],style)
                self.assertEqual(face.property("kind"),style)
                self.assertEqual(face.property("visible"),style!="text")
                self.assertEqual((panel.width(),panel.height()),(58,36))
                if style.startswith("jelly-"):
                    rest=face.findChild(QObject,"jellyRest")
                    if rest is None:
                        def get(node):
                            if node.objectName()=="jellyRest":return node
                            return next((x for child in node.childItems() if (x:=get(child)) is not None),None)
                        rest=get(face)
                    self.assertIsNotNone(rest,style);self.assertTrue(rest.property("assetReady"),style)
                shot=panel.grabWindow()
                if not shot.isNull():
                    self.assertGreater(shot.pixelColor(shot.width()//2,shot.height()//2).alpha(),100)
                    self.assertEqual(shot.pixelColor(1,1).alpha(),0)
                    previews.add(bytes(shot.constBits()))
                    if os.getenv("QINGYAN_PREVIEW"):
                        shot.save(str(Path(os.environ["QINGYAN_PREVIEW"])/(style+".png")))
                if style=="text":continue
                self.assertFalse(face.property("motion"))
                if os.getenv("QINGYAN_PREVIEW"):
                    face.setProperty("motion",True)
                    face.setProperty("happy",True)
                    QTest.qWait(125)
                    panel.grabWindow().save(str(Path(os.environ["QINGYAN_PREVIEW"])/(style+"-pop.png")))
                    QTest.qWait(330)
                    self.assertEqual(face.property("pulse"),0)
                    face.setProperty("happy",False)
                    face.setProperty("motion",False)
        if previews:self.assertEqual(len(previews),18)
        QMetaObject.invokeMethod(self.visual(self.main,"dockChoiceToggle"),"clicked");QTest.qWait(80)
        self.assertEqual(picker.property("optionCount"),0)
        reopened=Store(self.folder/"store.sqlite",self.folder/"none")
        try:self.assertEqual(Workspace(reopened).data["floating"]["dock_face"],"jelly-seal")
        finally:reopened.close()

    def test_dock_library_native_selection_and_blink(self):
        self.b.tools.configure(dict(start_docked=True,activation="仅点击",reduce_motion=False,
                                    display_mode=1,pinned=True,edge="right"))
        self.load();panel=self.panel;self.main.show()
        self.main.setProperty("section","settings");QTest.qWait(180)
        prefs=self.main.findChild(QObject,"preferencesPage")
        flick=prefs.property("contentItem")
        def click(name):
            item=self.visual(self.main,name)
            dy=item.mapToScene(QPointF(0,0)).y()-flick.mapToScene(QPointF(0,0)).y()
            y=max(0,min(flick.property("contentHeight")-flick.height(),flick.property("contentY")+dy-25))
            flick.setProperty("contentY",y);QTest.qWait(100)
            pos=item.mapToScene(QPointF(item.width()/2,item.height()/2)).toPoint()
            self.assertTrue(self.main.contentItem().contains(QPointF(pos)),name)
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,pos);QTest.qWait(150)
        def capture(name,window):
            target=os.getenv("QY46_PREVIEW")
            if target:
                Path(target).mkdir(parents=True,exist_ok=True)
                self.assertTrue(window.grabWindow().save(str(Path(target)/(name+".png"))))
        click("group浮标与透明度")
        picker=self.visual(self.main,"dockChoicePanel")
        self.assertFalse(picker.property("opened"))
        click("dockChoiceToggle")
        click("dockCategory_2")
        self.assertEqual(picker.property("optionCount"),8)
        flick.setProperty("contentY",max(0,flick.property("contentY")-65));QTest.qWait(100)
        capture("animal-library",self.main)
        click("dockChoice_jelly-cat")
        self.assertEqual(self.b.tools.prefs["dock_face"],"jelly-cat")
        choice=self.visual(self.main,"dockChoice_jelly-cat")
        choice.forceActiveFocus();QTest.keyClick(self.main,Qt.Key_Right);QTest.keyClick(self.main,Qt.Key_Return);QTest.qWait(120)
        self.assertEqual(self.b.tools.prefs["dock_face"],"jelly-shiba")
        face=self.visual(panel,"dockFace")
        self.assertTrue(face.property("animal"))
        self.assertTrue(self.visual(panel,"jellyRest").property("assetReady"))
        click("dockChoiceToggle");self.assertFalse(picker.property("opened"))
        self.assertEqual(picker.property("optionCount"),0)
        capture("library-collapsed",self.main)
        # All selected animals render at the physical dock button; the eight
        # assets are not eight windows. Keep existing panel and input geometry.
        for style in ("jelly-cat","jelly-shiba","jelly-rabbit","jelly-panda","jelly-fox","jelly-penguin","jelly-bear","jelly-seal"):
            self.b.tools.configure(dict(dock_face=style,dock_size=100))
            QTest.qWait(100);self.assertEqual((panel.width(),panel.height()),(58,36))
            self.assertTrue(self.visual(panel,"jellyRest").property("assetReady"),style)
            rest=self.visual(panel,"jellyRest")
            self.assertTrue(rest.parentItem().width()<=panel.width())
            grab=panel.grabWindow()
            self.assertFalse(grab.isNull(),style)
            self.assertGreater(grab.pixelColor(grab.width()//2,grab.height()//2).alpha(),100)
            capture(style+"-dock-actual",panel)
        self.b.tools.configure(dict(dock_face="jelly-cat",dock_size=200,edge="left"))
        QTest.qWait(160)
        self.assertEqual((panel.width(),panel.height()),(116,72))
        self.assertTrue(panel.screen().availableGeometry().contains(panel.geometry()))
        self.assertEqual(panel.x(),panel.screen().availableGeometry().x())
        capture("cat-left-dock",panel)
        self.b.tools.configure(dict(edge="right"))
        QTest.qWait(140)
        self.assertEqual(panel.geometry().right(),panel.screen().availableGeometry().right())
        # Wait for the real idle timer rather than forcing a synthetic eye pose.
        QTest.mouseMove(self.main,QPoint(20,20));QTest.qWait(100)
        capture("cat-right-rest",panel)
        idle=face.findChild(QObject,"dockIdleTimer")
        idle.setProperty("interval",200)
        seen=False
        for _ in range(45):
            QTest.qWait(25)
            if face.property("lid")>0 and face.property("breath")>0:
                blink=self.visual(panel,"jellyBlink")
                self.assertTrue(blink.property("assetReady"));capture("cat-right-blink",panel);seen=True;break
        self.assertTrue(seen,"visible native blink and breathing")
        self.b.tools.configure(dict(reduce_motion=True));QTest.qWait(50)
        self.assertEqual(face.property("lid"),0);self.assertEqual(face.property("breath"),0)
        self.assertFalse(idle.property("running"))
        original=panel
        self.main.hide()
        QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,QPoint(50,30));QTest.qWait(150)
        self.assertTrue(panel.property("expanded"));self.assertIs(panel,original)

    def test_mechanical_index_actual_rows(self):
        self.b.editNote("把上午的灵感整理成三条记录\n午后留半小时看新版原型\n把喜欢的配色收进素材夹\n整理本周笔记，留给周末回看\n给下一次迭代留一个小想法")
        self.b.flush();self.b.tools.configure(dict(pinned=True,display_mode=1))
        self.load();self.main.show();QTest.qWait(200)
        target=os.getenv("QY46_PREVIEW")
        def capture(name,window=self.main):
            if target:
                Path(target).mkdir(parents=True,exist_ok=True)
                self.assertTrue(window.grabWindow().save(str(Path(target)/(name+".png"))))
        def children(node):
            yield node
            for child in node.childItems():yield from children(child)
        def plates(index):
            return [p for p in children(index) if p.objectName().startswith("indexPlate-")]
        field=self.visual(self.main,"mainEditor")
        initial=self.visual(self.main,"recordIndex1")
        self.assertEqual(initial.property("formatted"),"01")
        self.assertEqual(len(plates(initial)),2)
        self.assertLessEqual(initial.property("implicitWidth"),initial.width())
        self.assertEqual(initial.property("plate").name(),"#eee0c1")
        capture("mechanical-main-light")
        # Use the actual six-dot press-and-hold and drag entry from the UI.
        def grip(n):
            g=self.visual(self.main,"noteActionGrip"+str(n))
            return g.mapToScene(QPointF(g.width()/2,g.height()/2)).toPoint()
        p,q=grip(1),grip(3)
        QTest.mousePress(self.main,Qt.LeftButton,Qt.NoModifier,p)
        QTest.qWait(395);self.assertTrue(field.property("arranging"))
        QTest.mouseMove(self.main,p+QPoint(0,8),delay=15);QTest.mouseMove(self.main,q,delay=25)
        copy=self.visual(self.main,"dragIndex1")
        self.assertEqual(copy.property("value"),3)
        turning=any(x.property("turning") for x in plates(copy))
        capture("mechanical-drag")
        QTest.qWait(210)
        self.assertEqual(copy.property("formatted"),"03")
        self.assertTrue(turning,"each changed digit actually flips while sorting")
        QTest.mouseRelease(self.main,Qt.LeftButton,Qt.NoModifier,q);QTest.qWait(340)
        self.assertTrue(self.b.noteText.splitlines()[2].startswith("把上午"))
        self.assertEqual(self.visual(self.main,"recordIndex3").property("formatted"),"03")
        # Insert two real keyboard actions before a line. The unchanged
        # following entries acquire new ordinal values and flip without
        # changing the text or hijacking the selection.
        field.forceActiveFocus()
        QTest.keyClick(self.main,Qt.Key_Home,Qt.ControlModifier)
        for key in (Qt.Key_N,Qt.Key_E,Qt.Key_W):QTest.keyClick(self.main,key)
        QTest.keyClick(self.main,Qt.Key_Return)
        QTest.qWait(35)
        inserted=self.visual(self.main,"recordIndex3")
        self.assertEqual(inserted.property("initialValue"),2,field.property("handleMarks").toVariant())
        self.assertTrue(any(p.property("turning") for p in plates(inserted)))
        QTest.qWait(210)
        self.assertEqual(inserted.property("formatted"),"03")
        self.assertTrue(field.property("text").startswith("new\n"))
        QTest.keyClick(self.main,Qt.Key_Home,Qt.ControlModifier)
        QTest.keyClick(self.main,Qt.Key_End,Qt.ShiftModifier)
        QTest.keyClick(self.main,Qt.Key_Delete)
        QTest.keyClick(self.main,Qt.Key_Delete)
        QTest.qWait(35)
        deleted=self.visual(self.main,"recordIndex2")
        self.assertEqual(deleted.property("initialValue"),3)
        self.assertTrue(any(p.property("turning") for p in plates(deleted)))
        QTest.qWait(210)
        self.assertFalse(field.property("text").startswith("new"))
        # Main retains H; mini uses the selected C letterpress impression.
        self.main.openPanel();QTest.qWait(250)
        mini=self.visual(self.panel,"floatingEditor")
        mini_index=self.visual(self.panel,"recordIndex1")
        self.assertEqual(mini_index.property("formatted"),"01")
        self.assertLessEqual(mini_index.property("implicitWidth"),mini_index.width())
        self.assertTrue(mini_index.property("stamp"))
        self.assertFalse(mini_index.property("animate"))
        self.assertEqual(mini_index.property("plate").name(),"#718a96")
        self.assertIsNotNone(mini_index.findChild(QObject,"letterpressFace"))
        self.assertEqual(len(plates(mini_index)),0)
        self.assertFalse(field.property("indexStamp"))
        capture("letterpress-mini-light",self.panel)
        self.b.tools.configure(dict(appearance="深色",reduce_motion=True))
        text="\n".join("合成序号 %03d"%i for i in range(1,111))
        self.b.editNote(text);self.b.flush();self.main.show();QTest.qWait(300)
        scroll=field.property("viewport")
        rect=field.positionToRectangle(text.index("合成序号 098"))
        scroll.setProperty("contentY",max(0,rect.y()-10));QTest.qWait(200)
        self.assertIn(100,[r["num"] for r in field.property("marks").toVariant()],(scroll.property("contentY"),rect.y(),field.property("offsets").toVariant()[-1]))
        idx=self.visual(self.main,"recordIndex100")
        self.assertEqual(idx.property("formatted"),"100")
        self.assertEqual(len([p for p in plates(idx) if p.isVisible()]),3)
        self.assertEqual(idx.property("plate").name(),"#4c493f")
        self.assertTrue(all(not p.property("turning") for p in plates(idx)))
        self.assertLessEqual(idx.property("implicitWidth"),idx.width())
        capture("mechanical-main-dark-three-digits")
        for size in (12,17,28):
            self.b.tools.configure(dict(journal_size=size,mini_size=size))
            QTest.qWait(150)
            for window,editor in [(self.main,field),(self.panel,mini)]:
                v=editor.property("viewport")
                rect=editor.positionToRectangle(text.index("合成序号 098"))
                v.setProperty("contentY",max(0,rect.y()-10));QTest.qWait(100)
                index=self.visual(window,"recordIndex100")
                self.assertLessEqual(index.property("implicitWidth"),index.width()+.01)
                self.assertLessEqual(index.x()+index.width()+3,editor.property("leftPadding"))
                self.assertTrue(all(not p.property("turning") for p in plates(index)))
                if window is self.panel:
                    self.assertTrue(index.property("stamp"))
                    self.assertEqual(index.property("plate").name(),"#a7bdc6")
                    self.assertEqual(index.property("ink").name(),"#23343d")
                    self.assertIsNotNone(index.findChild(QObject,"letterpressFace"))
        self.assertEqual(self.b.noteText,text)
        capture("letterpress-mini-dark-three-digits",self.panel)
        self.b.tools.configure(dict(journal_numbers=False,mini_numbers=False));QTest.qWait(150)
        self.assertFalse(self.visual(self.main,"mainEditor").property("showNumbers"))
        self.assertFalse(self.visual(self.panel,"floatingEditor").property("showNumbers"))

    def test_new_animal_dpi_and_index_bounds(self):
        self.b.tools.configure(dict(start_docked=True,reduce_motion=True,activation="仅点击",display_mode=1,pinned=True))
        text="\n".join("DPI合成记录 %03d"%i for i in range(1,108))
        self.b.editNote(text);self.b.flush();self.load()
        panel=self.panel;face=self.visual(panel,"dockFace")
        self.assertTrue(QTest.qWaitForWindowExposed(panel,1500))
        # Each asset stays within the original hit box. No duplicate dock window.
        for edge in ("left","right"):
            for size in (75,200):
                for style in ("jelly-cat","jelly-shiba","jelly-rabbit","jelly-panda","jelly-fox","jelly-penguin","jelly-bear","jelly-seal"):
                    self.b.tools.configure(dict(dock_face=style,dock_size=size,edge=edge))
                    QTest.qWait(70)
                    self.assertEqual((panel.width(),panel.height()),(round(58*size/100),round(36*size/100)))
                    self.assertTrue(panel.screen().availableGeometry().contains(panel.geometry()))
                    art=self.visual(panel,"jellyRest")
                    self.assertTrue(art.property("assetReady"))
                    self.assertEqual(face.property("kind"),style)
                    self.assertLessEqual(art.width(),panel.width())
                    # Crop uses shared RGBA artwork; all four native corner pixels stay transparent.
                    shot=panel.grabWindow();self.assertFalse(shot.isNull())
                    self.assertGreater(shot.pixelColor(shot.width()//2,shot.height()//2).alpha(),100)
                    self.assertEqual(shot.pixelColor(0,0).alpha(),0)
        self.main.show();self.main.openPanel();QTest.qWait(180);self.main.show();QTest.qWait(120)
        for window,name in ((self.main,"mainEditor"),(panel,"floatingEditor")):
            field=self.visual(window,name)
            rect=field.positionToRectangle(text.index("DPI合成记录 099"))
            scroll=field.property("viewport")
            scroll.setProperty("contentY",max(0,rect.y()-8));QTest.qWait(130)
            idx=self.visual(window,"recordIndex100")
            self.assertEqual(idx.property("formatted"),"100")
            self.assertLessEqual(idx.property("implicitWidth"),idx.width()+.01)
            self.assertFalse(idx.property("animate"))
        self.assertEqual(self.b.noteText,text)

    def test_row_actions(self):
        b=self.b
        b.selectPage("")
        b.editNote("甲\n乙\n丙")
        a,c=b.tools.lineKey(1),b.tools.lineKey(3)
        self.assertTrue(b.tools.arrangeRow(c,a,"move"))
        self.assertEqual(b.noteText,"丙\n甲\n乙")
        self.assertTrue(b.tools.arrangeRow(a,"","pin"))
        self.assertTrue(b.tools.rowPinned(a))
        self.assertEqual(b.noteText,"甲\n丙\n乙")
        self.assertTrue(b.tools.arrangeRow(c,"","remove"))
        self.assertEqual(b.noteText,"甲\n乙")
        b.selectPage("@tasks")
        for name in ("one","two","three"):b.saveTask("",name,"","",0)
        first,last=b.tasks[0]["id"],b.tasks[-1]["id"]
        self.assertTrue(b.tools.arrangeRow(last,first,"move"))
        self.assertEqual(b.tasks[0]["id"],last)
        self.assertTrue(b.tools.arrangeRow(first,"","pin"))
        self.assertEqual(b.tasks[0]["id"],first)

    def test_type_cards(self):
        self.load()
        self.main.show()
        self.main.setProperty("section","settings")
        QTest.qWait(180)
        find=lambda key:self.main.findChild(QObject,key)
        self.assertFalse(find("journal_size").isVisible())
        QMetaObject.invokeMethod(find("group记录排版"),"clicked")
        QTest.qWait(100)
        self.assertTrue(find("journal_size").isVisible())
        for name,value in (("journal_size",21),("journal_gap",190),("mini_size",14),("mini_gap",126),("journal_space",18),("mini_space",4)):
            bar=find(name)
            before=self.b.tools.prefs[name]
            bar.setProperty("pressed",True)
            bar.setProperty("value",value)
            QTest.qWait(100)
            sample=find(name.split("_")[0]+"Preview")
            self.assertEqual(sample.property("entrySpace") if name.endswith("space") else sample.property("gapPercent") if name.endswith("gap") else sample.property("font").pixelSize(),value)
            self.assertEqual(self.b.tools.prefs[name],before)
            bar.setProperty("pressed",False)
            QTest.qWait(100)
            self.assertEqual(self.b.tools.prefs[name],value)
        for name in ("journal_numbers","mini_rules"):
            switch=find(name)
            switch.setProperty("checked",False)
            QMetaObject.invokeMethod(switch,"clicked")
            QTest.qWait(80)
        self.assertFalse(find("journalPreview").property("showNumbers"))
        self.assertTrue(find("journalPreview").property("showRules"))
        self.assertTrue(find("miniPreview").property("showNumbers"))
        self.assertFalse(find("miniPreview").property("showRules"))
        db=Store(self.store.path,self.folder/"none")
        try:
            self.assertEqual([db.data["floating"][k] for k in ("journal_space","mini_space","journal_numbers","mini_rules")],[18,4,False,False])
            self.assertEqual([db.data["floating"][k] for k in ("journal_size","journal_gap","mini_size","mini_gap")],[21,190,14,126])
        finally:db.close()
        self.assertEqual(find("mainEditor").property("font").pixelSize(),21)
        self.assertEqual(self.panel.findChild(QObject,"floatingEditor").property("gapPercent"),126)
        QMetaObject.invokeMethod(find("journalReset"),"clicked")
        self.assertEqual(self.b.tools.prefs["journal_gap"],122)
        self.assertEqual(self.b.tools.prefs["mini_gap"],126)
        QMetaObject.invokeMethod(find("group键盘快捷键"),"clicked")
        QTest.qWait(100)
        self.assertFalse(find("journal_size").isVisible())
        self.main.resize(650,640)
        self.main.setProperty("section","workspace")
        find("mainEditor").setProperty("text","整理链接并跟进供应商进度"*8+"\n完成今日记录")
        QTest.qWait(240)
        editor=find("mainEditor")
        self.assertTrue(editor.property("slim"))
        self.assertGreater(editor.width(),450)
        marks=editor.property("marks").toVariant()
        self.assertGreater(marks[0]["span"],marks[0]["h"])
        self.assertGreater(marks[1]["top"]-marks[0]["top"],marks[0]["span"])

    def test_dock_size_live_preview_and_geometry(self):
        self.b.tools.configure(dict(start_docked=True,reduce_motion=True,activation="仅点击",
                                    display_mode=1,pinned=True,edge="right"))
        self.load()
        panel=self.panel
        self.main.show()
        self.main.setProperty("section","settings")
        QTest.qWait(120)
        QMetaObject.invokeMethod(self.main.findChild(QObject,"group浮标与透明度"),"clicked")
        QTest.qWait(100)
        for pref,value in (("tab_opacity",63.7),("opacity",81.3)):
            opacity=self.main.findChild(QObject,pref+"Slider")
            opacity.setProperty("pressed",True)
            opacity.setProperty("value",value)
            opacity.setProperty("pressed",False)
            QTest.qWait(90)
            self.assertAlmostEqual(self.b.tools.prefs[pref],value)
        slider=self.main.findChild(QObject,"dockSizeSlider")
        preview=self.main.findChild(QObject,"dockSizePreview")
        face=panel.findChild(QObject,"dockFace")
        self.assertEqual(slider.property("value"),100)
        self.assertTrue(slider.setProperty("pressed",True))
        self.assertTrue(slider.setProperty("value",200))
        QTest.qWait(120)
        self.assertEqual(self.b.tools.prefs["dock_size"],100)
        self.assertEqual(preview.property("width"),116)
        self.assertEqual(face.property("width"),116)
        self.assertEqual((panel.width(),panel.height()),(116,72))
        slider.setProperty("pressed",False)
        QTest.qWait(100)
        self.assertEqual(self.store.data["floating"]["dock_size"],200)
        for size,width,height in ((75,44,27),(100,58,36),(150,87,54),(200,116,72)):
            self.b.tools.configure(dict(dock_size=size))
            QTest.qWait(120)
            self.assertEqual(slider.property("value"),size)
            self.assertEqual((panel.width(),panel.height()),(width,height))
            self.assertEqual(face.property("sizeFactor"),size/100)
            self.assertEqual(preview.property("sizeFactor"),size/100)
            shot=panel.grabWindow()
            if not shot.isNull():
                self.assertGreater(shot.pixelColor(shot.width()//2,shot.height()//2).alpha(),100)
                self.assertEqual(shot.pixelColor(0,0).alpha(),0)
                if os.getenv("QINGYAN_PREVIEW"):
                    shot.save(str(Path(os.environ["QINGYAN_PREVIEW"])/("size-"+str(size)+".png")))
        reopened=Store(self.folder/"store.sqlite",self.folder/"none")
        try:
            self.assertEqual(Workspace(reopened).data["floating"]["dock_size"],200)
        finally:
            reopened.close()
        for edge in ("left","top","bottom","right"):
            self.b.tools.configure(dict(edge=edge,offset=99999))
            QTest.qWait(80)
            screen=panel.screen().availableGeometry()
            self.assertTrue(screen.contains(panel.geometry()))
            self.assertEqual((panel.width(),panel.height()),(116,72))
        self.b.tools.configure(dict(dock_face="text"))
        QTest.qWait(100)
        self.assertEqual((panel.width(),panel.height()),(116,72))
        self.assertFalse(face.property("visible"))
        self.b.tools.configure(dict(dock_face="cloud"))
        self.main.hide()
        QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,QPoint(95,40))
        QTest.qWait(140)
        self.assertTrue(panel.property("expanded"))
        self.assertGreater(panel.width(),116)
        self.b.services.miniRequested.emit()
        QTest.qWait(140)
        self.assertEqual((panel.width(),panel.height()),(116,72))
        reset=self.main.findChild(QObject,"dockSizeReset")
        QMetaObject.invokeMethod(reset,"clicked")
        QTest.qWait(100)
        self.assertEqual(self.b.tools.prefs["dock_size"],100)
        self.assertEqual((panel.width(),panel.height()),(58,36))

    def test_explicit_mini_stays_open(self):
        self.b.tools.configure(dict(start_docked=True,display_mode=1,pinned=False,
                                    activation="仅点击",mini_leave_ms=120,hide_ms=400))
        self.load()
        panel=self.panel
        QTest.qWait(160)
        QTest.mouseMove(panel,QPoint(22,15))
        QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,QPoint(22,15))
        QTest.mouseMove(panel,QPoint(-100,15))
        QTest.qWait(820)
        self.assertTrue(panel.property("expanded"))
        self.assertFalse(panel.property("quickLeave"))
        self.b.services.miniRequested.emit()
        QTest.qWait(400)
        self.assertFalse(panel.property("expanded"))
        self.b.services.miniRequested.emit()
        QTest.qWait(960)
        self.assertTrue(panel.isVisible() and panel.property("expanded"))
        self.assertGreater(panel.width(),200)
        self.assertEqual(panel.property("miniPhase"),1)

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


class UpdateRecovery(unittest.TestCase):
    def test_interrupted_download(self):
        from http.client import RemoteDisconnected
        from unittest.mock import Mock
        import io, updater, hashlib
        from clipmini_qt.update_check import check_release
        payload = b"test payload"
        version = updater.Release("v3.0.2", "https://github.com/test", len(payload),
                                  hashlib.sha256(payload).hexdigest(), 42)
        messages = []
        with TemporaryDirectory() as tmp, patch("clipmini_qt.update_check.time.sleep"), \
             patch.object(updater, "latest", side_effect=RemoteDisconnected()), patch.object(updater, "mirror_latest", return_value=version), \
             patch.object(updater, "fetch", side_effect=[RemoteDisconnected(), io.BytesIO(payload)]) as fetch:
            exe = Path(tmp)/"app.exe"
            release, stage = check_release("3.0.1", exe, messages.append, Mock())
            self.assertEqual(release, version)
            self.assertEqual((stage/"release.bin").read_bytes(), payload)
            self.assertEqual(list(exe.parent.iterdir()), [stage])
            self.assertEqual(fetch.call_args_list[0].args[0], updater.MIRROR+"/v3.0.2/clipmini.exe")
            self.assertEqual(fetch.call_args.args[0], version.url)
            self.assertIn("查询中断 · 重试 1/2", messages)
            self.assertIn("下载中断 · 重试 1/2", messages)

    def test_update_error_reporting(self):
        import updater
        from unittest.mock import Mock
        from urllib.error import HTTPError
        from clipmini_qt.update_check import check_release
        with patch("clipmini_qt.update_check.time.sleep"), patch.object(updater, "latest") as latest, patch.object(updater, "mirror_latest") as mirror:
            latest.side_effect = HTTPError("https://example.org", 403, "private", {}, None)
            mirror.side_effect = latest.side_effect
            log = Mock()
            self.assertIn("查询 · HTTP 403", check_release("3.0.1", Path("test"), Mock(), log))
            self.assertNotIn("private", str(log.mock_calls))
            self.assertEqual(latest.call_count, 1)
            latest.side_effect = mirror.side_effect = TimeoutError()
            self.assertIn("连接超时", check_release("3.0.1", Path("test"), Mock(), log))
            self.assertEqual(latest.call_count, 3)
            self.assertEqual(mirror.call_count, 2)
            latest.side_effect = None
            latest.return_value = updater.Release("v3.0.2", "https://github.com/test", 8, "0"*64)
            with patch.object(updater, "prepare", side_effect=ValueError()) as prepare:
                self.assertIn("v3.0.2 下载 · 数据校验失败", check_release("3.0.1", Path("test"), Mock(), log))
                self.assertEqual(prepare.call_count, 1)

    def test_mirror_routes_and_integrity(self):
        import io, updater, hashlib
        from unittest.mock import Mock
        from urllib.error import HTTPError
        from clipmini_qt.update_check import check_release
        payload = b"verified"
        version = updater.Release("v3.0.2", "https://github.com/test", len(payload),
                                  hashlib.sha256(payload).hexdigest(), 42)
        with TemporaryDirectory() as tmp, patch("clipmini_qt.update_check.time.sleep"), \
             patch.object(updater, "latest", return_value=version), \
             patch.object(updater, "fetch", side_effect=[ConnectionResetError(), io.BytesIO(payload)]) as fetch:
            exe = Path(tmp)/"app.exe"
            release, stage = check_release("3.0.1", exe, Mock(), Mock())
            self.assertEqual(fetch.call_args.args[0], updater.MIRROR+"/v3.0.2/clipmini.exe")
            self.assertEqual((stage/"release.bin").read_bytes(), payload)
        with TemporaryDirectory() as tmp, patch("clipmini_qt.update_check.time.sleep"), \
             patch.object(updater, "latest", side_effect=HTTPError("https://github.com",403,"",{},None)), \
             patch.object(updater, "mirror_latest", return_value=version), \
             patch.object(updater, "fetch", return_value=io.BytesIO(b"tampered")) as fetch:
            result = check_release("3.0.1", Path(tmp)/"app.exe", Mock(), Mock())
            self.assertIn("校验失败", result)
            self.assertEqual(fetch.call_count, 1)
            self.assertFalse(list(Path(tmp).iterdir()))
        with self.assertRaises(ValueError):
            updater.TrustedRedirect().redirect_request(updater.request.Request(updater.MIRROR+"/latest"),
                None,302,"",{},"https://github.com/other")
