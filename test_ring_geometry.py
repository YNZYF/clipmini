"""Actual Qt ring geometry + interaction regressions. All fixtures generated locally."""
import os, math, unittest, time
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen");os.environ.setdefault("QT_QUICK_BACKEND","software")
from PySide6.QtCore import QObject,QPoint,QPointF,QRect,QUrl,Qt,QMimeData,QCoreApplication
from PySide6.QtGui import QCursor,QDragEnterEvent,QDropEvent
from PySide6.QtQml import QJSEngine,QQmlApplicationEngine
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PIL import Image
from clipmini_qt.controller import Controller
from clipmini_qt.store import Store,Workspace
from clipmini_qt.diagnostics import configure
from clipmini_qt.conversion.manager import ConversionManager
from test_qt_conversion_workbench import item,tap,wait_result

HERE=Path(__file__).resolve().parent
class Geometry(unittest.TestCase):
    def test_same_geometry_every_slice_fan_gap_and_mixed_desktop(self):
        app=QApplication.instance() or QApplication([])
        js=QJSEngine()
        code=(HERE/"clipmini_qt/qml/RingGeometry.js").read_text().replace(".pragma library","",1)
        loaded=js.evaluate(code,"RingGeometry.js");self.assertFalse(loaded.isError(),loaded.toString())
        result=js.evaluate("""(function(){
        let checked=0;
        function check(ok,msg){if(!ok)throw Error(msg);checked++;}
        for(let side of [310,380,460,560,600]) {
          const R=side*.325, H=R*.42;
          const main=measure(side,side,R-2,H+3),fan=measure(side,side,side/2-7,R+8);
          for(let n=1;n<=8;n++) for(let i=0;i<n;i++) {
            let a=angle(i,n),p=at(main,main.mid,a);
            check(primaryIndex(polar(main,p.x,p.y),main,n)===i,"main label "+n+" "+i);
            for(let shift of [-.36,-.19,0,.19,.36]) {
              for(let r of [main.inner+.2,main.mid,main.outer-.2]) {
                p=at(main,r,a+shift*span(n));
                check(primaryIndex(polar(main,p.x,p.y),main,n)===i,"main painted sector");
              }
            }
            check(primaryIndex({r:main.inner-1,a:a},main,n)===-1,"hub border");
            check(primaryIndex({r:main.outer+1,a:a},main,n)===-1,"invisible radial gap");
            check(primaryIndex({r:main.mid,a:a+span(n)/2},main,n)===-1,"separator");
            for(let m=1;m<=14;m++) for(let k=0;k<m;k++) {
              let fa=fanAngle(i,k,m,n,fan.mid),q=at(fan,fan.mid,fa);
              check(fanIndex(polar(fan,q.x,q.y),fan,i,m,n)===k,"fan label "+n+" "+i+" "+m+" "+k);
              check(fanIndex({r:fan.inner-1,a:fa},fan,i,m,n)===-1,"fan gap");
              check(fanIndex({r:fan.outer+1,a:fa},fan,i,m,n)===-1,"outside");
              check(towardFan({r:fan.mid,a:fa},i,m,n,fan.mid),"fan path");
            }
          }
        }
        return checked;
        })()""")
        self.assertFalse(result.isError(),result.toString());self.assertGreater(result.toInt(),50000)
        print("Geometry assertions:",result.toInt(),flush=True)
        # Desktop islands with separate Qt logical origins; not a physical multi-monitor claim.
        layouts=[QRect(-1536,-140,1536,824),QRect(0,0,1920,1040),QRect(1920,-240,1280,720),QRect(-2048,880,320,220)]
        for area in layouts:
            for pt in (area.topLeft(),area.topRight(),area.bottomLeft(),area.bottomRight(),area.center()):
                for s in (380,460,560):
                    r=ConversionManager.fit_geometry(pt,area,s,s)
                    self.assertEqual(r["w"],r["h"]);self.assertTrue(area.contains(QRect(r["x"],r["y"],r["w"],r["h"])))
        print("Mixed-DPI logical work-area simulations: 60 placements",flush=True)
        for area in layouts[:3]:
            for origin in (area.topLeft(),area.topRight(),area.bottomLeft(),area.bottomRight(),area.center()):
                release=QPoint(origin.x()+3,origin.y()-8)
                p=ConversionManager.safe_progress_point(release,origin,area)
                r=ConversionManager.fit_geometry(p,area,144,144)
                self.assertFalse(QRect(r["x"],r["y"],r["w"],r["h"]).adjusted(-24,-24,24,24).contains(origin))
        print("Progress-source overlap regression: 15 logical monitor/edge placements",flush=True)

    def test_visible_targets_match_qt_pointer_fan_and_quick_workflow(self):
        app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root));b.poll.stop();b.cloud.pair=None
            e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b)
            b.desktop.install(e);b.desktopPins.install(e)
            e.load(QUrl.fromLocalFile(str(HERE/"clipmini_qt/qml/Main.qml")))
            try:
                self.assertTrue(e.rootObjects());main=e.rootObjects()[0]
                self.assertIs(b.conversion.current_ring_window(),item(main,"conversionRing"))
                main.setWidth(1040);main.setHeight(760);main.show();QTest.qWait(230)
                tap(main,"sideNav8");page=item(main,"conversionPage")
                self.assertEqual(page.property("category"),"quick")
                self.assertFalse(item(main,"formatTarget-webp")) # heavy catalog not instantiated until requested.
                out=os.environ.get("QY_UI_PREVIEW")
                def snap(window,name):
                    if out:
                        path=Path(out);path.mkdir(parents=True,exist_ok=True)
                        assert window.grabWindow().save(str(path/name))
                snap(main,"09-quick-home.png")
                src=root/"sample.png";Image.new("RGBA",(88,64),(20,120,220,150)).save(src);old=src.read_bytes()
                # Exercise the actual QML home DropArea via Qt drop events,
                # not just the manager method. Native Explorer drag-to-ring
                # is separately tested by the Windows integration script.
                zone=item(main,"conversionDropZone")
                p=zone.mapToScene(QPointF(zone.width()/2,zone.height()/2))
                mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(src))])
                enter=QDragEnterEvent(QPoint(round(p.x()),round(p.y())),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
                QCoreApplication.sendEvent(main,enter);QTest.qWait(25)
                self.assertTrue(enter.isAccepted())
                drop=QDropEvent(p,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
                QCoreApplication.sendEvent(main,drop);QTest.qWait(175)
                self.assertTrue(drop.isAccepted())
                ring=item(main,"conversionRing");self.assertTrue(ring.isVisible())
                self.assertEqual(b.conversion.ringStage,2)
                snap(ring,"10-quick-ring.png")
                def point(obj):
                    p=obj.mapToScene(QPointF(obj.width()/2,obj.height()/2))
                    return QPoint(round(p.x()),round(p.y()))
                def at(r,a):return QPoint(round(ring.width()/2+math.cos(a)*r),round(ring.height()/2+math.sin(a)*r))
                def move(p):QTest.mouseMove(ring,p);QTest.qWait(35)
                def center():return QPoint(ring.width()//2,ring.height()//2)
                def hit_face():
                    n=len(ring.property("sectors").toVariant() if hasattr(ring.property("sectors"),"toVariant") else ring.property("sectors"))
                    for i in range(n):
                        move(center())
                        target=item(ring,"ringTarget-"+str(i));self.assertIsNotNone(target)
                        move(point(target))
                        self.assertEqual(ring.property("hovered"),i,(i,point(target)))
                        self.assertTrue(ring.property("mainHot"))
                    return n
                self.assertEqual(hit_face(),6)
                move(center());QTest.keyClick(ring,Qt.Key_Tab);QTest.qWait(175)
                self.assertEqual(ring.property("face"),1);self.assertEqual(hit_face(),8)
                move(center());QTest.keyClick(ring,Qt.Key_Tab);QTest.qWait(175)
                self.assertEqual(ring.property("face"),0)
                mainPt=point(item(ring,"ringTarget-0"));move(mainPt);QTest.qWait(185)
                self.assertEqual(ring.property("groupIndex"),0)
                child=item(ring,"ringPreset-0");self.assertIsNotNone(child)
                p=point(child);a=math.atan2(p.y()-ring.height()/2,p.x()-ring.width()/2)
                # Diagonal route to the outermost preset crosses another
                # primary slice: its own fan must stay open.
                move(at(ring.property("baseR")*.89,a))
                self.assertEqual(ring.property("groupIndex"),0)
                move(p);self.assertEqual(ring.property("subHover"),0)
                snap(ring,"11-selected-quality-fan.png")
                QTest.mouseClick(ring,Qt.LeftButton,Qt.NoModifier,p);wait_result(b.conversion)
                self.assertTrue((root/"sample.jpg").exists())
                with Image.open(root/"sample.jpg") as img:self.assertLessEqual(img.quantization[0][0],3)
                self.assertEqual(src.read_bytes(),old)
                b.conversion.close_ring();QTest.qWait(80)
                # A sparse saved face was previously previewed with 6/8
                # capacity slots rather than two real angles. Prove actual
                # second target now lies opposite the first in both surfaces.
                self.assertTrue(b.conversion.configure({"ring_profiles":{"图片":{"front":["webp","gif"],"back":["jpg"]}}}))
                self.assertTrue(b.conversion.showSelectionRing());QTest.qWait(150)
                self.assertEqual(hit_face(),2)
                t0=point(item(ring,"ringTarget-0"));t1=point(item(ring,"ringTarget-1"))
                self.assertAlmostEqual(t0.x(),t1.x(),delta=2)
                self.assertGreater(t1.y(),ring.height()/2)
                snap(ring,"12-two-actual-sectors.png")
                QTest.mouseClick(ring,Qt.LeftButton,Qt.NoModifier,t1);wait_result(b.conversion)
                self.assertTrue((root/"sample.gif").exists())
                self.assertEqual(src.read_bytes(),old)
                b.conversion.close_ring()
                self.assertTrue(b.conversion.showSelectionRing());QTest.qWait(100)
                before=set(root.glob("sample*"));QTest.mouseClick(ring,Qt.LeftButton,Qt.NoModifier,center());QTest.qWait(100)
                self.assertEqual(b.conversion.ringStage,0);self.assertEqual(set(root.glob("sample*")),before)
                # Current quick page retains results and the full catalog is one click away.
                snap(main,"13-quick-results.png");tap(main,"formatCategory-all")
                self.assertIsNotNone(item(main,"formatTarget-avif"))
                print("Actual Qt label-center hits: 6 front + 8 back + 2 sparse; diagonal fan actual JPEG; exact GIF; hub cancel + quick home",flush=True)
            finally:
                b.conversion.stop();e.deleteLater();QTest.qWait(60)
                self.assertIsNone(b.conversion.current_ring_window())
                b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();store.close()
