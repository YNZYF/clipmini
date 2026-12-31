"""Real QML entry and bounded state tests; every record is synthetic."""
import os, unittest
from pathlib import Path
from PySide6.QtCore import QObject,QPoint,Qt
from PySide6.QtTest import QTest
import test_qt_continuity as continuity
from clipmini_qt.notebook import Notebook

class LeanUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):continuity.Continuity.setUpClass.__func__(cls)
    setUp=continuity.Continuity.setUp
    tearDown=continuity.Continuity.tearDown
    load=continuity.Continuity.load
    visual=continuity.Continuity.visual
    def click(self,name,window=None):
        win=window or self.main
        item=self.visual(win,name)
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,item.mapToScene(QPoint(int(item.width()/2),int(item.height()/2))).toPoint())
        QTest.qWait(150)
        return item
    def shot(self,name):
        out=os.getenv("QY_LEAN_PREVIEW")
        if out:
            p=Path(out);p.mkdir(parents=True,exist_ok=True)
            self.assertTrue(self.main.grabWindow().save(str(p/name)))
    def test_optional_screens_real_entry_reopen_and_eviction(self):
        self.b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True,activation="仅点击"))
        self.load();self.main.show();QTest.qWait(200)
        for name in ("deskChat","mainAssistant","floatAssistant","clipAssistant","focusPanel","commands","screenshotWindow","regionCapture","mainBoard","miniBoard"):
            self.assertIsNone(self.main.findChild(QObject,name),name)
        self.shot("01-主窗快捷入口.png")
        self.click("quickCommands")
        box=self.main.findChild(QObject,"commands")
        self.assertTrue(box.property("visible"))
        entry=self.main.findChild(QObject,"commandInput")
        # The native Windows popup is a separate window: type into that
        # actual focused field, without making the test depend on a global
        # clipboard update across competing hosted desktop fixtures.
        win=entry.window() or self.main
        self.assertTrue(entry.hasActiveFocus())
        for key in (Qt.Key_C,Qt.Key_O,Qt.Key_N,Qt.Key_V,Qt.Key_E,Qt.Key_R,Qt.Key_T):QTest.keyClick(win,key)
        QTest.qWait(220)
        self.assertEqual(entry.property("text"),"convert")
        QTest.keyClick(win,Qt.Key_Return);QTest.qWait(200)
        self.assertEqual(self.main.property("section"),"格式转换")
        self.click("sideNav0")
        self.click("mainFindNote");QTest.keyClick(self.main,Qt.Key_Escape);QTest.qWait(160)
        self.main.openFocus();QTest.qWait(130)
        panel=self.main.findChild(QObject,"focusPanel")
        self.assertTrue(panel.property("visible"));panel.setProperty("days",7);panel.close()
        self.main.openDesk();QTest.qWait(150)
        desk=self.main.findChild(QObject,"deskChat")
        self.assertTrue(desk.isVisible());desk.close()
        QTest.qWait(2800)
        for name in ("deskChat","focusPanel","commands"):
            self.assertIsNone(self.main.findChild(QObject,name),name)
        self.assertFalse(self.b.assistant.panelOpen)
        self.main.openFocus();QTest.qWait(150)
        panel=self.main.findChild(QObject,"focusPanel")
        self.assertEqual(panel.property("days"),7);panel.close()
        self.main.openPanel();QTest.qWait(320)
        self.assertTrue(self.panel.isVisible())
        self.click("miniNotes",self.panel)
        self.assertTrue(self.visual(self.panel,"floatingEditor").isVisible())
        print("LEAN UI PASS cold optional surfaces absent, actual command click, find, focus/AI entry and eviction, mini intact",flush=True)

    def test_settings_idle_release_and_preserved_conversion_draft(self):
        self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(100)
        self.main.setProperty("section","settings");QTest.qWait(180)
        self.click("group记录排版")
        p=self.main.findChild(QObject,"preferencesPage")
        self.assertEqual(p.property("expandedGroup"),"记录排版")
        self.main.setProperty("section","workspace");QTest.qWait(5250)
        self.assertIsNone(self.main.findChild(QObject,"preferencesPage"))
        self.main.setProperty("section","settings");QTest.qWait(180)
        p=self.main.findChild(QObject,"preferencesPage")
        self.assertEqual(p.property("expandedGroup"),"记录排版")
        p.property("contentItem").setProperty("contentY",0);QTest.qWait(130)
        self.click("group格式转换")
        editor=self.main.findChild(QObject,"conversionLayoutEditor")
        self.assertIsNotNone(editor)
        editor.setProperty("createMode","group")
        self.main.setProperty("section","workspace");QTest.qWait(5250)
        self.assertIs(self.main.findChild(QObject,"preferencesPage"),p)
        self.main.setProperty("section","settings");QTest.qWait(100)
        self.assertEqual(editor.property("createMode"),"group")
        editor.setProperty("createMode","")
        self.main.setProperty("section","workspace");QTest.qWait(5250)
        self.assertIsNone(self.main.findChild(QObject,"preferencesPage"))
        print("LEAN SETTINGS PASS closed persisted page releases, last group preserved, unfinished conversion creation retained",flush=True)

    def test_raw_clip_search_exact_order_and_no_unneeded_projection(self):
        from unittest.mock import patch
        data=dict(self.store.data,history=["合成普通一","合成普通二"],pinned=["合成固定"],clip_slots=[1],clip_tags={"合成普通二":["关键词"]})
        self.store.commit(data)
        ordered=[r["text"] for r in self.b.clips]
        self.assertEqual(ordered,["合成普通一","合成固定","合成普通二"])
        with patch("clipmini_qt.controller.classify",side_effect=AssertionError("unneeded category projection")):
            self.assertEqual(self.b.searchClipPositions("合成 关键词"),[2])
            self.assertEqual(self.b.searchClipPositions("固定"),[1])
            self.assertEqual(self.b.searchClipPositions(""),[0,1,2])

    def test_notebook_catalog_preserves_full_original(self):
        db=self.b.notebook
        self.assertIsNone(db._items)
        body="合成正文"*1000+"末尾关键词"
        from PySide6.QtGui import QImage,QColor
        from PySide6.QtCore import QUrl
        image=QImage(24,24,QImage.Format_RGB32);image.fill(QColor("teal"));file=self.folder/"synthetic.png";self.assertTrue(image.save(str(file)))
        rich="<p>"+body+"</p><img src='"+QUrl.fromLocalFile(str(file)).toString()+"'>"
        uid=db.put(dict(book=True,title="合成笔记",body=body,rich=rich,group="合成",tags="词",links=[dict(name="合成附件",url="https://example.invalid/example",image=False)]))
        self.assertTrue(uid)
        row=next(r for r in db.catalog if r["uid"]==uid)
        self.assertEqual(len(row["body"]),192);self.assertNotIn("rich",row);self.assertTrue(row["hasPictures"])
        self.assertEqual(db.matchingIds("末尾关键词",False),[uid])
        self.assertTrue(db.patch(uid,{"star":True}))
        actual=db.row(uid)
        self.assertEqual(actual["body"],body);self.assertEqual(actual["rich"],rich);self.assertTrue(actual["star"])
        self.assertEqual(actual["links"][0]["name"],"合成附件")
        self.assertEqual(Notebook(self.b).row(uid)["body"],body)
        self.load();self.main.show();QTest.qWait(100)
        self.click("sideNav6")
        self.click("editSpark")
        field=self.visual(self.main,"paperBody")
        self.assertIn("末尾关键词",field.property("text"))
        self.click("sideNav0")
        self.assertEqual(db.row(uid)["rich"],rich)
        print("LEAN NOTEBOOK PASS lazy store, 192-char projection, full tail search, metadata update and real rich editor without truncation",flush=True)

if __name__=="__main__":unittest.main()
