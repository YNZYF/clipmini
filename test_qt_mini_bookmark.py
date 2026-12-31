"""Real mini note click/hold/edit/colour tests using only synthetic fixtures."""
import os,unittest
from pathlib import Path
from PySide6.QtCore import QObject,QPoint,QPointF,Qt
from PySide6.QtTest import QTest
import test_qt_lean as lean
class MiniBookmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):lean.LeanUI.setUpClass.__func__(cls)
    setUp=lean.LeanUI.setUp;tearDown=lean.LeanUI.tearDown
    load=lean.LeanUI.load;visual=lean.LeanUI.visual;click=lean.LeanUI.click
    def capture(self,win,name):
        out=os.getenv("QY54_BOOKMARK_PREVIEW")
        if out:
            path=Path(out);path.mkdir(parents=True,exist_ok=True)
            self.assertTrue(win.grabWindow().save(str(path/name)))
    def point(self,item,dx=None,dy=None):
        return item.mapToScene(QPointF(item.width()/2 if dx is None else dx,item.height()/2 if dy is None else dy)).toPoint()
    def seed(self):
        b=self.b
        notes=["核对合成示例资料与尺寸（已完成）",
               "整理本周设计方案和交付清单，记录各项需要继续确认的内容，保持长文字编辑清晰",
               "确认下一次项目复盘（已完成）","汇总工作计划及素材","更新会议安排"]
        b.editNote("\n".join(notes));b.flush()
        b.tools.configure(dict(reduce_motion=True,display_mode=1,pinned=True,activation="仅点击",appearance="暮紫",
                               background="默认",mini_width=330,mini_height=410,mini_size=15,mini_gap=118,mini_space=9))
        b.selectPage("@tasks")
        for title in ("合成任务一","合成任务二","合成任务三"):b.saveTask("",title,"","",0)
        b.selectPage("")
        self.store.capture("合成剪贴内容一",[]);self.store.capture("合成剪贴内容二",[])
        b.notebook.put(dict(title="合成备忘录一",body="独立备忘录内容",book=True))
        self.load();self.main.show();QTest.qWait(220)
        return notes
    def mini(self):
        self.main.openPanel();QTest.qWait(250)
        win=self.panel
        field=self.visual(win,"floatingEditor")
        self.assertTrue(field.property("bookmarkMode"))
        self.assertTrue(win.property("miniStyle"))
        return win,field
    def test_real_bookmark_click_native_menu_edit_hold_and_color(self):
        notes=self.seed();original="\n".join(notes);b=self.b
        main=self.visual(self.main,"mainEditor")
        main_color=main.property("color").name();self.assertEqual(main_color,"#332548")
        main_right=main.property("rightPadding")
        self.assertEqual(main_right,34)
        win,field=self.mini()
        color=field.property("color").name();self.assertEqual(color,"#263d49")
        self.assertEqual(win.width(),330);self.assertEqual(win.height(),410)
        self.assertEqual(field.property("rightPadding"),7)
        self.assertEqual(main.property("color").name(),main_color)
        grip=self.visual(win,"noteActionGrip2");index=self.visual(win,"recordIndex2")
        self.assertTrue(grip.property("borrowedIndex"));self.assertTrue(index.property("stamp"))
        self.assertEqual(index.property("plate").name(),"#718a96")
        self.assertFalse(grip.findChild(QObject,"moveGripBadge").property("visible"))
        self.assertLess(self.point(grip).x(),field.mapToScene(QPointF(field.property("leftPadding"),0)).x())
        # True explicit pointer entry: click the rendered number, not a hidden right grip.
        field.forceActiveFocus();field.setProperty("cursorPosition",len(notes[0])+1);QTest.qWait(130)
        self.capture(win,"01-迷你序号书签浅色.png")
        before=(win.width(),win.height())
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(index));QTest.qWait(180)
        rail=grip.parentItem();menu=rail.property("bookmarkPopup")
        self.assertIsNotNone(menu);self.assertTrue(menu.property("visible"))
        self.assertTrue(rail.property("menuOpen"));self.assertEqual((win.width(),win.height()),before)
        self.assertEqual(rail.property("reveal"),0)
        self.assertEqual(b.noteText,original)
        self.capture(win,"02-单击序号-实际操作菜单.png")
        # Menu closes without changing text, and physical editor still accepts text.
        QTest.keyClick(win,Qt.Key_Escape);QTest.qWait(150)
        self.assertFalse(menu.property("visible"))
        field.forceActiveFocus();field.setProperty("cursorPosition",len(notes[0]))
        QTest.keyClick(win,Qt.Key_A);QTest.qWait(150)
        self.assertEqual(b.noteText.splitlines()[0],notes[0]+"a")
        # A short sideways movement before the hold threshold cannot accidentally sort.
        first=self.visual(win,"noteActionGrip1")
        p=self.point(first)
        QTest.mousePress(win,Qt.LeftButton,Qt.NoModifier,p);QTest.mouseMove(win,p+QPoint(50,0),delay=30)
        QTest.mouseRelease(win,Qt.LeftButton,Qt.NoModifier,p+QPoint(50,0));QTest.qWait(220)
        self.assertFalse(field.property("arranging"))
        self.assertEqual(b.noteText.splitlines()[0],notes[0]+"a")
        # Real hold and drag to a different native text block.
        g=self.visual(win,"noteActionGrip3");dest=self.visual(win,"noteActionGrip1")
        p,q=self.point(g),self.point(dest)
        QTest.mousePress(win,Qt.LeftButton,Qt.NoModifier,p);QTest.qWait(400)
        self.assertTrue(field.property("arranging"))
        QTest.mouseMove(win,q,delay=35);QTest.qWait(90)
        QTest.mouseRelease(win,Qt.LeftButton,Qt.NoModifier,q);QTest.qWait(260)
        self.assertFalse(field.property("arranging"))
        self.assertEqual(b.noteText.splitlines()[0],notes[2]);self.assertEqual(len(b.noteText.splitlines()),len(notes))
        self.assertEqual(sorted(b.noteText.splitlines()),sorted([notes[0]+"a",*notes[1:]]))
        # Main theme changes don't pollute fixed light miniature colors.
        for theme in ("杏茶","松烟","暮紫","浅色"):
            b.tools.configure(dict(appearance=theme));QTest.qWait(70);self.assertEqual(field.property("color").name(),"#263d49")
        b.tools.configure(dict(appearance="深色"));QTest.qWait(130)
        self.assertEqual(field.property("color").name(),"#e5eef1")
        self.assertEqual(self.visual(win,"recordIndex1").property("plate").name(),"#a7bdc6")
        QTest.mouseMove(win,QPoint(win.width()//2,win.height()-27));QTest.qWait(150)
        self.capture(win,"03-迷你序号书签深色.png")
        # Keeping old mini_numbers setting does not remove operations.
        b.tools.configure(dict(mini_numbers=False));QTest.qWait(130)
        self.assertFalse(field.property("showNumbers"))
        g=self.visual(win,"noteActionGrip1");self.assertTrue(g.property("visible"))
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(g));QTest.qWait(180)
        self.assertTrue(g.parentItem().property("menuOpen"))
        QTest.keyClick(win,Qt.Key_Escape);QTest.qWait(130)
        b.flush()
        print("MINI_BOOKMARK",dict(textWidth=field.width()-field.property("leftPadding")-field.property("rightPadding"),
            oldRight=main_right,newRight=field.property("rightPadding"),nativeMenu=True,realHoldSort=True),flush=True)
    def test_complete_menu_commands_confirm_delete_and_three_digit(self):
        notes=self.seed();b=self.b;win,field=self.mini()
        def open_row(n):
            grip=self.visual(win,"noteActionGrip"+str(n))
            QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(grip));QTest.qWait(130)
            grip=self.visual(win,"noteActionGrip"+str(n))
            menu=grip.parentItem().property("bookmarkPopup")
            self.assertIsNotNone(menu)
            self.assertTrue(menu.property("visible"))
            return menu
        def command(n,label):
            item=self.visual(win,"note"+str(n)+"Bookmark-"+label)
            QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(item));QTest.qWait(180)
        menu=open_row(2);command(2,"复制")
        self.assertEqual(b.clipboard.text(),notes[1])
        self.assertFalse(menu.property("visible"))
        menu=open_row(2);command(2,"选中")
        self.assertEqual(field.property("selectedText"),notes[1])
        field.deselect()
        menu=open_row(2);command(2,"向上移动")
        self.assertEqual(b.noteText.splitlines()[0],notes[1])
        b.tools.configure(dict(mini_height=245));QTest.qWait(120)
        self.assertEqual(win.height(),245)
        menu=open_row(1)
        self.assertLessEqual(menu.property("height"),win.height()-8)
        # Default Menu handles keyboard navigation/scroll even at minimum height.
        menu_view=menu.property("contentItem")
        print("NARROW MENU",dict(count=menu.property("count"),current=menu.property("currentIndex"),height=menu.property("height"),contentHeight=menu_view.property("contentHeight"),contentY=menu_view.property("contentY")),flush=True)
        for n in range(menu.property("count")):
            QTest.keyClick(win,Qt.Key_Down);QTest.qWait(30)
        print("NARROW AFTER KEYS",dict(current=menu.property("currentIndex"),contentY=menu_view.property("contentY")),flush=True)
        QTest.keyClick(win,Qt.Key_Right);QTest.qWait(170)
        if not menu.findChild(QObject,"note1BookmarkDeleteMenu").property("visible"):
            QTest.keyClick(win,Qt.Key_Return);QTest.qWait(160)
        self.assertEqual(b.noteText.splitlines()[0],notes[1],"first delete activation must only open confirmation")
        submenu=menu.findChild(QObject,"note1BookmarkDeleteMenu")
        self.assertIsNotNone(submenu)
        # Some Qt styles activate the final submenu via Right rather than Enter.
        if not submenu.property("visible"):
            QTest.keyClick(win,Qt.Key_Right);QTest.qWait(160)
        self.assertTrue(submenu.property("visible"),"delete confirmation reached using the scrollable menu")
        self.capture(win,"07-窄窗删除确认.png")
        confirm=self.visual(win,"note1BookmarkConfirmDelete")
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(confirm));QTest.qWait(240)
        self.assertEqual(len(b.noteText.splitlines()),len(notes)-1)
        self.assertNotIn(notes[1],b.noteText)
        # Existing history/long text remains accessible at three-digit indexes.
        body="\n".join("合成序号 %04d：需要保留原始内容"%n for n in range(1,1201))
        b.editNote(body);b.flush();b.tools.configure(dict(mini_height=410));QTest.qWait(220)
        for size in (12,17,28):
            b.tools.configure(dict(mini_size=size));QTest.qWait(170)
            scroll=field.property("viewport")
            rect=field.positionToRectangle(body.index("合成序号 0099"))
            scroll.setProperty("contentY",max(0,rect.y()-3));QTest.qWait(180)
            idx=self.visual(win,"recordIndex100")
            self.assertEqual(idx.property("formatted"),"100")
            self.assertLessEqual(idx.property("implicitWidth"),idx.width()+.01)
            self.assertLess(len(field.property("marks").toVariant()),65)
        self.assertEqual(b.noteText,body)
        print("MINI_MENU confirmed copy/select/reorder/destructive two-step and narrow height, 1200-row bounded indexed rendering",flush=True)
    def test_mini_sections_no_six_dot_and_main_unchanged(self):
        self.seed();win,field=self.mini()
        self.click("miniTasks",win);QTest.qWait(180)
        task=self.b.tasks[0];g=self.visual(win,"miniTaskActionGrip"+task["id"])
        self.assertGreater(g.property("bookmarkNumber"),0)
        self.assertFalse(g.findChild(QObject,"moveGripBadge").property("visible"))
        self.capture(win,"04-迷你待办.png")
        QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(g));QTest.qWait(140)
        self.assertTrue(self.visual(win,"task"+task["id"]+"Tray").property("visible"))
        close=self.visual(win,"task"+task["id"]+"Close");QTest.mouseClick(win,Qt.LeftButton,Qt.NoModifier,self.point(close));QTest.qWait(120)
        self.click("miniClips",win);QTest.qWait(180)
        g=self.visual(win,"historyActionGrip0")
        self.assertGreater(g.property("bookmarkNumber"),0);self.assertFalse(g.findChild(QObject,"moveGripBadge").property("visible"))
        self.capture(win,"05-迷你剪贴板.png")
        self.click("miniMemo",win);QTest.qWait(180)
        g=self.visual(win,"paperActionGrip0");self.assertGreater(g.property("bookmarkNumber"),0)
        self.assertFalse(g.findChild(QObject,"moveGripBadge").property("visible"))
        self.capture(win,"06-迷你备忘录.png")
        self.main.restoreMain();QTest.qWait(180)
        self.click("sideNav0")
        g=self.visual(self.main,"noteActionGrip1");self.assertFalse(g.property("bookmark"))
        self.assertTrue(g.findChild(QObject,"moveGripBadge").property("visible"))
        self.assertEqual(self.visual(self.main,"mainEditor").property("color").name(),"#332548")
        print("MINI_SECTIONS task, clips, memo numbered controls; main grip unchanged",flush=True)
if __name__=="__main__":unittest.main()
