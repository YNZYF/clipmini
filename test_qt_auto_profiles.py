"""Real Qt entry points: a stale manual selection must not determine fresh file routing."""
import os,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
from PySide6.QtCore import QObject,QUrl,QMimeData,QPoint,Qt
from PySide6.QtGui import QDragEnterEvent,QDropEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PIL import Image
from clipmini_qt.controller import Controller
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure
from clipmini_qt.conversion.text_packages import write_docx
from test_qt_conversion_workbench import item,tap

class AutoProfiles(unittest.TestCase):
    def test_advanced_manual_category_and_sequential_real_qt_drop(self):
        app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            d=Path(tmp);store=Store(d/"test.sqlite",d/"none");host=Controller(Workspace(store),d,configure(d));host.poll.stop();host.cloud.pair=None
            e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",host);host.desktop.install(e);host.desktopPins.install(e)
            e.load(QUrl.fromLocalFile(str(Path(__file__).parent/"clipmini_qt/qml/Main.qml")))
            try:
                w=e.rootObjects()[0];w.setWidth(1040);w.setHeight(760);w.show();QTest.qWait(250);tap(w,"sideNav8")
                c=host.conversion;page=item(w,"conversionPage")
                tap(w,"formatCategory-all");tap(w,"formatCategory-video");tap(w,"formatTarget-mp4")
                txt=d/"note.TXT";txt.write_text("Synthetic data")
                c.addUrls([QUrl.fromLocalFile(str(txt)).toString()]);QTest.qWait(160)
                self.assertEqual(page.property("category"),"compatible")
                self.assertEqual(c.selectedProfile,"文字")
                self.assertFalse(page.property("selectedReady"))
                # From a deliberately stale video tab, send an actual Qt drag/drop to the visible drop area.
                tap(w,"formatCategory-video")
                img=d/"image.PNG";Image.new("RGB",(32,20),"green").save(img)
                doc=d/"real.DOCX";write_docx("QY native text",doc)
                def drop(p):
                    target=item(w,"conversionDropZone");pt=target.mapToScene(target.boundingRect().center())
                    mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(p))])
                    q=QDragEnterEvent(QPoint(round(pt.x()),round(pt.y())),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
                    QApplication.sendEvent(w,q)
                    q=QDropEvent(pt,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
                    QApplication.sendEvent(w,q);QTest.qWait(200)
                drop(img);self.assertEqual(c.ringMeta["profile"],"图片");self.assertEqual(len(c.files),1)
                self.assertTrue(all(a["action"]!="mp4" for a in c.ringOptions))
                c.close_ring();QTest.qWait(90)
                # Saved custom picture has only PNG (same format => incompatible). Default ring must still be useful.
                self.assertTrue(c.configure({"ring_profiles":{"图片":{"front":["png"],"back":["@pack"]}}}))
                drop(img);self.assertTrue(any(r.get("action")=="jpg" for r in c.ringOptions))
                self.assertEqual(c.settings["ring_profiles"]["图片"]["front"],["png"])
                c.close_ring();QTest.qWait(90)
                drop(doc);self.assertEqual(c.ringMeta["profile"],"文档");self.assertEqual(len(c.files),1)
                self.assertTrue(any(a.get("action") in ("txt","md","office_pdf","office_odt") for a in c.ringOptions))
                folder=d/"group.mp4";folder.mkdir();(folder/"test.txt").write_text("generated")
                c.close_ring();QTest.qWait(90);drop(folder)
                self.assertEqual(c.ringMeta["profile"],"文件夹")
                self.assertEqual({a["action"] for a in c.ringOptions},{"zip","7z","tar","targz"})
                print("Actual Qt workbench: stale video category, new image, incompatible custom fallback, DOCX, folder auto matched; prior selection replaced",flush=True)
            finally:
                host.conversion.stop();e.deleteLater();QTest.qWait(70);host.clipboard.dataChanged.disconnect(host.capture);host.stopCleanup();store.close()
