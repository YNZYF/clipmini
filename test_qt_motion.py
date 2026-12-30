"""Native Qt motion invariants with synthetic, disposable content only."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QObject,QPoint
from PySide6.QtTest import QTest
import test_qt_continuity as continuity

class Motion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        continuity.Continuity.setUpClass.__func__(cls)
    setUp=continuity.Continuity.setUp
    tearDown=continuity.Continuity.tearDown
    load=continuity.Continuity.load
    visual=continuity.Continuity.visual

    def test_rapid_page_retarget_keeps_current_visual_progress(self):
        self.b.tools.configure(dict(reduce_motion=False));self.load();self.main.show();QTest.qWait(150)
        motion=self.main.findChild(QObject,"mainPageMotion")
        self.main.setProperty("section","clips");QTest.qWait(70)
        before=motion.property("amount")
        self.main.setProperty("section","workspace")
        self.assertGreaterEqual(motion.property("amount")+.04,before)
        self.assertEqual(self.main.property("section"),"workspace")
        QTest.qWait(400);self.assertAlmostEqual(motion.property("amount"),1.,delta=.001)

    def test_decorative_qml_is_loaded_on_demand(self):
        self.load();self.main.show();QTest.qWait(150)
        self.assertIsNone(self.main.findChild(QObject,"preferencesPage"))
        self.assertIsNone(self.main.findChild(QObject,"conversionProgress"))
        self.assertIsNone(self.main.findChild(QObject,"zoomRollingNumber"))
        self.assertIsNone(self.main.findChild(QObject,"noteWordFlow"))
        self.assertIsNone(self.main.findChild(QObject,"clickSparkCanvas"))
        self.b.editNote("合成动态字数验收");self.b.flush();QTest.qWait(120)
        self.assertIsNotNone(self.visual(self.main,"noteWordFlow"))
        QTest.qWait(800)
        self.assertIsNone(self.main.findChild(QObject,"noteWordFlow"))
        self.main.setProperty("section","settings");QTest.qWait(150)
        pref=self.main.findChild(QObject,"preferencesPage")
        self.assertIsNotNone(pref)
        self.main.setProperty("section","workspace");QTest.qWait(150)
        self.assertIs(self.main.findChild(QObject,"preferencesPage"),pref)
        self.b.tools.setSectionZoom("notes",90);QTest.qWait(100)
        self.assertIsNotNone(self.visual(self.main,"zoomRollingNumber"))
        QTest.qWait(2050)
        self.assertIsNone(self.main.findChild(QObject,"zoomRollingNumber"))

    def test_os_motion_preference_and_immediate_minimal_mode(self):
        b=self.b
        b.tools.configure(dict(reduce_motion=False,display_mode=1,pinned=True,activation="仅点击"))
        self.load();self.main.openPanel();QTest.qWait(360)
        p=self.panel
        self.assertTrue(p.isVisible() and p.property("expanded"))
        field=self.visual(p,"floatingEditor")
        bounds=p.geometry();anchor=field.mapToScene(QPoint(30,20))
        p.toggleMini();QTest.qWait(54)
        self.assertTrue(p.property("miniClosing"))
        self.assertEqual(p.geometry(),bounds)
        self.assertEqual(field.mapToScene(QPoint(30,20)),anchor)
        previous=p.property("miniPhase")
        p.toggleMini()
        self.assertLess(abs(p.property("miniPhase")-previous),.08)
        QTest.qWait(350)
        self.assertTrue(p.isVisible() and p.property("expanded"))
        self.assertAlmostEqual(p.property("miniPhase"),1,places=4)
        self.assertEqual(field.mapToScene(QPoint(30,20)),anchor)
        # Changing system animations must not silently edit the user's saved toggle.
        with patch("clipmini_qt.features.system_motion_enabled",return_value=False):
            p.toggleMini();QTest.qWait(35);b.tools.refreshSystemMotion()
            self.assertFalse(b.tools.systemMotion)
            self.assertFalse(b.tools.prefs["reduce_motion"])
            self.assertFalse(p.property("expanded"))
            p.toggleMini()
            self.assertTrue(p.property("expanded"))
            self.assertEqual(p.property("miniPhase"),1)
            self.assertEqual(p.property("progress"),1)
        b.tools.refreshSystemMotion()
        self.assertTrue(b.tools.systemMotion)

    def test_number_roll_coalesces_and_reduced_motion_snaps(self):
        self.b.tools.configure(dict(reduce_motion=False))
        self.load();self.main.show();QTest.qWait(150)
        pane=self.visual(self.main,"mainSectionZoom")
        self.assertEqual(pane.property("percent"),100)
        self.b.tools.setSectionZoom("notes",90);QTest.qWait(20)
        meter=self.visual(self.main,"zoomRollingNumber")
        self.assertEqual(meter.property("value"),90)
        unit_width=meter.width()
        for n in (110,120,130,140,150):
            self.b.tools.setSectionZoom("notes",n);QTest.qWait(15)
        self.assertEqual(meter.property("value"),150)
        self.assertEqual(meter.width(),unit_width)
        QTest.qWait(340)
        for index,char in enumerate("150"):
            digit=self.visual(self.main,"rollingDigit-"+str(index))
            self.assertEqual(digit.property("current"),char)
            self.assertEqual(digit.property("phase"),1)
        self.b.tools.configure(dict(reduce_motion=True))
        self.b.tools.setSectionZoom("notes",120)
        self.assertFalse(meter.property("animate"))
        self.assertEqual(meter.property("value"),120)
        for index,char in enumerate("120"):
            digit=self.visual(self.main,"rollingDigit-"+str(index))
            self.assertEqual(digit.property("current"),char)
            self.assertEqual(digit.property("phase"),1)
        self.assertEqual(self.b.tools.sectionZooms["notes"],120)

    def test_dpi_buffers_bounds_and_copy_truthfulness(self):
        self.load();self.main.show();QTest.qWait(200)
        lens=self.visual(self.main,"navigationLens")
        scale=lens.property("textureScale")
        self.assertGreater(scale,0)
        self.assertLessEqual(lens.width()*lens.height()*scale*scale,760001)
        self.assertTrue(self.main.screen().availableGeometry().intersects(self.main.geometry()))
        self.assertTrue(self.b.conversion.previewRing("图片","front"));QTest.qWait(250)
        ring=self.main.findChild(QObject,"conversionRing")
        self.assertTrue(ring.isVisible())
        self.assertTrue(ring.screen().availableGeometry().contains(ring.geometry()))
        self.b.conversion.close_ring()
        p=self.folder/"synthetic-result.txt";p.write_text("local QA only",encoding="utf-8")
        self.assertTrue(self.b.conversion.copyPath(str(p)))
        self.assertEqual(self.b.clipboard.text(),str(p))
        self.assertFalse(self.b.conversion.copyPath(str(self.folder/"missing")))
        self.assertEqual(self.b.clipboard.text(),str(p))
        out=os.environ.get("QY_UI_PREVIEW")
        if out:
            out=Path(out);out.mkdir(parents=True,exist_ok=True)
            self.main.grabWindow().save(str(out/"motion-main.png"))

if __name__=="__main__":unittest.main()
