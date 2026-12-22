"""Send a single Ctrl+V gesture to the foreground on an explicit panel click.

Uses real scan codes with KEYEVENTF_SCANCODE so every receiver sees a
complete keyboard event: native edit controls match on the virtual key,
while browsers and web spreadsheets (Feishu/Tencent Docs) match on the
event code derived from the scan code. Sending vk with scan=0 left the
browser event code empty and web tables silently ignored the paste.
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


def paste_keys():
    events = (Input * 4)(*(Input(1, Payload(keyboard=Keyboard(vk, scan, flags)))
                           for vk, scan, flags in (
                               (VK_CONTROL, SCAN_CONTROL, KEYEVENTF_SCANCODE),
                               (VK_V, SCAN_V, KEYEVENTF_SCANCODE),
                               (VK_V, SCAN_V, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP),
                               (VK_CONTROL, SCAN_CONTROL, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP))))
    return ctypes.windll.user32.SendInput(4, events, ctypes.sizeof(Input)) == 4
