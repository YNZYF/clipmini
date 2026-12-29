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


def same_text(value):
    """Read only the chosen Unicode value after writing it, not prior clipboard contents."""
    user = C.windll.user32
    kernel = C.windll.kernel32
    user.GetClipboardData.restype = W.HANDLE
    kernel.GlobalLock.restype = C.c_void_p
    kernel.GlobalSize.restype = C.c_size_t
    if not user.OpenClipboard(None):
        return False
    try:
        handle = user.GetClipboardData(13)  # CF_UNICODETEXT; requests delayed rendering if needed
        if not handle:
            return False
        ptr = kernel.GlobalLock(W.HANDLE(handle))
        if not ptr:
            return False
        try:
            size = kernel.GlobalSize(W.HANDLE(handle))
            # Bound decoding by the explicitly selected value; clipboard blocks may contain padding.
            if size < 2 or size > 16 * 1024 * 1024:
                return False
            raw = C.string_at(ptr, size - size % 2)
            actual = raw.decode("utf-16-le", errors="replace").split("\0",1)[0]
            return actual.replace("\r\n","\n") == value.replace("\r\n","\n")
        finally:
            kernel.GlobalUnlock(W.HANDLE(handle))
    finally:
        user.CloseClipboard()


def materialize_text():
    """Flush only our newly owned OLE text so other editors can consume it promptly."""
    try:
        C.windll.ole32.OleFlushClipboard()
    except OSError:
        # Verification of native CF_UNICODETEXT below is authoritative.
        pass
