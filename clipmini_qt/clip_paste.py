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


def paste_keys(grid=False):
    """Choose a single gesture, never retry an unacknowledged cell write."""
    if grid:
        # Extended Insert is distinct from numeric keypad zero.
        modifier=(0x10,0x2A,KEYEVENTF_SCANCODE)
        key=(0x2D,0x52,KEYEVENTF_SCANCODE | 0x0001)
    else:
        modifier=(VK_CONTROL,SCAN_CONTROL,KEYEVENTF_SCANCODE)
        key=(VK_V,SCAN_V,KEYEVENTF_SCANCODE)
    def event(pair,release=False):
        vk,scan,flags=pair
        return Input(1,Payload(keyboard=Keyboard(vk,scan,flags | (KEYEVENTF_KEYUP if release else 0))))
    events=(Input*4)(event(modifier),event(key),event(key,True),event(modifier,True))
    sent=ctypes.windll.user32.SendInput(4,events,ctypes.sizeof(Input))
    if sent==4:return True
    # A partial SendInput can otherwise leave an injected modifier held down.
    # Release only what our batch left down; never send a second paste.
    if sent in (1,2,3):
        releases=[event(modifier,True)] if sent!=2 else [event(key,True),event(modifier,True)]
        pending=(Input*len(releases))(*releases)
        ctypes.windll.user32.SendInput(len(releases),pending,ctypes.sizeof(Input))
    return False
