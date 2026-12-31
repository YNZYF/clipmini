"""Source acceptance through real Qt controls. Only synthetic local content."""
from pathlib import Path
import json,os,time,unittest
from copy import deepcopy
from PySide6.QtCore import QObject,QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtQuick import QQuickItem
import test_qt_lean

class Redesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):test_qt_lean.LeanUI.setUpClass.__func__(cls)
    setUp=test_qt_lean.LeanUI.setUp;tearDown=test_qt_lean.LeanUI.tearDown;load=test_qt_lean.LeanUI.load;visual=test_qt_lean.LeanUI.visual;click=test_qt_lean.LeanUI.click;shot=test_qt_lean.LeanUI.shot

    def seed(self):
        b=self.b
        versions=["合成历史项目一｜准备材料，审核测试","合成历史项目二｜旧文档备份，版本校验","合成历史项目三｜"+"正文"*1500+" 历史尾部测试关键词"]
        for text in versions:
            b.editNote(text);b.flush()
            b.editNote("短");b.flush()
        b.editNote("合成当前记录，不应被历史恢复覆盖");b.flush()
        b.selectPage("@tasks");b.saveTask("","合成已删除任务","2027-02-06","",0);b.deleteTask(b.tasks[0]["id"])
        b.selectPage("")
        # Saved date groups are independent of the old note source date.
        with self.store.db:
            rows=self.store.db.execute("SELECT id FROM recovery ORDER BY id").fetchall()
            for i,(uid,) in enumerate(rows):
                self.store.db.execute("UPDATE recovery SET stamp=? WHERE id=?",(int(time.time())-(i%3)*86400-i*90,uid))
        for i in range(8):
            self.b.tools.transfer("notes","合成验收资料 "+str(i)+" — 跟进示例、验证记录")
        b.notebook.put(dict(book=True,title="合成备忘录",body="普通正文"*5000+" 合成验收资料 长文末尾",rich="<p>合成验收资料 长文末尾</p>",tags="合成",group="本地测试",links=[dict(name="合成附件",url="https://example.invalid",image=False)]))
        b.notebook.put(dict(title="合成灵感卡",body="合成验收资料 <b>不能当成HTML</b>"))
        raw="合成长剪贴板"*5000+" 合成验收资料 剪贴板全文结尾"
        self.store.capture(raw,[])
        return raw

    def open_first_preview(self,search_result):
        title=self.visual(self.main,"searchResultTitle"+str(search_result))
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,title.mapToScene(QPoint(24,int(title.height()/2))).toPoint())
        QTest.qWait(160)

    def test_compact_search_preview_highlight_and_full_copy(self):
        raw=self.seed()
        rows=self.b.tools.search("合成验收资料")
        clip=next(r for r in rows if r["kind"]=="剪贴板")
        self.assertTrue(clip["value"].startswith("@search-clip:"))
        self.assertNotIn(raw,json.dumps(rows,ensure_ascii=False))
        self.assertEqual(self.b.tools.resultText("剪贴板",clip["value"]),raw)
        self.assertIn("剪贴板全文结尾",clip["title"])
        self.assertIn("仅预览部分内容",self.b.tools.resultPreview("剪贴板",clip["value"],"合成验收资料"))
        self.assertIn("剪贴板全文结尾",self.b.tools.resultPreview("剪贴板",clip["value"],"合成验收资料"))
        self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(160);self.click("sideNav4")
        field=self.visual(self.main,"globalSearchInput");field.setProperty("text","合成验收资料");QTest.qWait(260)
        view=self.visual(self.main,"globalSearchResults");self.assertGreaterEqual(view.property("count"),10)
        title=self.visual(self.main,"searchResultTitle0");self.assertIn("<b>",title.property("text"))
        self.assertIn("合成验收资料",title.property("text"))
        self.shot("01-全局搜索-紧凑浅色.png")
        self.open_first_preview(0)
        panel=self.main.findChild(QObject,"searchPreview")
        self.assertTrue(panel.property("visible"))
        self.assertIn("合成验收资料",self.visual(self.main,"searchPreviewBody").property("text"))
        self.shot("02-搜索预览.png")
        self.click("searchPreviewClose")
        # Keyboard selection and enter uses the same preview.
        field.forceActiveFocus();QTest.keyClick(self.main,Qt.Key_Down);QTest.keyClick(self.main,Qt.Key_Return);QTest.qWait(150)
        self.assertTrue(panel.property("visible"));self.click("searchPreviewClose")
        # Literal untrusted markup is rendered escaped rather than interpreted.
        field.setProperty("text","不能当成HTML");QTest.qWait(240)
        detail=self.visual(self.main,"searchResultDetail0")
        self.assertIn("&lt;b&gt;",detail.property("text"));self.assertIn("不能当成HTML",detail.property("text"))
        self.b.tools.configure(dict(appearance="深色"));field.setProperty("text","合成验收资料");QTest.qWait(250)
        self.shot("03-全局搜索-深色.png")
        self.main.resize(650,564);QTest.qWait(220)
        self.shot("03b-全局搜索-窄窗口.png")
        a=self.visual(self.main,"globalSearchInput");b=self.visual(self.main,"searchCategory");c=self.visual(self.main,"knowledgeEntry")
        self.assertLessEqual(a.mapToScene(QPoint(int(a.width()),0)).x(),b.mapToScene(QPoint(0,0)).x())
        self.assertLessEqual(b.mapToScene(QPoint(int(b.width()),0)).x(),c.mapToScene(QPoint(0,0)).x())
        self.main.resize(960,660);QTest.qWait(170)
        # Exercise the actual filter combo and direct copy, not a synthetic
        # clipboard key in QML. The raw clipboard remains exact.
        self.click("searchCategory")
        option=self.visual(self.main,"glassChoiceOption-3")
        QTest.mouseClick(self.main,Qt.LeftButton,Qt.NoModifier,option.mapToScene(QPoint(int(option.width()/2),int(option.height()/2))).toPoint());QTest.qWait(240)
        self.assertTrue(all(r["kind"]=="剪贴板" for r in view.property("model")))
        self.click("searchOpen0");QTest.qWait(120)
        self.assertEqual(self.b.clipboard.text(),raw)

    def test_recovery_group_preview_confirm_cancel_and_copy(self):
        self.seed();self.b.tools.configure(dict(reduce_motion=True))
        self.load();self.main.show();QTest.qWait(150);self.click("sideNav7")
        lst=self.visual(self.main,"versionList");model=lst.property("model")
        self.assertGreaterEqual(len({r["savedDay"] for r in model}),2)
        self.assertEqual([r["savedStamp"] for r in model],sorted((r["savedStamp"] for r in model),reverse=True))
        self.shot("04-恢复中心-日期分组.png")
        root=self.main.findChild(QObject,"recoveryPage")
        first_uid=model[0]["uid"];second_uid=model[1]["uid"]
        grip=self.visual(self.main,"versionActionGrip0");grip.forceActiveFocus();QTest.keyClick(self.main,Qt.Key_Down);QTest.qWait(170)
        self.assertTrue(root.property("customOrder"))
        self.assertEqual([r["uid"] for r in lst.property("model")[:2]],[second_uid,first_uid])
        self.click("restoreChronology")
        self.assertFalse(root.property("customOrder"))
        self.assertEqual(lst.property("model")[0]["uid"],first_uid)
        root.setProperty("category","已删除待办");root.applyFilter();QTest.qWait(130)
        self.assertTrue(all(r["kind"]=="已删除待办" for r in lst.property("model")))
        root.setProperty("category","全部");root.applyFilter();QTest.qWait(100)
        before=deepcopy(self.store.data["notes"])
        count=self.store.db.execute("SELECT COUNT(*) FROM recovery").fetchone()[0]
        self.click("versionPreview0")
        self.assertTrue(self.visual(self.main,"recoveryPreview").isVisible())
        self.shot("05-恢复预览.png")
        self.click("purgeHistory")
        purge=self.main.findChild(QObject,"confirmPurgeVersion");self.assertTrue(purge.property("visible"));purge.reject();QTest.qWait(100)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM recovery").fetchone()[0],count)
        self.click("restoreHistory")
        dialog=self.main.findChild(QObject,"confirmRestoreVersion");self.assertTrue(dialog.property("visible"))
        self.shot("06-恢复二次确认.png")
        dialog.reject();QTest.qWait(150)
        self.assertEqual(self.store.data["notes"],before)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM recovery").fetchone()[0],count)
        self.click("recoveryBack")
        query=self.visual(self.main,"recoveryQuery");query.setProperty("text","历史尾部测试关键词");QTest.qWait(250)
        self.assertGreater(lst.property("count"),0)
        self.click("versionPreview0")
        full=self.visual(self.main,"recoveryPreview").property("text");self.assertIn("历史尾部测试关键词",full)
        self.click("restoreHistory");dialog.accept();QTest.qWait(180)
        self.assertTrue(any("历史尾部测试关键词" in n["text"] for n in self.store.data["notes"]))
        self.assertTrue(any(n["text"]=="合成当前记录，不应被历史恢复覆盖" for n in self.store.data["notes"]))
        self.assertGreaterEqual(self.store.db.execute("SELECT COUNT(*) FROM recovery").fetchone()[0],count)
        query.setProperty("text","");QTest.qWait(220)
        self.b.tools.configure(dict(appearance="深色"));QTest.qWait(180)
        self.shot("07-恢复中心-深色.png")
        self.main.resize(650,564);QTest.qWait(200)
        self.shot("08-恢复中心-窄窗口.png")
        a=self.visual(self.main,"recoveryQuery");b=self.visual(self.main,"recoveryCategory");c=self.visual(self.main,"recoveryRefresh")
        self.assertLessEqual(a.mapToScene(QPoint(int(a.width()),0)).x(),b.mapToScene(QPoint(0,0)).x())
        self.assertLessEqual(b.mapToScene(QPoint(int(b.width()),0)).x(),c.mapToScene(QPoint(0,0)).x())

    def test_migrate_old_focus_mode_and_real_pomodoro_entry(self):
        from clipmini_qt.store import Store
        from clipmini_qt.focus import Focus
        # An actual v1 SQLite old field, not a new API write (which normalizes).
        path=self.folder/"old-mode.sqlite"
        old=Store(path,self.folder/"no-legacy");old.commit(dict(old.data,floating={"display_mode":0,"pinned":False,"edge":"left","start_docked":True,"mini_width":412,"custom_legacy":"retain"}))
        raw=dict(old.data["floating"],display_mode=2,pinned=False)
        with old.db:old.db.execute("UPDATE fields SET body=? WHERE name='floating'",(json.dumps(raw),))
        old.close()
        reopened=Store(path,self.folder/"no-legacy")
        try:
            actual=reopened.data["floating"]
            self.assertEqual(actual,dict(raw,display_mode=0,pinned=True))
            self.assertEqual(json.loads(reopened.db.execute("SELECT body FROM fields WHERE name='floating'").fetchone()[0]),actual)
        finally:reopened.close()
        reopened=Store(path,self.folder/"no-legacy");self.assertTrue(reopened.data["floating"]["pinned"]);reopened.close()
        self.b.tools.configure(dict(display_mode=2,pinned=False,edge="left",start_docked=False,reduce_motion=True))
        self.assertEqual(self.b.tools.prefs["display_mode"],0);self.assertTrue(self.b.tools.prefs["pinned"]);self.assertFalse(self.b.tools.saveMode(2))
        self.b.selectPage("@tasks");self.b.saveTask("","合成单任务番茄计时","2027-02-06","",0)
        key=self.b.tasks[0]["id"]
        self.load();self.main.show();QTest.qWait(180)
        self.click("sideNav1")
        self.assertIsNone(self.main.findChild(QObject,"focusEntry"))
        self.click("taskActionGrip"+key)
        action=self.visual(self.main,"task"+key+"Action3")
        self.assertEqual(action.property("text"),"番茄计时")
        self.click("task"+key+"Action3")
        focus=self.main.findChild(QObject,"focusPanel");self.assertTrue(focus.property("visible"))
        self.assertEqual(self.visual(self.main,"focusTaskPicker").property("currentValue"),key)
        self.click("focusStart-work")
        self.assertTrue(self.b.focusClock.state["active"]);self.assertEqual(self.b.focusClock.state["task"],key)
        self.shot("09-待办番茄计时.png")
        self.click("focusPause")
        self.assertTrue(self.b.focusClock.state["paused"])
        restarted=Focus(self.b);self.assertTrue(restarted.state["paused"]);self.assertEqual(restarted.state["task"],key);restarted.deleteLater()
        self.click("focusPause")
        self.assertFalse(self.b.focusClock.state["paused"])
        focus.close();QTest.qWait(100)
        self.assertTrue(self.visual(self.main,"focusStatus").isVisible())
        self.main.openPanel();QTest.qWait(250)
        self.assertTrue(self.panel.property("pinned"));self.assertEqual(self.panel.property("displayMode"),0)
        self.assertIsNone(self.panel.findChild(QObject,"focusMode"))
        self.click("switchMode",self.panel);self.click("miniMode",self.panel)
        self.assertEqual(self.panel.property("displayMode"),1);self.assertTrue(self.panel.property("pinned"))
        self.assertTrue(self.b.focusClock.state["active"])
        self.click("miniFocusStatus",self.panel)
        active=self.panel.findChild(QObject,"focusPanel")
        self.assertTrue(active.property("visible"))
        self.click("focusFinish",self.panel)
        self.assertFalse(self.b.focusClock.state["active"])
        active.close()
        self.assertFalse(self.panel.findChild(QObject,"miniFocusStatus").isVisible())
        self.assertTrue(self.b.tools.prefs["pinned"])
