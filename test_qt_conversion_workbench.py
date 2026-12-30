"""Exercise actual workbench user controls and produce real Qt window captures."""
import os,unittest,math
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

def scroll_settings_to(window,name):
    p=item(window,name);assert p is not None,name
    prefs=item(window,"preferencesPage");flick=prefs.property("contentItem")
    y=p.mapToScene(QPointF(p.width()/2,p.height()/2)).y()
    flick.setProperty("contentY",max(0,flick.property("contentY")+y-340))
    QTest.qWait(180)

def choose(window,name,index):
    tap(window,name)
    QTest.qWait(160)
    option=item(window,"glassChoiceOption-"+str(index));assert option is not None,"popup option"
    p=option.mapToScene(QPointF(option.width()/2,option.height()/2))
    QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(round(p.x()),round(p.y())))
    QTest.qWait(180)

def select_wedge(window,index):
    scroll_settings_to(window,"ringLayoutPreview")
    preview=item(window,"ringLayoutPreview")
    radius=preview.property("outerRadius")*.68
    angle=-math.pi/2+index*2*math.pi/preview.property("displayCount")
    p=preview.mapToScene(QPointF(preview.width()/2+math.cos(angle)*radius,preview.height()/2+math.sin(angle)*radius))
    QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(round(p.x()),round(p.y())))
    QTest.qWait(150)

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
                self.assertGreaterEqual(len(catalog),12)
                self.assertGreaterEqual(sum(len(x["actions"]) for x in catalog),75)
                self.assertEqual(page.property("category"),"quick");tap(main,"formatCategory-all")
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
                tap(main,"formatCategory-all");tap(main,"formatCategory-subtitle");tap(main,"formatTarget-vtt")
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
                self.assertEqual(trigger.property("text"),"拖拽打开环形菜单")
                self.assertIn("Ctrl",hint.property("text"))
                # Change the actual combo through its UI and verify stable generic heading.
                choose(main,"conversionModifier",1)
                self.assertEqual(b.conversion.settings["modifier"],"Alt")
                self.assertEqual(trigger.property("text"),"拖拽打开环形菜单")
                self.assertIn("Alt",hint.property("text"));self.assertNotIn("Ctrl",hint.property("text"))
                field=item(main,"conversionField-hotkey");self.assertIsNotNone(field)
                field.setProperty("text","Ctrl+Alt+U");QMetaObject.invokeMethod(field,"editingFinished");QTest.qWait(100)
                self.assertEqual(b.conversion.settings["hotkey"],"Ctrl+Alt+U")
                if preview:assert main.grabWindow().save(str(out/"06-dynamic-settings-alt.png"))
                # Choose a real visual wedge and replace it by clicking the function library.
                select_wedge(main,0)
                scroll_settings_to(main,"layoutAction-webp");tap(main,"layoutAction-webp")
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["front"][0],"webp")
                self.assertNotIn("webp",b.conversion.settings["hidden"])
                # The existing occupied wedges themselves can be dragged to
                # reorder. Test the actual painted hit geometry, not a slot API.
                scroll_settings_to(main,"ringLayoutPreview")
                wedge=item(main,"ringLayoutPreview")
                def point(i):
                    r=wedge.property("outerRadius")*.68
                    a=-math.pi/2+i*2*math.pi/wedge.property("displayCount")
                    q=wedge.mapToScene(QPointF(wedge.width()/2+math.cos(a)*r,wedge.height()/2+math.sin(a)*r))
                    return QPoint(round(q.x()),round(q.y()))
                front=list(b.conversion.settings["ring_profiles"]["图片"]["front"])
                self.assertGreaterEqual(len(front),2)
                QTest.mousePress(main,Qt.LeftButton,Qt.NoModifier,point(0))
                QTest.mouseMove(main,point(1),delay=35);QTest.mouseRelease(main,Qt.LeftButton,Qt.NoModifier,point(1))
                QTest.qWait(180)
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["front"],[front[1],front[0]]+front[2:])
                QTest.mousePress(main,Qt.LeftButton,Qt.NoModifier,point(1))
                QTest.mouseMove(main,point(0),delay=35);QTest.mouseRelease(main,Qt.LeftButton,Qt.NoModifier,point(0))
                QTest.qWait(180)
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["front"],front)
                self.assertEqual(store.data["conversion_settings"]["ring_profiles"]["图片"]["front"],front)
                scroll_settings_to(main,"profileBack");tap(main,"profileBack")
                before_back=list(b.conversion.settings["ring_profiles"]["图片"]["back"]);self.assertTrue(before_back)
                select_wedge(main,0);scroll_settings_to(main,"profileRemove");tap(main,"profileRemove")
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["back"],before_back[1:])
                scroll_settings_to(main,"profileAddSlot");tap(main,"profileAddSlot")
                scroll_settings_to(main,"layoutAction-jpg");tap(main,"layoutAction-jpg")
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["back"][-1],"jpg")
                scroll_settings_to(main,"profilePin");tap(main,"profilePin")
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["back"][0],"jpg")
                # Actual creation of a group from the library through the themed editor.
                scroll_settings_to(main,"layoutNewGroup");tap(main,"layoutNewGroup")
                scroll_settings_to(main,"layoutAction-png");tap(main,"layoutAction-png")
                scroll_settings_to(main,"layoutAction-jpg");tap(main,"layoutAction-jpg")
                name=item(main,"layoutCreationName");name.setProperty("text","分享组合")
                scroll_settings_to(main,"layoutSaveCreation");tap(main,"layoutSaveCreation")
                custom=b.conversion.settings["ring_groups"]["图片"][0]["id"]
                select_wedge(main,1);scroll_settings_to(main,"layoutAction-"+custom);tap(main,"layoutAction-"+custom)
                self.assertEqual(b.conversion.settings["ring_profiles"]["图片"]["back"][1],custom)
                # A named preset is a separate direct slot, with the current parameter recipe.
                self.assertTrue(b.conversion.savePreset("高清分享","图片"))
                spec=b.conversion.settings["presets"][-1]["id"]
                self.assertTrue(b.conversion.setProfileSlot("图片","back",2,"@p:"+spec+":jpg"))
                self.assertEqual(store.data["conversion_settings"]["ring_profiles"],b.conversion.settings["ring_profiles"])
                if preview:
                    scroll_settings_to(main,"layoutFilter-all");tap(main,"layoutFilter-all")
                    scroll_settings_to(main,"ringLayoutPreview")
                    assert main.grabWindow().save(str(out/"07-three-column-profile-editor.png"))
                self.assertTrue(b.conversion.previewRing("图片","back"));QTest.qWait(150)
                ring=item(main,"conversionRing");self.assertTrue(b.conversion.ringPreview)
                self.assertEqual(ring.property("face"),1)
                if preview:assert ring.grabWindow().save(str(out/"08-custom-back-ring.png"))
                b.conversion.close_ring();QTest.qWait(60)
                # A newly supported category gets its own independent back profile.
                sub_layout=next(r for r in b.conversion.profileLayouts if r["group"]=="字幕")
                vtt_idx=next(i for i,row in enumerate(sub_layout["front"]) if row["id"]=="vtt")
                self.assertTrue(b.conversion.removeProfileSlot("字幕","front",vtt_idx))
                self.assertTrue(b.conversion.setProfileSlot("字幕","back",0,"vtt"))
                self.assertEqual(b.conversion.settings["ring_profiles"]["字幕"]["back"][0],"vtt")
                # Workbench's unified directory and ask conflict policy must not leak into ring quick conversions.
                folder2=root/"different-source";folder2.mkdir();other=root/"workbench-output";other.mkdir()
                p2=folder2/"sample-b.png";Image.new("RGBA",(122,81),(100,200,50,120)).save(p2);p2_before=p2.read_bytes()
                self.assertTrue(b.conversion.configure({"directory":str(other),"collision":"ask"}))
                main.setProperty("section","格式转换");QTest.qWait(160)
                hk=item(main,"conversionHotkeyHint");self.assertIn("Ctrl+Alt+U",hk.property("text"))
                b.conversion.addUrls([QUrl.fromLocalFile(str(p)).toString(),QUrl.fromLocalFile(str(p2)).toString()])
                self.assertTrue(b.conversion.showSelectionRing());QTest.qWait(160)
                ring=item(main,"conversionRing");self.assertEqual(b.conversion.ringOptions[0]["action"],"webp")
                top=QPoint(round(ring.width()/2),round(ring.height()/2-ring.property("baseR")*.70))
                QTest.mouseMove(ring,top);QTest.qWait(65);QTest.mouseClick(ring,Qt.LeftButton,Qt.NoModifier,top)
                wait_result(b.conversion)
                self.assertTrue((root/"sample (2).webp").is_file())
                self.assertTrue((folder2/"sample-b.webp").is_file())
                self.assertFalse(list(other.iterdir()))
                self.assertEqual(p.read_bytes(),before);self.assertEqual(p2.read_bytes(),p2_before)
                b.conversion.close_ring();b.conversion.clear();QTest.qWait(100)
                if preview:
                    # Use the actual application's existing themes, not a separate visual mockup.
                    b.tools.configure({"appearance":"深色"});QTest.qWait(300)
                    assert main.grabWindow().save(str(out/"04-dark-catalog.png"))
                    b.tools.configure({"appearance":"杏茶"});QTest.qWait(250)
                    assert main.grabWindow().save(str(out/"05-warm-catalog.png"))
            finally:
                b.conversion.stop();e.deleteLater();QTest.qWait(60);b.clipboard.dataChanged.disconnect(b.capture);b.stopCleanup();store.close()
