"""Actual selected 星笺 production layout and one-shot native navigation animation."""
import os,time
from pathlib import Path
import unittest
from unittest.mock import patch
from PySide6.QtCore import QObject,QPoint,Qt
from PySide6.QtTest import QTest
import test_qt_continuity as continuity
from test_review_calendar import fixture,note,task

def demo_fixture():
    d=fixture()
    d["notes"]=[
        note("n1","2027-02-06","拍下老街晨光，留住新年的第一张照片","09:00"),
        note("n2","2027-02-06","整理本周的灵感与生活片段","10:30"),
        note("n3","2027-02-05","除夕 · 写下今年想做的小事","19:00"),
        note("n4","2027-01-31","为二月留一点空白","18:00"),
    ]+[note(f"demo-n{i}",f"2027-02-{i:02d}",txt) for i,txt in [
        (1,"二月计划"),(4,"立春 · 新的灵感"),(8,"整理旅行照片"),(12,"周末散步"),(16,"读完一本书"),
        (19,"雨水 · 写一张明信片"),(20,"记录元宵"),(25,"回顾本月"),(27,"周末小记")]]
    d["tasks"][0]["text"]="整理本周待办";d["tasks"][1]["text"]="备份相册";d["tasks"][2]["text"]="完成新年采购"
    d["tasks"][3]["text"]="给自己留一小时阅读";d["tasks"][4]["text"]="归档照片与便签"
    d["tasks"] += [task(f"demo-t{i}",f"2027-02-{i:02d}",text=txt) for i,txt in [(1,"月初规划"),(4,"整理资料"),(9,"读书"),(12,"整理电脑"),(17,"预约时间"),(20,"准备元宵"),(23,"检查待办"),(26,"归档记录")]]
    return d

