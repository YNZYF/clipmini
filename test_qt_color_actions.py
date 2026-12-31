"""Cached color badges on real action surfaces; no private screenshot or data."""
import os,unittest
from pathlib import Path
from PySide6.QtCore import QObject,QPoint,Qt,QUrl
from PySide6.QtGui import QImage,QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTest import QTest
import test_qt_lean as lean

class ColorActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):lean.LeanUI.setUpClass.__func__(cls)
    setUp=lean.LeanUI.setUp;tearDown=lean.LeanUI.tearDown;load=lean.LeanUI.load;visual=lean.LeanUI.visual;click=lean.LeanUI.click
    def shot(self,w,name):
        out=os.getenv("QY_COLOR_ACTIONS_PREVIEW")
        if out:
            p=Path(out);p.mkdir(parents=True,exist_ok=True)
            self.assertTrue(w.grabWindow().save(str(p/name)))
    def badge(self,button,kind,expected=True):
        icon=button.findChild(QObject,"actionBadge")
        self.assertIsNotNone(icon,button.objectName())
        self.assertEqual(button.property("badgeKind"),kind)
        self.assertEqual(icon.property("visible"),expected)
        if expected:
            self.assertTrue(icon.property("ready"))
            self.assertTrue(icon.property("source").toLocalFile().endswith("/"+kind+".svg"))
            self.assertGreater(icon.property("width"),0)
        return icon
    def test_all_local_vector_assets(self):
        p=Path(__file__).resolve().parent/"clipmini_qt/qml/action-icons"
        assets=list(p.glob("*.svg"));self.assertGreaterEqual(len(assets),50)
        self.assertLess(sum(a.stat().st_size for a in assets),70000)
        import xml.etree.ElementTree as ET
        for file in assets:
            raw=file.read_text();self.assertNotIn("<script",raw)
            root=ET.fromstring(raw);self.assertEqual(root.attrib["viewBox"],"0 0 24 24")
            renderer=QSvgRenderer(str(file));self.assertTrue(renderer.isValid(),file.name)
    def test_real_actions_row_menu_and_theme(self):
        b=self.b;b.tools.configure(dict(appearance="浅色",background="默认",reduce_motion=True,display_mode=1,pinned=True))
        b.editNote("合成记录一｜整理项目资料\n合成第二条｜核对操作\n合成第三条｜完成验收");b.flush()
        self.store.capture("合成剪贴板内容",[])
        self.load();self.main.resize(960,660);self.main.show();self.main.requestActivate();QTest.qWait(240)
        report=self.visual(self.main,"noteReport");self.badge(report,"report")
        search=self.visual(self.main,"mainFindNote");self.badge(search,"search")
        nav=self.visual(self.main,"navColor-note");self.assertTrue(nav.property("visible"))
        self.shot(self.main,"01-记录轨道和彩色工具栏.png")
        self.click("noteReport");rep=self.main.findChild(QObject,"workReports");self.assertTrue(rep.property("visible"))
        self.badge(self.visual(self.main,"reportCopy"),"copy");rep.close();QTest.qWait(120)
        grip=self.visual(self.main,"noteActionGrip1")
        self.assertTrue(grip.findChild(QObject,"moveGripBadge").property("ready"))
        self.click("noteActionGrip1")
        self.badge(self.visual(self.main,"note1Action1"),"copy")
        self.shot(self.main,"02-六点展开彩色操作.png")
        self.click("note1Action1");self.assertEqual(b.clipboard.text(),"合成记录一｜整理项目资料")
        self.click("noteActionGrip1")
        danger=self.visual(self.main,"note1Remove");self.badge(danger,"remove")
        self.click("note1Remove");armed=self.visual(self.main,"note1Remove")
        self.assertEqual(armed.property("text"),"确认删除")
        self.assertFalse(armed.property("hasBadge"))
        self.assertIn("合成记录一",b.noteText)
        QTest.keyClick(self.main,Qt.Key_Escape);QTest.qWait(180)
        b.tools.configure(dict(appearance="深色"));QTest.qWait(130)
        self.badge(self.visual(self.main,"noteReport"),"report")
        self.shot(self.main,"03-深色记录和彩色按钮.png")
        self.main.setProperty("section","settings");QTest.qWait(180)
        # No decoded source is held by the hidden record toolbar.
        from shiboken6 import isValid
        if isValid(report):
            old_badge=report.findChild(QObject,"actionBadge")
            if old_badge is not None and not old_badge.property("visible"):
                self.assertTrue(old_badge.property("source").isEmpty())
        settings=self.visual(self.main,"settingsSectionBadge格式转换")
        self.assertEqual(settings.property("kind"),"convert")
        self.assertTrue(settings.property("ready"))
        self.shot(self.main,"04-设置页彩色类别.png")
        b.tools.configure(dict(appearance="浅色"))
        self.click("sideNav2");self.badge(self.visual(self.main,"historyCopy"),"copy")
        self.shot(self.main,"05-剪贴板彩色复制.png")
        self.click("historyCopy");self.assertIn("合成",b.clipboard.text())
        self.click("sideNav8");self.badge(self.visual(self.main,"formatChoose"),"open")
        self.badge(self.visual(self.main,"formatClipboard"),"clip")
        self.shot(self.main,"06-格式转换彩色按钮.png")
        self.main.openPanel();QTest.qWait(230)
        for key,kind in (("miniNotes","record"),("miniTasks","check"),("miniMemo","memo"),("miniClips","clip")):
            self.badge(self.visual(self.panel,key),kind)
        self.click("miniMemo",self.panel);self.assertTrue(self.panel.property("writing"))
        self.shot(self.panel,"08-迷你四种彩色入口.png")
        self.click("miniNotes",self.panel);self.assertFalse(self.panel.property("writing"))

    def test_synthetic_capture_controls_keep_actions(self):
        pins=self.b.desktopPins
        pins._frame=QImage(960,660,QImage.Format_RGB32);pins._frame.fill(QColor("#c6dfef"));pins._logical=(960,660)
        self.load();self.main.findChild(QObject,"screenshotSurface").ensure()
        shot=self.main.findChild(QObject,"screenshotWindow")
        path=self.folder/"color-capture-fixture.png";pins._frame.save(str(path))
        shot.setProperty("source",QUrl.fromLocalFile(str(path)).toString());shot.setGeometry(0,0,960,660);shot.show();QTest.qWait(140)
        QTest.mousePress(shot,Qt.LeftButton,Qt.NoModifier,QPoint(40,40));QTest.mouseMove(shot,QPoint(540,320),delay=30);QTest.mouseRelease(shot,Qt.LeftButton,Qt.NoModifier,QPoint(540,320))
        self.assertTrue(shot.property("selected"));QTest.qWait(120)
        copy=self.visual(shot,"screenshotCopy");self.badge(copy,"copy")
        self.badge(self.visual(shot,"screenshotPin"),"pin")
        self.shot(shot,"07-截图工具栏彩色按钮.png")
        self.click("screenshotCopy",shot);QTest.qWait(130)
        self.assertFalse(shot.isVisible());self.assertFalse(self.b.clipboard.image().isNull())
if __name__=="__main__":unittest.main()
