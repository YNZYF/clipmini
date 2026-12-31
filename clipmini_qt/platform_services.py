"""Windows integration. Qt calls stay on the application thread."""
import ctypes
import sys
import subprocess
import threading
import time
from pathlib import Path
from PySide6.QtCore import Qt, QObject, Signal, Slot, QTimer, QAbstractNativeEventFilter, Property
from PySide6.QtGui import QGuiApplication, QKeySequence
import updater
from .update_check import check_release
from .diagnostics import failure

WIN=sys.platform=="win32"
FROZEN=WIN and getattr(sys,"frozen",False)
EXE=Path(sys.executable).resolve()


class Keys(QAbstractNativeEventFilter):
    def __init__(self,services):
        super().__init__()
        self.services=services
        self.ident=0
        self.miniIdent=0
        self.clipIdent=0
        self.sparkIdent=0
        self.screenshotIdent=0

    def nativeEventFilter(self,event,message):
        from ctypes.wintypes import MSG
        msg=MSG.from_address(int(message))
        if msg.message==0x1A:  # WM_SETTINGCHANGE, including OS animation accessibility
            QTimer.singleShot(0,self.services.host.tools.refreshSystemMotion)
        if msg.message in (0x21,0x46,0x7c) and msg.hWnd and self.services.clipHandle:
            from .clip_target import panel_root,protect_panel_message
            if panel_root(msg.hWnd)==self.services.clipHandle:
                if msg.message==0x21:
                    return True,3  # WM_MOUSEACTIVATE / MA_NOACTIVATE: keep the caret.
                if msg.hWnd==self.services.clipHandle:
                    protect_panel_message(msg.message,msg.wParam,msg.lParam)
        if msg.message==0x312 and self.sparkIdent and msg.wParam==self.sparkIdent:
            if self.services.recording:self.services.recorded.emit(self.services.sparkHotkey)
            else:QTimer.singleShot(0,self.services.host.notebook.start)
            return True,0
        if msg.message==0x312 and msg.wParam==getattr(self.services.host.conversion,"key_id",0) and getattr(self.services.host.conversion,"key_registered",False):
            if not self.services.recording:self.services.host.conversion.requestPanel()
            return True,0
        if msg.message==0x312 and self.clipIdent and msg.wParam==self.clipIdent:
            if self.services.recording:self.services.recorded.emit(self.services.clipHotkey)
            else:self.services.requestClipShortcut()
            return True,0
        if msg.message==0x312 and self.screenshotIdent and msg.wParam==self.screenshotIdent:
            if self.services.recording:self.services.recorded.emit(self.services.screenshotHotkey)
            else:self.services.screenshotRequested.emit()
            return True,0
        if msg.message==0x312 and self.services.recording:
            if self.miniIdent and msg.wParam==self.miniIdent:
                self.services.recorded.emit(self.services.miniHotkey)
                return True,0
            if self.ident and msg.wParam==self.ident:
                self.services.recorded.emit(self.services.hotkey)
                return True,0
            if msg.wParam in (0x4C11,0x4C12,0x4C13,0x4C14):
                self.services.recorded.emit("")
                return True,0
        if msg.message==0x312 and self.miniIdent and msg.wParam==self.miniIdent:
            self.services.miniRequested.emit()
            return True,0
        if msg.message==0x312 and msg.wParam==0x4C14 and self.services.regionKey:
            self.services.regionRequested.emit()
            return True,0
        if msg.message==0x312 and msg.wParam==0x4C13 and self.services.commandKey:
            self.services.commandRequested.emit()
            return True,0
        if msg.message==0x312 and msg.wParam==0x4C12 and self.services.queueSize:
            self.services.advanceQueue()
            return True,0
        if msg.message==0x312 and msg.wParam==0x4C11 and self.services.translationActive:
            self.services.translate()
            return True,0
        if msg.message==0x312 and self.ident and msg.wParam==self.ident:
            self.services.showRequested.emit()
            return True,0
        return False,0

    @staticmethod
    def parse(value):
        seq=QKeySequence.fromString(value.strip(),QKeySequence.PortableText)
        if seq.count()!=1:return None
        key=seq[0].key().value
        bits=seq[0].keyboardModifiers().value
        mods=sum(v for mask,v in [(Qt.ControlModifier,2),(Qt.AltModifier,1),
                                  (Qt.ShiftModifier,4),(Qt.MetaModifier,8)] if bits & mask.value)
        if not mods or bits & Qt.KeypadModifier.value:return None
        if Qt.Key_F1.value<=key<=Qt.Key_F24.value and key!=Qt.Key_F12.value:
            key=112+key-Qt.Key_F1.value
        elif not (48<=key<=57 or 65<=key<=90 or key==32):return None
        name=seq.toString(QKeySequence.PortableText)
        if name in ("Alt+F4","Ctrl+Alt+K","Ctrl+Alt+T","Ctrl+Alt+X","Ctrl+Alt+N"):return None
        return name,mods,key

    def register(self,value,save=None,mini=False,clip=False,screenshot=False,spark=False):
        parsed=self.parse(value)
        if not parsed:return False
        name,mods,key=parsed
        attr="sparkIdent" if spark else "screenshotIdent" if screenshot else "clipIdent" if clip else "miniIdent" if mini else "ident"
        old=getattr(self,attr)
        first=0x4C21 if spark else 0x4C19 if screenshot else 0x4C17 if clip else 0x4C15 if mini else 1
        ident=first+1 if old==first else first
        user=ctypes.windll.user32
        if not user.RegisterHotKey(None,ident,mods|0x4000,key):return False
        # Keep the old binding until both Windows and the database accept the new one.
        try:
            if save and not save(name):return False
            if old:user.UnregisterHotKey(None,old)
            setattr(self,attr,ident)
            return True
        finally:
            if getattr(self,attr)!=ident:user.UnregisterHotKey(None,ident)

    def stop(self):
        if self.sparkIdent:ctypes.windll.user32.UnregisterHotKey(None,self.sparkIdent)
        self.sparkIdent=0
        if self.ident: ctypes.windll.user32.UnregisterHotKey(None,self.ident)
        if self.miniIdent:ctypes.windll.user32.UnregisterHotKey(None,self.miniIdent)
        if self.clipIdent:ctypes.windll.user32.UnregisterHotKey(None,self.clipIdent)
        if self.screenshotIdent:ctypes.windll.user32.UnregisterHotKey(None,self.screenshotIdent)
        self.ident=self.miniIdent=self.clipIdent=self.screenshotIdent=0


