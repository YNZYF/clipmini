"""Exercise actual workbench user controls and produce real Qt window captures."""
import os,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
from PySide6.QtCore import QObject,QPoint,QPointF,QUrl,Qt,QMetaObject
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PIL import Image
from clipmini_qt.controller import Controller
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure

def item(root,name):
    found=root.findChild(QObject,name)
    if found is not None:return found
    def walk(obj):
        if obj.objectName()==name:return obj
        for child in obj.childItems():
            result=walk(child)
            if result is not None:return result
    return walk(root.contentItem())

def tap(window,name):
    target=item(window,name)
    assert target is not None,name
    assert target.property("visible") and target.property("enabled"),name
    p=target.mapToScene(QPointF(target.width()/2,target.height()/2))
    QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(round(p.x()),round(p.y())))
    QTest.qWait(160)

def wait_result(c):
    for _ in range(200):
        if not c.active:break
        QTest.qWait(100)
    assert not c.active and c.results[0]["ok"],c.results

class Workbench(unittest.TestCase):
    def test_clickable_directory_and_conversion(self):
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root));b.poll.stop();b.cloud.pair=None
            e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b)
            b.desktop.install(e);b.desktopPins.install(e)
            e.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            try:
                self.assertTrue(e.rootObjects())
                main=e.rootObjects()[0];main.setWidth(1040);main.setHeight(760);main.show();QTest.qWait(220)
                nav=item(main,"sideNav8");self.assertIsNotNone(nav);self.assertEqual(nav.property("glyph"),"convert")
                tap(main,"sideNav8");QTest.qWait(100)
                page=item(main,"conversionPage");self.assertIsNotNone(page)
                catalog=b.conversion.catalog
                self.assertEqual(len(catalog),8)
                self.assertEqual(sum(len(x["actions"]) for x in catalog),53)
                self.assertTrue(item(main,"formatTarget-webp").property("enabled"))
                self.assertIn("HEIC/HEIF",catalog[0]["hint"])
                self.assertIn("RAR",catalog[-2]["hint"])
                preview=os.environ.get("QY_UI_PREVIEW")
                if preview:
                    out=Path(preview);out.mkdir(parents=True,exist_ok=True)
                    image=main.grabWindow()
                    assert not image.isNull() and image.save(str(out/"01-format-catalog.png"))
                tap(main,"formatCategory-image");self.assertEqual(page.property("category"),"image")
                tap(main,"formatTarget-webp");self.assertEqual(page.property("selectedAction"),"webp")
                p=root/"sample.png";Image.new("RGBA",(122,81),(20,120,220,150)).save(p)
                before=p.read_bytes();b.conversion.addUrls([QUrl.fromLocalFile(str(p)).toString()]);QTest.qWait(130)
                self.assertTrue(page.property("selectedReady"))
                self.assertFalse(item(main,"formatTarget-png").property("enabled"))
                # Hiding applies to radial menus only, not the workbench and its direct actions.
                b.conversion.toggleFormat("webp","hidden");QTest.qWait(130)
                self.assertNotIn("webp",[r["action"] for r in b.conversion.get_options([str(p)])[2]])
                self.assertTrue(item(main,"formatTarget-webp").property("enabled"))
                if preview:
                    image=main.grabWindow();assert image.save(str(out/"02-selected-image.png"))
                tap(main,"formatSettings")
                popup=item(main,"formatParameters");self.assertTrue(popup.property("opened"))
                if preview:
                    QTest.qWait(250);assert main.grabWindow().save(str(out/"03-conversion-parameters.png"))
                popup.close();QTest.qWait(120)
                tap(main,"formatStart");wait_result(b.conversion)
                self.assertEqual(page.property("category"),"history")
                with Image.open(root/"sample.webp") as im:self.assertEqual(im.size,(122,81))
                self.assertEqual(p.read_bytes(),before)
                # Previous-result windows must yield to the next real drag's gate/ring.
                progress=item(main,"conversionProgress");self.assertIsNotNone(progress)
                self.assertTrue(progress.property("visible"))
                b.conversion.open_probe(QPoint(230,230));QTest.qWait(100)
                self.assertEqual(b.conversion.ringStage,1)
                self.assertFalse(progress.property("visible"))
                b.conversion.end_drag();QTest.qWait(100)
                self.assertTrue(progress.property("visible"))
                # Click-mode ring is the same menu as OLE drag, including a real conversion.
                self.assertTrue(b.conversion.showSelectionRing());QTest.qWait(200)
                ring=item(main,"conversionRing");self.assertEqual(b.conversion.ringStage,2)
                self.assertTrue(b.conversion.ringClickMode)
                top=QPoint(round(ring.width()/2),round(ring.height()/2-ring.property("baseR")*.70))
                QTest.mouseMove(ring,top);QTest.qWait(80);QTest.mouseClick(ring,Qt.LeftButton,Qt.NoModifier,top)
                wait_result(b.conversion)
                self.assertEqual(b.conversion.ringStage,3)
                self.assertTrue((root/"sample.jpg").is_file())
                b.conversion.close_ring();QTest.qWait(120)
                tap(main,"formatClear");self.assertFalse(b.conversion.files)
                tap(main,"formatCategory-subtitle");tap(main,"formatTarget-vtt")
                sub=root/"dialog.srt";sub.write_text("1\n00:00:01,000 --> 00:00:02,500\nSynthetic dialogue\n",encoding="utf-8")
                b.conversion.addUrls([QUrl.fromLocalFile(str(sub)).toString()]);QTest.qWait(130)
                self.assertTrue(page.property("selectedReady"))
                tap(main,"formatStart");wait_result(b.conversion)
                self.assertIn("00:00:01.000 --> 00:00:02.500",(root/"dialog.vtt").read_text())
                tap(main,"formatClear");tap(main,"formatCategory-all")
                # Settings actual dynamic labels and live no-file layout preview.
                main.setProperty("section","settings");QTest.qWait(140)
                header=item(main,"group格式转换");self.assertIsNotNone(header);QMetaObject.invokeMethod(header,"clicked");QTest.qWait(180)
                trigger=item(main,"conversionTriggerLabel");hint=item(main,"conversionTriggerHint");self.assertIsNotNone(trigger)
                self.assertIn("Ctrl",trigger.property("text"))
                self.assertTrue(b.conversion.configure({"modifier":"Alt"}));QTest.qWait(120)
                self.assertIn("Alt",trigger.property("text"));self.assertIn("Alt",hint.property("text"));self.assertNotIn("Ctrl",hint.property("text"))
                if preview:assert main.grabWindow().save(str(out/"06-dynamic-settings-alt.png"))
                self.assertTrue(b.conversion.previewRing("图片"));QTest.qWait(120);self.assertTrue(b.conversion.ringPreview)
                if preview:
                    live=item(main,"conversionRing")
                    assert live.grabWindow().save(str(out/"07-live-ring-preview.png"))
                    pt=QPoint(round(live.width()/2),round(live.height()/2-live.property("baseR")*.70))
                    QTest.mouseMove(live,pt);QTest.qWait(380)
                    assert live.grabWindow().save(str(out/"08-live-external-preset-fan.png"))
                b.conversion.close_ring();QTest.qWait(60)
                main.setProperty("section","格式转换");QTest.qWait(160)
                if preview:
                    # Use the actual application's existing themes, not a separate visual mockup.
                    b.tools.configure({"appearance":"深色"});QTest.qWait(300)
                    assert main.grabWindow().save(str(out/"04-dark-catalog.png"))
                    b.tools.configure({"appearance":"杏茶"});QTest.qWait(250)
                    assert main.grabWindow().save(str(out/"05-warm-catalog.png"))
            finally:
                b.conversion.stop();e.deleteLater();QTest.qWait(60);b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();store.close()
