"""Actual application calendar UI, not a screenshot mock, with synthetic data."""
import os
from pathlib import Path
import unittest
from PySide6.QtCore import QObject,QPoint,Qt
from PySide6.QtTest import QTest
import test_qt_continuity as continuity
from test_review_calendar import fixture

class ReviewCalendarUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):continuity.Continuity.setUpClass.__func__(cls)
    setUp=continuity.Continuity.setUp
    tearDown=continuity.Continuity.tearDown
    load=continuity.Continuity.load
    visual=continuity.Continuity.visual

    def click(self,name):
        item=self.visual(self.main,name)
        p=item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint()
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,p);QTest.qWait(120)
        return item
    def save(self,name):
        output=os.environ.get("QY_UI_PREVIEW")
        if output:
            where=Path(output);where.mkdir(parents=True,exist_ok=True)
            im=self.main.grabWindow()
            self.assertFalse(im.isNull());self.assertTrue(im.save(str(where/name)))
    def test_real_month_click_filters_theme_zoom_and_date_navigation(self):
        d=dict(self.store.data);d.update(fixture());self.store.commit(d)
        self.b.tools.configure(dict(reduce_motion=True,appearance="浅色"))
        self.load();self.main.show();self.main.setProperty("width",960);self.main.setProperty("height",700);QTest.qWait(220)
        self.click("sideNav3")
        month=self.visual(self.main,"monthlyReview")
        self.assertFalse(month.property("detailsOpen"));self.assertEqual(len(month.property("cells")),42)
        self.click("reviewMonthJump")
        year=self.main.findChild(QObject,"reviewYearField");mon=self.main.findChild(QObject,"reviewMonthField")
        self.assertIsNotNone(year);self.assertIsNotNone(mon)
        year.setProperty("value",2027);mon.setProperty("value",2);self.click("reviewGoMonth")
        self.assertEqual(month.property("month"),"2027-02-01")
        note=self.visual(self.main,"reviewNoteMarker-2027-02-06")
        task=self.visual(self.main,"reviewTaskMarker-2027-02-06")
        self.assertTrue(note.isVisible() and task.isVisible())
        self.save("01-month-light-2027-02.png")
        self.click("reviewDay-2027-02-06")
        self.assertTrue(month.property("detailsOpen"))
        self.click("reviewShowAlmanac")
        self.assertIn("正月初一",self.visual(self.main,"reviewLunar").property("text"))
        self.assertIn("春节",self.visual(self.main,"reviewFestival").property("text"))
        self.assertTrue(self.visual(self.main,"reviewYi").property("text"))
        self.assertTrue(self.visual(self.main,"reviewJi").property("text"))
        alm=self.visual(self.main,"reviewAlmanacScroll")
        self.assertGreaterEqual(alm.property("height")+1,alm.property("contentHeight"),"Normal detail must not clip the cultural-reference text")
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),7)
        self.assertIn("春节记录甲",self.b.tools.reviewMaterial("2027-02-06"))
        self.save("02-day-light-2027-02-06.png")
        self.click("reviewBackToMonth");self.assertFalse(month.property("detailsOpen"))
        self.b.tools.configure(dict(appearance="深色"));QTest.qWait(180);self.save("03-month-dark-2027-02.png")
        self.click("reviewDay-2027-02-06");self.save("04-day-dark-2027-02-06.png")
        self.click("reviewBackToMonth")
        self.click("reviewPreviousMonth");self.assertEqual(month.property("month"),"2027-01-01")
        self.click("reviewNextMonth");self.assertEqual(month.property("month"),"2027-02-01")
        self.b.tools.setSectionZoom("review",150);self.main.setProperty("width",650);self.main.setProperty("height",565);QTest.qWait(130)
        flick=self.visual(self.main,"reviewCalendarScroll")
        self.assertGreaterEqual(flick.property("contentHeight"),flick.property("height"))
        self.save("05-month-150-percent-zoom-narrow.png")
        self.b.tools.setSectionZoom("review",100);self.main.setProperty("width",1240);self.main.setProperty("height",820);QTest.qWait(160)
        self.click("reviewDay-2027-02-06")
        self.assertTrue(month.property("wide"))
        self.assertTrue(self.visual(self.main,"reviewMonthView").isVisible())
        self.save("06-wide-split-review.png")
        self.click("reviewDay-2027-02-07")
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),0)
        self.assertEqual(month.property("day"),"2027-02-07")
        self.click("reviewBackToMonth")
        self.click("reviewToday")
        self.assertEqual(month.property("month"),self.b.dateOffset(0)[:7]+"-01")
        print("REVIEW UI PASS navigation, two markers, actual date selection, all rows, lunar/almanac, themes, zoom, wide split, empty, today",flush=True)
if __name__=="__main__":unittest.main()
