"""Observe an Explorer drag without intercepting or consuming shell input."""
import ctypes as C
from ctypes import wintypes as W
import math
import os
import sys
import time
from PySide6.QtCore import QObject,QTimer
from PySide6.QtGui import QGuiApplication,QCursor

MODS={"Ctrl":(17,),"Alt":(18,),"Shift":(16,),"Ctrl+Shift":(17,16),"Ctrl+Alt":(17,18),"Alt+Shift":(18,16)}

class Mouse(C.Structure):
    _fields_=[("point",W.POINT),("data",W.DWORD),("flags",W.DWORD),("time",W.DWORD),("extra",C.c_size_t)]

def trace(message):
    if os.environ.get("QY_OLE_DIAGNOSTIC")=="1" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted":
        print("conversion gesture:",message,flush=True)

def held(mod):
    if sys.platform!="win32":return False
    keys=MODS.get(mod,MODS["Ctrl"])
    u=C.windll.user32
    active={k for k in (16,17,18) if u.GetAsyncKeyState(k)&0x8000}
    return active==set(keys) and not any(u.GetAsyncKeyState(k)&0x8000 for k in (91,92))

def shell_at(x,y):
    """Only local Windows Explorer/desktop window classes and their actual explorer.exe process."""
    u=C.windll.user32;k=C.windll.kernel32
    u.WindowFromPoint.restype=W.HWND;u.GetAncestor.restype=W.HWND
    h=u.WindowFromPoint(W.POINT(x,y))
    if not h:return 0
    h=u.GetAncestor(W.HWND(h),2) or h
    buf=C.create_unicode_buffer(96);u.GetClassNameW(W.HWND(h),buf,len(buf))
    trace("shell window class="+buf.value)
    if buf.value not in ("CabinetWClass","ExploreWClass","Progman","WorkerW"):return 0
    pid=W.DWORD();u.GetWindowThreadProcessId(W.HWND(h),C.byref(pid))
    k.OpenProcess.restype=W.HANDLE
    proc=k.OpenProcess(0x1000,False,pid.value)
    if not proc:return 0
    try:
        size=W.DWORD(32768);text=C.create_unicode_buffer(size.value)
        if not k.QueryFullProcessImageNameW(W.HANDLE(proc),0,text,C.byref(size)):return 0
        import os
        expected=os.path.join(os.environ["SystemRoot"],"explorer.exe")
        trace("shell image matched="+str(os.path.normcase(text.value)==os.path.normcase(expected)))
        return h if os.path.normcase(text.value)==os.path.normcase(expected) else 0
    finally:k.CloseHandle(W.HANDLE(proc))

