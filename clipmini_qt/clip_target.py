"""The native focus and clipboard transaction for one explicit quick-panel click."""
import ctypes as C
from ctypes import wintypes as W
from typing import NamedTuple


class Target(NamedTuple):
    window: int
    process: int
    thread: int
    focus: int


class GuiThread(C.Structure):
    _fields_ = [("size", W.DWORD), ("flags", W.DWORD), ("active", W.HWND),
                ("focus", W.HWND), ("capture", W.HWND), ("menu", W.HWND),
                ("move", W.HWND), ("caret", W.HWND), ("rect", W.RECT)]


def native_window():
    user = C.windll.user32
    user.GetForegroundWindow.restype = W.HWND
    return user.GetForegroundWindow() or 0


def focus_target():
    """Identify both the foreground application and its real focused child."""
    user = C.windll.user32
    hwnd = native_window()
    if not hwnd:
        return None
    pid = W.DWORD()
    tid = user.GetWindowThreadProcessId(W.HWND(hwnd), C.byref(pid))
    if not tid or not pid.value:
        return None
    info = GuiThread()
    info.size = C.sizeof(info)
    if not user.GetGUIThreadInfo(tid, C.byref(info)):
        return None
    # Menus and move/size loops aren't text targets.
    if info.flags & 0x1e:
        return None
    # A missing focused child is not permission to paste into a top-level
    # window. In particular a shell rename can have already ended.
    if not info.focus or panel_root(info.focus) != hwnd:
        return None
    if info.active and info.active != hwnd:
        return None
    # A native button or static label is not a text destination. Leave
    # custom editors, document canvases and grids eligible: many of them
    # deliberately implement their own text/cell input without a Win32 Edit.
    cls=C.create_unicode_buffer(80)
    user.GetClassNameW(W.HWND(info.focus),cls,len(cls))
    if cls.value.lower() in ("button","static") or cls.value.lower().startswith(("windowsforms10.button.","windowsforms10.static.")):
        return None
    return Target(hwnd, pid.value, tid, info.focus)


def panel_root(hwnd):
    user = C.windll.user32
    user.GetAncestor.restype = W.HWND
    return user.GetAncestor(W.HWND(hwnd), 2) or hwnd


class WindowPosition(C.Structure):
    _fields_ = [("window",W.HWND),("after",W.HWND),("x",C.c_int),("y",C.c_int),
                ("width",C.c_int),("height",C.c_int),("flags",W.UINT)]


class WindowStyle(C.Structure):
    _fields_ = [("old",W.DWORD),("new",W.DWORD)]


def protect_panel_message(message, wparam, lparam):
    """Protect the panel on show, resize, restack, and style changes too."""
    if message==0x0046 and lparam:  # WM_WINDOWPOSCHANGING
        pos=C.cast(lparam,C.POINTER(WindowPosition)).contents
        pos.flags |= 0x0010 | 0x0200  # SWP_NOACTIVATE | SWP_NOOWNERZORDER
    elif message==0x007c and lparam and C.c_ssize_t(wparam).value==-20:
        # WM_STYLECHANGING / GWL_EXSTYLE; keep NOACTIVATE across DPI changes.
        C.cast(lparam,C.POINTER(WindowStyle)).contents.new |= 0x08000000


def no_activate(hwnd):
    """Keep the panel mouse-interactive without giving it the keyboard caret."""
    user = C.windll.user32
    get = user.GetWindowLongPtrW
    set_ = user.SetWindowLongPtrW
    get.argtypes=[W.HWND,C.c_int]
    set_.argtypes=[W.HWND,C.c_int,C.c_ssize_t]
    get.restype = set_.restype = C.c_ssize_t
    style = get(W.HWND(hwnd), -20)
    if not style & 0x08000000:
        set_(W.HWND(hwnd), -20, C.c_ssize_t(style | 0x08000000))
        user.SetWindowPos(W.HWND(hwnd), W.HWND(0), 0, 0, 0, 0, 0x237)
    return bool(get(W.HWND(hwnd),-20)&0x08000000)


class ForegroundWatch:
    """Short-lived native focus events, not a keyboard hook or text reader."""
    def __init__(self):
        self.handles=[]
        self.callback=None

    def start(self, target, lost):
        self.stop()
        if not target:return
        user=C.windll.user32
        callback_type=C.WINFUNCTYPE(None,W.HANDLE,W.DWORD,W.HWND,W.LONG,W.LONG,W.DWORD,W.DWORD)
        user.SetWinEventHook.argtypes=[W.DWORD,W.DWORD,W.HMODULE,callback_type,W.DWORD,W.DWORD,W.DWORD]
        user.SetWinEventHook.restype=W.HANDLE
        @callback_type
        def changed(_hook,event,hwnd,_object,child,_thread,_time):
            if not hwnd:return
            if event==3:
                if hwnd!=target.window:lost()
            elif panel_root(hwnd)==target.window:
                # A web or other virtual editor can change its accessible
                # child without changing the top-level or render HWND.
                if hwnd!=target.focus or child!=0 or focus_target()!=target:lost()
        self.callback=changed
        self.handles=[h for h in (
            user.SetWinEventHook(3,3,None,changed,0,0,0),
            user.SetWinEventHook(0x8005,0x8005,None,changed,target.process,0,0)
        ) if h]

    def stop(self):
        for handle in self.handles:
            C.windll.user32.UnhookWinEvent(W.HANDLE(handle))
        self.handles=[]
        self.callback=None


