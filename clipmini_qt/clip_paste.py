"""Send a single Ctrl+V gesture to the foreground on an explicit panel click.

Supply physical scan codes so a web grid can handle KeyboardEvent.code
as well as the paste event. Dispatch alone cannot confirm a remote edit.
"""
import ctypes
from ctypes import wintypes

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
VK_CONTROL, SCAN_CONTROL = 0x11, 0x1D
VK_V, SCAN_V = 0x56, 0x2F


class Keyboard(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class Payload(ctypes.Union):
    # INPUT is sized for its largest member, MOUSEINPUT.
    _fields_ = [("keyboard", Keyboard), ("storage", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]


class Input(ctypes.Structure):
    _fields_ = [("kind", wintypes.DWORD), ("payload", Payload)]


# The old "表格" switch chose Shift+Insert. Browser sheets (including Feishu)
# document Ctrl+V; keep that alternative only as an explicitly selected legacy mode.
PASTE_MODES = ("standard", "values", "legacy")


def paste_mode(value):
    return value if value in PASTE_MODES else "standard"


def paste_keys(mode="standard"):
    """Choose a single gesture, never retry an unacknowledged cell write."""
    control=(VK_CONTROL,SCAN_CONTROL,KEYEVENTF_SCANCODE)
    shift=(0x10,0x2A,KEYEVENTF_SCANCODE)
    letter_v=(VK_V,SCAN_V,KEYEVENTF_SCANCODE)
    extended_insert=(0x2D,0x52,KEYEVENTF_SCANCODE | 0x0001)
    keys={"standard":(control,letter_v),
          "values":(control,shift,letter_v),
          "legacy":(shift,extended_insert)}[paste_mode(mode)]
    def event(pair,release=False):
        vk,scan,flags=pair
        return Input(1,Payload(keyboard=Keyboard(vk,scan,flags | (KEYEVENTF_KEYUP if release else 0))))
    events=[event(k) for k in keys]+[event(k,True) for k in reversed(keys)]
    batch=(Input*len(events))(*events)
    sent=ctypes.windll.user32.SendInput(len(events),batch,ctypes.sizeof(Input))
    if sent==len(events):return True
    # A partial SendInput can otherwise leave an injected modifier held down.
    # Release only the keys still held by our incomplete batch. Never repeat a paste.
    held=min(sent,len(events)-sent)
    if held>0:
        releases=[event(k,True) for k in reversed(keys[:held])]
        pending=(Input*len(releases))(*releases)
        ctypes.windll.user32.SendInput(len(releases),pending,ctypes.sizeof(Input))
    return False