class DragGesture(QObject):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.hook=0;self.callback=None
        self.origin=None;self.logical_origin=None;self.point=None;self.moved=0.;self.last=0.;self.released=0.;self.shell=None;self.shown=False;self.tab=False
        self.modifier="Ctrl";self.late=False;self.flip_wheel=True;self.flip_tab=True;self.wheels=0;self.last_wheel_flip=0.;self.opened_at=0.;self.had_modifier=False
        self.timer=QTimer(self,interval=16);self.timer.timeout.connect(self.tick)
    def install(self):
        if self.hook or sys.platform!="win32" or QGuiApplication.platformName()!="windows":return
        u=C.windll.user32;k=C.windll.kernel32
        typ=C.WINFUNCTYPE(C.c_ssize_t,C.c_int,W.WPARAM,W.LPARAM)
        u.CallNextHookEx.restype=C.c_ssize_t
        u.CallNextHookEx.argtypes=[W.HANDLE,C.c_int,W.WPARAM,W.LPARAM]
        u.SetWindowsHookExW.restype=W.HANDLE
        u.SetWindowsHookExW.argtypes=[C.c_int,typ,W.HINSTANCE,W.DWORD]
        k.GetModuleHandleW.restype=W.HANDLE
        # Always return CallNextHookEx, even in the event of an app exception.
        @typ
        def callback(code,message,param):
            try:
                if code>=0:
                    if message==0x201:
                        settings=self.owner.settings
                        self.modifier=settings["modifier"];self.late=settings["late_modifier"]
                        self.flip_wheel=settings["flip_wheel"];self.flip_tab=settings["flip_tab"] and "Alt" not in self.modifier;self.wheels=0;self.last_wheel_flip=0.
                        if not settings["enabled"] or not(held(self.modifier) or self.late):
                            return u.CallNextHookEx(W.HANDLE(self.hook),code,message,param)
                        self.had_modifier=held(self.modifier)
                        if self.had_modifier:self.owner.prepare_drag_press()
                        elif self.timer.isActive() and self.shown:QTimer.singleShot(0,self.owner.end_drag)
                        self.timer.stop()
                        p=C.cast(param,C.POINTER(Mouse)).contents.point
                        self.origin=(p.x,p.y);self.logical_origin=QCursor.pos();self.point=self.origin;self.last=time.monotonic()
                        self.moved=0.;self.released=0.;self.shell=None;self.shown=False;self.tab=False
                        # Windows' native drag loop may omit mouse-move hooks. Only while the actual button
                        # is held, poll for a late modifier; the idle desktop has no running poll timer.
                        self.timer.setInterval(16 if self.had_modifier else 32);self.timer.start()
                    elif self.origin:
                        if message==0x200:
                            p=C.cast(param,C.POINTER(Mouse)).contents.point
                            q=(p.x,p.y)
                            if math.dist(q,self.point)>=3:self.last=time.monotonic();self.point=q
                            self.moved=max(self.moved,math.dist(q,self.origin))
                            if not self.timer.isActive() and self.late and held(self.modifier):self.timer.start()
                        elif message==0x202:
                            if self.timer.isActive():self.released=time.monotonic()
                            else:
                                self.origin=None
                                if self.owner.dragActive:QTimer.singleShot(0,self.owner.end_drag)
                        elif message==0x20a and self.shown and self.flip_wheel:
                            datum=C.cast(param,C.POINTER(Mouse)).contents.data
                            self.wheels+=C.c_short((datum>>16)&0xffff).value
            except Exception as exc:trace("hook exception "+type(exc).__name__)
            return u.CallNextHookEx(W.HANDLE(self.hook),code,message,param)
        self.callback=callback
        self.hook=u.SetWindowsHookExW(14,self.callback,k.GetModuleHandleW(None),0) or 0
        trace("hook installed="+str(bool(self.hook))+" error="+str(k.GetLastError()))
    def valid_drop(self):
        return bool(self.origin and self.shown and self.shell and held(self.modifier)
                    and not (C.windll.user32.GetAsyncKeyState(27)&0x8000))
    def tick(self):
        if not self.origin:return self.reset()
        now=time.monotonic();u=C.windll.user32
        if u.GetAsyncKeyState(27)&0x8000:
            trace("cancelled Esc");return self.reset()
        if self.released:
            # Give the native OLE target a small grace after a qualified release.
            if not self.shown or now-self.released>.25:return self.reset()
            return
        if not u.GetAsyncKeyState(1)&0x8000:
            if not self.shown:return self.reset()
            self.released=now;return
        if not held(self.modifier):
            if self.had_modifier or not self.late:
                trace("cancelled modifier");return self.reset()
            return
        if not self.had_modifier:
            self.had_modifier=True;self.owner.prepare_drag_press();self.timer.setInterval(16)
            trace("late modifier detected during held mouse")
        if self.shell is None:
            self.shell=shell_at(*self.origin)
            if not self.shell:trace("origin is not verified Explorer");return self.reset()
        # The low-level hook arms the gesture; query actual motion during the drag as well.
        position=W.POINT()
        if u.GetCursorPos(C.byref(position)):
            q=(position.x,position.y)
            if math.dist(q,self.point)>=3:self.last=now;self.point=q
            self.moved=max(self.moved,math.dist(q,self.origin))
        dpi=max(96,u.GetDpiForWindow(W.HWND(self.shell)))
        threshold=max(4,u.GetSystemMetricsForDpi(68,dpi),u.GetSystemMetricsForDpi(69,dpi))
        if not self.shown and self.moved>=threshold:
            self.shown=True;self.opened_at=now;trace("qualified drag probe");self.owner.open_probe(QCursor.pos())
        # A transparent probe without an actual OLE file list must not linger.
        if self.owner.ringStage==1 and now-self.opened_at>2.0:self.owner.close_ring()
        tab=bool(u.GetAsyncKeyState(9)&0x8000)
        if tab and not self.tab and self.owner.ringStage==2 and self.flip_tab:self.owner.flip.emit()
        if abs(self.wheels)>=120:
            if self.owner.ringStage==2 and now-self.last_wheel_flip>.16:
                self.last_wheel_flip=now;self.owner.flip.emit()
            self.wheels=0
        self.tab=tab
    def reset(self):
        self.timer.stop();self.origin=None;self.logical_origin=None;self.shell=None;self.shown=False;self.had_modifier=False;self.released=0.
        self.owner.end_drag()
    def stop(self):
        self.reset()
        if self.hook:C.windll.user32.UnhookWindowsHookEx(W.HANDLE(self.hook))
        self.hook=0;self.callback=None