def target_state(target, panel):
    """A lost input position must never be brought back by activating a window."""
    current=focus_target()
    return "ready" if target and current==target and current.window!=panel else "changed"


def physical_keys_held(shortcut_key=0):
    user = C.windll.user32
    return any(user.GetAsyncKeyState(k) & 0x8000
               for k in {1, 2, 16, 17, 18, 45, 86, 91, 92, shortcut_key} if k)


def clipboard_sequence():
    user = C.windll.user32
    user.GetClipboardSequenceNumber.restype = W.DWORD
    return user.GetClipboardSequenceNumber()


def clipboard_owner():
    user = C.windll.user32
    user.GetClipboardOwner.restype = W.HWND
    return user.GetClipboardOwner() or 0


def unicode_clipboard_bytes(value):
    """CF_UNICODETEXT uses a terminal NUL and Windows line endings."""
    if not isinstance(value, str) or "\0" in value:
        raise ValueError("invalid unicode clipboard text")
    raw=value.replace("\r\n","\n").replace("\n","\r\n").encode("utf-16-le")+b"\0\0"
    if len(raw)>16*1024*1024:
        raise ValueError("clipboard value too large")
    return raw


def put_unicode_text(value, owner, expected_sequence):
    """Materialize one explicit text choice, without Qt/OLE delayed rendering.

    A transient native lock is retryable, but never empty the clipboard if
    another writer changed it since this click. Ownership of the HGLOBAL
    transfers to Windows only after SetClipboardData succeeds.
    """
    raw=unicode_clipboard_bytes(value)
    user=C.windll.user32
    kernel=C.windll.kernel32
    kernel.GlobalAlloc.argtypes=[W.UINT,C.c_size_t]
    kernel.GlobalAlloc.restype=W.HANDLE
    kernel.GlobalLock.argtypes=[W.HANDLE]
    kernel.GlobalLock.restype=C.c_void_p
    kernel.GlobalUnlock.argtypes=[W.HANDLE]
    kernel.GlobalFree.argtypes=[W.HANDLE]
    kernel.GlobalFree.restype=W.HANDLE
    user.OpenClipboard.argtypes=[W.HWND]
    user.SetClipboardData.argtypes=[W.UINT,W.HANDLE]
    user.SetClipboardData.restype=W.HANDLE
    if not owner:return ("failed",None)
    # Avoid allocating a second large block on each busy retry.
    if not user.OpenClipboard(W.HWND(owner)):
        return ("busy",None)
    handle=None
    transferred=False
    try:
        if clipboard_sequence()!=expected_sequence:
            return ("changed",None)
        handle=kernel.GlobalAlloc(0x0002|0x0040,len(raw)) # GMEM_MOVEABLE|ZEROINIT
        if not handle:return ("failed",None)
        ptr=kernel.GlobalLock(W.HANDLE(handle))
        if not ptr:return ("failed",None)
        try:C.memmove(ptr,raw,len(raw))
        finally:kernel.GlobalUnlock(W.HANDLE(handle))
        if not user.EmptyClipboard():return ("failed",None)
        if not user.SetClipboardData(13,W.HANDLE(handle)):return ("failed",None)
        transferred=True
    finally:
        user.CloseClipboard()
        if handle and not transferred:kernel.GlobalFree(W.HANDLE(handle))
    # No delayed format and no Qt OLE flush. A different owner here means
    # another clipboard writer already won the post-close race; do not retry.
    if clipboard_owner()!=owner:return ("changed",None)
    return ("ready",clipboard_sequence())


def probe_unicode_text(value, expected_sequence=None):
    """Separate a temporary clipboard lock from an actual changed value."""
    user = C.windll.user32
    kernel = C.windll.kernel32
    user.GetClipboardData.argtypes=[W.UINT]
    user.GetClipboardData.restype = W.HANDLE
    kernel.GlobalLock.argtypes=[W.HANDLE]
    kernel.GlobalLock.restype = C.c_void_p
    kernel.GlobalSize.argtypes=[W.HANDLE]
    kernel.GlobalSize.restype = C.c_size_t
    kernel.GlobalUnlock.argtypes=[W.HANDLE]
    if expected_sequence is not None and clipboard_sequence()!=expected_sequence:return "changed"
    if not user.OpenClipboard(None):return "busy"
    try:
        if expected_sequence is not None and clipboard_sequence()!=expected_sequence:return "changed"
        handle = user.GetClipboardData(13)
        if not handle:return "changed"
        ptr = kernel.GlobalLock(W.HANDLE(handle))
        if not ptr:return "busy"
        try:
            size = kernel.GlobalSize(W.HANDLE(handle))
            # Bound decoding; compare exactly except Windows CRLF.
            if size < 2 or size > 16 * 1024 * 1024:return "changed"
            raw = C.string_at(ptr, size - size % 2)
            actual = raw.decode("utf-16-le", errors="replace").split("\0",1)[0]
            if actual.replace("\r\n","\n") != value.replace("\r\n","\n"):return "changed"
        finally:
            kernel.GlobalUnlock(W.HANDLE(handle))
    finally:
        user.CloseClipboard()
    if expected_sequence is not None and clipboard_sequence()!=expected_sequence:return "changed"
    return "ready"


def same_text(value):
    # Keep the existing read-only native QA helper contract.
    return probe_unicode_text(value)=="ready"
