"""clipmini 纯逻辑测试（不依赖 tkinter、不碰真剪贴板）。

跑：python test_clipmini.py
覆盖：置顶/拼接（老行为）、记事增删、日报格式、标签+筛选、
贴边几何计算、老格式 clipmini.json 加载、存盘往返、坏文件不崩。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import clipmini
from clipmini import (
    ClipStore, NoteStore, build_report, filter_by_tag, split_note_input,
    hotkey_toggle_action,
    nearest_edge, collapsed_geometry, report_path, is_new_clip,
    is_plain_click,
    order_selection, parse_geometry, clamp_geometry_to_screen,
    slide_start_position,
    dib_to_bmp_bytes, bmp_to_dib_bytes, is_image_entry,
    image_path_for_entry, save_clipboard_image,
    get_startup_command, is_autostart_enabled, set_autostart,
    parse_hotkey, hotkey_to_string, format_hotkey, capture_event_to_hotkey,
    MOD_CONTROL, MOD_ALT, MOD_SHIFT, MOD_WIN,
    save_data_file, load_data_file, atomic_write_text, backup_data_file,
    read_json_with_backup,
)

passed = 0


def check(name, cond):
    global passed
    assert cond, f"FAIL: {name}"
    passed += 1
    print(f"  ok - {name}")


print("== 1. 置顶 / 拼接（老行为）==")
s = ClipStore()
check("add 三条", s.add("第一条") and s.add("第二条") and s.add("第三条"))
check("空文本不收", not s.add("   ") and not s.add(""))
check("显示顺序最新在前",
      [t for t, _ in s.all_items()] == ["第三条", "第二条", "第一条"])
check("重复的不重复收", not s.add("第三条"))
check("置顶", s.toggle_pin("第二条") is True)
check("置顶条排最前",
      [t for t, _ in s.all_items()] == ["第二条", "第三条", "第一条"])
check("取消置顶回历史最前", s.toggle_pin("第二条") is False)
check("取消后顺序",
      [t for t, _ in s.all_items()] == ["第二条", "第三条", "第一条"])
check("拼接按显示顺序",
      s.join(["第三条", "第一条"], "\n") == "第三条\n第一条")
check("拼好的在最前面", s.all_items()[0][0] == "第三条\n第一条")
for i in range(210):
    s.add(f"条{i}")
check("未置顶历史最多 200 条", len(s.history) == 200)
s2 = ClipStore()
s2.add("a")
s2.toggle_pin("a")
for i in range(210):
    s2.add(f"x{i}")
check("置顶条满 200 也不被清", s2.pinned == ["a"])

print("== 2. 记事增删 ==")
n = NoteStore()
a = n.add("开晨会", date="2026-11-30", time="09:30")
b = n.add("跟进客户报价", date="2026-11-30", time="10:15")
n.add("昨天的事", date="2026-11-29", time="18:00")
check("只显示当天", [x["text"] for x in n.today("2026-11-30")] == ["开晨会", "跟进客户报价"])
check("按时间排", [x["time"] for x in n.today("2026-11-30")] == ["09:30", "10:15"])
check("空内容不记", n.add("   ") is None)
check("删一条", n.remove(a) is True)
check("删后只剩一条", [x["text"] for x in n.today("2026-11-30")] == ["跟进客户报价"])
check("往日的还留着", len(n.notes) == 2)
check("删不存在的返回 False", n.remove({"date": "2026-11-30", "time": "09:30",
                                       "text": "开晨会", "tags": []}) is False)
# v1.0.14：改一条记事的内容
check("改内容成功", n.update_text(b, "跟进客户报价（已改）") is True)
check("改完内容变了，时间不动", b["text"] == "跟进客户报价（已改）"
      and b["time"] == "10:15")
check("改成空内容不改", n.update_text(b, "   ") is False
      and b["text"] == "跟进客户报价（已改）")
check("改不存在的返回 False", n.update_text({"text": "x"}, "y") is False)
# v1.0.34：输入框换成多行 Text，可以直接粘贴一段内容，每行记一条；
# 列表里不再显示时间（时间还记着，只用于当天排序）。
check("粘贴多行内容按行拆成多条", split_note_input("做了A\n做了B\n\n做了C\n")
      == ["做了A", "做了B", "做了C"])
check("单行还是一条", split_note_input("只做了一件事") == ["只做了一件事"])
check("空行跳过，空内容没有条", split_note_input("  \n\n ") == [])
check("每行首尾空格去掉", split_note_input("  做了A  \n  做了B  ") == ["做了A", "做了B"])
# v1.0.35：快捷键开关窗口，按一次出来，再按一次藏起来。
check("快捷键：展开着按一下是藏", hotkey_toggle_action(False, True, False) == "hide")
check("快捷键：贴边时按一下是出来", hotkey_toggle_action(True, True, False) == "show")
check("快捷键：藏着/最小化按一下是出来", hotkey_toggle_action(False, False, False) == "show")
check("快捷键：动画进行中这次忽略", hotkey_toggle_action(False, True, True) is None)

print("== 3. 日报格式 ==")
n2 = NoteStore()
n2.add("做了产品图", date="2026-11-30", time="09:30")
n2.add("跟进了客户报价", date="2026-11-30", time="10:15")
n2.add_tag(n2.notes[1], "客户")
report = build_report("2026-11-30", n2.today("2026-11-30"))
expected = ("2026年11月30日 工作日报\n\n"
            "做了产品图\n"
            "跟进了客户报价 【客户】")
check("日报文本和规定格式一字不差", report == expected)
check("日报里不带时间", "09:30" not in report and "10:15" not in report)
print("--- 日报样例 ---")
print(report)
print("--- 样例结束 ---")
check("日报文件名", report_path("2026-11-30").name == "今日日报-2026-11-30.txt")
check("多标签用顿号", build_report("2026-11-30", [
    {"date": "2026-11-30", "time": "09:00", "text": "开会", "tags": ["客户", "加急"]}])
    == "2026年11月30日 工作日报\n\n开会 【客户、加急】")

print("== 4. 标签 + 筛选 ==")
s3 = ClipStore()
s3.add("客户微信号")
s3.add("报价单链接")
check("打标签", s3.add_tag("客户微信号", "客户") is True)
check("同一标签不重复加", s3.add_tag("客户微信号", "客户") is False)
check("空标签不加", s3.add_tag("客户微信号", "  ") is False)
s3.add_tag("报价单链接", "客户")
s3.add_tag("报价单链接", "报价")
check("查一条的标签", s3.tags_for("报价单链接") == ["客户", "报价"])
check("按标签筛（显示顺序）",
      [t for t, _ in s3.items_with_tag("客户")] == ["报价单链接", "客户微信号"])
check("按标签筛（只有一个）",
      [t for t, _ in s3.items_with_tag("报价")] == ["报价单链接"])
check("全部标签去重", s3.all_clip_tags() == ["客户", "报价"])
check("删条目清掉它的标签", (s3.remove("报价单链接"), s3.tags_for("报价单链接") == [])[1])
check("记事打标签", n2.add_tag(n2.notes[0], "设计") is True)
check("记事按标签筛", filter_by_tag(n2.notes, "客户")[0]["text"] == "跟进了客户报价")
check("筛全部", filter_by_tag(n2.notes, None) == n2.notes)
check("筛不到是空列表", filter_by_tag(n2.notes, "不存在") == [])
check("当天标签列表", n2.all_tags(today_only=True, date="2026-11-30") == ["设计", "客户"])

print("== 5. 贴边几何 ==")
check("屏幕中间默认贴右边",
      nearest_edge(320, 140, 640, 520, 1280, 800) == "right")
check("贴左", nearest_edge(0, 140, 640, 520, 1280, 800) == "left")
check("贴右", nearest_edge(640, 140, 640, 520, 1280, 800) == "right")
check("贴上", nearest_edge(320, 0, 640, 520, 1280, 800) == "top")
check("贴下", nearest_edge(320, 280, 640, 520, 1280, 800) == "bottom")
check("左上角按左", nearest_edge(0, 0, 640, 520, 1280, 800) == "left")
check("贴边后只留小标签在右（64x28，高度不变）",
      collapsed_geometry("right", 320, 140, 640, 520, 1280, 800) == (64, 28, 1216, 140))
check("贴边后只留小标签在左",
      collapsed_geometry("left", 0, 140, 640, 520, 1280, 800) == (64, 28, 0, 140))
check("贴边后只留小标签在上",
      collapsed_geometry("top", 320, 0, 640, 520, 1280, 800) == (64, 28, 320, 0))
check("贴边后只留小标签在下",
      collapsed_geometry("bottom", 320, 280, 640, 520, 1280, 800) == (64, 28, 320, 772))
check("贴边后纵坐标 clamp 不出屏幕",
      collapsed_geometry("right", 320, 790, 640, 520, 1280, 800)[3] == 772)
check("贴边后小标签不是一整条黑边（只有 64x28）",
      collapsed_geometry("right", 320, 140, 640, 520, 1280, 800)[:2] == (64, 28))

print("== 5c. 拼接点选顺序 / 几何解析 ==")
check("拼接按点选顺序", order_selection([2, 0, 1], {0, 1, 2}) == [2, 0, 1])
check("点选记录外的按列表顺序补在后面", order_selection([2], {0, 1, 2}) == [2, 0, 1])
check("没点选记录时按列表顺序", order_selection([], {1, 0}) == [0, 1])
check("不在选中里的点选记录丢掉", order_selection([5, 1], {1}) == [1])
check("解析几何字符串", parse_geometry("692x540+100+100") == (692, 540, 100, 100))
check("解析负坐标", parse_geometry("692x540-10+20") == (692, 540, -10, 20))
check("解析失败用默认", parse_geometry("不对") == (692, 540, 0, 0))

print("== 5d. 图片剪贴板 / 开机自启 ==")
import struct
# 造一个 2x2、32 位的 DIB（微信截图就是这种）
_dib_header = struct.pack("<IiiHHIIiiII", 40, 2, 2, 1, 32, 0, 16, 0, 0, 0, 0)
_dib_pixels = bytes([0, 0, 255, 255,   # 蓝（BGR）
                     0, 255, 0, 255,   # 绿
                     255, 0, 0, 255,   # 红
                     255, 255, 255, 255])  # 白
_dib = _dib_header + _dib_pixels
_bmp = dib_to_bmp_bytes(_dib)
check("DIB 转 BMP：BM 开头、70 字节", _bmp is not None and _bmp[:2] == b"BM" and len(_bmp) == 70)
check("DIB 转 BMP：宽高 2x2", _bmp is not None and struct.unpack_from("<ii", _bmp, 18) == (2, 2))
check("BMP 转回 DIB：和原来一样", bmp_to_dib_bytes(_bmp) == _dib)
check("DIB 太短返回 None", dib_to_bmp_bytes(b"xx") is None)
check("非 24/32 位 DIB 返回 None",
      dib_to_bmp_bytes(struct.pack("<IiiHHIIiiII", 40, 2, 2, 1, 8, 0, 0, 0, 0, 0, 0)) is None)
check("图片条目能认出来", is_image_entry("[图片] 20261130-143800.bmp"))
check("普通文本不是图片条目", not is_image_entry("你好"))
check("图片条目对应文件在 clipmini-images/ 下",
      image_path_for_entry("[图片] 20261130-143800.bmp") is not None
      and image_path_for_entry("[图片] 20261130-143800.bmp").name == "20261130-143800.bmp")
check("带路径的图片条目不认（防目录穿越）",
      image_path_for_entry("[图片] ../x.bmp") is None)
# 存一张图到临时目录再读回来（不污染真正的 clipmini-images）
import clipmini, tempfile
from pathlib import Path as _P
_orig_image_dir = clipmini.IMAGE_DIR
try:
    with tempfile.TemporaryDirectory() as _d:
        clipmini.IMAGE_DIR = _P(_d)
        _entry = save_clipboard_image(_dib)
        check("存图返回 [图片] 条目", _entry is not None and _entry.startswith("[图片] ") and _entry.endswith(".bmp"))
        check("存图文件真的在磁盘上", _entry is not None and (_P(_d) / _entry[len("[图片] "):]).exists())
finally:
    clipmini.IMAGE_DIR = _orig_image_dir
check("非 Windows 下开机自启默认关", not is_autostart_enabled())
check("非 Windows 下改开机自启返回 False", not set_autostart(True))
check("开机命令不为空", bool(get_startup_command()))

print("== 5e. 自定义快捷键 ==")
check("默认快捷键 ctrl+alt+v", parse_hotkey("ctrl+alt+v") == (MOD_CONTROL | MOD_ALT, 0x56))
check("大小写和空格不影响", parse_hotkey(" Ctrl + Alt + V ") == (MOD_CONTROL | MOD_ALT, 0x56))
check("ctrl+shift+f1", parse_hotkey("ctrl+shift+f1") == (MOD_CONTROL | MOD_SHIFT, 0x70))
check("alt+1", parse_hotkey("alt+1") == (MOD_ALT, 0x31))
check("win+x", parse_hotkey("win+x") == (MOD_WIN, 0x58))
check("没带修饰键不算", parse_hotkey("v") is None)
check("只有修饰键不算", parse_hotkey("ctrl+alt") is None)
check("不存在的键不算", parse_hotkey("ctrl+alt+xyz") is None)
check("空的不算", parse_hotkey("") is None)
check("转回字符串是规范写法", hotkey_to_string(MOD_CONTROL | MOD_ALT, 0x56) == "ctrl+alt+v")
check("界面显示是大写开头", format_hotkey(MOD_CONTROL | MOD_ALT, 0x56) == "Ctrl+Alt+V")
check("F 键显示", format_hotkey(MOD_CONTROL | MOD_SHIFT, 0x70) == "Ctrl+Shift+F1")


class _FakeKeyEvent:
    def __init__(self, state, keysym):
        self.state = state
        self.keysym = keysym


check("捕获 Ctrl+Alt+V", capture_event_to_hotkey(_FakeKeyEvent(0x4 | 0x8, "v")) == (MOD_CONTROL | MOD_ALT, 0x56))
check("捕获 Shift 也算修饰键", capture_event_to_hotkey(_FakeKeyEvent(0x1, "F2")) == (MOD_SHIFT, 0x71))
check("单按修饰键不算", capture_event_to_hotkey(_FakeKeyEvent(0x4, "Control_L")) is None)
check("没带修饰键的字母不算", capture_event_to_hotkey(_FakeKeyEvent(0, "v")) is None)
check("抓不到的键不算", capture_event_to_hotkey(_FakeKeyEvent(0x4, "space")) is None)

print("== 5f. Windows 类型回归（v1.0.7 崩在 WNDPROC 不存在）==")
# v1.0.7 一打开就崩：ctypes.wintypes 里根本没有 WNDPROC / LRESULT / HCURSOR / UINT_PTR，
# 但托盘代码在模块级就用了它们（Linux 上跑不到那段代码，测不出来）。
# 这里静态检查源码里用到的所有 wintypes.X 都真实存在，免得下次又带崩 Windows 版。
import re, ctypes.wintypes as _wt
_src = Path(__file__).with_name("clipmini.py").read_text(encoding="utf-8")
_used = sorted(set(re.findall(r"wintypes\.([A-Za-z_][A-Za-z0-9_]*)", _src)))
_missing = [a for a in _used if not hasattr(_wt, a)]
check("源码里用到的 wintypes 属性都真实存在", not _missing)
check("没再用不存在的 WNDPROC/LRESULT/HCURSOR/UINT_PTR",
      not any(a in _src for a in ("wintypes.WNDPROC", "wintypes.LRESULT",
                                   "wintypes.HCURSOR", "wintypes.UINT_PTR")))

print("== 5f2. 记事输入框多行粘贴 + 列表不显示时间（v1.0.34）==")
# v1.0.34：用户要直接粘贴一段内容进每日记录框，单行 Entry 粘贴多行会被截断，
# 所以输入框换成多行 Text；回车记一笔（拦住默认换行），Shift+回车才换行。
# 同一天用户又说列表前面不要加时间：时间还记着（只用于当天排序），列表里不显示。
check("记事输入框是多行 Text（不是单行 Entry）",
      'note_input = tk.Text(note_row' in _src
      and 'note_input = ttk.Entry(note_row)' not in _src)
check("回车记一笔不换行（拦住默认换行）",
      'note_input.bind("<Return>", on_note_input_return)' in _src
      and 'def on_note_input_return(event):' in _src
      and 'return "break"' in _src)
# 只看 refresh_notes 这一段：时间还记着（排序用），列表里不显示。
_rn = _src[_src.index('def refresh_notes'): _src.index('def on_note_filter_click')]
check("今日记录列表不显示时间（只留内容和标签）",
      "note.get('time'" not in _rn
      and 'preview(note.get(' in _rn)

print("== 5f3. 快捷键开关窗口（v1.0.35）==")
# v1.0.35：用户说按快捷键一次出现窗口，再按一次窗口消失。快捷键线程的回调
# 从 show_window 换成 toggle_window；show_window 本身留着，粘贴失败兜底
# （_paste_after_focus）调的还是它——那里只要“出来”，不能跟着开关。
check("快捷键回调是 toggle_window（不是 show_window）",
      'args=(toggle_window, mods, vk)' in _src)
check("toggle_window 藏起来用 withdraw，出来用 deiconify + 展开",
      'def toggle_window():' in _src
      and 'root.withdraw()' in _src)
check("show_window 还在（粘贴失败兜底还要用它把窗口叫回来）",
      'def show_window():' in _src
      and 'show_window()' in _src)

print("== 5g. Win32 函数归属回归（v1.0.8 又崩：GetModuleHandleW 不在 user32）==")
# v1.0.8 一打开又崩：GetModuleHandleW 是 kernel32 的函数，代码却写在了 _user32 上，
# user32.dll 根本不导出它，ctypes 在模块级就报 function not found。
# 同样是 Windows 才跑得到的代码，Linux 测不出来，只能静态核对每个函数所在的 DLL。
_FUNC_DLL = {
    # kernel32
    "GetModuleHandleW": "kernel32", "GlobalAlloc": "kernel32",
    "GlobalFree": "kernel32", "GlobalLock": "kernel32",
    "GlobalSize": "kernel32", "GlobalUnlock": "kernel32",
    "CreateMutexW": "kernel32", "GetLastError": "kernel32",
    # user32
    "AppendMenuW": "user32", "CloseClipboard": "user32",
    "CreateIconIndirect": "user32", "CreatePopupMenu": "user32",
    "CreateWindowExW": "user32", "DefWindowProcW": "user32",
    "DestroyMenu": "user32", "DestroyWindow": "user32",
    "DispatchMessageW": "user32", "EmptyClipboard": "user32",
    "FillRect": "user32", "GetClipboardData": "user32",
    "GetClipboardSequenceNumber": "user32", "GetCursorPos": "user32",
    "GetDC": "user32", "GetForegroundWindow": "user32",
    "GetMessageW": "user32", "IsClipboardFormatAvailable": "user32",
    "LoadIconW": "user32", "LoadImageW": "user32",
    "GetWindowLongW": "user32", "SetWindowLongW": "user32",
    "SetWindowPos": "user32", "OpenClipboard": "user32",
    "PostQuitMessage": "user32", "PostThreadMessageW": "user32",
    "RegisterClassW": "user32", "RegisterHotKey": "user32",
    "ReleaseDC": "user32", "SetClipboardData": "user32",
    "SetForegroundWindow": "user32", "TrackPopupMenu": "user32",
    "TranslateMessage": "user32", "UnregisterHotKey": "user32",
    "FindWindowW": "user32", "ShowWindow": "user32",
    "RegisterWindowMessageW": "user32", "PostMessageW": "user32",
    "keybd_event": "user32",
    # shell32
    "Shell_NotifyIconW": "shell32",
    # gdi32
    "CreateBitmap": "gdi32", "CreateCompatibleBitmap": "gdi32",
    "CreateCompatibleDC": "gdi32", "CreateFontW": "gdi32",
    "CreateSolidBrush": "gdi32", "DeleteDC": "gdi32",
    "DeleteObject": "gdi32", "SelectObject": "gdi32",
    "SetBkMode": "gdi32", "SetTextColor": "gdi32", "TextOutW": "gdi32",
}
_wrong = []
for _dll, _fn in re.findall(r"_([a-z0-9]+)\.([A-Za-z_][A-Za-z0-9_]*)\.(?:restype|argtypes)", _src):
    if _fn in _FUNC_DLL and _FUNC_DLL[_fn] != _dll:
        _wrong.append(f"{_fn} 写在 {_dll}，应在 {_FUNC_DLL[_fn]}")
check("所有 Win32 函数都挂在正确的 DLL 上", not _wrong)
check("GetModuleHandleW 在 kernel32 上", "_kernel32.GetModuleHandleW" in _src
      and "_user32.GetModuleHandleW" not in _src)
# v1.0.28 回归：v1.0.27 启动就崩，NameError: _gdi32 is not defined。
# 原因：CreateRoundRectRgn 的声明写在了 _gdi32 = ctypes.windll.gdi32 之前，
# 模块一加载就先执行到它，_gdi32 还没定义。Linux 上 win32 分支根本不跑，
# 所以测试和冒烟都没抓到——这就是 v1.0.7/v1.0.8 那类启动崩溃的老毛病。
# 新规则：每个 DLL 句柄（_user32/_kernel32/_shell32/_gdi32）的赋值，
# 必须在第一次用它声明函数之前。
_dll_order_bad = []
for _h in ("_user32", "_kernel32", "_shell32", "_gdi32"):
    _assign = _src.find(f"{_h} = ctypes.windll.")
    _uses = [m.start() for m in re.finditer(
        re.escape(_h) + r"\.[A-Za-z_][A-Za-z0-9_]*\.(?:restype|argtypes)", _src)]
    if _assign == -1:
        _dll_order_bad.append(f"{_h} 没找到赋值")
    elif _uses and min(_uses) < _assign:
        _dll_order_bad.append(f"{_h} 在赋值之前就被用来声明函数")
check("DLL 句柄先赋值、后声明函数（v1.0.27 启动崩溃回归）", not _dll_order_bad)

print("== 5h. 单实例 + 双击粘贴（v1.0.10）==")
# v1.0.10 修两个用户报的问题：(1) 快捷键按一次出一个窗口——其实是同时跑了两个
# clipmini（旧版没关又开了新版），新版用互斥体 + 找窗口挡住第二个实例；
# (2) 双击一条要直接粘贴到刚才的窗口里（模拟 Ctrl+V），不是只复制。
check("main() 开头有单实例检查",
      "_ensure_single_instance()" in _src)
check("单实例用互斥体 + 按标题找窗口（新旧标题都认）",
      'CreateMutexW' in _src
      and 'FindWindowW(None, "Lennycopy")' in _src
      and 'FindWindowW(None, "记事本 · 剪贴板小工具")' in _src)
check("窗口标题和顶栏、托盘提示都叫 Lennycopy",
      'root.title("Lennycopy")' in _src
      and 'text="Lennycopy"' in _src
      and 'szTip = "Lennycopy"' in _src)
check("托盘窗口会收单实例唤醒消息",
      '_SHOW_MSG_NAME' in _src and 'RegisterWindowMessageW(_SHOW_MSG_NAME)' in _src)
check("双击 / 回车走粘贴，不再只复制",
      'listbox.bind("<Double-Button-1>", paste_to_foreground)' in _src
      and 'listbox.bind("<Return>", paste_to_foreground)' in _src)
check("有“粘贴到当前窗口”按钮",
      '"粘贴到当前窗口"' in _src)
check("粘贴用 keybd_event 模拟 Ctrl+V",
      '_send_ctrl_v' in _src and 'keybd_event(0x11' in _src
      and 'keybd_event(0x56' in _src)
check("粘贴前先确认焦点真的切过去了",
      '_paste_after_focus' in _src
      and 'GetForegroundWindow()' in _src
      and 'fg == target' in _src)
check("等不到焦点就把窗口叫回来",
      '没能切回刚才的窗口' in _src
      and '_paste_after_focus' in _src)
check("先切焦点再藏窗口（不是先藏再切）",
      _src.index('SetForegroundWindow(target)') < _src.index('root.withdraw()',
            _src.index('def paste_to_foreground')))
check("V 按下抬起之间有停顿（Electron 不漏键）",
      'time.sleep(0.03)' in _src)

print("== 5i. 剪贴板排版（v1.0.12）==")
# v1.0.12：用户说剪贴板列表的字排版太丑（行挤在一起分不清）。
# 改三样：斑马纹（奇数行浅灰）、字号 11→12 行高一点、
# 多行内容显示“（共 N 行）”，不然只看到第一行。
check("多行内容显示共几行",
      'f"（共 {len(lines)} 行）"' in _src)
check("列表用 12 号字（行高一点）",
      'font=("Microsoft YaHei", 12)' in _src)
check("斑马纹函数存在，两个列表刷新后都调用",
      'def stripe_listbox(lb):' in _src
      and 'stripe_listbox(notes_listbox)' in _src
      and 'stripe_listbox(listbox)' in _src)
check("斑马纹奇数行浅灰偶数行白",
      'background=UI_BG if i % 2 else UI_CARD' in _src)

print("== 5j. 记事编辑 + 弹出动画（v1.0.14）==")
# v1.0.14：(1) 今日记录要能改，打错字不用删了重记；
# (2) 贴边弹出动画卡——原来是匀速 + update_idletasks 不重绘，
# 帧攒在一起一跳一跳的。改成缓出曲线 + 每帧强制重绘 + 18 帧×16ms。
check("NoteStore 有改内容的方法，只改 text 不动时间标签",
      'def update_text(self, note, new_text):' in _src
      and 'item["text"] = text' in _src)
check("双击记事或点编辑进改的状态，按钮变“保存修改”",
      'notes_listbox.bind("<Double-Button-1>", start_edit_note)' in _src
      and 'add_note_btn.config(text="保存修改")' in _src)
check("保存修改走 update_text，改完按钮变回“记一笔”",
      'note_store.update_text(state["editing_note"], text)' in _src
      and 'add_note_btn.config(text="记一笔")' in _src)
check("Esc 取消修改",
      'note_input.bind("<Escape>", cancel_edit_note)' in _src)
check("弹出动画是缓出曲线不是匀速",
      'e = 1 - (1 - t) ** 3' in _src
      and 't = i / ANIM_STEPS  # 线性' not in _src)
check("动画按真实耗时推进（perf_counter），不是数步数",
      't0 = time.perf_counter()' in _src
      and 'elapsed_ms = (time.perf_counter() - t0) * 1000' in _src
      and 't = min(elapsed_ms / ANIM_DURATION_MS, 1.0)' in _src)
check("每帧强制重绘",
      'root.update()' in _src)
check("动画 350ms 总时长、16ms 一帧（对齐 60Hz，约 22 帧）",
      'ANIM_DURATION_MS = 350' in _src and 'ANIM_FRAME_MS = 16' in _src)
check("动画进行中不贴边、不重入",
      'if dock["collapsed"] or dock["animating"]:' in _src)

print("== 5m. 只动位置滑出（v1.0.18）==")
# v1.0.18：改大小每帧都要重新排版、重画全部内容，在 Windows 上就是卡的根——
# 匀速、缓出、加帧、按真实时间推进都救不了。改成只动位置：
# 窗口先瞬间放到完整尺寸、藏在贴边的那条屏外，再平移滑进来；
# 只动位置窗口管理器直接搬已经画好的画面，又快又顺。
check("右贴边起点在屏外右边",
      slide_start_position("right", 692, 540, 100, 100, 1920, 1080) == (1920, 100))
check("左贴边起点在屏外左边",
      slide_start_position("left", 692, 540, 100, 100, 1920, 1080) == (-692, 100))
check("上贴边起点在屏外上边",
      slide_start_position("top", 692, 540, 100, 100, 1920, 1080) == (100, -540))
check("下贴边起点在屏外下边",
      slide_start_position("bottom", 692, 540, 100, 100, 1920, 1080) == (100, 1080))
check("展开时宽高全程不变、只动位置",
      'root.geometry(f"{tw}x{th}+{cx}+{cy}")' in _src
      and 'cw = int(round(w + (tw - w)' not in _src
      and 'sx, sy = slide_start_position(dock["edge"], tw, th, tx, ty, sw, sh)' in _src)

print("== 5n. 贴边黑边去掉（v1.0.19）==")
# v1.0.19：展开的窗口里不再留标签条（52px 深灰侧边栏，又丑、又会因为
# 贴边方向变了就挪位置、把内容顶得移位）。小标签只在贴边时出现。
# 标题栏也在滑出前就恢复（窗口还在屏外），滑的过程全程带标题栏，
# 结尾不用再开关标题栏，位置不会跳一下。贴边改成 1.5 秒。
check("贴边改成 1.5 秒", "DOCK_IDLE_SECONDS = 1.5" in _src)
check("展开的窗口里不留标签条（不 pack 侧边栏）",
      'tab_frame.pack(side=tk.LEFT' not in _src
      and 'tab_frame.pack(side=tk.RIGHT' not in _src
      and 'tab_frame.pack(side=tk.TOP' not in _src
      and 'tab_frame.pack(side=tk.BOTTOM' not in _src)
check("展开时标签条收起来（pack_forget）",
      'tab_frame.pack_forget()' in _src)
check("拖窗口换边只记方向，不挪标签条",
      'layout_tab_strip(edge)' not in _src.split('def snap_if_near_edge')[1].split('def on_configure')[0])
check("标题栏在滑出前就恢复（不是结尾才恢复）",
      _src.index('root.overrideredirect(False)')
      < _src.index('def step():', _src.index('def expand_from_edge'))
      and _src.index('root.overrideredirect(False)')
      < _src.index('root.geometry(f"{tw}x{th}+{sx}+{sy}")'))
check("滑完不用再开关标题栏（结尾只定位置）",
      'root.geometry(target)\n                        root.after(200, clear_programmatic)' in _src
      and 'root.withdraw()\n                        root.overrideredirect(False)' not in _src)
check("顶栏有 ＋ 记一笔（quick_add 还在，不丢功能）",
      'quick_add_btn = ttk.Button(topbar, text="＋ 记一笔", command=quick_add)' in _src)

print("== 5o. 小标签样式（v1.0.20 → v1.0.26 → v1.0.29 → v1.0.30 → v1.0.31 → v1.0.32）==")
# v1.0.20：用户圈的下面那种是实色中灰 #696969、白字、不透明。
# v1.0.26：用户要求改成半透明的黑色、字体细一点，不要灰色。
# v1.0.29：小标签改成预渲染图片（药丸形 + 白字“日报”，PIL 4 倍超采样，
# 光滑抗锯齿），不再是 Button 文字。底色还是黑色 #000000（药丸本身），
# DOCK_ALPHA 0.7 半透明。
# v1.0.30：用户说图片里的白字缩小后在“报”字周围出很多白点，给了参照
# 图要求完全一致——参照就是 v1.0.20 那个矩形 #696969 实色标签 + 系统
# 渲染的粗体白字。所以药丸图片、key 色、透明色全删了，小标签改回
# 普通矩形 Button（Microsoft YaHei 11 粗体），字不再做进图片里。
# v1.0.31：用户说把小标签换成一个皮卡丘。图又回来了，但图里没有文字
# （v1.0.30 的教训），也不用 key 色/透明色——整张图就是 64x28 的标签，
# 底色皮卡丘黄 #FED723 和 tab_frame 一样，脸在中间。
# v1.0.32：用户说不要背景只留皮卡丘本体。图换成抠图版（只有脸，底色是
# key 色 #010101），贴边时窗口开 -transparentcolor 把 key 色透掉——
# 透明色开关从 v1.0.29 请回来了。图里还是没有文字。
check("小标签是皮卡丘图片 Label（不是 Button 文字）",
      'tab_btn = tk.Label(tab_frame, image=tab_pikachu_img, bg=TAB_BG,' in _src
      and 'tab_btn = tk.Button(tab_frame, text="日报"' not in _src)
check("小标签底色是透明色 key #010101（只留皮卡丘本体）",
      'TAB_BG = "#010101"' in _src and '_TAB_KEY_COLOR = "#010101"' in _src)
check("小标签不透明（DOCK_ALPHA = 1.0）",
      'DOCK_ALPHA = 1.0' in _src)
check("小标签还是 64x28",
      'TAB_COLLAPSED_W = 64' in _src and 'TAB_COLLAPSED_H = 28' in _src)
# 图片本身：base64 解出来是 64x28 的 PNG，四角和两边是皮卡丘黄（脸在
# 中间），脸里有黑眼睛/轮廓和红脸颊。
try:
    from PIL import Image as _PILImage
    import base64 as _b64, io as _io, re as _re2
    _m = _re2.search(r'_TAB_PIKACHU_B64 = \(\s*"""([A-Za-z0-9+/=\s]+)"""', _src)
    _img = _PILImage.open(_io.BytesIO(_b64.b64decode("".join(_m.group(1).split()))))
    check("皮卡丘图是 64x28",
          _img.size == (64, 28))
    check("皮卡丘图四角和两边是 key 色（背景透掉）",
          _img.getpixel((0, 0)) == (1, 1, 1)
          and _img.getpixel((63, 0)) == (1, 1, 1)
          and _img.getpixel((0, 27)) == (1, 1, 1)
          and _img.getpixel((63, 27)) == (1, 1, 1)
          and _img.getpixel((0, 14)) == (1, 1, 1)
          and _img.getpixel((63, 14)) == (1, 1, 1))
    check("皮卡丘图里有黑眼睛和红脸颊",
          any(sum(_img.getpixel((x, y))) < 120
              for x in range(64) for y in range(28))
          and any(_img.getpixel((x, y))[0] > 200
                  and _img.getpixel((x, y))[1] < 80
                  and _img.getpixel((x, y))[2] < 80
                  for x in range(64) for y in range(28)))
except Exception as _e:
    check(f"皮卡丘图能解码并检查像素（{type(_e).__name__}）", False)

print("== 5p. 应用图标真正显示（v1.0.21）==")
# v1.0.21：用户说图标哪都不显示——任务栏、下载的 exe 文件、软件里全都没有。
# 查到的原因：exe 里其实有图标资源（RT_ICON 7 个 + RT_GROUP_ICON 1 个，icon.ico
# 本身 7 个尺寸都能解码），但代码从来没设过窗口图标（标题栏/任务栏一直是 Tk
# 默认图标），托盘也一直是手绘蓝方块。所以三处都要改：
# (1) 主窗口 iconbitmap（标题栏+任务栏）；(2) 托盘改用真正的 icon.ico；
# (3) workflow 加 --add-data 把 icon.ico 打进 onefile 包里，运行时才能找到。
check("有 app_icon_path()（frozen 走 sys._MEIPASS，否则走脚本旁边）",
      'def app_icon_path():' in _src and '_MEIPASS' in _src
      and 'ICON_FILENAME = "icon.ico"' in _src)
check("有 apply_window_icon()（iconbitmap，失败也不报错）",
      'def apply_window_icon(root):' in _src and 'root.iconbitmap(path)' in _src)
check("main() 建窗口后立即设图标",
      'root.title("Lennycopy")\n    apply_window_icon(root)' in _src)
check("弹回/兜底恢复后重新设图标（overrideredirect 会重建窗口）",
      _src.count('apply_window_icon(root)  # 切换 overrideredirect 会重建窗口，图标要重新设') == 2)
check("托盘优先加载真正的 icon.ico（LoadImageW + LR_LOADFROMFILE）",
      '_LR_LOADFROMFILE = 0x10' in _src and '_IMAGE_ICON = 1' in _src
      and 'LoadImageW(None, path, _IMAGE_ICON,' in _src)
check("LoadImageW 声明在正确的 DLL 上（user32，不是 kernel32）",
      '_user32.LoadImageW.restype = wintypes.HICON' in _src)
check("托盘加载失败仍退回手绘蓝方块（不丢托盘功能）",
      'def _make_tray_icon():' in _src and '蓝底白「记」' in _src)

print("== 5q. 任务栏永远不显示图标（v1.0.23 → v1.0.33）==")
# v1.0.23：用户说贴边后任务栏还留着图标（截图里左边红框），想要贴边时任务栏
# 不显示、只留托盘图标（右边红框），弹回时再显示。光靠 overrideredirect(True)
# 藏不住，Tk 的无边框窗口在 Windows 上还是会留任务栏按钮，所以直接改窗口的
# 扩展样式：贴边加 WS_EX_TOOLWINDOW，弹回去掉它、加 WS_EX_APPWINDOW。
# v1.0.33：用户说点任务栏图标主窗口出不来，要求直接去掉任务栏的图标——
# 任务栏永远不显示，展开也不恢复，只留托盘图标、快捷键、贴边小标签。
# 同一天还修了一个真 bug：旧版没退又双击新版 exe 时，单实例唤醒对着托盘
# 那个隐藏消息窗口（标题 "clipmini tray"）调 ShowWindow，把它变成一个
# 0x0 的可见窗口跑到屏幕左上角、还多一个任务栏按钮，点它主窗口也出不来。
# 修法：只给托盘窗口发消息（它收到会弹主窗口），ShowWindow 只对主窗口。
check("有 set_taskbar_visible()（只在 Windows 上干活，失败不报错）",
      'def set_taskbar_visible(root, visible):' in _src
      and 'if sys.platform != "win32":' in _src)
check("藏：加 TOOLWINDOW、去 APPWINDOW；显：反过来",
      '(ex & ~_WS_EX_TOOLWINDOW) | _WS_EX_APPWINDOW' in _src
      and '(ex & ~_WS_EX_APPWINDOW) | _WS_EX_TOOLWINDOW' in _src)
check("改完样式用 SetWindowPos(SWAP_FRAMECHANGED) 生效",
      '_SWP_FRAMECHANGED = 0x0020' in _src
      and '_SWP_NOACTIVATE | _SWP_FRAMECHANGED' in _src)
check("贴边前藏任务栏（窗口还藏着时改样式，任务栏不建按钮）",
      'set_taskbar_visible(root, False)  # 贴边前先藏任务栏：窗口还藏着，任务栏不会建按钮；' in _src)
check("启动就藏任务栏（任务栏永远不显示）",
      'set_taskbar_visible(root, False)' in _src
      and '# v1.0.33：启动就藏任务栏——任务栏永远不显示图标，只留托盘图标。' in _src)
check("弹回也不恢复任务栏（两处都是 False，没有一处 True）",
      _src.count('set_taskbar_visible(root, True)') == 0
      and _src.count('set_taskbar_visible(root, False)  # v1.0.33：任务栏永远不显示，弹回也不恢复') == 2)
# 只看 _ensure_single_instance 这一段（托盘右键菜单里也有一个合法的
# SetForegroundWindow(hwnd)，那是弹菜单前必须的，别误伤）。
_ens = _src[_src.index('def _ensure_single_instance'):_src.index('def tray_icon_thread')]
check("单实例唤醒不再 ShowWindow/SetForegroundWindow 托盘窗口（幽灵窗口的根源）",
      '_user32.ShowWindow(hwnd, _SW_RESTORE)' not in _ens
      and '_user32.SetForegroundWindow(hwnd)' not in _ens
      and '_user32.PostMessageW(hwnd, show_msg, 0, 0)' in _ens)
check("单实例唤醒 ShowWindow 的是主窗口（Lennycopy）",
      '_user32.ShowWindow(main_hwnd, _SW_RESTORE)' in _src
      and '_user32.SetForegroundWindow(main_hwnd)' in _src)
check("三个新函数都声明在 user32 上",
      '_user32.GetWindowLongW.restype = ctypes.c_long' in _src
      and '_user32.SetWindowLongW.restype = ctypes.c_long' in _src
      and '_user32.SetWindowPos.restype = wintypes.BOOL' in _src)

print("== 5r. 贴边窗口不再自己弹出来（v1.0.24）==")
# v1.0.24：用户说软件在使用中随时自己弹出。原因：root 上绑了 <FocusIn> 和
# <Map> 自动弹回，贴边的窗口一拿到焦点（Alt+Tab 切到它、别的窗口关掉后焦点
# 落回来、窗口被重新显示）就自己弹出来，用户什么都没干。修法：删掉这两个
# 自动弹回的绑定，弹回只认明确的动作（点小标签、悬停、快捷键、托盘）。
check("不再绑 <FocusIn>/<Map> 自动弹回",
      'root.bind("<FocusIn>"' not in _src and 'root.bind("<Map>"' not in _src)
check("点一下小标签弹出来（明确的动作）",
      'widget.bind("<Button-1>", lambda e: expand_from_edge())' in _src)
check("悬停 350ms 弹回还在（原来的鼠标方式）",
      'widget.bind("<Enter>", lambda e: schedule_hover_expand())' in _src)

print("== 5t. 透明色开关回来了（v1.0.32）；药丸图片 + Win32 region 还是死的 ==")
# v1.0.27：用户发了一张圆角药丸形按钮的图，要求小标签也做成这种圆角。
# 当时用 Win32 region（CreateRoundRectRgn + SetWindowRgn）裁窗口，
# v1.0.28 还修了它启动就崩的 bug（声明写在 _gdi32 定义之前）。
# 但用户反馈：region 是 1bit 的，边缘全是锯齿，“整个小标签都是锯齿形状
# 的，需要光滑”。v1.0.29 改成预渲染图片 + 透明色：图片是 PIL 4 倍超采样
# 渲染的药丸形，边缘本来就是光滑的；key 色的四个角直接透出桌面。
# v1.0.30：用户说图片里的白字缩小后在“报”字周围出很多白点，给了参照
# 图要求完全一致——参照是直角矩形灰色标签。所以药丸图片、key 色、透明色
# 开关全删了，小标签改回普通矩形 Button，字由系统渲染，不再做进图片里。
# v1.0.31：小标签换成皮卡丘黄底图片，不用透明色。
# v1.0.32：用户说不要背景只留皮卡丘本体——透明色开关请回来了（贴边开，
# 展开关），图换成抠图版。药丸图片和 Win32 region 还是死的，别复活。
check("透明色开关函数在源码里",
      'def set_dock_tab_transparent' in _src)
check("贴边开透明、两条展开路都关透明（1 开 2 关）",
      _src.count('set_dock_tab_transparent(root, True)') == 1
      and _src.count('set_dock_tab_transparent(root, False)') == 2)
check("没有药丸图片",
      '_TAB_PILL_B64' not in _src)
check("不再用 Win32 region 裁圆角（锯齿的根源）",
      '_user32.SetWindowRgn' not in _src
      and '_gdi32.CreateRoundRectRgn' not in _src
      and 'def set_dock_tab_round_corners' not in _src
      and 'def clear_window_region' not in _src)

print("== 5k. 展开后窗口完整显示（v1.0.16）==")
# v1.0.16：贴边前窗口可能被拖到半出屏（比如右边缘 x=1500，窗口 692 宽，
# 屏只有 1920 宽，右边 272px 在屏外）。原来动画滑向夹过的位置，
# 但最后一帧 root.geometry(target) 又用回没夹的保存位置，窗口就跳回
# 半出屏，一半藏在边缘里。修：最终位置和保存位置都用夹过的。
check("右边缘半出屏夹回屏内",
      clamp_geometry_to_screen("692x540+1500+300", 1920, 1080) == "692x540+1228+300")
check("左边缘负坐标夹回 0",
      clamp_geometry_to_screen("692x540-100+300", 1920, 1080) == "692x540+0+300")
check("下边缘半出屏夹回屏内",
      clamp_geometry_to_screen("692x540+100+800", 1920, 1080) == "692x540+100+540")
check("上边缘负坐标夹回 0",
      clamp_geometry_to_screen("692x540+100-50", 1920, 1080) == "692x540+100+0")
check("屏内位置不动",
      clamp_geometry_to_screen("692x540+100+100", 1920, 1080) == "692x540+100+100")
check("展开时最终位置和保存位置都用夹过的",
      'target = clamp_geometry_to_screen(target, sw, sh)' in _src
      and 'dock["saved_geometry"] = target' in _src)
check("兜底恢复也夹到屏幕内",
      'root.geometry(clamp_geometry_to_screen(' in _src)

print("== 5l. 应用图标（v1.0.17）==")
# v1.0.17：用户给的 LennyCopy 图标（紫色圆角剪贴板，透明角）。
# 打包时 PyInstaller 用 --icon=icon.ico 嵌进 exe，任务栏/标题栏就显示它。
# 工作流文件改不了（GitHub App 没 workflows 权限），--icon 是在网页上改的，
# 这里只验图标文件本身在仓库里、格式对。
_icon = Path(__file__).resolve().parent / "icon.ico"
check("icon.ico 在仓库里", _icon.is_file())
check("icon.ico 是真 ICO（文件头 00 00 01 00）",
      _icon.read_bytes()[:4] == b"\x00\x00\x01\x00")
try:
    from PIL import Image as _PILImage
    _sizes = _PILImage.open(_icon).info.get("sizes", set())
    check("icon.ico 含 16/32/48/256 四档", {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(_sizes))
except Exception:
    check("icon.ico 能用 PIL 读出多尺寸", False)

print("== 5b. 剪贴板收录判断 ==")
check("新复制该收录", is_new_clip("abc", None, None) is True)
check("和上次一样的不收", is_new_clip("abc", None, "abc") is False)
check("自己写的不收", is_new_clip("abc", "abc", None) is False)
check("空文本不收", is_new_clip("", None, None) is False)
check("换了新内容该收", is_new_clip("def", None, "abc") is True)

print("== 6. 老格式加载 / 存盘往返 / 坏文件 ==")
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "clipmini.json"
    # 老格式：只有 pinned/history，都是字符串
    p.write_text(json.dumps({"pinned": ["置顶A"], "history": ["历史1", "历史2"]},
                           ensure_ascii=False), encoding="utf-8")
    s4, n4 = ClipStore(), NoteStore()
    load_data_file(p, s4, n4)
    check("老文件读出置顶", s4.pinned == ["置顶A"])
    check("老文件读出历史", s4.history == ["历史1", "历史2"])
    check("老文件标签为空", s4.clip_tags == {})
    check("老文件记事为空", n4.notes == [])
    # 新格式往返
    s4.add_tag("历史1", "测试")
    n4.add("写日报", date="2026-11-30", time="17:00")
    n4.add("旧事", date="2026-11-28", time="09:00")
    save_data_file(p, s4, n4)
    s5, n5 = ClipStore(), NoteStore()
    load_data_file(p, s5, n5)
    check("往返后标签还在", s5.tags_for("历史1") == ["测试"])
    check("往返后记事还在", [x["text"] for x in n5.notes] == ["写日报", "旧事"])
    check("往返后往日记事还在文件里",
          json.loads(p.read_text(encoding="utf-8"))["notes"][1]["date"] == "2026-11-28")
    # 坏文件不崩：v1.0.36 起从 .bak 备份恢复（前面 save_data_file 存过一次，
    # 备份里是那次之前的老格式数据：置顶A + 历史1/历史2，没有记事）。
    p.write_text("{不是 json", encoding="utf-8")
    s6, n6 = ClipStore(), NoteStore()
    data, rec = load_data_file(p, s6, n6)
    check("坏文件不报错且从备份恢复",
          rec is True and s6.pinned == ["置顶A"]
          and s6.history == ["历史1", "历史2"] and n6.notes == [])
    # 文件不存在不崩
    s7, n7 = ClipStore(), NoteStore()
    load_data_file(Path(td) / "nope.json", s7, n7)
    check("缺文件不报错且为空", s7.pinned == [] and n7.notes == [])
    # ClipStore 老接口 save/load 照常
    s8 = ClipStore()
    s8.add("x")
    clipmini.DATA_FILE = p
    s8.save()
    s9 = ClipStore()
    s9.load()
    check("ClipStore.save/load 老接口照常", s9.history == ["x"])

print("== 6b. 防崩溃：原子写 + .bak 备份 + 坏了从备份恢复（v1.0.36）==")
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "clipmini.json"
    bak = Path(td) / "clipmini.json.bak"
    good = {"pinned": ["置顶A"], "history": ["历史1"], "notes": []}
    # 主文件好好的：正常读，不是从备份恢复
    p.write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
    data, rec = read_json_with_backup(p)
    check("主文件好就读主文件", data == good and rec is False)
    # 主文件坏了、备份好好的：从备份恢复
    p.write_text("{不是 json", encoding="utf-8")
    bak.write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
    data, rec = read_json_with_backup(p)
    check("主文件坏了从备份恢复", data == good and rec is True)
    # 主文件没了、备份还在：从备份恢复
    p.unlink()
    data, rec = read_json_with_backup(p)
    check("主文件没了从备份恢复", data == good and rec is True)
    # 主文件不是 dict、备份是 dict：跳过主文件读备份
    p.write_text("[1, 2, 3]", encoding="utf-8")
    data, rec = read_json_with_backup(p)
    check("主文件不是 dict 就读备份", data == good and rec is True)
    # 两个都坏了：返回空，不是从备份恢复
    bak.write_text("{也坏了", encoding="utf-8")
    data, rec = read_json_with_backup(p)
    check("两个都坏了返回空", data is None and rec is False)
    # 原子写：内容对，没有 .tmp 残留
    atomic_write_text(p, json.dumps(good, ensure_ascii=False))
    check("原子写内容对", json.loads(p.read_text(encoding="utf-8")) == good)
    check("原子写完没有 .tmp 残留",
          not Path(str(p) + ".tmp").exists())
    # 保存两次：第二次以后 .bak 留的是第一次的内容，主文件是第二次的。
    # 先把上面几步留下的文件清掉，从“没有好文件”开始。
    p.unlink()
    bak.unlink()
    s10, n10 = ClipStore(), NoteStore()
    s10.add("第一次")
    save_data_file(p, s10, n10)
    check("第一次保存还没有备份（之前没有好文件）", not bak.exists())
    s10.add("第二次")
    save_data_file(p, s10, n10)
    check("第二次保存后备份留的是第一次的内容",
          json.loads(bak.read_text(encoding="utf-8"))["history"] == ["第一次"])
    check("第二次保存后主文件是第二次的内容",
          json.loads(p.read_text(encoding="utf-8"))["history"] == ["第二次", "第一次"])
    check("保存完没有 .tmp 残留", not Path(str(p) + ".tmp").exists())
    # 主文件坏了再保存：坏文件不会盖掉好的备份，主文件写回好的
    p.write_text("{写一半崩了", encoding="utf-8")
    s10.add("第三次")
    save_data_file(p, s10, n10)
    check("坏主文件不会盖掉好备份",
          json.loads(bak.read_text(encoding="utf-8"))["history"] == ["第一次"])
    check("坏主文件保存后被写回好的",
          json.loads(p.read_text(encoding="utf-8"))["history"]
          == ["第三次", "第二次", "第一次"])
    # load_data_file 从备份恢复：返回 (数据, True)，记事和剪贴板都回来
    p.write_text("{又坏了", encoding="utf-8")
    bak.write_text(json.dumps({"pinned": ["置顶B"], "history": ["历史9"],
                               "notes": [{"date": "2026-11-30", "time": "17:00",
                                          "text": "备份里的记事", "tags": []}]},
                              ensure_ascii=False), encoding="utf-8")
    s11, n11 = ClipStore(), NoteStore()
    data, rec = load_data_file(p, s11, n11)
    check("load 主文件坏了从备份恢复",
          rec is True and s11.pinned == ["置顶B"]
          and [x["text"] for x in n11.notes] == ["备份里的记事"])
    # 两个都坏了：返回 ({}, False)，不报错
    p.write_text("{坏", encoding="utf-8")
    bak.write_text("{也坏", encoding="utf-8")
    s12, n12 = ClipStore(), NoteStore()
    data, rec = load_data_file(p, s12, n12)
    check("load 两个都坏了返回空", data == {} and rec is False
          and s12.pinned == [] and n12.notes == [])

print("== 7. 单击粘贴（v1.0.37）==")
# v1.0.37：用户嫌“点一条再点粘贴按钮”麻烦，要 Win+V 的用法——光标定好位，
# 快捷键呼出剪贴板，点一下那条就直接上屏。单击改成粘贴后，置顶 / 拼接 /
# 打标签的多选改走 Ctrl+单击（拼接本来就是这么选的，提示里写过）。
check("普通单击认作粘贴（什么修饰键都没按）", is_plain_click(0) is True)
check("单击时 Button1 位不影响判断", is_plain_click(0x100) is True)
check("大小写锁定不影响判断", is_plain_click(0x2) is True)
check("Alt+单击也粘贴（Alt 在列表里没有选区含义）", is_plain_click(0x8) is True)
check("Shift+单击是多选，不粘贴", is_plain_click(0x1) is False)
check("Ctrl+单击是多选，不粘贴", is_plain_click(0x4) is False)
check("Shift+Ctrl+单击也不粘贴", is_plain_click(0x5) is False)
check("剪贴板列表绑了单击粘贴",
      'listbox.bind("<Button-1>", on_clip_click)' in _src)
check("单击处理先判修饰键，再按行号粘贴",
      'def on_clip_click(event):' in _src
      and 'is_plain_click(event.state)' in _src
      and 'listbox.nearest(event.y)' in _src
      and 'listbox.bbox(idx)' in _src
      and 'paste_to_foreground()' in _src)
check("点在空白处不粘贴（bbox 为空或点不在行高内就返回）",
      'box is None' in _src
      and 'box[1] <= event.y < box[1] + box[3]' in _src)
check("单击粘贴前先把点到的行选上（粘贴读的就是当前选中）",
      'listbox.selection_set(idx)' in _src)
check("提示语写清了单击粘贴和 Ctrl+单击多选",
      '单击一条直接粘贴到当前窗口' in _src
      and 'Ctrl+单击多选' in _src)
check("双击 / 回车 / 粘贴按钮还在（老用法不断）",
      'listbox.bind("<Double-Button-1>", paste_to_foreground)' in _src
      and 'listbox.bind("<Return>", paste_to_foreground)' in _src
      and 'command=paste_to_foreground' in _src)

print(f"\n全部 {passed} 项通过。")
