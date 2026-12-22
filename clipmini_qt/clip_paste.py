"""Send a single Ctrl+V gesture to the foreground on an explicit panel click."""
import ctypes
from ctypes import wintypes


class Keyboard(ctypes.Structure):
    _fields_=[("vk",wintypes.WORD),("scan",wintypes.WORD),("flags",wintypes.DWORD),
              ("time",wintypes.DWORD),("extra",ctypes.c_size_t)]


class Payload(ctypes.Union):
    # INPUT is sized for its largest member, MOUSEINPUT.
    _fields_=[("keyboard",Keyboard),("storage",ctypes.c_byte*(32 if ctypes.sizeof(ctypes.c_void_p)==8 else 24))]


class Input(ctypes.Structure):
    _fields_=[("kind",wintypes.DWORD),("payload",Payload)]


def paste_keys():
    events=(Input*4)(*(Input(1,Payload(keyboard=Keyboard(key,0,flags)))
                       for key,flags in ((17,0),(86,0),(86,2),(17,2))))
    return ctypes.windll.user32.SendInput(4,events,ctypes.sizeof(Input))==4
