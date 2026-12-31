"""Native-entry merge and original data invariants; synthetic records only."""
import unittest
from PySide6.QtCore import QObject,QUrl
from PySide6.QtTest import QTest
import test_qt_lean
from test_review_calendar import fixture
from clipmini_qt.notebook import Notebook

class Consolidated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):test_qt_lean.LeanUI.setUpClass.__func__(cls)
    setUp=test_qt_lean.LeanUI.setUp;tearDown=test_qt_lean.LeanUI.tearDown;load=test_qt_lean.LeanUI.load;visual=test_qt_lean.LeanUI.visual;click=test_qt_lean.LeanUI.click;shot=test_qt_lean.LeanUI.shot
    def test_report_inside_notes_date_and_legacy_route(self):
        from copy import deepcopy
        self.store.commit(dict(self.store.data,**fixture()))
        self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(150)
        self.click("sideNav3")
        self.assertIsNone(self.main.findChild(QObject,"dayReport"))
        self.assertIsNone(self.main.findChild(QObject,"monthReport"))
        self.click("sideNav0");self.b.tools.goDay("2027-02-06");QTest.qWait(100)
        original_day=self.b.day;before=deepcopy(self.store.data["notes"])
        self.click("noteReport")
        panel=self.main.findChild(QObject,"workReports")
        self.assertTrue(panel.property("visible"))
        report=self.visual(self.main,"reportText")
        self.assertIn("2027-02-06  工作日报",report.property("text"))
        self.assertIn("春节记录甲",report.property("text"));self.assertNotIn("除夕记录",report.property("text"))
        self.shot("01-今日记录工作报表.png")
        choice=self.visual(self.main,"reportPeriod");choice.setProperty("currentIndex",2);panel.refresh();QTest.qWait(100)
        self.assertIn("2027-02-01 至 2027-02-28",report.property("text"));self.assertIn("除夕记录",report.property("text"))
        self.b.tools.exportReport(QUrl.fromLocalFile(str(self.folder/"report.txt")),report.property("text"))
        self.assertIn("春节记录甲",(self.folder/"report.txt").read_text("utf-8-sig"))
        self.click("reportDate")
        self.click("calendarDay-2027-02-05")
        self.assertEqual(panel.property("day"),"2027-02-05")
        self.assertEqual(self.b.day,original_day)
        self.click("reportClose")
        self.assertEqual(self.b.day,original_day);self.assertEqual(self.store.data["notes"],before)
        self.click("sideNav1")
        self.main.navigate("工作报表");QTest.qWait(200)
        self.assertEqual(self.main.property("section"),"workspace");self.assertEqual(self.b.kind,"notes");self.assertTrue(panel.property("visible"))
        panel.close()
    def test_search_all_notebook_full_tail_knowledge_and_open(self):
        self.b.editNote("合成统一资料检索");self.b.flush()
        uid=self.b.notebook.put(dict(book=True,title="合成完整备忘录",body="正文"*3000+"统一资料检索",rich="<p>"+"正文"*3000+"统一资料检索</p>",tags="合成"))
        self.b.notebook.put(dict(title="合成灵感",body="统一资料检索"))
        self.b.notebook.put(dict(book=True,trash=True,title="统一资料检索 垃圾"))
        self.assertNotIn("rich",self.b.notebook.items[uid])
        self.assertEqual({r["kind"] for r in self.b.tools.search("统一资料检索")},{"记录","备忘录","灵机一动"})
        self.assertEqual(self.b.tools.search("统一资料检索","备忘录")[0]["value"],uid)
        self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(150)
        self.click("sideNav4")
        field=self.visual(self.main,"globalSearchInput");field.setProperty("text","统一资料检索");QTest.qWait(250)
        results=self.visual(self.main,"globalSearchResults")
        self.assertEqual(results.property("count"),3)
        self.shot("02-统一资料检索.png")
        self.click("knowledgeEntry");QTest.qWait(200)
        panel=self.main.findChild(QObject,"knowledge")
        self.assertTrue(panel.property("visible"))
        self.assertEqual(self.main.findChild(QObject,"knowledgeQuery").property("text"),"统一资料检索")
        self.assertTrue(any("合成统一资料检索" in r["body"] for r in panel.property("hits")))
        self.shot("03-统一检索资料问答.png")
        panel.close()
        self.click("searchOpen1" if results.property("model")[1]["kind"]=="备忘录" else "searchOpen2")
        QTest.qWait(150)
        self.assertEqual(self.main.property("section"),"备忘录")
        self.assertIn("统一资料检索",self.visual(self.main,"paperBody").property("text"))
        self.assertIn("统一资料检索",Notebook(self.b).row(uid)["rich"])
    def test_mini_reopen_after_hidden_scene_released(self):
        self.b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True,activation="仅点击"))
        self.b.editNote("合成可逆恢复");self.b.flush();self.load();self.main.show();QTest.qWait(150)
        self.main.openPanel();QTest.qWait(300);self.assertTrue(self.panel.isVisible())
        self.main.restoreMain();QTest.qWait(2000);self.assertFalse(self.panel.isVisible())
        self.main.openPanel();QTest.qWait(300)
        self.assertTrue(self.panel.isVisible());self.assertTrue(self.visual(self.panel,"floatingEditor").isVisible())
        self.assertEqual(self.b.noteText,"合成可逆恢复")
