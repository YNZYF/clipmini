import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
os.environ.setdefault("QT_QUICK_BACKEND","software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
from PySide6.QtCore import QObject, QRect, Qt, QUrl, QMetaObject
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from clipmini_qt.desktop import crop_for
from clipmini_qt.displays import nearest, resolve, dock_target
from clipmini_qt.store import Store, Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure


class Geometry(unittest.TestCase):
    def test_dock_across_logical_gap_and_unplug(self):
        a=dict(name="a",primary=True,x=0,y=0,w=1280,h=760)
        b=dict(name="b",primary=False,x=-1920,y=-240,w=1536,h=864)
        prefs=dict(screen="b",edge="left",width=460,height=580,offset=120)
        profiles={"b":dict(edge="bottom",width=536,height=560,offset=300,span=500)}
        self.assertIs(nearest([a,b],-310,40),b)
        self.assertIs(nearest([a,b],-40,40),a)
        self.assertEqual(resolve([a,b],prefs,profiles)["offset"],600)
        self.assertEqual(resolve([a],prefs,profiles)["name"],"a")
        self.assertEqual(resolve([a,b],prefs,profiles)["edge"],"bottom")
        tiny=resolve([dict(b,w=370,h=490)],prefs,profiles)
        self.assertEqual((tiny["width"],tiny["height"],tiny["offset"]),(370,490,0))

    def test_drag_tracks_global_cursor_and_stabilizes_corners(self):
        a=dict(name="A",label="主屏",x=0,y=0,w=1440,h=900,ratio=1)
        b=dict(name="B",label="副屏",x=-1920,y=-200,w=1536,h=864,ratio=1.25)
        for x,y in [(1200,140),(40,40),(-440,200),(-1800,-120),(200,12)]:
            result=dock_target([a,b],x,y,45,21)
            self.assertEqual((result["x"]+45,result["y"]+21),(x,y))
            self.assertEqual(result["screen"],"B" if x<0 else "A")
        self.assertEqual(dock_target([a,b],36,32,8,10,"A","left")["edge"],"left")
        self.assertEqual(dock_target([a,b],60,32,8,10,"A","left")["edge"],"top")
        self.assertEqual(dock_target([a,b],36,32,8,10,"B","left")["edge"],"top")

    def test_capture_coordinates(self):
        left=QRect(-1600,-170,1600,900)
        self.assertEqual(crop_for(QRect(-600,-20,600,500),left),QRect(1000,150,600,500))
        self.assertIsNone(crop_for(QRect(-400,-20,600,500),left))
        self.assertIsNone(crop_for(QRect(-400,0,58,36),left))


@unittest.skipUnless(os.getenv("CHECK_DESKTOP"),"requires Windows compositor")
class Compositor(unittest.TestCase):
    def setUp(self):
        if os.getenv("CHECK_DESKTOP"):
            import faulthandler
            faulthandler.dump_traceback_later(75,exit=True)
            self.addCleanup(faulthandler.cancel_dump_traceback_later)

    def test_desktop_changes_under_glass(self):
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root))
            b.poll.stop()
            b.cloud.pair=None
            b.tools.configure(dict(desktop=True, pinned=True, reduce_motion=True,offset=32))
            engine=QQmlApplicationEngine()
            b.desktop.install(engine)
            engine.rootContext().setContextProperty("backend",b)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            main=engine.rootObjects()[0]
            panel=main.findChild(QObject,"floatingWindow")
            # Synthetic solid desktop underneath. Never persist or publish captured pixels.
            background=QWidget(None,Qt.WindowType.FramelessWindowHint)
            background.setGeometry(app.primaryScreen().availableGeometry())
            try:
                background.setStyleSheet("background:rgb(240,20,30)")
                background.show()
                background.raise_()
                QTest.qWait(300)
                main.openPanel()
                QTest.qWait(1650)
                self.assertTrue(panel.property("liveRequested"))
                self.assertTrue(b.desktop.source,b.desktop.state)
                red=b.desktop.provider.frame.pixelColor(30,30)
                self.assertGreater(red.red()-red.blue(),120,"did not see red behind panel")
                first=panel.grabWindow()
                background.setStyleSheet("background:rgb(10,20,245)")
                background.update()
                QTest.qWait(1550)
                blue=b.desktop.provider.frame.pixelColor(30,30)
                self.assertGreater(blue.blue()-blue.red(),120,"did not see blue behind panel")
                second=panel.grabWindow()
                self.assertFalse(first.isNull())
                self.assertNotEqual(first,second)
                # A fixed pattern distinguishes displacement from a simple tint change.
                origin=panel.x()-background.x()
                for x in range(0,64,16):
                    stripe=QWidget(background)
                    stripe.setGeometry(origin+x,0,8,background.height())
                    stripe.setStyleSheet("background:white")
                    stripe.show()
                b.tools.configure(dict(strength=1))
                QTest.qWait(1400)
                mild=panel.grabWindow()
                b.tools.configure(dict(strength=28))
                QTest.qWait(400)
                strong=panel.grabWindow()
                scale=panel.devicePixelRatio()
                def rim_delta(x):
                    return max(abs(mild.pixelColor(round(i*scale),round(80*scale)).red()-
                                   strong.pixelColor(round(i*scale),round(80*scale)).red())
                               for i in range(x,x+10))
                self.assertGreater(rim_delta(2),12)
                self.assertLess(rim_delta(36),5)
                b.tools.configure(dict(appearance="深色"))
                QTest.qWait(420)
                night=panel.grabWindow()
                # Sample exposed glass in the gutter between the header and page picker.
                # The text at (36,80) intentionally becomes lighter in dark mode.
                def glass_luma(frame):
                    samples=[frame.pixelColor(round(x*scale),round(53*scale)).lightness()
                             for x in range(80,260,4)]
                    return sorted(samples)[len(samples)//2]
                self.assertGreater(glass_luma(strong),glass_luma(night)+50)
                self.assertEqual(panel.findChild(QObject,"lensShader").property("tone"),-1)
                self.assertTrue(b.desktop.source)
                self.assertFalse(b.clips)
                QMetaObject.invokeMethod(panel,"foldNow")
                QTest.qWait(150)
                self.assertIsNone(b.desktop.affinity.handle)
                self.assertFalse(b.desktop.timer.isActive())
                self.assertFalse(b.desktop.source)
                buffer=panel.findChild(QObject,'lensTexture')
                self.assertIsNotNone(buffer)
                self.assertIsNone(buffer.property('sourceItem'))
                self.assertEqual((buffer.property('textureSize').width(),buffer.property('textureSize').height()),(1,1))
                for _ in range(6):
                    QMetaObject.invokeMethod(panel,"showPanel")
                    QTest.qWait(480)
                    self.assertTrue(b.desktop.source,b.desktop.state)
                    QMetaObject.invokeMethod(panel,"foldNow")
                    QTest.qWait(80)
                    self.assertFalse(b.desktop.source)
                    self.assertFalse(b.desktop.timer.isActive())
                    self.assertIsNone(b.desktop.affinity.handle)
            finally:
                b.desktop.stop()
                panel.hide()
                background.hide()
                engine.deleteLater()
                QTest.qWait(80)
                b.clipboard.dataChanged.disconnect(b.capture)
                b.tools._temp.cleanup()
                store.close()
                for h in b.log.handlers[:]:
                    h.close()
                    b.log.removeHandler(h)

    def test_dynamic_effects_switch_and_freeze(self):
        from test_qt_continuity import Continuity
        Continuity.setUpClass()
        sample=Continuity()
        sample.setUp()
        self.addCleanup(sample.doCleanups)
        self.addCleanup(sample.tearDown)
        sample.b.tools.configure(dict(background="液态",flow_strength=2))
        sample.load()
        main=sample.main
        main.requestActivate()
        QTest.qWait(550)
        layer=main.findChild(QObject,"liquidBackground")
        self.assertTrue(layer.property("playing"))
        for idx in range(1,13):
            sample.b.tools.configure(dict(flow_effect=idx,appearance="浅色" if idx in (1,2,8,12) else "深色"))
            QTest.qWait(560)
            self.assertEqual(layer.property("displayed"),idx)
            first=main.grabWindow()
            self.assertFalse(first.isNull())
            QTest.qWait(200)
            self.assertNotEqual(main.grabWindow(),first,idx)
        for mode in (dict(flow_strength=0),dict(flow_strength=2,reduce_motion=True)):
            sample.b.tools.configure(mode)
            QTest.qWait(120)
            t=layer.property("time")
            QTest.qWait(150)
            self.assertEqual(layer.property("time"),t)
        main.showMinimized()
        sample.b.tools.configure(dict(reduce_motion=False))
        QTest.qWait(180)
        self.assertFalse(layer.property("playing"))
        # Return the foreground from the runner's console before the next test.
        main.showNormal()
        main.requestActivate()
        QTest.qWait(280)
        main.hide()

    def test_native_mini_corners_and_shortcut_geometry(self):
        import ctypes
        from ctypes import wintypes
        from test_qt_continuity import Continuity
        Continuity.setUpClass()
        sample=Continuity()
        sample.setUp()
        self.addCleanup(sample.doCleanups)
        self.addCleanup(sample.tearDown)
        sample.b.tools.configure(dict(display_mode=1,pinned=True,activation="仅点击"))
        # Check the composited result, not just the Win32 hit-test region.
        backdrop=QWidget(None,Qt.WindowType.FramelessWindowHint)
        backdrop.setGeometry(sample.app.primaryScreen().availableGeometry())
        backdrop.setStyleSheet("background:rgb(13,232,48)")
        backdrop.show()
        backdrop.raise_()
        backdrop.activateWindow()
        self.assertTrue(QTest.qWaitForWindowExposed(backdrop.windowHandle(),3000))
        QTest.qWait(280)
        self.addCleanup(backdrop.close)
        sample.load()
        sample.main.setPosition(18,18)
        sample.main.raise_()
        sample.main.requestActivate()
        QTest.qWait(500)
        def pixels(win):
            frame=win.screen().grabWindow(0,win.x(),win.y(),win.width(),win.height()).toImage()
            self.assertFalse(frame.isNull())
            def green(x,y):
                c=frame.pixelColor(x,y)
                return c.green()-max(c.red(),c.blue())>100
            self.assertFalse(green(frame.width()//2,frame.height()//2))
            for x in (2,frame.width()-3):
                for y in (2,frame.height()-3):
                    self.assertTrue(green(x,y),(win.objectName(),x,y,frame.pixelColor(x,y).name()))
            # Transparent corner pixels alone cannot detect a jagged binary arc.
            surface=win.grabWindow()
            edge=round(32*win.devicePixelRatio())
            for right in (False,True):
                for bottom in (False,True):
                    partial=sum(1 for x in range(edge) for y in range(edge)
                                if 5 < surface.pixelColor(surface.width()-1-x if right else x,
                                                         surface.height()-1-y if bottom else y).alpha() < 200)
                    print("arc coverage",win.objectName(),right,bottom,partial)
                    self.assertGreaterEqual(partial,6)
            if win is sample.panel:
                # The old inset acrylic rectangle introduced a sharp step 10px
                # above the bottom. A clean footer should have only a slow tint.
                colors=[frame.pixelColor(frame.width()//2,frame.height()-1-round(y*win.devicePixelRatio()))
                        # The editor starts 13 logical pixels from the edge.
                        for y in range(4,13)]
                self.assertLess(max(abs(a.red()-b.red()) for a,b in zip(colors,colors[1:])),8)
        def verify(win):
            user=ctypes.windll.user32
            gdi=ctypes.windll.gdi32
            gdi.CreateRectRgn.restype=wintypes.HANDLE
            region=wintypes.HANDLE(gdi.CreateRectRgn(0,0,1,1))
            try:
                self.assertGreater(user.GetWindowRgn(wintypes.HWND(int(win.winId())),region),1)
                bounds=wintypes.RECT()
                gdi.GetRgnBox(region,ctypes.byref(bounds))
                self.assertAlmostEqual(bounds.right,win.width()*win.devicePixelRatio(),delta=2)
                self.assertAlmostEqual(bounds.bottom,win.height()*win.devicePixelRatio(),delta=2)
                self.assertTrue(gdi.PtInRegion(region,bounds.right//2,bounds.bottom//2))
                for x in (1,bounds.right-2):
                    for y in (1,bounds.bottom-2):
                        self.assertFalse(gdi.PtInRegion(region,x,y))
            finally:
                gdi.DeleteObject(region)
        verify(sample.main)
        pixels(sample.main)
        panel=sample.panel
        sample.b.services.miniRequested.emit()
        # Sample the footer only once the full-size frame has been composited.
        QTest.qWait(320)
        for _ in range(60):
            if panel.property("miniPhase")==1:break
            QTest.qWait(10)
        self.assertEqual(panel.property("miniPhase"),1)
        QTest.qWait(100)
        verify(panel)
        pixels(panel)
        normal=panel.geometry()
        widths=[]
        panel.widthChanged.connect(lambda:widths.append(panel.width()))
        for n in range(8):
            widths.clear()
            sample.b.services.miniRequested.emit()
            expected=58 if n%2==0 else normal.width()
            # Measure from the final size swap, not the shortcut. WARP frame times vary.
            for _ in range(50):
                if panel.width()==expected:break
                QTest.qWait(10)
            self.assertEqual(panel.width(),expected)
            QTest.qWait(100 if n%2==0 else 325)
            verify(panel)
            if n==0:
                # Inspect the 58x36 dock tab independently of the expanded editor.
                QTest.qWait(220)
                tab=panel.grabWindow()
                for x in (2,tab.width()-3):
                    for y in (2,tab.height()-3):
                        self.assertEqual(tab.pixelColor(x,y).alpha(),0)
                self.assertGreater(tab.pixelColor(tab.width()//2,tab.height()//2).alpha(),100)
            self.assertEqual(widths,[58 if n%2==0 else normal.width()])
        QTest.qWait(400)
        self.assertEqual(panel.geometry(),normal)
        panel.hide()
        sample.b.tools.configure(dict(clip_pinned=True))
        sample.b.services.clipRequested.emit()
        QTest.qWait(350)
        clips=sample.main.findChild(QObject,"clipPanel")
        verify(clips)
        pixels(clips)
        clips.hide()

    @unittest.skipUnless(os.getenv("GITHUB_ACTIONS"),"isolated Windows browser runner")
    def test_web_grid_click_paste(self):
        """Exercise a non-input HTML grid in an isolated browser, not a text editor."""
        import ctypes
        import subprocess
        from ctypes import wintypes
        from PySide6.QtCore import QPoint
        from clipmini_qt.selection import foreground
        from test_qt_continuity import Continuity
        Continuity.setUpClass()
        sample=Continuity()
        sample.setUp()
        self.addCleanup(sample.doCleanups)
        self.addCleanup(sample.tearDown)
        sample.b.tools.configure(dict(clip_pinned=True,translation_key=False,clip_grid=True))
        self.assertEqual(sample.b.tools.prefs["clip_paste_mode"],"standard")
        sample.store.capture("青花-0123",[])
        sample.load()
        svc=sample.b.services
        sample.app.installNativeEventFilter(svc.keys)
        self.addCleanup(sample.app.removeNativeEventFilter,svc.keys)
        self.addCleanup(svc.keys.stop)
        self.assertTrue(svc.clipShortcut("Alt+V"))
        page=sample.folder/"grid.html"
        page.write_text(r"""<!doctype html><meta charset="UTF-8">
        <style>#cell{min-height:240px;border:1px solid #48a}</style><div role="grid"><div role="row"><div tabindex="0" role="gridcell" id="cell">A1</div></div></div>
        <script>
        const grid=document.getElementById('cell')
        let key=false, count=0
        grid.onkeydown=e=>{
            key=e.ctrlKey && e.code==='KeyV' && !e.altKey && (count===1?e.shiftKey:!e.shiftKey)
        }
        grid.onpaste=e=>{
            e.preventDefault()
            const text=e.clipboardData.getData('text/plain').replace(/\r\n/g,'\n')
            grid.textContent=text
            document.title=(document.hasFocus() && document.activeElement===grid && key && (count<2?text==='青花-0123':false)?'GridOK':'GridMismatch')+(++count)
        }
        grid.focus()
        document.title='GridReady'
        </script>""",encoding="utf-8")
        chrome=Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
        if not chrome.exists():
            chrome=Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
        user=ctypes.windll.user32
        with TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            proc=subprocess.Popen([str(chrome),"--user-data-dir="+profile,"--no-first-run",
                "--no-default-browser-check","--disable-background-networking","--disable-sync","--new-window",page.as_uri()])
            def title():
                buf=ctypes.create_unicode_buffer(256)
                hwnd,pid=foreground()
                if hwnd:user.GetWindowTextW(wintypes.HWND(hwnd),buf,256)
                return buf.value if buf.value.startswith("Grid") else ""
            try:
                for _ in range(100):
                    if title().startswith("GridReady"):break
                    QTest.qWait(100)
                self.assertTrue(title().startswith("GridReady"),"Browser did not become active")
                # Real click in ordinary browser page, not browser address bar.
                br=foreground()[0]
                bounds=wintypes.RECT();self.assertTrue(user.GetWindowRect(wintypes.HWND(br),ctypes.byref(bounds)))
                scale=user.GetDpiForWindow(wintypes.HWND(br))/96
                user.SetCursorPos(bounds.left+int(160*scale),bounds.top+int(210*scale))
                QTest.qWait(70);user.mouse_event(2,0,0,0,0);user.mouse_event(4,0,0,0,0)
                QTest.qWait(180)
                for key,scan,flags in [(18,56,0),(86,47,0),(86,47,2),(18,56,2)]:
                    user.keybd_event(key,scan,flags,0)
                QTest.qWait(500)
                panel=sample.main.findChild(QObject,"clipPanel")
                self.assertTrue(panel.isVisible())
                self.assertTrue(title().startswith("GridReady"))
                pt=panel.mapToGlobal(QPoint(100,83))
                user.SetCursorPos(pt.x(),pt.y())
                QTest.qWait(80)
                user.WindowFromPoint.restype=wintypes.HWND
                self.assertEqual(user.WindowFromPoint(wintypes.POINT(pt.x(),pt.y())),int(panel.winId()))
                user.mouse_event(2,0,0,0,0)
                user.mouse_event(4,0,0,0,0)
                QTest.qWait(600)
                self.assertTrue(title().startswith("GridOK1"),(title(),panel.property("feedback")))
                # Explicit paste-values is a different standard browser gesture.
                # An old clip_grid=True must still have issued Ctrl+V above.
                menu=panel.findChild(QObject,"clipTools")
                QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,menu.mapToScene(QPoint(10,14)).toPoint())
                QTest.qWait(200)
                toggle=panel.findChild(QObject,"clipValues")
                QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,toggle.mapToScene(QPoint(10,14)).toPoint())
                self.assertEqual(sample.b.tools.prefs["clip_paste_mode"],"values")
                panel.hide()
                sample.b.tools.configure(dict(clip_pinned=False))
                QTest.qWait(160)
                self.assertTrue(title().startswith("GridOK1"))
                for key,scan,flags in [(18,56,0),(86,47,0),(86,47,2),(18,56,2)]:
                    user.keybd_event(key,scan,flags,0)
                QTest.qWait(420)
                self.assertTrue(panel.isVisible())
                pt=panel.mapToGlobal(QPoint(100,83))
                user.SetCursorPos(pt.x(),pt.y())
                QTest.qWait(80)
                self.assertEqual(user.WindowFromPoint(wintypes.POINT(pt.x(),pt.y())),int(panel.winId()))
                user.mouse_event(2,0,0,0,0)
                user.mouse_event(4,0,0,0,0)
                QTest.qWait(600)
                self.assertTrue(title().startswith("GridOK2"),(title(),panel.property("feedback")))
                self.assertFalse(panel.isVisible())
                # A fixed panel must not inject into an application opened after the shortcut.
                sample.b.tools.configure(dict(clip_pinned=True,clip_paste_mode="standard"))
                for key,scan,flags in [(18,56,0),(86,47,0),(86,47,2),(18,56,2)]:
                    user.keybd_event(key,scan,flags,0)
                QTest.qWait(420)
                self.assertTrue(panel.isVisible())
                from PySide6.QtWidgets import QPlainTextEdit
                decoy=QPlainTextEdit()
                try:
                    decoy.setPlainText("untouched target")
                    # use OS foreground activation, not UI Automation text insertion
                    decoy.show();decoy.raise_();decoy.activateWindow();decoy.setFocus()
                    QTest.qWait(250)
                    self.assertEqual(foreground()[0],int(decoy.winId()))
                    sample.b._ignore_clip=True
                    sample.b.clipboard.setText("unchosen clipboard")
                    QTest.qWait(100)
                    sample.b._ignore_clip=False
                    pt=panel.mapToGlobal(QPoint(100,83))
                    user.SetCursorPos(pt.x(),pt.y())
                    QTest.qWait(80)
                    user.mouse_event(2,0,0,0,0);user.mouse_event(4,0,0,0,0)
                    QTest.qWait(650)
                    self.assertEqual(decoy.toPlainText(),"untouched target")
                    self.assertEqual(sample.b.clipboard.text(),"unchosen clipboard")
                    self.assertTrue(panel.property("feedback"),"Unsafe target must show a cancellation")
                finally:
                    decoy.hide();panel.hide()
            finally:
                if proc.poll() is None:
                    subprocess.run(["taskkill","/T","/F","/PID",str(proc.pid)],capture_output=True)
                    proc.wait(timeout=8)

    def test_clip_panel_pastes_into_focused_editor(self):
        from PySide6.QtWidgets import QPlainTextEdit
        from PySide6.QtCore import QPoint
        from clipmini_qt.selection import foreground
        from unittest.mock import patch
        from clipmini_qt.features import system_motion_enabled
        print('Actual Windows animation policy:',system_motion_enabled(),flush=True)
        app=QApplication.instance() or QApplication([])
        app.setQuitOnLastWindowClosed(False)
        # This test explicitly exercises animated liquid then the clipboard.
        # The real OS-disabled path has its own dedicated test; do not change
        # machine settings to make this animation-specific fixture deterministic.
        with TemporaryDirectory() as tmp, patch('clipmini_qt.features.system_motion_enabled',return_value=True):
            root=Path(tmp)
            store=Store(root/"test.sqlite",root/"none")
            b=Controller(Workspace(store),root,configure(root))
            b.poll.stop()
            b.cloud.pair=None
            b.tools.configure(dict(clip_pinned=True,background="液态",translation_key=False))
            store.capture("Alpha",[])
            store.capture("Beta",[])
            engine=QQmlApplicationEngine()
            engine.rootContext().setContextProperty("backend",b)
            engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"clipmini_qt/qml/Main.qml")))
            main=engine.rootObjects()[0]
            panel=None
            target=QPlainTextEdit()
            try:
                QTest.qWait(680)
                self.assertTrue(QTest.qWaitForWindowExposed(main,5000))
                self.assertFalse(main.grabWindow().isNull())
                liquid=main.findChild(QObject,"liquidBackground")
                for _ in range(100):
                    if liquid.property("compiled"):break
                    QTest.qWait(50)
                self.assertTrue(liquid.property("compiled"))
                main.raise_();main.requestActivate()
                for _ in range(20):
                    QTest.qWait(100)
                    if main.isActive() and liquid.property('playing'):break
                print('Liquid foreground',main.isActive(),'systemMotion',b.tools.systemMotion,'level',liquid.property('level'),'compiled',liquid.property('compiled'),flush=True)
                self.assertTrue(liquid.property("playing"))
                b.tools.configure(dict(flow_strength=2,appearance="深色"))
                QTest.qWait(85)
                self.assertLess(liquid.property("mixTime"),1.)
                QTest.qWait(500)
                self.assertEqual(liquid.property("mixTime"),1.)
                self.assertEqual(liquid.property("level"),2)
                b.tools.configure(dict(appearance="浅色"))
                QTest.qWait(500)
                QTest.qWait(120)
                first=main.grabWindow()
                QTest.qWait(350)
                self.assertNotEqual(first,main.grabWindow())
                app.installNativeEventFilter(b.services.keys)
                target.show()
                target.raise_()
                target.activateWindow()
                target.setFocus()
                QTest.qWait(420)
                self.assertEqual(foreground()[0],int(target.winId()))
                self.assertFalse(liquid.property("playing"))
                stopped=liquid.property("time")
                QTest.qWait(120)
                self.assertEqual(stopped,liquid.property("time"))
                self.assertTrue(b.services.clipShortcut("Ctrl+Shift+F8"))
                b.services.clipRequested.emit()
                panel=main.findChild(QObject,"clipPanel")
                QTest.qWait(200)
                self.assertEqual(foreground()[0],int(target.winId()))
                def choose(y):
                    QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,QPoint(105,y))
                    QTest.qWait(250)
                choose(82)
                self.assertEqual(target.toPlainText(),"Beta",panel.property("feedback"))
                self.assertTrue(panel.isVisible())
                def click(name):
                    item=panel.findChild(QObject,name)
                    QTest.mouseClick(panel,Qt.LeftButton,Qt.NoModifier,item.mapToScene(QPoint(10,15)).toPoint())
                    QTest.qWait(200)
                click("clipTools")
                click("clipCombine")
                choose(130)
                choose(82)
                click("clipInsert")
                self.assertEqual(target.toPlainText(),"BetaAlpha\nBeta",panel.property("feedback"))
                click("clipTools")
                click("clipStay")
                choose(130)
                self.assertEqual(target.toPlainText(),"BetaAlpha\nBetaAlpha",panel.property("feedback"))
                self.assertFalse(panel.isVisible())
            finally:
                if panel:panel.hide()
                target.hide()
                app.removeNativeEventFilter(b.services.keys)
                b.services.keys.stop()
                engine.deleteLater()
                QTest.qWait(100)
                b.clipboard.dataChanged.disconnect(b.capture)
                b.tools._temp.cleanup()
                store.close()
                for h in b.log.handlers[:]:
                    h.close()
                    b.log.removeHandler(h)
