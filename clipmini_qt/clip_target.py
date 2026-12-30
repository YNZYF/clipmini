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
    return Target(hwnd, pid.value, tid, info.focus or hwnd)


def panel_root(hwnd):
    user = C.windll.user32
    user.GetAncestor.restype = W.HWND
    return user.GetAncestor(W.HWND(hwnd), 2) or hwnd


def no_activate(hwnd):
    """Keep the panel mouse-interactive without giving it the keyboard caret."""
    user = C.windll.user32
    get = user.GetWindowLongPtrW
    set_ = user.SetWindowLongPtrW
    get.restype = set_.restype = C.c_ssize_t
    style = get(W.HWND(hwnd), -20)
    if not style & 0x08000000:
        set_(W.HWND(hwnd), -20, C.c_ssize_t(style | 0x08000000))
        user.SetWindowPos(W.HWND(hwnd), W.HWND(0), 0, 0, 0, 0, 0x37)


def target_state(target, panel):
    """Never switch to another app: recovery is allowed only from our panel."""
    current = focus_target()
    if current == target:
        return "ready"
    if target and panel and native_window() == panel:
        return "panel"
    return "changed"


def restore_from_panel(target, panel):
    if target_state(target, panel) != "panel":
        return False
    user = C.windll.user32
    pid = W.DWORD()
    tid = user.GetWindowThreadProcessId(W.HWND(target.window), C.byref(pid))
    if tid != target.thread or pid.value != target.process or not user.IsWindow(W.HWND(target.window)):
        return False
    # No AttachThreadInput, synthetic clicks, cursor repositioning, or blind focus assignment.
    user.SetForegroundWindow(W.HWND(target.window))
    return True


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
