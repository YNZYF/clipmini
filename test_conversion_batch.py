"""Synthetic cancellation, failure isolation, queue concurrency, placement bounds."""
import hashlib,os,time,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PIL import Image
from clipmini_qt.controller import Controller
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure
def filehash(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def wait(f,seconds=30):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if f():return
        QTest.qWait(25)
    raise RuntimeError("Conversion state not reached")
class Batch(unittest.TestCase):
    def test_large_cancel_parallel_failure_and_dpi_bounds(self):
        app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);s=Store(root/"cosmetic.sqlite",root/"unused.json");b=Controller(Workspace(s),root,configure(root));b.poll.stop();b.cloud.pair=None
            c=b.conversion
            try:
                self.assertTrue(c.configure({"parallel":2,"collision":"rename"}))
                paths=[root/n for n in ("good1.png","malformed.png","good2.png")]
                for p,color in [(paths[0],"red"),(paths[2],"blue")]:Image.new("RGB",(160,120),color).save(p)
                paths[1].write_bytes(b"synthetic invalid image")
                before=[filehash(p) for p in paths]
                self.assertTrue(c.enqueue([str(p) for p in paths],"webp"))
                self.assertEqual(len(c._running),2);self.assertEqual(len(c._waiting),1)
                wait(lambda:not c.active)
                by={x["name"]:x for x in c.results}
                self.assertTrue(by[paths[0].name]["ok"]);self.assertFalse(by[paths[1].name]["ok"]);self.assertTrue(by[paths[2].name]["ok"])
                self.assertEqual([filehash(p) for p in paths],before)
                for p in (paths[0],paths[2]):
                    with Image.open(p.with_suffix(".webp")) as im:self.assertEqual(im.size,(160,120))
                print("PASS parallel 2, corrupt middle member failed independently, both valid files decoded",flush=True)
                # 96 MiB random test file: it is generated, not user material.
                large=root/"random-96MiB.bin"
                with large.open("wb") as f:
                    for _ in range(96):f.write(os.urandom(1024*1024))
                h=filehash(large);self.assertTrue(c.enqueue([str(large)],"zip"))
                wait(lambda:bool(c.active) and c.active[0]["percent"]>0)
                job=c.active[0]["id"];c.cancel(job);wait(lambda:not c.active)
                self.assertFalse(c.results[0]["ok"]);self.assertEqual(c.results[0]["message"],"已取消")
                self.assertFalse(large.with_suffix(".zip").exists());self.assertFalse(list(root.glob(".qingyan-convert-*")))
                self.assertEqual(filehash(large),h)
                print("PASS 96 MiB ZIP actively cancelled while running; no publication, no staging remnants, source unchanged",flush=True)
                for screen in app.screens():
                    a=screen.availableGeometry()
                    for pos in (a.topLeft(),a.topRight(),a.bottomLeft(),a.bottomRight(),a.center()):
                        for w,h,g in ((176,52,True),(416,416,False),(340,190,True)):
                            r=c.geometry(pos,w,h,g)
                            self.assertTrue(a.contains(QPoint(r["x"],r["y"])))
                            self.assertTrue(a.contains(QPoint(r["x"]+r["w"]-1,r["y"]+r["h"]-1)))
                print("PASS available-screen geometry all corners at configured Qt scale",flush=True)
            finally:c.stop();b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();s.close()
if __name__=="__main__":unittest.main()
