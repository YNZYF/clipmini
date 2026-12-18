"""Actual QML window smoke and interaction tests using isolated temporary storage."""
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
import tempfile
from pathlib import Path
import unittest
try:
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtCore import QPointF,QObject,QUrl,QMetaObject,Qt
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from clipmini_qt.controller import Controller
except ImportError:
    QApplication=None
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure

@unittest.skipIf(QApplication is None,"PySide6 not installed")
class QmlInteractions(unittest.TestCase):
    def test_edit_task_close_reopen(self):
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            store=Store(folder/"data.sqlite",folder/"legacy.json")
            backend=Controller(Workspace(store),folder,configure(folder))
            backend.poll.stop()
            backend.cloud.pair=None
            engine=QQmlApplicationEngine()
            engine.rootContext().setContextProperty("backend",backend)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            self.assertTrue(engine.rootObjects())
            main=engine.rootObjects()[0]
            self.assertTrue(main.isVisible())
            QTest.qWait(100)
            editor=main.findChild(QObject,"mainEditor")
            self.assertIsNotNone(editor)
            editor.forceActiveFocus()
            QTest.qWait(40)
            editor.setProperty("text","direct edit")
            self.assertEqual(backend.noteText,"direct edit")
            self.assertTrue(backend.flush())
            editor.setProperty("text","")
            self.assertTrue(backend.flush())
            self.assertEqual(backend.noteText,"")
            backend.undoNote()
            self.assertEqual(backend.noteText,"direct edit")
            backend.selectPage("@tasks")
            QTest.qWait(50)
            def click(item):
                pos=item.mapToScene(QPointF(item.width()/2,item.height()/2)).toPoint()
                QTest.mouseClick(main,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,pos)
                QTest.qWait(60)
            quick=main.findChild(QObject,"mainQuick")
            click(quick)
            quick.setProperty("text","quick note")
            QTest.keyClick(main,Qt.Key.Key_Return)
            self.assertEqual(backend.tasks[0]["text"],"quick note")
            backend.toggleTask(backend.tasks[0]["id"])
            self.assertTrue(backend.tasks[0]["completed"])
            button=main.findChild(QObject,"mainNewTask")
            click(button)
            QTest.qWait(50)
            title=main.findChild(QObject,"mainTaskTitle")
            title.setProperty("text","meeting")
            save=main.findChild(QObject,"mainTaskSave")
            click(save)
            self.assertEqual(backend.tasks[0]["text"],"meeting")
            # Leave a second, invalid draft open: closing must never raise a modal loop.
            click(button)
            title.setProperty("text","")
            main.close()
            QTest.qWait(250)
            self.assertFalse(main.isVisible())
            floating=main.findChild(QObject,"floatingWindow")
            self.assertTrue(floating.property("visible"))
            floating.setProperty("pinned",False)
            QMetaObject.invokeMethod(floating,"collapse",Qt.ConnectionType.DirectConnection)
            QTest.qWait(300)
            self.assertTrue(floating.property("visible"))
            self.assertEqual(floating.property("width"),58)
            QMetaObject.invokeMethod(floating,"showPanel",Qt.ConnectionType.DirectConnection)
            QTest.qWait(300)
            self.assertTrue(floating.property("expanded"))
            backend.selectPage("")
            field=main.findChild(QObject,"floatingEditor")
            field.forceActiveFocus()
            QTest.qWait(60)
            field.setProperty("text","待办")
            self.assertEqual(backend.noteText,"待办")
            field.setProperty("text","")
            self.assertTrue(backend.flush())
            self.assertEqual(backend.work.note_text(),"")
            floating.hide()
            engine.deleteLater()
            QTest.qWait(20)
            backend.tools._temp.cleanup()
            backend.clipboard.dataChanged.disconnect(backend.capture)
            store.close()
            for handler in backend.log.handlers[:]:
                handler.close()
                backend.log.removeHandler(handler)

if __name__=="__main__":unittest.main()
