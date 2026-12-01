"""clipmini 冒烟测试（X11 harness，重建于 2026-12-01，/tmp 被清后）。

流程：找到标题含 Lennycopy 的窗口 -> 断言打开时 >=600 宽 ->
把鼠标挪到 (1200,700) 等它自动贴边 -> 断言贴边后是 64x28 ->
把鼠标挪到小标签上触发悬停弹出 -> 每 30ms 轮询，抓到动画中途一帧
（宽 692 且 -692 < x < 0，只动位置不改大小）-> 等动画滑完，断言
展开后 >=600 宽且回到原位 (0,0) -> 发 WM_DELETE_WINDOW -> 断言
map_state == 0（藏起来了）且进程还活着（点 X 是收到托盘，不是退出）。

只杀精确 PID，不用 pkill。
"""
import ctypes
import subprocess
import sys
import time

x11 = ctypes.CDLL("libX11.so.6")

x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XQueryTree.restype = ctypes.c_int
x11.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                           ctypes.POINTER(ctypes.c_ulong),
                           ctypes.POINTER(ctypes.c_ulong),
                           ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                           ctypes.POINTER(ctypes.c_uint)]
x11.XFetchName.restype = ctypes.c_int
x11.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                           ctypes.POINTER(ctypes.c_char_p)]
x11.XFree.restype = ctypes.c_int
x11.XFree.argtypes = [ctypes.c_void_p]
x11.XGetWindowAttributes.restype = ctypes.c_int


class XWindowAttributes(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int), ("y", ctypes.c_int),
        ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("border_width", ctypes.c_int), ("depth", ctypes.c_int),
        ("visual", ctypes.c_void_p), ("root", ctypes.c_ulong),
        ("class", ctypes.c_int), ("bit_gravity", ctypes.c_int),
        ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int),
        ("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong),
        ("save_under", ctypes.c_int), ("colormap", ctypes.c_ulong),
        ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int),
        ("all_event_masks", ctypes.c_long),
        ("your_event_mask", ctypes.c_long),
        ("do_not_propagate_mask", ctypes.c_long),
        ("override_redirect", ctypes.c_int),
        ("screen", ctypes.c_void_p),
    ]


x11.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                     ctypes.POINTER(XWindowAttributes)]
x11.XWarpPointer.restype = ctypes.c_int
x11.XWarpPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong,
                             ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                             ctypes.c_uint, ctypes.c_int, ctypes.c_int]
x11.XFlush.restype = ctypes.c_int
x11.XFlush.argtypes = [ctypes.c_void_p]
x11.XInternAtom.restype = ctypes.c_ulong
x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x11.XSendEvent.restype = ctypes.c_int


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int), ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int), ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
        ("format", ctypes.c_int), ("data", ctypes.c_long * 5),
    ]


class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int),
                ("xclient", XClientMessageEvent),
                ("pad", ctypes.c_long * 24)]


x11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                           ctypes.c_long, ctypes.POINTER(XEvent)]


def fail(msg):
    print("冒烟测试失败：" + msg)
    sys.exit(1)


dpy = x11.XOpenDisplay(b":99")
if not dpy:
    fail("打不开 X 显示 :99")
root = x11.XDefaultRootWindow(dpy)


def find_lennycopy():
    parent = ctypes.c_ulong()
    root_ret = ctypes.c_ulong()
    children = ctypes.POINTER(ctypes.c_ulong)()
    n = ctypes.c_uint()
    if not x11.XQueryTree(dpy, root, ctypes.byref(root_ret),
                          ctypes.byref(parent), ctypes.byref(children),
                          ctypes.byref(n)):
        return None
    found = None
    for i in range(n.value):
        w = children[i]
        name = ctypes.c_char_p()
        if x11.XFetchName(dpy, w, ctypes.byref(name)) and name.value:
            if b"Lennycopy" in name.value:
                found = w
            x11.XFree(name)
    if children:
        x11.XFree(children)
    return found