class Services(QObject):
    recorded=Signal(str)
    regionRequested=Signal()
    screenshotRequested=Signal()
    commandRequested=Signal()
    showRequested=Signal()
    miniRequested=Signal()
    clipRequested=Signal()
    clipResult=Signal(str)
    selectionReady=Signal(str)
    selectionRead=Signal(str)
    changed=Signal()
    progress=Signal(str)
    ready=Signal(object)
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.clipHandle=0
        self.clipOrigin=None
        self.clipTargetLost=False
        self.clipShortcutOrigin=None
        self.clipFromShortcut=False
        from .clip_target import ForegroundWatch
        self.clipWatch=ForegroundWatch()
        self.clipPending=None
        self.clipTimer=QTimer(self,interval=20)
        self.clipTimer.timeout.connect(self.sendClip)
        self.recording=False
        self.keys=Keys(self)
        self._translation=False
        self.reading=False
        self.selectionRead.connect(self.selectionDone)
        self.pending=None
        self.busy=False
        self.label="检查更新"
        self.progress.connect(self.showProgress)
        self.ready.connect(self.received)
        self.timer=QTimer(self,singleShot=True)
        self.timer.timeout.connect(self.checkAutomatically)
        self.flushSheets=None
        self.regionKey=False
        self.commandKey=False
        self.started=False
        self.queue=[]
        self.queueTimer=QTimer(self,singleShot=True,interval=300000)
        self.queueTimer.timeout.connect(self.stopQueue)
        self.queueTarget=None
        self.queueCheck=QTimer(self,interval=30)
        self.queueCheck.timeout.connect(self.sendNext)
        self.target=None
        self.focusTimer=QTimer(self,interval=250)
        self.focusTimer.timeout.connect(self.trackTarget)

    @Property(int,notify=changed)
    def queueSize(self):return len(self.queue)

    @Slot()
    def stopQueue(self):
        self.queueCheck.stop()
        self.queueTimer.stop()
        if self.queue:
            ctypes.windll.user32.UnregisterHotKey(None,0x4C12)
            self.queue=[]
            self.changed.emit()

    @Slot("QVariantList",result=bool)
    def startQueue(self,items):
        if not WIN or not self.started or self.queue or not items:return False
        allowed={c["text"] for c in self.host.clips if c["category"]!="图片"}
        if len(items)>50 or not all(t in allowed for t in items):
            self.host.tools.message.emit("请选择最多 50 条有效文字")
            return False
        if not ctypes.windll.user32.RegisterHotKey(None,0x4C12,0x4003,ord("N")):
            self.host.tools.message.emit("Ctrl+Alt+N 已被占用")
            return False
        self.queue=list(items)
        self.queueTimer.start()
        self.changed.emit()
        return True

    def advanceQueue(self):
        from .selection import foreground
        target=foreground()
        if target[1] in (0,QGuiApplication.applicationPid()) or self.queueCheck.isActive():return
        self.queueTarget=target
        self.waitCount=0
        self.queueCheck.start()

    def sendNext(self):
        from .selection import foreground
        user=ctypes.windll.user32
        self.waitCount+=1
        if not self.queue or self.waitCount>55 or foreground()!=self.queueTarget:
            self.queueCheck.stop()
            return
        if any(user.GetAsyncKeyState(k)&0x8000 for k in (16,17,18,78,91,92)):return
        self.queueCheck.stop()
        text=self.queue[0]
        if text not in self.host.work.data["history"] and text not in self.host.work.data["pinned"]:
            self.stopQueue()
            return
        self.host.copyClip(text)
        if self.host.clipboard.text()!=text or foreground()!=self.queueTarget:return
        for key,flag in ((17,0),(86,0),(86,2),(17,2)):user.keybd_event(key,0,flag,0)
        if len(self.queue)==1:self.stopQueue()
        else:
            self.queue.pop(0)
            self.queueTimer.start()
            self.changed.emit()

    def trackTarget(self):
        from ctypes import wintypes
        user=ctypes.windll.user32
        user.GetForegroundWindow.restype=wintypes.HWND
        hwnd=user.GetForegroundWindow()
        pid=wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd),ctypes.byref(pid))
        if hwnd and pid.value not in (0,QGuiApplication.applicationPid()):
            self.target=(hwnd,pid.value)

    def start(self):
        if not WIN:return
        self.started=True
        self.focusTimer.start()
        QGuiApplication.instance().installNativeEventFilter(self.keys)
        if not self.keys.register(self.hotkey): self.host.set_error("快捷键已占用，请在设置中更换")
        if Keys.parse(self.miniHotkey)==Keys.parse(self.hotkey) or not self.keys.register(self.miniHotkey,mini=True):
            self.host.set_error("迷你窗快捷键已占用，请在设置中更换")
        self.changed.emit()
        if not self.keys.register(self.clipHotkey,clip=True):
            self.host.set_error("剪贴板快捷键已占用，请在设置中更换")
        self.changed.emit()
        if self.host.tools.prefs["translation_key"]:self.setTranslation(True)
        self.commandKey=bool(ctypes.windll.user32.RegisterHotKey(None,0x4C13,0x4003,ord("K")))
        if not self.commandKey:self.host.set_error("Ctrl+Alt+K 已被占用，可在主窗按 Ctrl+K")
        if not self.keys.register(self.sparkHotkey,spark=True):self.host.set_error("灵机一动快捷键已被占用，请在设置中更换")
        self.regionKey=bool(ctypes.windll.user32.RegisterHotKey(None,0x4C14,0x4003,ord("X")))
        if not self.regionKey:self.host.set_error("Ctrl+Alt+X 已被占用，可从剪贴板页框选提字")
        if (Keys.parse(self.screenshotHotkey) in map(Keys.parse,(self.hotkey,self.miniHotkey,self.clipHotkey))
                or not self.keys.register(self.screenshotHotkey,screenshot=True)):
            self.host.set_error("截图快捷键已被占用，请在设置中更换，或从主窗点击截图")
        self.changed.emit()
        self.refreshNetwork()

    @Property(bool,notify=changed)
    def translationActive(self):return self._translation

    @Slot(bool)
    def setTranslation(self,enabled):
        if not WIN or not self.started or self._translation==enabled:return
        user=ctypes.windll.user32
        if enabled and not user.RegisterHotKey(None,0x4C11,0x4003,ord("T")):
            self.host.set_error("Ctrl+Alt+T 已被占用，请更换冲突快捷键")
            self.changed.emit()
            return
        if self.host.tools.prefs["translation_key"]!=enabled and not self.host.tools.change(
            "translation.shortcut",lambda data:data.update(floating={**self.host.tools.prefs,"translation_key":enabled})):
            if enabled:user.UnregisterHotKey(None,0x4C11)
            return
        if not enabled:user.UnregisterHotKey(None,0x4C11)
        self._translation=enabled
        self.changed.emit()

    def translate(self):
        if self.host.offline:return
        from .selection import foreground, read_selection
        if self.reading or self.host.assistant.busy or self.host.assistant.panelOpen:return
        target=foreground()
        if target[1] in (0,QGuiApplication.applicationPid()):return
        self.reading=True
        def work():
            try:text=read_selection(target)
            except Exception:text=""
            try:self.selectionRead.emit(text)
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()

    @Slot(str)
    def selectionDone(self,text):
        self.reading=False
        if self.host.offline or not self._translation or self.host.assistant.panelOpen:return
        if self.host.assistant.containsKey(text) or text.startswith("sk-"):text=""
        self.selectionReady.emit(text)

    @Property(bool,constant=True)
    def windows(self):return WIN

    @Property(str,notify=changed)
    def hotkey(self):return self.host.work.data.get("hotkey") or "Ctrl+Alt+V"

    @Property(str,notify=changed)
    def miniHotkey(self):
        return self.host.tools.prefs["mini_hotkey"]

    @Property(bool,notify=changed)
    def miniUnavailable(self):
        return self.started and not self.keys.miniIdent

    @Slot(bool)
    def setRecording(self,active):
        self.recording=active

    @Slot(int,int,result=str)
    def keyName(self,key,mods):
        name=QKeySequence(key | mods).toString(QKeySequence.PortableText)
        parsed=Keys.parse(name)
        return parsed[0] if parsed else ""

    @Slot(str,result=bool)
    def shortcut(self,value):
        return self._shortcut(value,False)

    @Slot(str,result=bool)
    def miniShortcut(self,value):
        return self._shortcut(value,True)

    @Property(str,notify=changed)
    def clipHotkey(self):return self.host.tools.prefs["clip_hotkey"]

    @Property(bool,notify=changed)
    def clipUnavailable(self):return self.started and not self.keys.clipIdent

    @Slot(str,result=bool)
    def clipShortcut(self,value):
        return self._shortcut(value,False,True)

    @Property(str,notify=changed)
    def screenshotHotkey(self):return self.host.tools.prefs["screenshot_hotkey"]

    @Property(bool,notify=changed)
    def screenshotUnavailable(self):return self.started and not self.keys.screenshotIdent

    @Slot(str,result=bool)
    def screenshotShortcut(self,value):
        return self._shortcut(value,False,False,True)

    @Property(str,notify=changed)
    def sparkHotkey(self):return self.host.tools.prefs["spark_hotkey"]

    @Property(bool,notify=changed)
    def sparkUnavailable(self):return self.started and not self.keys.sparkIdent

    @Slot(str,result=bool)
    def sparkShortcut(self,value):return self._shortcut(value,False,spark=True)

    def _shortcut(self,value,mini,clip=False,screenshot=False,spark=False):
        parsed=Keys.parse(value)
        bindings=[self.hotkey,self.miniHotkey,self.clipHotkey,self.screenshotHotkey,self.sparkHotkey]
        index=4 if spark else 3 if screenshot else 2 if clip else int(mini)
        current=bindings.pop(index)
        if not parsed or not WIN or parsed in map(Keys.parse,bindings) or parsed[0] in ("Ctrl+V","Ctrl+Shift+V") or (spark and parsed[0] in ("Ctrl+C","Ctrl+X","Ctrl+A","Ctrl+Z")):
            self.host.set_error("此组合无效或已由轻延使用")
            return False
        name=parsed[0]
        if [self.keys.ident,self.keys.miniIdent,self.keys.clipIdent,self.keys.screenshotIdent,self.keys.sparkIdent][index] and parsed==Keys.parse(current):
            self.host.set_error("")
            return True
        def save(canonical):
            if spark:
                return self.host.tools.change("spark.shortcut",lambda d:d.update(floating={**self.host.tools.prefs,"spark_hotkey":canonical}))
            if screenshot:
                return self.host.tools.change("screenshot.shortcut",lambda d:d.update(floating={**self.host.tools.prefs,"screenshot_hotkey":canonical}))
            if clip:
                return self.host.tools.change("clip.shortcut",lambda d:d.update(floating={**self.host.tools.prefs,"clip_hotkey":canonical}))
            if mini:
                return self.host.tools.change("mini.shortcut",lambda d:d.update(floating={**self.host.tools.prefs,"mini_hotkey":canonical}))
            return self.host.tools.change("shortcut",lambda d:d.update(hotkey=canonical))
        if not self.keys.register(name,save,mini,clip,screenshot,**({'spark':True} if spark else {})):
            self.host.set_error("无法注册或保存快捷键，请检查占用情况")
            return False
        self.changed.emit()
        return True

    @Property(bool,notify=changed)
    def autostart(self):
        if not WIN:return False
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                return winreg.QueryValueEx(key,"LennyQt")[0]==self.command()
        except OSError:return False

    def command(self):
        if FROZEN: return subprocess.list2cmdline([str(EXE),"--data-dir",str(self.host.folder)])
        python=EXE.with_name("pythonw.exe")
        return subprocess.list2cmdline([str(python if python.exists() else EXE),str(Path(__file__).resolve().parent.parent/"run_qt.py"),"--data-dir",str(self.host.folder)])

    @Slot(bool)
    def startup(self,value):
        if not WIN:return
        import winreg
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                if value:winreg.SetValueEx(key,"LennyQt",0,winreg.REG_SZ,self.command())
                elif self.autostart:winreg.DeleteValue(key,"LennyQt")
        except OSError as exc:self.host.failed("startup.setting",exc)
        self.changed.emit()

    def requestClipShortcut(self):
        # Capture the real focused child from WM_HOTKEY, before any QML
        # window creation, rendering, or activation can change it.
        from .clip_target import focus_target
        self.clipShortcutOrigin=focus_target() if WIN and QGuiApplication.platformName()=="windows" else None
        self.clipFromShortcut=True
        try:self.clipRequested.emit()
        finally:
            self.clipShortcutOrigin=None
            self.clipFromShortcut=False

    def invalidateClipTarget(self):
        if self.clipOrigin:
            self.clipOrigin=None
            self.clipTargetLost=True

    @Slot()
    def rememberClipTarget(self):
        self.clipWatch.stop()
        self.clipOrigin=None
        self.clipTargetLost=False
        if WIN and QGuiApplication.platformName()=="windows":
            from .clip_target import focus_target
            target=self.clipShortcutOrigin if self.clipFromShortcut else focus_target()
            if target and target.window!=self.clipHandle:
                self.clipOrigin=target
                self.clipWatch.start(target,self.invalidateClipTarget)

    @Slot()
    def cancelClipPanel(self):
        # Retain the native handle during the fade. Even its last painted
        # frame must remain non-activating, although no paste may be sent.
        self.clipWatch.stop()
        self.clipTimer.stop()
        self.clipPending=None
        self.clipOrigin=None

    @Slot(QObject)
    def watchClipPanel(self,window):
        self.clipHandle=int(window.winId()) if window else 0
        if self.clipHandle and WIN and QGuiApplication.platformName()=="windows":
            from .clip_target import no_activate
            if not no_activate(self.clipHandle):self.invalidateClipTarget()
        if not window:self.cancelClipPanel()

    @Slot(result=bool)
    def dismissClipPanel(self):
        if not WIN or not self.clipHandle:return False
        from ctypes import wintypes
        user=ctypes.windll.user32
        if user.GetAsyncKeyState(27)&0x8000:return True
        if not any(user.GetAsyncKeyState(k)&0x8000 for k in (1,2)):return False
        point=wintypes.POINT()
        bounds=wintypes.RECT()
        if not user.GetCursorPos(ctypes.byref(point)) or not user.GetWindowRect(
                wintypes.HWND(self.clipHandle),ctypes.byref(bounds)):return False
        return not (bounds.left<=point.x<bounds.right and bounds.top<=point.y<bounds.bottom)

    @Slot("QVariantList",str,result=bool)
    def insertClips(self,items,separator):
        from .clip_target import target_state,clipboard_sequence
        if self.clipPending:return False
        if not WIN or QGuiApplication.platformName()!="windows" or not self.clipHandle:
            self.clipResult.emit("请在 Windows 中使用直接粘贴")
            return False
        target=self.clipOrigin
        if not target or target.window==self.clipHandle:
            self.clipResult.emit("原输入位置已改变，未发送粘贴，请重新呼出悬浮板" if self.clipTargetLost else
                                 "请先选中单元格或输入框，再按快捷键")
            return False
        if target_state(target,self.clipHandle)!="ready":
            self.invalidateClipTarget()
            self.clipResult.emit("粘贴位置已改变，请重新选中输入位置并呼出悬浮板")
            return False
        # A pinned panel accepts repeated clicks into the same target. Reopen for another application.
        self.clipPending=dict(target=target,items=list(items),sep=separator,
                              sequence=None,initial_sequence=clipboard_sequence(),
                              mode=self.host.tools.prefs["clip_paste_mode"],
                              image=False,value="",deadline=time.monotonic()+2.3,
                              prepared=False,locked=False)
        self.clipTimer.start(20)
        return True

    def finishClip(self,error):
        self.clipTimer.stop()
        self.clipPending=None
        self.clipResult.emit(error)

    def sendClip(self):
        from .clip_target import (target_state,physical_keys_held,
                                  clipboard_sequence,clipboard_owner,put_unicode_text,probe_unicode_text)
        from .clip_paste import paste_keys
        p=self.clipPending
        if not p:return
        target=p["target"];written=p["sequence"] is not None
        state=target_state(target,self.clipHandle)
        if state!="ready" or self.clipOrigin!=target:
            self.invalidateClipTarget()
            self.finishClip("粘贴位置已改变，未发送粘贴，请重新选中原输入位置")
            return
        if time.monotonic()>=p["deadline"]:
            self.finishClip("剪贴板仍被占用，未发送粘贴；稍后重新点选" if p["locked"] else
                "已超时，未发送粘贴；请松开快捷键并重新选中原单元格")
            return
        binding=Keys.parse(self.clipHotkey)
        key=binding[2] if binding else 0
        if physical_keys_held(key):return
        try:
            if written:
                current=clipboard_sequence()
                if p["image"]:
                    if current!=p["sequence"]:
                        self.finishClip("剪贴板内容已被其他程序改变，未发送粘贴；请重新点选")
                        return
                    cb=self.host.clipboard
                    status="ready" if cb.ownsClipboard() and not cb.image().isNull() else "changed"
                else:
                    # Windows may synthesize CF_TEXT/other formats while
                    # retaining this owner. Re-read exact Unicode for that
                    # sequence; never rewrite or accept a foreign owner.
                    if clipboard_owner()!=self.clipHandle:
                        self.finishClip("剪贴板内容已被其他程序改变，未发送粘贴；请重新点选")
                        return
                    status=probe_unicode_text(p["value"],current)
                    if clipboard_sequence()!=current and clipboard_owner()==self.clipHandle:
                        return
                    if status=="ready" and current!=p["sequence"]:
                        p["sequence"]=current
                        self.host.ignoreNativeClipboard(current,self.clipHandle)
                if status=="busy":
                    p["locked"]=True
                    return
                if status!="ready" or clipboard_sequence()!=p["sequence"]:
                    self.finishClip("剪贴板文字或图片已改变，未发送粘贴；请重新点选")
                    return
                # Never send to the wrong caret or while physical keys are held.
                # A changed focus or clip sequence is an abort, not a blind retry.
                if self.clipOrigin!=target or target_state(target,self.clipHandle)!="ready" or clipboard_sequence()!=p["sequence"]:
                    self.finishClip("粘贴位置或剪贴板已改变，未发送粘贴")
                    return
                if physical_keys_held(key):return
                if not paste_keys("standard" if p["image"] and p["mode"]=="values" else p["mode"]):
                    self.finishClip("内容已复制，但未确认粘贴；请检查窗口及权限")
                    return
                self.host.log.info("clipboard paste dispatched mode=%s",p["mode"])
                self.finishClip("")
                return
            if not p["prepared"]:
                items,sep=p["items"],p["sep"]
                allowed=set(self.host.work.data["pinned"])|set(self.host.work.data["history"])
                if not items or not all(isinstance(t,str) and t in allowed for t in items):
                    self.finishClip("所选内容已变化，请重新选择")
                    return
                image=any(t.startswith("[图片] ") for t in items)
                if image and (len(items)!=1 or not self.host.image_path(items[0])):
                    self.finishClip("图片已失效或无法拼接")
                    return
                value=sep.join(items)
                if not image and value.startswith("[图片] "):
                    self.finishClip("无法粘贴图片标记")
                    return
                p.update(value=value,image=image,prepared=True)
            # A user can delete a row internally while a native lock is held.
            if not all(t in self.host.work.data["pinned"] or t in self.host.work.data["history"] for t in p["items"]):
                self.finishClip("所选内容已变化，请重新选择")
                return
            if clipboard_sequence()!=p["initial_sequence"]:
                self.finishClip("剪贴板已被其他程序改变，未发送粘贴；请重新点选")
                return
            if p["image"]:
                # Retain the existing image path. Do not rewrite a newer clipboard.
                if not self.host.copyClip(p["value"]):
                    self.finishClip("图片剪贴板忙，未发送粘贴")
                    return
                cb=self.host.clipboard
                if not cb.ownsClipboard() or cb.image().isNull():
                    self.finishClip("图片剪贴板忙，未发送粘贴")
                    return
                p["sequence"]=clipboard_sequence()
            else:
                # Qt/OLE writes can be delayed, temporarily locked, or flush to
                # a different sequence. A native materialized Unicode buffer
                # avoids that race. All transient retries happen before a write.
                ignored=self.host._ignore_clip
                self.host._ignore_clip=True
                try:
                    status,seq=put_unicode_text(p["value"],self.clipHandle,p["initial_sequence"])
                    if status=="ready":self.host.ignoreNativeClipboard(seq,self.clipHandle)
                finally:self.host._ignore_clip=ignored
                if status=="busy":
                    p["locked"]=True
                    return
                if status!="ready":
                    self.finishClip("剪贴板内容已被其他程序改变，未发送粘贴" if status=="changed" else
                                    "无法写入剪贴板，未发送粘贴；请重新点选")
                    return
                p["sequence"]=seq
                self.host.copySucceeded.emit()
            p["locked"]=False
            self.clipTimer.start(20)
        except (OSError,ValueError,TypeError,OverflowError) as exc:
            self.host.log.warning("clipboard transaction failed %s",type(exc).__name__)
            self.finishClip("无法写入或验证剪贴板，未发送粘贴")

    @Slot(str)
    def paste(self,text):
        if not WIN:return
        from ctypes import wintypes
        user=ctypes.windll.user32
        user.GetForegroundWindow.restype=wintypes.HWND
        window=QGuiApplication.focusWindow()
        if not window:return
        self.host.copyClip(text)
        target=self.target
        if not target:
            self.host.tools.message.emit("未找到上一个窗口，仅复制")
            return
        window.hide()
        def send():
            hwnd=user.GetForegroundWindow()
            pid=wintypes.DWORD()
            user.GetWindowThreadProcessId(wintypes.HWND(hwnd),ctypes.byref(pid))
            if (hwnd,pid.value)!=target or not hwnd or pid.value in (0,QGuiApplication.applicationPid()) or user.GetForegroundWindow()!=hwnd:
                window.show()
                self.host.tools.message.emit("目标窗口已变化，仅复制")
                return
            for key,flag in ((17,0),(86,0),(86,2),(17,2)):user.keybd_event(key,0,flag,0)
        QTimer.singleShot(180,send)

    @Property(bool,notify=changed)
    def autoUpdate(self):return not self.host.offline and self.host.work.data.get("auto_update",True)

    def refreshNetwork(self):
        self.timer.stop()
        if FROZEN and self.autoUpdate and not self.pending and not self.busy:
            self.timer.start(12000)
        self.changed.emit()

    @Slot(bool)
    def auto(self,value):
        self.host.tools.change("updates.auto",lambda d:d.update(auto_update=value))
        self.refreshNetwork()

    @Property(str,notify=changed)
    def updateLabel(self):return self.label

    @Slot(str)
    def showProgress(self,text):
        if self.busy and self.label!=text:
            self.label=text
            self.changed.emit()

    def checkAutomatically(self):
        if not self.pending:self.check()

    @Slot()
    def check(self):
        if self.host.offline or self.busy:return
        if self.pending:
            if self.flushSheets and not self.flushSheets():return
            if not self.host.flush():return
            try:
                release,stage=self.pending
                updater.handoff(EXE,stage,release.digest)
                self.pending=None
                self.host.desktopPins.beginShutdown()
                QGuiApplication.quit()
            except Exception as exc:self.host.failed("update.install",exc)
            return
        self.busy=True
        self.label="检查中…"
        self.changed.emit()
        def run():
            result=check_release("3.0.53",EXE if FROZEN else None,self.progress.emit,self.host.log)
            self.ready.emit(result)
        threading.Thread(target=run,daemon=True).start()

    @Slot(object)
    def received(self,result):
        self.busy=False
        if isinstance(result,tuple):
            self.timer.stop()
            self.pending=result
            self.label="立即更新"
            self.host.notification.emit("新版已下载并校验","请在设置中点「立即更新」重启")
        else:
            self.label=result
        if FROZEN and self.autoUpdate and not self.pending:self.timer.start(12*3600000)
        self.changed.emit()

    def stop(self):
        self.cancelClipPanel()
        if self.regionKey:ctypes.windll.user32.UnregisterHotKey(None,0x4C14)
        self.regionKey=False
        if self.commandKey:ctypes.windll.user32.UnregisterHotKey(None,0x4C13)
        self.commandKey=False
        self.stopQueue()
        self.keys.stop()
        if self._translation:ctypes.windll.user32.UnregisterHotKey(None,0x4C11)
        self._translation=False
        if self.started:QGuiApplication.instance().removeNativeEventFilter(self.keys)
        if self.pending:
            try:updater.discard(self.pending[1],EXE.name)
            except OSError:pass


def acknowledge(args):
    if not FROZEN or len(args) not in (2,3) or args[0]!=updater.ACK or not updater.STAGE.fullmatch(args[1]):return
    stage=EXE.parent/args[1]
    if stage.resolve()!=stage or not (stage/EXE.name).is_file():return
    def tidy():
        try:updater.discard(stage,EXE.name)
        except OSError:pass
    def ready():
        (stage/"ready").touch()
        QTimer.singleShot(5000,tidy)
    QTimer.singleShot(1200,ready)
