import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
from PySide6.QtCore import QObject, QRect, Qt, QUrl, QMetaObject
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.desktop import crop_for
from clipmini_qt.store import Store, Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure


class Geometry(unittest.TestCase):
    def test_capture_coordinates(self):
        left=QRect(-1600,-170,1600,900)
        self.assertEqual(crop_for(QRect(-600,-20,600,500),left),QRect(1000,150,600,500))
        self.assertIsNone(crop_for(QRect(-400,-20,600,500),left))
        self.assertIsNone(crop_for(QRect(-400,0,58,36),left))


@unittest.skipUnless(os.getenv("CHECK_DESKTOP"),"requires Windows compositor")
class Compositor(unittest.TestCase):
    def test_desktop_changes_under_glass(self):
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root))
            b.poll.stop()
            b.cloud.pair=None
            b.tools.configure(dict(desktop=True, pinned=True, reduce_motion=True,offset=32))
            engine=QQmlApplicationEngine()
            b.desktop.install(engine)
            engine.rootContext().setContextProperty("backend",b)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            main=engine.rootObjects()[0]
            panel=main.findChild(QObject,"floatingWindow")
            # Synthetic solid desktop underneath. Never persist or publish captured pixels.
            background=QWidget(None,Qt.WindowType.FramelessWindowHint)
            background.setGeometry(app.primaryScreen().availableGeometry())
            try:
                background.setStyleSheet("background:rgb(240,20,30)")
                background.show()
                background.raise_()
                QTest.qWait(300)
                main.close()
                QTest.qWait(1650)
                self.assertTrue(panel.property("liveRequested"))
                self.assertTrue(b.desktop.source,b.desktop.state)
                red=b.desktop.provider.frame.pixelColor(30,30)
                self.assertGreater(red.red()-red.blue(),120,"did not see red behind panel")
                first=panel.grabWindow()
                background.setStyleSheet("background:rgb(10,20,245)")
                background.update()
                QTest.qWait(1550)
                blue=b.desktop.provider.frame.pixelColor(30,30)
                self.assertGreater(blue.blue()-blue.red(),120,"did not see blue behind panel")
                second=panel.grabWindow()
                self.assertFalse(first.isNull())
                self.assertNotEqual(first,second)
                self.assertFalse(b.clips)
                QMetaObject.invokeMethod(panel,"foldNow")
                QTest.qWait(150)
                self.assertIsNone(b.desktop.affinity.handle)
                self.assertFalse(b.desktop.timer.isActive())
                self.assertFalse(b.desktop.source)
            finally:
                b.desktop.stop()
                panel.hide()
                background.hide()
                engine.deleteLater()
                QTest.qWait(80)
                b.clipboard.dataChanged.disconnect(b.capture)
                b.tools._temp.cleanup()
                store.close()
                for h in b.log.handlers[:]:
                    h.close()
                    b.log.removeHandler(h)
