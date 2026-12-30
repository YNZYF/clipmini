import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
from PySide6.QtCore import QObject,QUrl,QMetaObject
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PIL import Image
from clipmini_qt.controller import Controller
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure
from clipmini_qt.conversion.image_adapter import svg_image

class QtConversion(unittest.TestCase):
    def test_duplicate_progress_does_not_rebuild_qml(self):
        import json
        from PySide6.QtTest import QSignalSpy
        app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root));b.poll.stop();b.cloud.pair=None
            c=b.conversion
            try:
                c._running["fixture"]={"id":"fixture","paths":["test.png"],"action":"jpg","base":root,"percent":0}
                spy=QSignalSpy(c.changed)
                c._progress();self.assertEqual(spy.count(),0)
                (root/"progress.json").write_text(json.dumps({"percent":25}))
                c._progress();self.assertEqual(spy.count(),1)
                c._progress();c._progress();self.assertEqual(spy.count(),1)
                (root/"progress.json").write_text(json.dumps({"percent":72}))
                c._progress();self.assertEqual(spy.count(),2)
                self.assertEqual(c.active[0]["percent"],72)
            finally:
                c._running.clear();c.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();store.close()

    def test_existing_qml_and_worker(self):
        app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root));b.poll.stop();b.cloud.pair=None
            engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("backend",b)
            b.desktop.install(engine);b.desktopPins.install(engine)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            try:
                self.assertTrue(engine.rootObjects(),"Conversion QML must load with full original main window")
                main=engine.rootObjects()[0];main.setProperty("section","格式转换");QTest.qWait(100)
                self.assertIsNotNone(main.findChild(QObject,"conversionRing"))
                self.assertTrue(main.findChild(QObject,"conversionPage").property("visible"))
                p=root/"synthetic.png";Image.new("RGBA",(38,30),(20,140,200,100)).save(p)
                before=p.read_bytes();b.conversion.addUrls([QUrl.fromLocalFile(str(p)).toString()])
                self.assertTrue(b.conversion.convert("webp","高清"))
                for _ in range(180):
                    if not b.conversion.active:break
                    QTest.qWait(100)
                self.assertFalse(b.conversion.active,b.conversion.status)
                self.assertTrue(b.conversion.results[0]["ok"],b.conversion.results)
                with Image.open(root/"synthetic.webp") as im:self.assertEqual(im.size,(38,30))
                self.assertEqual(p.read_bytes(),before)
                svg=root/"vector.svg";svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="20"><rect width="32" height="20" fill="#ff0000"/></svg>')
                self.assertEqual(svg_image(svg).size,(32,20))
                pdf=root/"vector.pdf";svg_image(svg,pdf=pdf)
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
                # Actual settings fold loads on demand and stores presets/order in the same v3 profile.
                main.setProperty("section","settings");QTest.qWait(100)
                header=main.findChild(QObject,"group格式转换")
                self.assertIsNotNone(header)
                QMetaObject.invokeMethod(header,"clicked");QTest.qWait(250)
                self.assertIsNotNone(main.findChild(QObject,"conversionSettingsPage"))
                self.assertTrue(b.conversion.configure({"quality":91,"dpi":180,"modifier":"Ctrl+Shift"}))
                self.assertTrue(b.conversion.savePreset("清晰方案","图片"))
                key=b.conversion.settings["presets"][0]["id"]
                self.assertTrue(b.conversion.configure({"quality":70}))
                b.conversion.applyPreset(key);self.assertEqual(b.conversion.settings["quality"],91)
                b.conversion.moveFormat("webp",0);self.assertEqual(b.conversion.formats[0]["action"],"webp")
                # An existing file really enters the conflict queue; user chooses numbered save.
                self.assertTrue(b.conversion.configure({"collision":"ask"}))
                self.assertTrue(b.conversion.convert("webp","默认"))
                self.assertEqual(len(b.conversion.conflicts),1)
                b.conversion.resolveConflict(b.conversion.conflicts[0]["id"],True)
                for _ in range(180):
                    if not b.conversion.active:break
                    QTest.qWait(100)
                self.assertTrue((root/"synthetic (2).webp").is_file())
                self.assertTrue(b.conversion.configure({"collision":"rename","clipboard_output":"image"}))
                from PySide6.QtGui import QImage,QColor
                temp=QImage(19,15,QImage.Format_ARGB32);temp.fill(QColor("#447799"))
                b.clipboard.setImage(temp);b.conversion.fromClipboard()
                self.assertEqual(len(b.conversion.files),1)
                self.assertTrue(b.conversion.convert("jpg","高清"))
                for _ in range(180):
                    if not b.conversion.active:break
                    QTest.qWait(100)
                self.assertTrue(b.conversion.results[0]["ok"],b.conversion.results)
                self.assertTrue(b.clipboard.mimeData().hasImage())
                self.assertEqual((b.clipboard.image().width(),b.clipboard.image().height()),(19,15))
            finally:
                b.conversion.stop();engine.deleteLater();QTest.qWait(50);b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();store.close()