def geom(w):
    attr = XWindowAttributes()
    if not x11.XGetWindowAttributes(dpy, w, ctypes.byref(attr)):
        fail("读不到窗口属性")
    return attr.x, attr.y, attr.width, attr.height, attr.map_state


win = None
for _ in range(50):
    win = find_lennycopy()
    if win:
        break
    time.sleep(0.1)
if not win:
    fail("找不到 Lennycopy 窗口")

x, y, w, h, ms = geom(win)
print(f"打开布局：{w}x{h}+{x}+{y}，map_state={ms}")
if w < 600:
    fail(f"打开时窗口太窄：{w}")

# 鼠标挪到窗外 (1200,700)，等 1.5 秒闲置后自动贴边
x11.XWarpPointer(dpy, 0, root, 0, 0, 0, 0, 1200, 700)
x11.XFlush(dpy)
collapsed = False
for _ in range(100):
    time.sleep(0.1)
    x, y, w, h, ms = geom(win)
    if w == 64 and h == 28:
        collapsed = True
        break
if not collapsed:
    fail(f"等 10 秒还没贴边，最后尺寸 {w}x{h}")
print(f"自动贴边：{w}x{h}+{x}+{y}")

# 鼠标挪到小标签中心（贴边位置读出来的几何中心，别写死右边缘——
# 窗口在 (0,0) 时贴的是左边缘，标签在左上角 64x28 里），触发悬停弹出；
# 轮询抓动画中途一帧
tab_x, tab_y = x + w // 2, y + h // 2
x11.XWarpPointer(dpy, 0, root, 0, 0, 0, 0, tab_x, tab_y)
x11.XFlush(dpy)
mid_frame = False
for _ in range(200):
    time.sleep(0.03)
    x, y, w, h, ms = geom(win)
    if w == 692 and -692 < x < 0:
        mid_frame = True
        print(f"动画中途：{w}x{h}+{x}+{y}（只动位置）")
        break
if not mid_frame:
    fail("没抓到动画中途帧（宽 692 且 -692 < x < 0）")

# 等动画滑完：回到原位 (0,0)，宽度 >=600
expanded = False
for _ in range(100):
    time.sleep(0.1)
    x, y, w, h, ms = geom(win)
    if w >= 600 and x == 0 and y == 0:
        expanded = True
        break
if not expanded:
    fail(f"动画结束没回到原位，最后 {w}x{h}+{x}+{y}")
print(f"对焦弹回原位：{w}x{h}+{x}+{y}")

# 发 WM_DELETE_WINDOW（点 X），窗口应藏起来（map_state 0），进程还活着
wm_protocols = x11.XInternAtom(dpy, b"WM_PROTOCOLS", 0)
wm_delete = x11.XInternAtom(dpy, b"WM_DELETE_WINDOW", 0)
ev = XEvent()
ev.type = 33  # ClientMessage
ev.xclient.type = 33
ev.xclient.serial = 0
ev.xclient.send_event = 1
ev.xclient.display = dpy
ev.xclient.window = win
ev.xclient.message_type = wm_protocols
ev.xclient.format = 32
ev.xclient.data[0] = wm_delete
ev.xclient.data[1] = 0
x11.XSendEvent(dpy, win, 0, 0, ctypes.byref(ev))
x11.XFlush(dpy)
time.sleep(0.5)
x, y, w, h, ms = geom(win)
print(f"点 X 后窗口状态：map_state = {ms} （0=藏起来了）")
if ms != 0:
    fail(f"点 X 后窗口没藏起来，map_state={ms}")

out = subprocess.run(["pgrep", "-f", "clipmini.py"], capture_output=True,
                     text=True).stdout.strip()
if not out:
    fail("点 X 后进程退出了（应收到托盘不退出）")
print("冒烟测试通过：打开布局正常 -> 自动贴边 -> 动画中途只动位置 -> "
      "对焦弹回原位 -> 点 X 收到托盘不退出 都正常")