class TodayDesigns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):continuity.Continuity.setUpClass.__func__(cls)
    setUp=continuity.Continuity.setUp
    tearDown=continuity.Continuity.tearDown
    load=continuity.Continuity.load
    visual=continuity.Continuity.visual
    def pos(self,item):
        return item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint()
    def click(self,name,delay=130):
        el=self.visual(self.main,name)
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,self.pos(el));QTest.qWait(delay)
        return el
    def assertVisible(self,name):return self.visual(self.main,name)
    def shot(self,name):
        where=os.getenv("QY_TODAY_PREVIEW")
        if where:
            p=Path(where);p.mkdir(parents=True,exist_ok=True)
            image=self.main.grabWindow();self.assertFalse(image.isNull());self.assertTrue(image.save(str(p/name)))
    def test_navigation_rename_old_order_and_one_shot_motion(self):
        self.b.tools.configure(dict(reduce_motion=False,appearance="浅色",sidebar_order=["剪贴板","每日回顾","今日记录"]))
        self.load();self.main.show();self.main.setProperty("width",1140);self.main.setProperty("height",760);QTest.qWait(330)
        clip=self.visual(self.main,"sideNav2");review=self.visual(self.main,"sideNav3")
        self.assertEqual(review.property("text"),"今时今日");self.assertEqual(review.property("navKey"),"每日回顾")
        self.assertLess(clip.y(),review.y());self.assertEqual(self.b.tools.prefs["sidebar_order"],["剪贴板","每日回顾","今日记录"])
        self.b.tools.configure(dict(sidebar_order=[]));QTest.qWait(400)
        names=["note","check","clip","review","search","idea","memo","history","convert"]
        routes=["workspace","workspace","clips","每日回顾","全局搜索","灵机一动","备忘录","恢复中心","格式转换"]
        icons=[self.visual(self.main,"navColor-"+name) for name in names]
        self.assertEqual(len({i.property("vivid").name() for i in icons}),9)
        cursor=QPoint(int(self.main.width()-35),55)
        frame=0;where=os.getenv("QY_NAV_FRAMES")
        if where:Path(where).mkdir(parents=True,exist_ok=True)
        def record():
            nonlocal frame
            if where:
                # Real app pixels, just a crop of the navigation sidebar.
                image=self.main.grabWindow().copy(12,42,200,430)
                image.save(str(Path(where)/f"{frame:04d}.png"));frame+=1
        for i,icon in enumerate(icons):
            target=self.visual(self.main,"sideNav"+str(i))
            QTest.mouseMove(self.main,cursor);QTest.qWait(80)
            QTest.mouseMove(self.main,self.pos(target));QTest.qWait(40)
            self.assertTrue(icon.property("engaged"),("hover",names[i]))
            self.assertTrue(icon.property("animating"),names[i])
            self.assertLess(icon.property("phase"),1,names[i])
            for _ in range(16 if where else 3):record();QTest.qWait(45)
            # Still hovering: user explicitly rejected breathing/pulsing.
            QTest.qWait(690)
            self.assertTrue(icon.property("engaged"),names[i])
            self.assertEqual(icon.property("phase"),1,names[i])
            self.assertFalse(icon.property("animating"),("continuous hover must be still",names[i]))
            self.assertEqual(icon.metaObject().indexOfProperty("breath"),-1)
            QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,self.pos(target));QTest.qWait(50)
            self.assertEqual(self.main.property("section"),routes[i],names[i])
            self.assertLess(icon.property("phase"),1,("click replay",names[i]))
            for _ in range(21 if where else 3):record();QTest.qWait(45)
        QTest.mouseMove(self.main,cursor);QTest.qWait(700)
        self.assertTrue(all(not i.property("animating") for i in icons))
        self.b.tools.configure(dict(reduce_motion=True));QTest.qWait(80)
        QTest.mouseMove(self.main,self.pos(clip));QTest.qWait(80)
        self.assertFalse(icons[2].property("animating"));self.assertEqual(icons[2].property("phase"),1)
        self.shot("00-彩色导航-浅色.png")
        self.b.tools.configure(dict(appearance="深色"));QTest.qWait(120);self.shot("00-彩色导航-深色.png")
        self.main.setProperty("width",650);self.main.setProperty("height",565);QTest.qWait(110)
        self.assertTrue(self.visual(self.main,"navColor-clip").isVisible())
        self.shot("00-彩色导航-窄窗口.png")
        print("NAV PASS nine colorful native icons, single hover/click replay, still during sustained hover, stable legacy order, no idle animation, reduced motion, narrow and dark",flush=True)
    def test_selected_star_calendar_actual_dates_and_sign(self):
        d=dict(self.store.data);d.update(demo_fixture());self.store.commit(d)
        self.b.tools.configure(dict(reduce_motion=True,appearance="浅色"))
        projection=self.b.tools._review_index()
        meter=patch.object(projection,"day",wraps=projection.day)
        day_reads=meter.start();self.addCleanup(meter.stop)
        self.load();self.main.show();self.main.setProperty("width",1240);self.main.setProperty("height",820);QTest.qWait(230)
        self.click("sideNav3")
        self.assertEqual(day_reads.call_count,1,"automatic wide entry must fetch selected-day data only once")
        month=self.visual(self.main,"monthlyReview")
        self.assertEqual(month.metaObject().indexOfProperty("prototypeStyle"),-1)
        self.assertTrue(month.property("wide"))
        self.assertTrue(month.property("detailsOpen"),"On a wide display 星笺 must open in the actual user's normal entry")
        self.assertVisible("reviewMonthView");self.assertVisible("reviewStarDateHero")
        self.click("reviewMonthJump")
        year=self.main.findChild(QObject,"reviewYearField");m=self.main.findChild(QObject,"reviewMonthField")
        year.setProperty("value",2027);m.setProperty("value",2);self.click("reviewGoMonth")
        self.assertEqual(month.property("month"),"2027-02-01")
        self.assertEqual(month.property("day"),"2027-02-01")
        self.assertTrue(month.property("detailsOpen"))
        self.assertVisible("reviewNoteMarker-2027-02-06");self.assertVisible("reviewTaskMarker-2027-02-06")
        reads=day_reads.call_count
        self.click("reviewDay-2027-02-06")
        self.assertEqual(day_reads.call_count,reads+1)
        self.click("reviewDay-2027-02-06")
        self.assertEqual(day_reads.call_count,reads+1,"reselecting unchanged date must not rematerialize the day")
        self.assertEqual(month.property("day"),"2027-02-06")
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),7)
        self.assertEqual(self.visual(self.main,"reviewZodiacTitle").property("text"),"水瓶座")
        self.shot("01-星笺-浅色星座.png")
        choice=self.visual(self.main,"reviewZodiacChoice")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,self.pos(choice));QTest.qWait(120)
        option=self.visual(self.main,"glassChoiceOption-2")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,self.pos(option));QTest.qWait(130)
        self.assertEqual(self.visual(self.main,"reviewZodiacTitle").property("text"),"双鱼座")
        self.assertEqual(self.b.tools.readPlacement("review:zodiac-choice")["sign"],"双鱼座")
        self.assertIn("水瓶座",self.visual(self.main,"reviewZodiacSeason").property("text"))
        self.click("reviewDay-2027-02-07")
        self.assertEqual(self.visual(self.main,"reviewZodiacTitle").property("text"),"双鱼座")
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),0)
        self.click("reviewDay-2027-02-06")
        self.click("reviewShowAlmanac")
        self.assertIn("正月初一",self.visual(self.main,"reviewLunar").property("text"))
        self.assertIn("春节",self.visual(self.main,"reviewFestival").property("text"))
        self.shot("02-星笺-浅色农历.png")
        # The selected day, user-chosen tab, and actual saved sign stay useful
        # when moving between ordinary software pages.
        reads=day_reads.call_count
        self.click("sideNav0");self.click("sideNav3")
        self.assertEqual(day_reads.call_count,reads,"a quick unchanged revisit should reuse the existing date projection")
        self.assertEqual(month.property("day"),"2027-02-06")
        self.assertTrue(self.visual(self.main,"reviewAlmanacScroll").isVisible())
        self.click("reviewShowStars")
        self.assertEqual(self.visual(self.main,"reviewZodiacTitle").property("text"),"双鱼座")
        self.b.tools.configure(dict(appearance="深色"));QTest.qWait(140);self.shot("03-星笺-深色星座.png")
        self.click("reviewBackToMonth");self.assertFalse(month.property("detailsOpen"))
        self.assertVisible("reviewMonthView")
        self.click("reviewDay-2027-02-06");self.assertTrue(month.property("detailsOpen"))
        # Narrow and high content zoom retain all real row actions and date context.
        self.b.tools.configure(dict(appearance="浅色"))
        self.main.setProperty("width",650);self.main.setProperty("height",565);QTest.qWait(180)
        self.assertFalse(month.property("wide"));self.assertTrue(month.property("detailsOpen"))
        self.assertEqual(self.visual(self.main,"reviewSelectedDate").property("text"),"06")
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),7)
        self.shot("04-星笺-窄窗口日期.png")
        self.b.tools.setSectionZoom("review",150);QTest.qWait(150)
        day_scroll=self.visual(self.main,"reviewStarDayScroll")
        self.assertGreater(day_scroll.property("contentHeight"),day_scroll.height())
        day_scroll.setProperty("contentY",day_scroll.property("contentHeight")-day_scroll.height());QTest.qWait(100)
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),7)
        # The sticky button stays accessible after scrolling on a small, zoomed viewport.
        self.click("reviewStickyBack");self.assertFalse(month.property("detailsOpen"))
        self.b.tools.setSectionZoom("review",100);QTest.qWait(120)
        self.click("reviewDay-2027-02-06");self.assertTrue(month.property("detailsOpen"))
        self.assertEqual(self.visual(self.main,"dayEntries").property("count"),7)
        self.main.setProperty("width",1240);self.main.setProperty("height",820);QTest.qWait(140)
        self.click("reviewToday")
        self.assertTrue(month.property("detailsOpen"));self.assertEqual(month.property("day"),self.b.dateOffset(0))
        # Changes while the calendar is hidden still invalidate its snapshot.
        self.click("sideNav0");self.b.editNote(self.b.noteText+"\n快速切页新增的合成记录");self.assertTrue(self.b.flush())
        QTest.qWait(180);reads=day_reads.call_count
        self.click("sideNav3")
        self.assertGreater(day_reads.call_count,reads)
        self.assertIn("快速切页新增的合成记录",self.b.tools.reviewMaterial(self.b.dateOffset(0)))
        # A command-driven page switch must not leave the cached date picker
        # or sign popup covering the destination. They are real Qt overlays.
        self.click("reviewMonthJump")
        month_popup=self.main.findChild(QObject,"reviewMonthPicker")
        self.assertTrue(month_popup.property("visible"))
        self.main.setProperty("section","workspace");QTest.qWait(180)
        self.assertFalse(month_popup.property("visible"))
        self.click("sideNav3")
        self.click("reviewShowStars")
        self.click("reviewZodiacChoice")
        sign_choice=self.visual(self.main,"reviewZodiacChoice")
        self.assertTrue(sign_choice.property("menuOpen"))
        self.main.setProperty("section","workspace");QTest.qWait(180)
        self.assertFalse(sign_choice.property("menuOpen"))
        # Retention has a bounded lifetime, never a new permanent hidden view.
        self.assertTrue(month.property("keepViews"))
        QTest.qWait(4300)
        self.assertFalse(month.property("keepViews"))
        cells=month.property("cells")
        self.assertEqual(len(cells.toVariant() if hasattr(cells,"toVariant") else cells),0)
        self.assertFalse(self.main.findChild(QObject,"reviewMonthLoader").property("active"))
        self.assertFalse(self.main.findChild(QObject,"reviewDetailLoader").property("active"))
        print("STAR FINAL PASS actual default editorial split, no alternative selector, day/year context, old data, empty day, personal sign, almanac, return and high zoom",flush=True)

if __name__=="__main__":unittest.main()
