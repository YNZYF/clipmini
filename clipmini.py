# clipmini.py — 记事本 + 极简剪贴板小工具（Windows 专用）
#
# 主功能是桌面悬浮记事本：
#   (1) 今日记录：随手记一笔（时间自动记下，用于当天排序；列表和日报里都不显示时间），晚上点一下生成今日日报
#   (2) 贴边吸附：失焦 + 鼠标离开 3 秒，自动缩到屏幕边上，只留一个「日报」小标签和一个 ＋，
#       点一下就弹回来；小标签留在贴的那条边上，高度不变
#   (3) 标签：记事和剪贴板条目都能打标签、点标签筛选
# 附带剪贴板小功能（原来那两个）：
#   (4) 置顶：把常用的一条固定在最上面
#   (5) 拼接：Ctrl 点选多条（含已置顶的），按分隔符拼成一条新内容
#   (6) 删除能撤回：删记事 / 删剪贴板条目后按 Ctrl+Z 或点“↩ 撤回”恢复；
#       右键可只删一条，Delete 键删选中；数据存在 exe 旁边，走到哪跟到哪
#   (7) 苹果玻璃：Win11 上标题栏是真 Mica 毛玻璃 + 圆角，界面是苹果磨砂配色
#   (8) 排错日志：启动和单实例拦截都写进 exe 旁边的 clipmini-debug.log；
#       顶栏显示版本号，一眼确认跑的是哪个版本
#
# 没有搜索、没有同步、没有设置页。仅用 Python 标准库，不用装任何第三方包。
# 数据存在 exe 旁边的 clipmini.json 里（源码运行时在脚本旁边），走到哪数据跟到哪：
#   pinned / history（字符串列表，和老版本格式一样）、clip_tags（文本 → 标签列表）、
#   notes（{date: 'YYYY-MM-DD', time: 'HH:MM', text: str, tags: [str]} 的列表，
#   往日的记录也一直留着，只是今日记录页只显示当天）。
# 老版本只有 pinned/history 的 clipmini.json 也能直接读，不会报错。
# 防崩溃：每次保存先把上一次好的文件留一份 clipmini.json.bak，再原子写新文件
#（先写 .tmp 刷盘，再整体替换——写一半崩了，原文件还是完整的）；启动时主文件
# 读不出来就从 .bak 恢复，不会一崩就全丢。
#
# 运行：python clipmini.py        （需要 Python 3.11+，官网 python.org，安装时勾选 Add to PATH）
# 打包 exe：pip install pyinstaller
#           pyinstaller --onefile --windowed --name 记事本小工具 clipmini.py

import hashlib
import json
import os
import re
import struct
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

MAX_HISTORY = 200         # 未置顶的历史最多留 200 条，置顶的不占这个名额，永远不删
MAX_PREVIEW_CHARS = 100   # 列表里每条只显示第一行，截到 100 字
def app_data_dir():
    """数据文件（clipmini.json、debug 日志）放哪个目录。

    打包成 exe（PyInstaller --onefile）后放 exe 旁边：走到哪数据跟到哪，
    放 D 盘也能打开，数据就存在 D 盘 exe 旁边。
    以前直接用 __file__ 旁边，打包后 __file__ 在临时解压目录 _MEIPASS 里，
    数据写进去重启就丢、换盘也带不走——v1.0.39 之前一直是这个毛病。
    源码运行时放脚本旁边，不变。"""
    if getattr(sys, "frozen", False):
        try:
            return Path(sys.executable).resolve().parent
        except Exception:
            return Path(__file__).resolve().parent
    return Path(__file__).resolve().parent


def _newest_legacy_data(tmp_path):
    """在给定的临时目录里找旧版落下的数据文件（_MEI*/clipmini.json），
    返回最新一份的路径；没有或都读不出来返回 None。
    只认能解析成 dict 的文件，坏文件直接跳过。"""
    try:
        tmp_path = Path(tmp_path)
        if not tmp_path.is_dir():
            return None
        best = None
        best_mtime = -1.0
        for cand in tmp_path.glob("_MEI*/clipmini.json"):
            try:
                if not cand.is_file():
                    continue
                data = json.loads(cand.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                mtime = cand.stat().st_mtime
            except (OSError, ValueError):
                continue
            if mtime > best_mtime:
                best, best_mtime = cand, mtime
    except OSError:
        return None
    return best


def find_legacy_temp_data():
    """找旧版落在 Windows 临时目录里的数据文件，返回最新一份的路径，
    找不到返回 None。只在 exe 旁边还没有数据文件时用一次：
    旧版数据写在临时解压目录里，正常退出就被清掉；如果那份还在
    （比如上次是被任务管理器杀掉的），搬过来，别让用户升级一次丢一次数据。"""
    if sys.platform != "win32":
        return None
    tmp = os.environ.get("TEMP") or os.environ.get("TMP")
    if not tmp:
        return None
    return _newest_legacy_data(tmp)


DATA_FILE = app_data_dir() / "clipmini.json"
ICON_FILENAME = "icon.ico"  # 应用图标（紫色 LennyCopy 剪贴板），和 clipmini.py 在同一个目录


def app_icon_path():
    """应用图标 icon.ico 的实际路径，找到了返回 str，找不到返回 None。

    打包成 exe（PyInstaller --onefile）后，icon.ico 靠 --add-data 打进包里，
    运行时解到临时目录 sys._MEIPASS；源码运行时就在脚本旁边。
    v1.0.21 之前从来没在代码里设过窗口图标，标题栏/任务栏一直是 Tk 默认图标，
    托盘也是手绘的蓝方块——这就是图标哪都不显示的原因。"""
    try:
        if getattr(sys, "frozen", False):
            base = Path(getattr(sys, "_MEIPASS", "")) or Path(sys.executable).parent
            p = base / ICON_FILENAME
            if p.is_file():
                return str(p)
        p = Path(__file__).resolve().with_name(ICON_FILENAME)
        return str(p) if p.is_file() else None
    except Exception:
        return None


def apply_window_icon(root):
    """给主窗口设图标（标题栏 + 任务栏都用它）。图标文件丢了也不报错，
    只是窗口继续用默认图标。注意：贴边/弹回切换 overrideredirect 会重建窗口，
    图标会被重置，所以每次弹回后都要重新调一次。"""
    try:
        path = app_icon_path()
        if path:
            root.iconbitmap(path)
    except Exception:
        pass


def apply_glass_effect(root):
    """苹果式玻璃：Win11 上给展开的主窗口加 Mica 毛玻璃背景 + 圆角。
    只在展开状态（有标题栏）调用；贴边小标签是 overrideredirect + 透明色抠图，
    沾 Mica 会花掉，所以贴边时不调。
    tkinter 的内容区是不透明的，Mica 只会在标题栏和窗口边缘露出来；
    想让整个窗口都透出毛玻璃得用 -transparentcolor 抠图，那条路太脆
    （v1.0.29 的教训），不走。玻璃感主要靠 Mica 标题栏 + 圆角 + 磨砂配色。
    Win10 上 DwmSetWindowAttribute 会失败，静默跳过。"""
    if sys.platform != "win32":
        return
    try:
        hwnd = root.winfo_id()
        mica = ctypes.c_int(2)  # DWMSBT_MAINWINDOW = Mica（属性号 20）
        _dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(mica),
                                      ctypes.sizeof(mica))
        corner = ctypes.c_int(2)  # DWMWCP_ROUND = 圆角（属性号 33）
        _dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner),
                                      ctypes.sizeof(corner))
    except Exception:
        pass
DEBUG_LOG = app_data_dir() / "clipmini-debug.log"


def debug_log(msg):
    """排错日志：只记关键事件（启动、收到剪贴板、打不开剪贴板），
    文件超过 100KB 时只保留最后 200 行。复制收不到时，把这个文件发给我看。"""
    try:
        if DEBUG_LOG.exists() and DEBUG_LOG.stat().st_size > 100 * 1024:
            lines = DEBUG_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
            DEBUG_LOG.write_text("\n".join(lines[-200:]) + "\n", encoding="utf-8")
        with DEBUG_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass

SEPARATORS = {"换行": "\n", "空格": " ", "逗号": "，", "无分隔": ""}

DOCK_IDLE_SECONDS = 1.5   # 失焦 + 鼠标在窗外满 1.5 秒就贴边
SNAP_DIST = 24            # 拖到离屏幕边缘这么近就吸上去
DOCK_NEAR_DIST = 120      # 离某条边不到这个距离才贴那条边，否则默认贴右边

TAB_COLLAPSED_W = 64      # 贴边后小标签的宽：只够放「日报」两个字（按截图里的大小）
TAB_COLLAPSED_H = 28      # 贴边后小标签的高：截图里就是这么一条细横条
TAB_BG = "#010101"        # 贴边小标签底色（v1.0.32：透明色 key 色——只显示皮卡丘本体，背景透出桌面）
_TAB_KEY_COLOR = "#010101"  # 和 TAB_BG 同一个值：窗口里这个颜色的像素会被透掉（v1.0.29 起就是它）
DOCK_ALPHA = 1.0           # 贴边后小标签不透明（-alpha 1.0；透明靠 -transparentcolor 抠 key 色，不是半透明）

# 贴边小标签的图：皮卡丘脸（64x28，只有本体，没有背景）。做法：
# media.generate_icon 生成的皮卡丘头像，先漫水填充把脸外面的黄底/白角
# 抠掉（黑轮廓是屏障，脸里面的黄、红脸颊、白眼睛都留着），再缩到 28 高，
# 贴在 key 色 #010101 的画布上（/tmp/make_pikachu_cutout.py）。base64
# 嵌在源码里，省得改打包 workflow 去加 --add-data。源图存 tab_pikachu.png。
# 注意：图里没有文字（v1.0.30 的教训：白字做进图片缩小后会出白点）。
# key 色选 #010101：脸里没有这个颜色（脸的黑是纯黑 0,0,0），边缘向
# key 色过渡也几乎是黑的，看不见；别换成亮色 key，否则脸边会有一圈亮边。
_TAB_PIKACHU_B64 = (
    """iVBORw0KGgoAAAANSUhEUgAAAEAAAAAcCAIAAABeRy4FAAAGAUlEQVR4nMVXW2wc1Rn+/nPOzN53vWt7iZ2LIU5wbkJG6YVcUJKmIZBQElWgUpGHSBWtQEFteUClgJNGSR9QSV1Q1agSap9ArRqoaNNSIaJiIki5RWlCCRUhxE5cX3c3m92d2Zk55+/D2gQQEnjWgU/naWb++b/vP//lHCIizBCtLYoEJgrBTA2vBEQIG8/nYiloz6lmHH8Yt3RSZtKyJSXD/SeMAMMcaC6Vg2wmpFcAzBBC5FqkH5jypQDE4f4TRkAjdp7PiiidVB8+mREWd9m7dmQKJV1zDAAhwjABAJo5smkFoKvTfvvFrnVfTRKREJ/LcPorsXV96v2Bq81/F3fkLQCZpIrHZAgmRBRGdyNYv3gg13ND5Mc7M5YSzPjMXkAAA4DYtSPz7G/b589VRnD3fAUgEhGOa0IwQbgUulTj7gX2bZvi5lyw9ZuxtStjnyBK9Cmrwf4nd2ce358TGrpi2EZri5BSjBf8cOxDCvB93nBD3G6Rgccijp3fThERphsLA8yfsgC697vpnz+U1RWGgbJJBVyphSifjyFcK+SJguE62wrGNbfcGJnfYQ0Oe9NvqSWj2rIiEQURVRyeLOriRb15beLAnpx2wAYkINP0yL7CwBuOMTydXV+cABw5Vjv9Tn3xUktXuK1TblwV/d0hL5uW31gT37YxtnJ5pKNdxW0GqFbHWFG/daq+ujdiKdI1I22iKPr2FfcfvAgYNME+vIBLVf3koeqje3O+1mxTb09k7cr4gT2tX1lhsYT2GJob3JIRSmbFoiUpcgw7hhRKNX6or3jwD2XAEDWyKzyIZn6UaHhty1pHn5qz8FqlmN47EyzoEDIjuGxA1Kjj6b7DzMJwI0+IorTzR2NPHa4A3Dx7hCviRtOcKPoPP14UTJPjwaJFUinBZZYSUrAQEELQ9IwRwigpVNKybCLC3XemM6mwY2tWBABTafv3fzp33DN+Ycz4AXwfIGp0G4B4KrYMBglJ5J48MTFZMASs2xC7c2tqlviHFcCAIFQdXXPNdSssqSiSI5VmISX4YzlpIHzUf3947q7HlizbOvjCS662+K5bE7b1ucbflRIAwDAA3LwmjqwaOOrsuHf80SfqbmBYAtOjwDDJhPz3ieJbH6y6//4HxiaDvv4CV8z1y+1li+xmuTcpAABAXfNU+QJv/t7w2eLqpRue290/KRKkNYuoEHEiBvygs7Pt4G/6t2/fBoBgpE+JVrlpdRz4kor4o4jYGDrjej7On31t7yPff/l1FxrCwtCg//apOtkcuNwxTz7Rl2/Pye4Fdn9fGydRMWbLxpiSl+d3aDR1KQF4ZFRv3hRbck3k9NnJwfOTv96TN8xG0JlzfrXGy5ZHyWMY/GBn+js3J2NJuBov7/ZiI6itoo5Oa2jI+2wnV04AgVLtwk3RS4c6nv5TtWuuvf2WKBjCovU3RZ2LHpEv0/TcX+trrrda21Wd+Y2HvRXHVUsCA3/0a05jTHwZAhozSsVo9Aif/lvg9Zof3pcBozahDx+pL+yRp45h8JXsvOXuu0POsq/p3Jw4B2boHT3ntIi2UdVwvi7YNbh8zP5iBTTA4O7j8rq0/OAkjlxyb7zPjlmit1fu223usr++rTtZGRP/mzh1602j5AEREdR0RJMhZFg87zpl03QJNzMHAGiDd4VnomjNU+ZVURhhEljcHdm9V74p33t/1D06PDp303CuzQo8A9dc1SOH8todNf/x/Mcmy0HdNBl+hDsLTVkCDCzNR/4876quiDxR9vO/kl0LVVBhlcTZ4fo/npHpnL79DktpQTDMBCVGRoPScX7w6cJf3qzCn4UdCC9gCjata4/tT2djW8SKeyyuQkqAWUYEYgYsUIE2hpkBQhKS6acHSv1PlupOyDvkJ9BkGwU8Hhh3vuX4D0ZbFlZkpl0Zj7kO40O7IGKhgKhQUcDno6/Vf/bL0ovHak0nzmU0vQOXIZZ2W7dvSW5ZH+/pkpmEIEkwpubi/Jj+18n6s8/XXnilVq3qWXI3hVkUMIVUwrpmvurMi2hUBp4ZL5lzF/yR8WAWo/5R/B9LxKZP7HFnJgAAAABJRU5ErkJggg=="""
)

APP_VERSION = "1.0.42"  # 界面顶栏显示这个版本号，方便确认跑的是哪个版本

# 苹果磨砂配色（v1.0.41）：窗口底再压深一点 #e9e9ee，白卡片浮出来才看得出
# 是磨砂玻璃——v1.0.40 的 #f5f5f7 和旧底色 #f7f8fa 几乎一样，用户说完全没变化。
# Win11 上标题栏再加真 Mica 毛玻璃（见 apply_glass_effect），
# Win10 上只有这套配色、没有真毛玻璃。
UI_BG = "#e9e9ee"         # 主背景（磨砂灰，比 v1.0.40 的 #f5f5f7 再深一点）
UI_CARD = "#ffffff"       # 卡片 / 输入框 / 列表背景
UI_FG = "#1d1d1f"         # 正文（苹果近黑）
UI_MUTED = "#6e6e73"      # 次要文字
UI_ACCENT = "#007aff"     # 主按钮蓝（苹果系统蓝）
UI_ACCENT_HOVER = "#0a84ff"
UI_BORDER = "#d2d2d7"     # 细边框（苹果分隔线）

HOVER_DELAY_MS = 350      # 鼠标在贴边小标签上停留这么久才弹出来，路过不触发
ANIM_DURATION_MS = 350    # 弹出动画总时长（约 350ms，60Hz 下约 22 帧）
ANIM_FRAME_MS = 16        # 每帧约 16ms，对齐 60Hz 刷新（1000/60 ≈ 16.7ms）

# 截图/图片剪贴板：图片存到程序旁边的 clipmini-images/，列表里记一条
# “[图片] 文件名.bmp”；双击这条能把图片再复制回剪贴板。
IMAGE_ENTRY_PREFIX = "[图片] "
IMAGE_DIR = app_data_dir() / "clipmini-images"  # v1.0.40：跟 exe 走，别落临时目录


# ---------------------------------------------------------------- 数据层（不依赖界面，可单独测试）
class ClipStore:
    """只管两份清单：pinned（置顶，最新置顶在前）和 history（未置顶，最新在前）。
    标签存在 clip_tags 里，以文本为键；条目删了，标签跟着清。"""

    def __init__(self):
        self.pinned = []
        self.history = []
        self.clip_tags = {}

    # -- 写入 ------------------------------------------------------
    def add(self, text):
        """新复制进来的文本。返回 True 表示清单真的变了（界面才需要刷新）。"""
        if not text or not text.strip():
            return False
        if text in self.pinned:
            return False                    # 已置顶的 stays where it is
        if self.history and self.history[0] == text:
            return False                    # 和最新一条重复
        if text in self.history:
            self.history.remove(text)       # 旧位置删掉，挪到最前面
        self.history.insert(0, text)
        del self.history[MAX_HISTORY:]
        return True

    def toggle_pin(self, text):
        """置顶 / 取消置顶。返回 True 表示现在是置顶状态，False 表示已取消。"""
        if text in self.pinned:
            self.pinned.remove(text)
            self.history.insert(0, text)
            del self.history[MAX_HISTORY:]
            return False
        if text in self.history:
            self.history.remove(text)
        self.pinned.insert(0, text)
        return True

    def remove(self, text):
        if text in self.pinned:
            self.pinned.remove(text)
        if text in self.history:
            self.history.remove(text)
        self.clip_tags.pop(text, None)

    def join(self, texts, sep):
        """把选中的几条按列表里从上到下的顺序拼成一条新内容，存到历史最前面并返回它。"""
        new_text = sep.join(texts)
        if not new_text:
            return ""
        if new_text in self.pinned:
            return new_text
        if new_text in self.history:
            self.history.remove(new_text)
        self.history.insert(0, new_text)
        del self.history[MAX_HISTORY:]
        return new_text

    # -- 标签 ------------------------------------------------------
    def add_tag(self, text, tag):
        """给一条打标签。返回 True 表示新加上了，False 表示标签为空或已经有了。"""
        tag = tag.strip() if isinstance(tag, str) else ""
        if not tag:
            return False
        tags = self.clip_tags.setdefault(text, [])
        if tag in tags:
            return False
        tags.append(tag)
        return True

    def tags_for(self, text):
        return list(self.clip_tags.get(text, []))

    def all_clip_tags(self):
        """现在还留着的条目上的全部标签，按出现顺序去重。"""
        out = []
        for text, _ in self.all_items():
            for tag in self.clip_tags.get(text, []):
                if tag not in out:
                    out.append(tag)
        return out

    def items_with_tag(self, tag):
        """带这个标签的全部条目，按界面显示顺序。"""
        return [(t, p) for t, p in self.all_items() if tag in self.clip_tags.get(t, [])]

    # -- 读取 ------------------------------------------------------
    def all_items(self):
        """界面显示顺序：先全部置顶条，再全部历史条。每项是 (文本, 是否置顶)。"""
        return [(t, True) for t in self.pinned] + [(t, False) for t in self.history]

    # -- 落盘 ------------------------------------------------------
    def save_dict(self):
        """转成能写进 clipmini.json 的 dict（只含剪贴板部分；记事由 NoteStore 另附）。"""
        alive = {t for t, _ in self.all_items()}
        clip_tags = {t: tags for t, tags in self.clip_tags.items() if t in alive}
        return {"pinned": list(self.pinned),
                "history": list(self.history),
                "clip_tags": clip_tags}

    def load_dict(self, data):
        """从 dict 读回。老版本文件只有 pinned/history 也能读，不会报错。"""
        if not isinstance(data, dict):
            return
        self.pinned = [t for t in data.get("pinned", []) if isinstance(t, str)]
        self.history = [t for t in data.get("history", []) if isinstance(t, str)][:MAX_HISTORY]
        raw_tags = data.get("clip_tags", {})
        self.clip_tags = {}
        if isinstance(raw_tags, dict):
            for key, value in raw_tags.items():
                if isinstance(key, str) and isinstance(value, list):
                    tags = [t for t in value if isinstance(t, str)]
                    if tags:
                        self.clip_tags[key] = tags

    def save(self):
        """只存剪贴板部分（老接口，照常能用；主程序用 save_data_file 存全部数据）。"""
        try:
            backup_data_file(DATA_FILE)
            atomic_write_text(DATA_FILE,
                              json.dumps(self.save_dict(), ensure_ascii=False, indent=2))
        except OSError:
            pass

    def load(self):
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.load_dict(data)


class NoteStore:
    """今日记录：一行就是一条，{date, time, text, tags}，往日的也一直留着。"""

    def __init__(self):
        self.notes = []

    def add(self, text, date=None, time=None):
        """记一笔。没给日期/时间就用现在。返回新记事，没内容返回 None。"""
        text = text.strip() if isinstance(text, str) else ""
        if not text:
            return None
        now = datetime.now()
        note = {"date": date or now.strftime("%Y-%m-%d"),
                "time": time or now.strftime("%H:%M"),
                "text": text, "tags": []}
        self.notes.append(note)
        return note

    def remove(self, note):
        """按对象本身删（内容相同的两条也不会删错）。"""
        for i, item in enumerate(self.notes):
            if item is note:
                del self.notes[i]
                return True
        return False

    def today(self, date=None):
        """当天的全部记事，按时间先后排。"""
        day = date or datetime.now().strftime("%Y-%m-%d")
        return sorted([n for n in self.notes if n.get("date") == day],
                      key=lambda n: n.get("time", ""))

    def update_text(self, note, new_text):
        """改一条记事的内容（打错字不用删了重记）。
        只改 text，时间、日期、标签都保留；内容为空不改，返回 False。"""
        text = new_text.strip() if isinstance(new_text, str) else ""
        if not text:
            return False
        for item in self.notes:
            if item is note:
                item["text"] = text
                return True
        return False

    def add_tag(self, note, tag):
        tag = tag.strip() if isinstance(tag, str) else ""
        if not tag:
            return False
        tags = note.setdefault("tags", [])
        if tag in tags:
            return False
        tags.append(tag)
        return True

    def all_tags(self, today_only=False, date=None):
        """全部标签，按出现顺序去重；today_only 只看当天的（可传 date 指定哪天，默认今天）。"""
        items = self.today(date) if today_only else self.notes
        out = []
        for note in items:
            for tag in note.get("tags", []):
                if tag not in out:
                    out.append(tag)
        return out

    def dump(self):
        """转成能写进 clipmini.json 的 notes 列表（只留规定好的四个字段）。"""
        out = []
        for note in self.notes:
            tags = note.get("tags", [])
            out.append({"date": note.get("date", "") if isinstance(note.get("date"), str) else "",
                        "time": note.get("time", "") if isinstance(note.get("time"), str) else "",
                        "text": note.get("text", "") if isinstance(note.get("text"), str) else "",
                        "tags": [t for t in tags if isinstance(t, str)] if isinstance(tags, list) else []})
        return out

    def load_data(self, data):
        """从 dict 读回 notes；缺了或格式不对就当没有，不报错。"""
        if not isinstance(data, dict):
            return
        raw = data.get("notes", [])
        notes = []
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                text = item.get("text")
                if not isinstance(text, str):
                    continue
                tags = item.get("tags", [])
                notes.append({"date": item.get("date") if isinstance(item.get("date"), str) else "",
                              "time": item.get("time") if isinstance(item.get("time"), str) else "",
                              "text": text,
                              "tags": [t for t in tags if isinstance(t, str)] if isinstance(tags, list) else []})
        self.notes = notes


class UndoStack:
    """删除操作的撤回栈：删之前把数据快照压进来，Ctrl+Z 按快照恢复。

    只记删除（记事、剪贴板两路），不记新增/改字——栈浅，恢复也简单。
    最多留 20 步，再多就把最早的扔掉。"""

    def __init__(self, limit=20):
        self._items = []
        self.limit = limit

    def push(self, kind, snapshot):
        self._items.append((kind, snapshot))
        del self._items[:-self.limit]

    def pop(self):
        return self._items.pop() if self._items else None

    def __len__(self):
        return len(self._items)


def snapshot_notes(note_store):
    """记事快照：每条都复制一份（含标签列表），恢复时不怕原对象被改过。"""
    return [dict(n, tags=list(n.get("tags", []))) for n in note_store.notes]


def restore_notes(note_store, snapshot):
    """按快照恢复记事（删之前那一刻的整份数据，删多条也是一次全回来）。"""
    note_store.notes = [dict(n, tags=list(n.get("tags", []))) for n in snapshot]


def snapshot_clips(store):
    """剪贴板快照：置顶、历史、标签三份一起存，恢复就是原样。"""
    return (list(store.pinned), list(store.history),
            {k: list(v) for k, v in store.clip_tags.items()})


def restore_clips(store, snapshot):
    pinned, history, clip_tags = snapshot
    store.pinned = list(pinned)
    store.history = list(history)
    store.clip_tags = {k: list(v) for k, v in clip_tags.items()}


def delete_note_at(note_store, displayed_notes, index):
    """删今日记录里下标 index 的那一条（只删这一条，不管列表里多选了几条）。
    下标不对返回 None，什么都不删；删成了返回那条记事。"""
    if index is None or index < 0 or index >= len(displayed_notes):
        return None
    note = displayed_notes[index]
    return note if note_store.remove(note) else None


def delete_clip_at(store, displayed, index):
    """删剪贴板列表里下标 index 的那一条（只删这一条）。下标不对返回 None。"""
    if index is None or index < 0 or index >= len(displayed):
        return None
    text = displayed[index][0]
    store.remove(text)
    return text


def atomic_write_text(path, text):
    """原子写文件：先写同目录的临时文件（写完刷盘），再整体替换目标文件。
    写一半崩了，目标文件还是完整的——不会留半截文件。
    临时文件必须和目标文件在同一目录，os.replace 才能原子完成。"""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def backup_data_file(path):
    """把现在能正常读的旧数据文件留一份 .bak（也是原子写）。
    下次主文件读不出来，就从这份备份恢复。
    旧文件本身已经坏了就不备份——别拿坏文件盖掉好的备份。"""
    path = Path(path)
    if not path.exists():
        return
    try:
        text = path.read_text(encoding="utf-8")
        json.loads(text)
    except (OSError, ValueError):
        return
    try:
        atomic_write_text(path.with_name(path.name + ".bak"), text)
    except OSError:
        pass


def read_json_with_backup(path):
    """读 json 文件：主文件读不出来（没有、坏了、不是 dict）就读 .bak 备份。
    返回 (数据或 None, 是否从备份恢复的)。"""
    path = Path(path)
    for candidate, from_backup in ((path, False),
                                   (path.with_name(path.name + ".bak"), True)):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data, from_backup
    return None, False


def save_data_file(path, store, note_store, extra=None):
    """把剪贴板 + 记事一起写进一个 json 文件。extra 是额外要存的设置（比如快捷键）。
    先把上一次好的文件留一份 .bak，再原子写新文件——写一半崩了，
    原文件还在，下次启动还能从 .bak 恢复。"""
    data = store.save_dict()
    data["notes"] = note_store.dump()
    if extra:
        data.update(extra)
    backup_data_file(path)
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2))


def load_data_file(path, store, note_store):
    """从 json 文件读回剪贴板 + 记事；文件没有、坏了、老格式，都不报错。
    主文件坏了就从 .bak 备份恢复。返回 (读到的整个 dict，主程序从里面
    拿快捷键之类的设置；是否从备份恢复的)。"""
    data, recovered = read_json_with_backup(path)
    if data is None:
        return {}, False
    store.load_dict(data)
    note_store.load_data(data)
    return data, recovered


def filter_by_tag(items, tag):
    """从带 tags 的条目列表里筛出含这个标签的；tag 为空就是全部。"""
    if not tag:
        return list(items)
    return [item for item in items if tag in item.get("tags", [])]


def hotkey_toggle_action(collapsed, viewable, animating):
    """快捷键按一下该干什么：返回 "hide"、"show" 或 None。
    展开着（没贴边、看得见、没在动画）就藏起来；其他情况（藏着、贴边、
    最小化）就弹出来。动画进行中返回 None（这次按键忽略，等动画跑完，
    不然中途藏窗口会和动画抢窗口状态）。"""
    if animating:
        return None
    if not collapsed and viewable:
        return "hide"
    return "show"


def split_note_input(text):
    """输入框内容按行拆成多条记事：每行非空的记一条，空行跳过。
    记一笔本来是单行 Entry，粘贴多行内容会被截断；v1.0.34 起输入框
    换成多行 Text，可以直接粘贴一段内容，每行自动记成一条。"""
    if not isinstance(text, str):
        return []
    return [line.strip() for line in text.splitlines() if line.strip()]


def build_report(date_str, notes):
    """拼今日日报。notes 是当天的记事（已按时间排好）。
    格式（日报里不带时间，只留内容和标签；每条前面不加序号，
    纯文字，方便用户后期自己加序号）：
        2026年11月30日 工作日报
        <空行>
        做了XXX
        跟进了XXX 【标签】"""
    year, month, day = date_str.split("-")
    lines = [f"{int(year)}年{int(month)}月{int(day)}日 工作日报", ""]
    for note in notes:
        tags = note.get("tags", [])
        tag_txt = (" 【" + "、".join(tags) + "】") if tags else ""
        lines.append(f"{note.get('text', '')}{tag_txt}")
    return "\n".join(lines)


def report_path(date_str):
    """日报 txt 存哪：脚本同目录，今日日报-2026-11-30.txt。"""
    return Path(__file__).resolve().with_name(f"今日日报-{date_str}.txt")


def nearest_edge(x, y, w, h, sw, sh):
    """窗口该贴哪条边：离哪条边最近就贴哪条；
    离每条边都超过 DOCK_NEAR_DIST（窗口飘在屏幕中间）就默认贴右边。"""
    dists = {"left": x, "right": sw - (x + w), "top": y, "bottom": sh - (y + h)}
    order = {"left": 0, "top": 1, "right": 2, "bottom": 3}
    edge = min(dists, key=lambda k: (dists[k], order[k]))
    if dists[edge] > DOCK_NEAR_DIST:
        return "right"
    return edge


def collapsed_geometry(edge, x, y, w, h, sw, sh):
    """贴边后只留一个「日报」小标签（64x28，实色不透明），位置跟原来窗口在同一高度/横向位置。
    不管贴哪条边，都是这么一条细横条，跟截图里的样式一样。"""
    if edge in ("left", "right"):
        nx = 0 if edge == "left" else sw - TAB_COLLAPSED_W
        ny = max(0, min(y, sh - TAB_COLLAPSED_H))
    else:
        nx = max(0, min(x, sw - TAB_COLLAPSED_W))
        ny = 0 if edge == "top" else sh - TAB_COLLAPSED_H
    return TAB_COLLAPSED_W, TAB_COLLAPSED_H, nx, ny


# ---------------------------------------------------------------- Windows 剪贴板（ctypes，标准库自带）
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32
    _dwmapi = ctypes.windll.dwmapi  # v1.0.40：Win11 毛玻璃 + 圆角（dwmapi.dll）

    # DwmSetWindowAttribute(hwnd, 属性号, 值的指针, 值的字节数)：Win11 才认
    # 属性号 20（Mica 毛玻璃）和 33（圆角），Win10 上调用直接失败，
    # 由调用方 apply_glass_effect 静默跳过。
    _dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
    _dwmapi.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                              ctypes.c_void_p, ctypes.c_uint]
    CF_UNICODETEXT = 13
    CF_DIB = 8
    GMEM_MOVEABLE = 0x0002

    # 64 位 Windows 上句柄和指针是 64 位，必须显式声明 restype/argtypes。
    # 不声明的话 ctypes 默认按 32 位 int 截断返回值：GetClipboardData 拿到的
    # 句柄会被截断，GlobalLock 就锁不住，剪贴板永远读不到东西；
    # GetForegroundWindow 拿到的句柄被截断，和 winfo_id() 永远对不上，
    # 前台判断也就永远是错的。这两个毛病都是一直空白 / 贴边不对的根源。
    _user32.GetClipboardSequenceNumber.restype = ctypes.c_uint32
    _user32.OpenClipboard.restype = ctypes.c_int
    _user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    _user32.CloseClipboard.restype = ctypes.c_int
    _user32.IsClipboardFormatAvailable.restype = ctypes.c_int
    _user32.IsClipboardFormatAvailable.argtypes = [ctypes.c_int]
    _user32.GetClipboardData.restype = ctypes.c_void_p
    _user32.GetClipboardData.argtypes = [ctypes.c_int]
    _user32.SetClipboardData.restype = ctypes.c_void_p
    _user32.SetClipboardData.argtypes = [ctypes.c_int, ctypes.c_void_p]
    _user32.EmptyClipboard.restype = ctypes.c_int
    _user32.GetForegroundWindow.restype = ctypes.c_void_p
    _user32.RegisterHotKey.restype = ctypes.c_int
    _user32.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int]
    _user32.UnregisterHotKey.restype = ctypes.c_int
    _user32.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _user32.PostThreadMessageW.restype = ctypes.c_int
    _user32.PostThreadMessageW.argtypes = [ctypes.c_uint, ctypes.c_uint,
                                           ctypes.c_void_p, ctypes.c_void_p]
    _user32.GetMessageW.restype = ctypes.c_int
    _user32.GetMessageW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_uint, ctypes.c_uint]
    _user32.TranslateMessage.restype = ctypes.c_int
    _user32.TranslateMessage.argtypes = [ctypes.c_void_p]
    _user32.DispatchMessageW.restype = ctypes.c_int
    _user32.DispatchMessageW.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalAlloc.restype = ctypes.c_void_p
    _kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    _kernel32.GlobalLock.restype = ctypes.c_void_p
    _kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalUnlock.restype = ctypes.c_int
    _kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalSize.restype = ctypes.c_size_t
    _kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalFree.restype = ctypes.c_void_p
    _kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    # 单实例 + 直接粘贴要用的函数（都在正确的 DLL 上，见测试里的归属表）。
    _kernel32.CreateMutexW.restype = wintypes.HANDLE
    _kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL,
                                       wintypes.LPCWSTR]
    _kernel32.GetLastError.restype = wintypes.DWORD
    _kernel32.GetLastError.argtypes = []

    def clipboard_seq():
        return _user32.GetClipboardSequenceNumber()

    def read_clipboard_text():
        """返回剪贴板里的文本。
        打不开剪贴板（正被别的程序占用）返回 None，调用方不要推进序号，下次再试；
        剪贴板里没有文本返回 ""，序号正常推进。"""
        if not _user32.OpenClipboard(None):
            return None
        try:
            handle = _user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            ptr = _kernel32.GlobalLock(handle)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr)
            finally:
                _kernel32.GlobalUnlock(handle)
        finally:
            _user32.CloseClipboard()

    def write_clipboard_text(text):
        if not _user32.OpenClipboard(None):
            return False
        try:
            _user32.EmptyClipboard()
            data = text.encode("utf-16-le") + b"\x00\x00"
            handle = _kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not handle:
                return False
            ptr = _kernel32.GlobalLock(handle)
            try:
                ctypes.memmove(ptr, data, len(data))
            finally:
                _kernel32.GlobalUnlock(handle)
            _user32.SetClipboardData(CF_UNICODETEXT, handle)
            return True  # 所有权交给剪贴板，不要 GlobalFree
        finally:
            _user32.CloseClipboard()

    def read_clipboard_dib():
        """读剪贴板里的图片（DIB 位图），返回原始 DIB 字节；没有图片返回 None。
        微信截图就是以这种格式进剪贴板的（不是文本，所以只读文本的程序收不到）。"""
        if not _user32.OpenClipboard(None):
            return None
        try:
            if not _user32.IsClipboardFormatAvailable(CF_DIB):
                return None
            handle = _user32.GetClipboardData(CF_DIB)
            if not handle:
                return None
            ptr = _kernel32.GlobalLock(handle)
            if not ptr:
                return None
            try:
                size = _kernel32.GlobalSize(handle)
                return ctypes.string_at(ptr, size)
            finally:
                _kernel32.GlobalUnlock(handle)
        finally:
            _user32.CloseClipboard()

    def write_clipboard_dib(dib):
        """把 DIB 字节写回剪贴板（让图片能再粘贴出去）。"""
        if not _user32.OpenClipboard(None):
            return False
        try:
            _user32.EmptyClipboard()
            handle = _kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib))
            if not handle:
                return False
            ptr = _kernel32.GlobalLock(handle)
            if not ptr:
                _kernel32.GlobalFree(handle)
                return False
            try:
                ctypes.memmove(ptr, dib, len(dib))
            finally:
                _kernel32.GlobalUnlock(handle)
            return bool(_user32.SetClipboardData(CF_DIB, handle))
        finally:
            _user32.CloseClipboard()

    class _MSG(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                    ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
                    ("time", wintypes.DWORD), ("pt", wintypes.POINT)]

    _hotkey_thread_id = None  # 快捷键线程的操作系统线程 id（用来发 WM_QUIT 让它停掉）

    def hotkey_loop(on_hotkey, mods, vk):
        """在后台线程里等全局快捷键。RegisterHotKey(窗口句柄=None) 时消息进本线程队列。
        注册不上（被别的程序占了）就直接退出，调用方靠线程是否还活着来判断。"""
        global _hotkey_thread_id
        _hotkey_thread_id = threading.get_native_id()
        WM_HOTKEY = 0x0312
        WM_QUIT = 0x0012
        if not _user32.RegisterHotKey(None, 1, mods, vk):
            return
        msg = _MSG()
        try:
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == WM_HOTKEY:
                    on_hotkey()
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            _user32.UnregisterHotKey(None, 1)

    def stop_hotkey_thread():
        """让快捷键线程停掉（发 WM_QUIT）。换快捷键时先停旧的再起新的。"""
        tid = _hotkey_thread_id
        if tid:
            _user32.PostThreadMessageW(tid, 0x0012, None, None)
else:
    def clipboard_seq():
        return 0

    def read_clipboard_text():
        return None

    def write_clipboard_text(text):
        return False

    def read_clipboard_dib():
        return None

    def write_clipboard_dib(dib):
        return False

    def hotkey_loop(on_hotkey, mods, vk):
        return

    def stop_hotkey_thread():
        return


# ---------------------------------------------------------------- 开机自启（Windows 注册表 Run 键，标准库 winreg）
def get_startup_command():
    """开机要跑的那条命令。打包成 exe 后就是 exe 自己的路径；
    源码运行时用 pythonw（不弹黑窗口）+ 脚本路径。"""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw) if pythonw.exists() else sys.executable
    return f'"{exe}" "{Path(__file__).resolve()}"'


def is_autostart_enabled():
    """开机自启开着没有（读注册表 Run 键）。非 Windows 返回 False。"""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run",
                            0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, "clipmini")
            return value == get_startup_command()
    except OSError:
        return False


def set_autostart(enabled):
    """开/关开机自启（写注册表 Run 键）。成功返回 True，失败返回 False。"""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run",
                            0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, "clipmini", 0, winreg.REG_SZ,
                                  get_startup_command())
            else:
                try:
                    winreg.DeleteValue(key, "clipmini")
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- 全局快捷键（可自定义，默认 Ctrl+Alt+V）
HOTKEY_DEFAULT = "ctrl+alt+v"
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
_FKEYS = {f"f{i}": 0x70 + i - 1 for i in range(1, 13)}


def parse_hotkey(text):
    """把 "ctrl+alt+v" 这样的快捷键写法律成 (修饰键, 虚拟键码)。
    修饰键：ctrl/alt/shift/win；主键：字母、数字、F1–F12。
    至少要一个修饰键 + 一个主键，否则返回 None。"""
    if not text:
        return None
    parts = [p.strip().lower() for p in str(text).split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    key = None
    for p in parts:
        if p == "ctrl":
            mods |= MOD_CONTROL
        elif p == "alt":
            mods |= MOD_ALT
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p in ("win", "windows", "meta"):
            mods |= MOD_WIN
        elif len(p) == 1 and (p.isalpha() or p.isdigit()):
            key = ord(p.upper())
        elif p in _FKEYS:
            key = _FKEYS[p]
        else:
            return None
    if not mods or key is None:
        return None
    return mods, key


def hotkey_to_string(mods, vk):
    """(修饰键, 虚拟键码) → "ctrl+alt+v"，存进配置文件。"""
    names = []
    if mods & MOD_CONTROL:
        names.append("ctrl")
    if mods & MOD_ALT:
        names.append("alt")
    if mods & MOD_SHIFT:
        names.append("shift")
    if mods & MOD_WIN:
        names.append("win")
    if 0x41 <= vk <= 0x5A:
        names.append(chr(vk).lower())
    elif 0x30 <= vk <= 0x39:
        names.append(chr(vk))
    elif 0x70 <= vk <= 0x7B:
        names.append(f"f{vk - 0x70 + 1}")
    else:
        return None
    return "+".join(names)


def format_hotkey(mods, vk):
    """(修饰键, 虚拟键码) → 界面上显示的 "Ctrl+Alt+V"。"""
    s = hotkey_to_string(mods, vk)
    if s is None:
        return None
    return "+".join(p.capitalize() for p in s.split("+"))


def capture_event_to_hotkey(event):
    """把 tkinter 的 <KeyPress> 事件转成 (修饰键, 虚拟键码)。
    只认 Ctrl/Alt/Shift + 字母/数字/F1–F12；单按修饰键、没带修饰键的单个字母
    都不算（全局快捷键不能跟正常打字抢键）。"""
    state = getattr(event, "state", 0) or 0
    mods = 0
    if state & 0x4:
        mods |= MOD_CONTROL
    if state & 0x8:
        mods |= MOD_ALT
    if state & 0x1:
        mods |= MOD_SHIFT
    keysym = (getattr(event, "keysym", "") or "").lower()
    if keysym in ("control_l", "control_r", "alt_l", "alt_r",
                  "shift_l", "shift_r", "meta_l", "meta_r", "super_l", "super_r"):
        return None
    if len(keysym) == 1 and (keysym.isalpha() or keysym.isdigit()):
        vk = ord(keysym.upper())
    elif keysym in _FKEYS:
        vk = _FKEYS[keysym]
    else:
        return None
    if not mods:
        return None
    return mods, vk


# ---------------------------------------------------------------- 系统托盘（点 X 后不退出，留在托盘里）
# Windows 才有托盘。图标跑在一个后台线程里：建一个隐藏窗口收托盘消息，
# 双击/单击托盘图标 = 显示窗口；右键 = 菜单（显示 / 退出）。
if sys.platform == "win32":
    _WM_USER = 0x0400
    TRAY_CALLBACK_MSG = _WM_USER + 1
    _NIM_ADD = 0x00000000
    _NIM_DELETE = 0x00000002
    _NIF_MESSAGE = 0x00000001
    _NIF_ICON = 0x00000002
    _NIF_TIP = 0x00000004
    _WM_LBUTTONUP = 0x0202
    _WM_LBUTTONDBLCLK = 0x0203
    _WM_RBUTTONUP = 0x0205
    _WM_DESTROY = 0x0002
    _TPM_RETURNCMD = 0x0100
    _TPM_RIGHTBUTTON = 0x0002
    _IDI_APPLICATION = 32512
    _IMAGE_ICON = 1          # LoadImageW 的 uType：加载图标
    _LR_LOADFROMFILE = 0x10  # LoadImageW 的 fuLoad：从文件加载（而不是从模块资源）
    # 任务栏显隐：贴边时把窗口藏到任务栏外面（只留托盘图标），弹回时再显示。
    _GWL_EXSTYLE = -20
    _WS_EX_TOOLWINDOW = 0x80     # 工具窗口：不进任务栏、不进 Alt+Tab
    _WS_EX_APPWINDOW = 0x40000   # 强制进任务栏
    _SWP_NOMOVE = 0x0002
    _SWP_NOSIZE = 0x0001
    _SWP_NOZORDER = 0x0004
    _SWP_NOACTIVATE = 0x0010
    _SWP_FRAMECHANGED = 0x0020
    _TRAY_MENU_SHOW = 1
    _TRAY_MENU_QUIT = 2
    # 单实例：互斥体名字 + 唤醒消息名（两个实例靠它们认出彼此）。
    _SINGLE_MUTEX_NAME = "clipmini-single-instance"
    _SHOW_MSG_NAME = "clipmini-show-window"
    _ERROR_ALREADY_EXISTS = 183
    _SW_RESTORE = 9

    class _NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HICON),
            ("szTip", wintypes.WCHAR * 128),
            ("dwState", wintypes.DWORD),
            ("dwStateMask", wintypes.DWORD),
            ("szInfo", wintypes.WCHAR * 256),
            ("uVersion", wintypes.UINT),
            ("szInfoTitle", wintypes.WCHAR * 64),
            ("dwInfoFlags", wintypes.DWORD),
            ("guidItem", wintypes.BYTE * 16),
            ("hBalloonIcon", wintypes.HICON),
        ]

    # ctypes.wintypes 里没有这三个（Windows 上也没有），自己定义。
    # LRESULT 是 LONG_PTR（和 LPARAM 一样大），HCURSOR 和 HICON 都是句柄，
    # WNDPROC 是窗口过程的函数指针类型。
    _LRESULT = wintypes.LPARAM
    _HCURSOR = wintypes.HICON
    _WNDPROC = ctypes.WINFUNCTYPE(_LRESULT, wintypes.HWND, wintypes.UINT,
                                  wintypes.WPARAM, wintypes.LPARAM)

    class _WNDCLASSW(ctypes.Structure):
        _fields_ = [
            ("style", wintypes.UINT),
            ("lpfnWndProc", _WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", _HCURSOR),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
        ]

    _shell32 = ctypes.windll.shell32
    _shell32.Shell_NotifyIconW.restype = wintypes.BOOL
    _shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD,
                                           ctypes.POINTER(_NOTIFYICONDATAW)]
    _user32.RegisterClassW.restype = wintypes.ATOM
    _user32.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
    _user32.CreateWindowExW.restype = wintypes.HWND
    _user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR,
                                        wintypes.LPCWSTR, wintypes.DWORD,
                                        ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int,
                                        wintypes.HWND, wintypes.HMENU,
                                        wintypes.HINSTANCE, wintypes.LPVOID]
    _user32.DefWindowProcW.restype = _LRESULT
    _user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT,
                                       wintypes.WPARAM, wintypes.LPARAM]
    _user32.PostQuitMessage.argtypes = [ctypes.c_int]
    _user32.DestroyWindow.restype = wintypes.BOOL
    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.CreatePopupMenu.restype = wintypes.HMENU
    _user32.AppendMenuW.restype = wintypes.BOOL
    _user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT,
                                    wintypes.WPARAM, wintypes.LPCWSTR]
    _user32.TrackPopupMenu.restype = ctypes.c_uint
    _user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT,
                                       ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, wintypes.HWND,
                                       ctypes.POINTER(wintypes.RECT)]
    _user32.GetCursorPos.restype = wintypes.BOOL
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _user32.SetForegroundWindow.restype = wintypes.BOOL
    _user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _user32.LoadIconW.restype = wintypes.HICON
    _user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    _user32.LoadImageW.restype = wintypes.HICON
    _user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR,
                                   wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                   wintypes.UINT]
    _user32.GetWindowLongW.restype = ctypes.c_long
    _user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.SetWindowLongW.restype = ctypes.c_long
    _user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int,
                                       ctypes.c_long]
    _user32.SetWindowPos.restype = wintypes.BOOL
    _user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, wintypes.UINT]
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _user32.CreateIconIndirect.restype = wintypes.HICON
    _user32.CreateIconIndirect.argtypes = [ctypes.c_void_p]
    _user32.DestroyMenu.restype = wintypes.BOOL
    _user32.DestroyMenu.argtypes = [wintypes.HMENU]
    _user32.GetDC.restype = wintypes.HDC
    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.ReleaseDC.restype = ctypes.c_int
    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    _user32.FindWindowW.restype = wintypes.HWND
    _user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.GetClassNameW.restype = ctypes.c_int
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR,
                                      ctypes.c_int]
    _user32.ShowWindow.restype = wintypes.BOOL
    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.RegisterWindowMessageW.restype = wintypes.UINT
    _user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    _user32.PostMessageW.restype = wintypes.BOOL
    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                     wintypes.WPARAM, wintypes.LPARAM]
    # keybd_event 用来模拟 Ctrl+V（直接粘贴）。第 4 个参数是 ULONG_PTR，
    # wintypes 里没有这个名字，用同样是指针大小的 WPARAM 代替。
    _user32.keybd_event.restype = None
    _user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE,
                                    wintypes.DWORD, wintypes.WPARAM]
    _user32.FillRect.restype = ctypes.c_int
    _user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                 wintypes.HBRUSH]
    _gdi32 = ctypes.windll.gdi32
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    _gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int,
                                              ctypes.c_int]
    _gdi32.CreateBitmap.restype = wintypes.HBITMAP
    _gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                                    ctypes.c_uint, ctypes.c_void_p]
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
    _gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint32]
    _gdi32.CreateFontW.restype = wintypes.HFONT
    _gdi32.CreateFontW.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wintypes.LPCWSTR]
    _gdi32.SetBkMode.restype = ctypes.c_int
    _gdi32.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
    _gdi32.SetTextColor.restype = ctypes.c_uint32
    _gdi32.SetTextColor.argtypes = [wintypes.HDC, ctypes.c_uint32]
    _gdi32.TextOutW.restype = wintypes.BOOL
    _gdi32.TextOutW.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int,
                                wintypes.LPCWSTR, ctypes.c_int]
    _gdi32.DeleteObject.restype = wintypes.BOOL
    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteDC.restype = wintypes.BOOL
    _gdi32.DeleteDC.argtypes = [wintypes.HDC]

    _tray_thread_id = None  # 托盘线程的操作系统线程 id（退出时发 WM_QUIT）

    def _make_tray_icon():
        """托盘图标：优先用真正的应用图标 icon.ico（紫色 LennyCopy 剪贴板）；
        图标文件找不到或加载失败，才退回手绘的蓝底白「记」。
        v1.0.21 之前一直只用手绘蓝方块，托盘里从来没出现过真正的应用图标。"""
        try:
            path = app_icon_path()
            if path:
                hicon = _user32.LoadImageW(None, path, _IMAGE_ICON,
                                           32, 32, _LR_LOADFROMFILE)
                if hicon:
                    return hicon
        except Exception:
            pass
        try:
            hdc_screen = _user32.GetDC(None)
            hdc = _gdi32.CreateCompatibleDC(hdc_screen)
            hbmp = _gdi32.CreateCompatibleBitmap(hdc_screen, 32, 32)
            hmask = _gdi32.CreateBitmap(32, 32, 1, 1, None)
            old_bmp = _gdi32.SelectObject(hdc, hbmp)
            # 蓝底（#007aff，苹果系统蓝，和界面主按钮一个颜色；COLORREF 是 BGR 顺序）
            brush = _gdi32.CreateSolidBrush(0xFF7A00)
            rect = wintypes.RECT(0, 0, 32, 32)
            _user32.FillRect(hdc, ctypes.byref(rect), brush)
            # 白字「记」
            hfont = _gdi32.CreateFontW(-20, 0, 0, 0, 700, 0, 0, 0, 0x86,
                                       0, 0, 0, 0, "Microsoft YaHei")
            old_font = _gdi32.SelectObject(hdc, hfont)
            _gdi32.SetBkMode(hdc, 1)  # TRANSPARENT
            _gdi32.SetTextColor(hdc, 0xFFFFFF)
            _gdi32.TextOutW(hdc, 5, 4, "记", 1)

            class _ICONINFO(ctypes.Structure):
                _fields_ = [("fIcon", wintypes.BOOL),
                            ("xHotspot", wintypes.DWORD),
                            ("yHotspot", wintypes.DWORD),
                            ("hbmMask", wintypes.HBITMAP),
                            ("hbmColor", wintypes.HBITMAP)]

            ii = _ICONINFO(True, 0, 0, hmask, hbmp)
            hicon = _user32.CreateIconIndirect(ctypes.byref(ii))
            _gdi32.SelectObject(hdc, old_font)
            _gdi32.SelectObject(hdc, old_bmp)
            _gdi32.DeleteObject(hfont)
            _gdi32.DeleteObject(brush)
            _gdi32.DeleteObject(hbmp)
            _gdi32.DeleteObject(hmask)
            _gdi32.DeleteDC(hdc)
            _user32.ReleaseDC(None, hdc_screen)
            if hicon:
                return hicon
        except Exception:
            pass
        return _user32.LoadIconW(None, _IDI_APPLICATION)

    _single_instance_mutex = None

    def _window_is_tk_toplevel(hwnd):
        """按标题找到的窗口，先验类名再认：必须是 tkinter 主窗口
        （类 "TkTopLevel"）才算 clipmini 的主窗口。资源管理器打开
        同名文件夹时标题一样（类 "CabinetWClass"），不能认。"""
        _buf = ctypes.create_unicode_buffer(256)
        _user32.GetClassNameW(hwnd, _buf, 256)
        return _buf.value == "TkTopLevel"

    def _ensure_single_instance():
        r"""单实例检查：已经在跑就把旧窗口弹出来并返回 True（调用方直接退出）；
        没在跑就占住互斥体并返回 False。

        为什么需要这个：旧版没关（点 X 只是收到托盘里，不退出）又双击 exe，
        就会同时跑两个 clipmini，各有各的窗口和快捷键——按一次快捷键出一个窗口，
        按两次出两个。修好以后，再双击 exe 只会把已经在跑的那个弹出来。
        互斥体是 Windows 的标准做法；托盘窗口的类名 "clipmini_tray" 是本程序
        独有的，也可以认。千万别再按标题找主窗口（"Lennycopy"）来判断是否
        已在运行：FindWindow 按标题是大小写不敏感的，资源管理器打开一个名叫
        lennycopy 的文件夹时，窗口标题正好就是 "lennycopy"，会被误认成已在
        运行的旧实例——用户 2026-12-09 就是这么撞上的（E:\lennycopy\ 里双击
        直接被吞掉，任务管理器里又根本没有 clipmini.exe；D 盘根目录能开、
        文件夹里打不开，也是同一个原因：根目录的资源管理器标题是
        "本地磁盘 (D:)"，对不上号）。"""
        global _single_instance_mutex
        _single_instance_mutex = _kernel32.CreateMutexW(
            None, False, _SINGLE_MUTEX_NAME)
        already = (_kernel32.GetLastError() == _ERROR_ALREADY_EXISTS)
        hwnd = _user32.FindWindowW("clipmini_tray", None)
        if already or hwnd:
            if hwnd:
                # 只发自定义消息（新版托盘窗口收到会弹主窗口）。
                # 千万别对着 hwnd 调 ShowWindow/SetForegroundWindow：
                # hwnd 可能是托盘那个隐藏的消息窗口（标题 "clipmini tray"），
                # 对它 ShowWindow 会把它变成一个 0x0 的可见窗口，跑到屏幕
                # 左上角、还多一个任务栏按钮，点它主窗口也出不来——
                # 用户 2026-12-02 就是这么撞上的（旧版没退又双击了新版）。
                show_msg = _user32.RegisterWindowMessageW(_SHOW_MSG_NAME)
                _user32.PostMessageW(hwnd, show_msg, 0, 0)
            # 再直接把主窗口提到前面（旧版主窗口只认这一招）。
            # 按标题找到的窗口先验类名再动：资源管理器打开同名文件夹时
            # 标题一样（见上），把它提到前面就前功尽弃了。
            main_hwnd = (_user32.FindWindowW(None, "Lennycopy")
                         or _user32.FindWindowW(None, "记事本 · 剪贴板小工具"))
            if main_hwnd and _window_is_tk_toplevel(main_hwnd):
                _user32.ShowWindow(main_hwnd, _SW_RESTORE)
                _user32.SetForegroundWindow(main_hwnd)
            return True
        return False

    def tray_icon_thread(on_show, on_quit):
        """托盘图标线程：建隐藏窗口、加托盘图标、跑消息循环。
        on_show / on_quit 由调用方传进来（它们自己负责切回主线程）。"""
        global _tray_thread_id
        _tray_thread_id = threading.get_native_id()
        # 单实例的唤醒消息：另一个 clipmini 双击 exe 时发来，让我们把主窗口弹出来。
        _show_msg = _user32.RegisterWindowMessageW(_SHOW_MSG_NAME)

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == _show_msg:
                on_show()
                return 0
            if msg == TRAY_CALLBACK_MSG:
                if lparam in (_WM_LBUTTONDBLCLK, _WM_LBUTTONUP):
                    on_show()
                elif lparam == _WM_RBUTTONUP:
                    pt = wintypes.POINT()
                    _user32.GetCursorPos(ctypes.byref(pt))
                    menu = _user32.CreatePopupMenu()
                    _user32.AppendMenuW(menu, 0, _TRAY_MENU_SHOW, "显示窗口")
                    _user32.AppendMenuW(menu, 0, _TRAY_MENU_QUIT, "退出")
                    _user32.SetForegroundWindow(hwnd)
                    chosen = _user32.TrackPopupMenu(
                        menu, _TPM_RETURNCMD | _TPM_RIGHTBUTTON,
                        pt.x, pt.y, 0, hwnd, None)
                    _user32.DestroyMenu(menu)
                    if chosen == _TRAY_MENU_SHOW:
                        on_show()
                    elif chosen == _TRAY_MENU_QUIT:
                        on_quit()
                return 0
            if msg == _WM_DESTROY:
                _user32.PostQuitMessage(0)
                return 0
            return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        proc = _WNDPROC(wndproc)
        hinst = _kernel32.GetModuleHandleW(None)
        cls = _WNDCLASSW()
        cls.style = 0
        cls.lpfnWndProc = proc
        cls.cbClsExtra = 0
        cls.cbWndExtra = 0
        cls.hInstance = hinst
        cls.hIcon = None
        cls.hCursor = None
        cls.hbrBackground = None
        cls.lpszMenuName = None
        cls.lpszClassName = "clipmini_tray"
        if not _user32.RegisterClassW(ctypes.byref(cls)):
            return
        hwnd = _user32.CreateWindowExW(0, "clipmini_tray", "clipmini tray", 0,
                                       0, 0, 0, 0, None, None, hinst, None)
        if not hwnd:
            return
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = _NIF_MESSAGE | _NIF_ICON | _NIF_TIP
        nid.uCallbackMessage = TRAY_CALLBACK_MSG
        nid.hIcon = _make_tray_icon()
        nid.szTip = "Lennycopy"
        if not _shell32.Shell_NotifyIconW(_NIM_ADD, ctypes.byref(nid)):
            _user32.DestroyWindow(hwnd)
            return
        msg = _MSG()
        while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))
        nid.uFlags = 0
        _shell32.Shell_NotifyIconW(_NIM_DELETE, ctypes.byref(nid))
        _user32.DestroyWindow(hwnd)

    def stop_tray_thread():
        """让托盘线程停掉（发 WM_QUIT，它会自己删图标再退出）。"""
        tid = _tray_thread_id
        if tid:
            _user32.PostThreadMessageW(tid, 0x0012, None, None)
else:
    def tray_icon_thread(on_show, on_quit):
        return

    def stop_tray_thread():
        return

    def _ensure_single_instance():
        return False


def set_taskbar_visible(root, visible):
    """贴边时把窗口藏到任务栏外面（只留托盘图标），弹回时再显示出来。

    光靠 overrideredirect(True) 藏不住：Tk 的无边框窗口在 Windows 上还是会
    留一个任务栏按钮。所以直接改窗口的扩展样式：藏起来就加 WS_EX_TOOLWINDOW
    （工具窗口不进任务栏、不进 Alt+Tab），显示就去掉它、加 WS_EX_APPWINDOW，
    再用 SetWindowPos(SWAP_FRAMECHANGED) 让系统重新算一遍。
    只在 Windows 上干活，其他系统直接返回；改样式失败也不报错。"""
    if sys.platform != "win32":
        return
    try:
        hwnd = root.winfo_id()
        ex = _user32.GetWindowLongW(hwnd, _GWL_EXSTYLE)
        if visible:
            ex = (ex & ~_WS_EX_TOOLWINDOW) | _WS_EX_APPWINDOW
        else:
            ex = (ex & ~_WS_EX_APPWINDOW) | _WS_EX_TOOLWINDOW
        _user32.SetWindowLongW(hwnd, _GWL_EXSTYLE, ex)
        _user32.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                             _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER
                             | _SWP_NOACTIVATE | _SWP_FRAMECHANGED)
    except Exception:
        pass



def set_dock_tab_transparent(root, on):
    """贴边时把小标签窗口里 key 色的像素透掉（只留皮卡丘本体）。

    Windows 层叠窗口的 -transparentcolor：窗口里刚好是 key 色的像素
    直接透出桌面，点也点不穿（透明的地方点到的是桌面）。图本身底色就
    是 key 色，脸的边缘向 key 色过渡也几乎是黑的，所以脸边没有亮圈。
    v1.0.29 的药丸就用的这一招；v1.0.30 改回灰色矩形后删了，v1.0.32
    用户说不要背景、只留皮卡丘本体，又请回来了。展开时必须关掉，
    不然主窗口里 key 色的地方也会透。Linux 上这个属性不存在，
    失败就当没这回事（冒烟测试在 Linux 上跑，别让它崩了）。"""
    try:
        root.attributes("-transparentcolor", _TAB_KEY_COLOR if on else "")
    except Exception:
        pass


# ---------------------------------------------------------------- 界面（tkinter，标准库自带）
def preview(text):
    """列表里一行显示用的缩略：只取第一行，太长就截断。
    多行的后面加“（共 N 行）”，不然复制了一大段只看到第一行，
    还以为只记了一行。"""
    lines = text.splitlines() if text else []
    first_line = lines[0].strip() if lines else ""
    if len(first_line) > MAX_PREVIEW_CHARS:
        first_line = first_line[:MAX_PREVIEW_CHARS] + "…"
    if len(lines) > 1:
        first_line += f"（共 {len(lines)} 行）"
    return first_line


def is_new_clip(text, ignore_text, last_text):
    """这段剪贴板文本是不是一次新的、该收录的复制。
    空的不要，自己程序刚写进去的不要，和上次读到的一样的不要。"""
    if not text:
        return False
    if ignore_text is not None and text == ignore_text:
        return False
    return text != last_text


def order_selection(sel_order, current_selection):
    """把当前选中的下标按点选顺序排出来（拼接时用）。
    sel_order 是之前记录的点选顺序，current_selection 是现在选中的下标。
    不在点选记录里的（比如 Shift 框选多出来的）按列表顺序补在后面。"""
    cur = set(current_selection)
    ordered = [i for i in sel_order if i in cur]
    for i in sorted(cur):
        if i not in ordered:
            ordered.append(i)
    return ordered


def parse_geometry(geom):
    """把 "692x540+100+100" 解析成 (宽, 高, x, y)；解析失败时用默认 692x540+0+0。"""
    m = re.match(r"(\d+)x(\d+)(?:([+-]\d+)([+-]\d+))?$", geom or "")
    if not m:
        return 692, 540, 0, 0
    w, h = int(m.group(1)), int(m.group(2))
    x = int(m.group(3)) if m.group(3) else 0
    y = int(m.group(4)) if m.group(4) else 0
    return w, h, x, y


def clamp_geometry_to_screen(geom, sw, sh):
    """把 "692x540+100+100" 夹到屏幕内：展开后窗口必须完整显示，
    不能一半藏在屏幕边缘外面。贴边前窗口可能被拖到半出屏
    （比如右边缘 x=1500，窗口 692 宽，屏只有 1920 宽，右边 272px 在屏外），
    展开时不夹回来，窗口就只露一半。返回夹过的 "宽x高+x+y"。"""
    w, h, x, y = parse_geometry(geom)
    x = max(0, min(x, sw - w))
    y = max(0, min(y, sh - h))
    return f"{w}x{h}+{x}+{y}"


def slide_start_position(edge, tw, th, tx, ty, sw, sh):
    """只动位置滑出时的起点：完整尺寸，藏在贴边的那条屏外。
    返回 (sx, sy)。另一条轴直接就是最终位置，不斜着滑。"""
    if edge == "left":
        return -tw, ty
    if edge == "top":
        return tx, -th
    if edge == "bottom":
        return tx, sh
    return sw, ty  # "right"（默认也是右边）


def dib_to_bmp_bytes(dib):
    """把剪贴板里的 DIB（BITMAPINFOHEADER + 像素）转成 BMP 文件字节。
    只处理 24/32 位 BI_RGB（微信截图就是这种，没压缩、没调色板）。
    解析失败返回 None。"""
    if not dib or len(dib) < 40:
        return None
    try:
        header_size, w, h, planes, bpp, comp = struct.unpack_from("<IiiHHI", dib, 0)
    except struct.error:
        return None
    if header_size < 40 or w <= 0 or h == 0 or bpp not in (24, 32) or comp != 0:
        return None
    height = abs(h)
    row_bytes = ((w * bpp + 31) // 32) * 4
    need = header_size + row_bytes * height
    if len(dib) < need:
        return None
    pixels = dib[header_size:need]
    file_size = 54 + len(pixels)
    file_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    info_header = struct.pack("<IiiHHIIiiII", 40, w, h, 1, bpp, 0,
                              len(pixels), 0, 0, 0, 0)
    return file_header + info_header + pixels


def bmp_to_dib_bytes(bmp):
    """把 BMP 文件字节转回 DIB（去掉前面 14 字节文件头），用来写回剪贴板。"""
    if not bmp or len(bmp) < 54 or bmp[:2] != b"BM":
        return None
    return bmp[14:]


def is_image_entry(text):
    """这条是不是图片剪贴记录（以 “[图片] ” 开头）。"""
    return bool(text) and text.startswith(IMAGE_ENTRY_PREFIX)


def image_path_for_entry(text):
    """图片剪贴记录对应的文件路径（clipmini-images/ 下的 bmp）。"""
    if not is_image_entry(text):
        return None
    name = text[len(IMAGE_ENTRY_PREFIX):].strip()
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    return IMAGE_DIR / name


def save_clipboard_image(dib, now=None):
    """把剪贴板里的图片存成 bmp 文件，返回列表里要记的那条文本；
    存失败返回 None。文件名按时间起，同名加序号。"""
    bmp = dib_to_bmp_bytes(dib)
    if bmp is None:
        return None
    try:
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    for i in range(100):
        name = f"{stamp}.bmp" if i == 0 else f"{stamp}-{i}.bmp"
        path = IMAGE_DIR / name
        if not path.exists():
            break
    else:
        return None
    try:
        path.write_bytes(bmp)
    except OSError:
        return None
    return f"{IMAGE_ENTRY_PREFIX}{name}"


def main():
    # 排错日志：双击后到底有没有跑起来、是不是被单实例拦了，看 exe 旁边
    # 的 clipmini-debug.log 就知道。日志先于单实例检查写——被拦住的那个
    # 进程也会留下一行，不然“文件夹里打不开”和“旧实例在跑”根本分不出来。
    try:
        debug_log(f"启动：{sys.executable}")
    except Exception:
        pass
    # 单实例：已经在跑就把旧窗口弹出来，自己直接退出，不再开第二个窗口。
    if sys.platform == "win32" and _ensure_single_instance():
        try:
            debug_log("已有实例在运行，已通知旧窗口弹出，本进程退出")
        except Exception:
            pass
        return
    import tkinter as tk
    from tkinter import messagebox, ttk

    store = ClipStore()
    note_store = NoteStore()
    # v1.0.39：数据改放 exe 旁边。exe 旁边还没有数据时，把旧版落在临时目录
    # 里的那份搬过来（如果还在的话），升级不丢记录。
    if not DATA_FILE.exists():
        legacy = find_legacy_temp_data()
        if legacy is not None:
            try:
                atomic_write_text(DATA_FILE, legacy.read_text(encoding="utf-8"))
            except OSError:
                pass
    saved, recovered = load_data_file(DATA_FILE, store, note_store)
    hotkey_str = saved.get("hotkey") or HOTKEY_DEFAULT
    if parse_hotkey(hotkey_str) is None:
        hotkey_str = HOTKEY_DEFAULT

    def save_all():
        try:
            save_data_file(DATA_FILE, store, note_store,
                           {"hotkey": app.hotkey_str})
        except OSError:
            pass

    root = tk.Tk()
    root.title("Lennycopy")
    apply_window_icon(root)  # 标题栏 + 任务栏显示真正的应用图标（之前一直没设）
    apply_glass_effect(root)  # v1.0.40：Win11 毛玻璃 + 圆角
    root.geometry("692x540")
    debug_log(f"主窗口已创建，版本 {APP_VERSION}")
    root.attributes("-topmost", True)   # 默认始终置顶，顶栏按钮可关

    # 现代 UI：clam 主题 + 浅色配色，替代默认的灰底立体控件
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    root.configure(bg=UI_BG)
    style.configure("TFrame", background=UI_BG)
    style.configure("Border.TFrame", background=UI_BORDER)
    style.configure("TLabel", background=UI_BG, foreground=UI_FG,
                    font=("Microsoft YaHei", 10))
    style.configure("Muted.TLabel", foreground=UI_MUTED)
    style.configure("Title.TLabel", font=("Microsoft YaHei", 11, "bold"))
    style.configure("TButton", font=("Microsoft YaHei", 10), padding=(12, 6),
                    background=UI_CARD, foreground=UI_FG, borderwidth=1)
    style.map("TButton",
              background=[("active", "#dcdce2"), ("disabled", "#f2f2f7")],
              foreground=[("disabled", "#9aa3af")])
    # 顶栏按钮用紧凑内边距：四个按钮 + 标题要挤进 692px 宽的窗口，
    # 默认内边距 (12, 6) 会把「快捷键：Ctrl+Alt+V」挤到显示不全。
    style.configure("Topbar.TButton", font=("Microsoft YaHei", 10), padding=(4, 2),
                    background=UI_CARD, foreground=UI_FG, borderwidth=1)
    style.map("Topbar.TButton",
              background=[("active", "#dcdce2"), ("disabled", "#f2f2f7")],
              foreground=[("disabled", "#9aa3af")])
    style.configure("Accent.TButton", background=UI_ACCENT, foreground="white",
                    borderwidth=0)
    style.map("Accent.TButton",
              background=[("active", UI_ACCENT_HOVER), ("disabled", "#a9d0ff")],
              foreground=[("disabled", "white")])
    style.configure("FilterActive.TButton", background=UI_ACCENT,
                    foreground="white", borderwidth=0)
    style.map("FilterActive.TButton", background=[("active", UI_ACCENT_HOVER)])
    style.configure("TNotebook", background=UI_BG, borderwidth=0)
    style.configure("TNotebook.Tab", font=("Microsoft YaHei", 10), padding=(16, 7),
                    background="#dcdce2", foreground=UI_FG, borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", UI_CARD), ("active", "#d8d8de")])
    style.configure("TEntry", font=("Microsoft YaHei", 11), padding=5,
                    fieldbackground=UI_CARD, foreground=UI_FG, borderwidth=1)
    style.configure("TCombobox", font=("Microsoft YaHei", 10), padding=4,
                    fieldbackground=UI_CARD, foreground=UI_FG)

    app = type("App", (), {})()
    app.ignore_text = None
    app.last_clip_text = None  # 上一次从剪贴板读到的文本，用来判断是不是新复制
    app.last_image_hash = None  # 上一次收录的图片指纹，同一张截图不重复收
    app.last_open_fail_log = 0.0  # 上次把“剪贴板打不开”记进日志的时间
    app.last_fg_hwnd = None  # 上一次在 clipmini 之外的前台窗口（“粘贴到当前窗口”要贴回它）
    app.hotkey_str = hotkey_str  # 当前全局快捷键（可自定义，默认 Ctrl+Alt+V）
    app.hotkey_thread = None
    app.tray_thread = None

    state = {"clip_filter": None, "note_filter": None, "clip_sel_order": [],
             "editing_note": None}  # 正在改的那条记事（None = 不在改）
    undo_stack = UndoStack()  # v1.0.39：删记事 / 删剪贴板条目的撤回栈，Ctrl+Z 恢复
    displayed = []        # 剪贴板列表框每一行：(文本, 是否置顶)
    displayed_notes = []  # 今日记录列表框每一行：note dict 本身

    dock = {"collapsed": False, "saved_geometry": None, "away_since": None,
            "programmatic": False, "snap_after_id": None, "edge": "right",
            "hover_after_id": None, "animating": False}

    main_frame = ttk.Frame(root)
    main_frame.pack(fill=tk.BOTH, expand=True)

    # -- 贴边吸附：只留一个「日报」小标签 -------------------------------
    # 小标签只在贴边时出现。展开的窗口里没有标签条，内容占满整个窗口：
    # 没有黑边，标签条也不会因为贴边方向变了就挪位置、把内容顶得移位。
    # 贴边以后窗口缩到只剩小标签露在屏幕外，点一下就弹回来。
    # v1.0.31：小标签换成皮卡丘脸图片（64x28，黄底，脸在中间），
    # 不再是“日报”文字。v1.0.32：用户说不要背景只留皮卡丘本体——
    # 图换成抠图版（只有脸，底色是 key 色 #010101），贴边时窗口开
    # -transparentcolor 把 key 色透掉，背景就是桌面。图里没有文字。
    # Label 没有 command，点一下弹回靠下面的 <Button-1> 绑定
    # （v1.0.25 起就是这样，避免 command 和绑定双重触发）。
    tab_frame = tk.Frame(root, bg=TAB_BG)
    tab_pikachu_img = tk.PhotoImage(data=_TAB_PIKACHU_B64)
    tab_btn = tk.Label(tab_frame, image=tab_pikachu_img, bg=TAB_BG,
                       bd=0, highlightthickness=0)
    tab_btn.image = tab_pikachu_img  # 留住引用，别被垃圾回收收掉

    def layout_tab_strip(edge):
        """贴边小标签只在贴边时出现。展开时标签条收起来，内容占满窗口。
        edge 参数留着（贴边方向决定小标签贴哪条边），展开时不用它。"""
        tab_btn.pack_forget()
        tab_frame.pack_forget()
        if dock["collapsed"]:
            # 贴边后小标签就是整个窗口，日报按钮填满它
            tab_frame.config(width=TAB_COLLAPSED_W, height=TAB_COLLAPSED_H)
            tab_frame.pack_propagate(False)
            tab_frame.pack(fill=tk.BOTH, expand=True)
            tab_btn.pack(fill=tk.BOTH, expand=True)
        # 展开：标签条收起来。main_frame 由调用处负责 pack。

    # -- 贴边吸附 -----------------------------------------------------
    def clear_programmatic():
        dock["programmatic"] = False

    def window_is_foreground():
        """本窗口是不是当前前台窗口。
        注意：不能用 focus_displayof() 判断——窗口被别的程序盖住时，
        tkinter 里的焦点还在本窗口的控件上，它一直返回非空，贴边永远触发不了。
        Windows 上直接问系统当前前台窗口的句柄是不是本窗口。"""
        if sys.platform == "win32":
            try:
                return _user32.GetForegroundWindow() == root.winfo_id()
            except Exception:
                return True
        return root.focus_displayof() is not None

    def collapse_to_edge():
        if dock["collapsed"] or dock["animating"]:
            return
        dock["saved_geometry"] = root.geometry()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        edge = nearest_edge(x, y, w, h, sw, sh)
        dock["edge"] = edge
        # 先标 collapsed 再布标签条：贴边后只留皮卡丘一个小标签，＋ 收起来
        dock["collapsed"] = True
        dock["away_since"] = None
        layout_tab_strip(edge)
        tw, th, nx, ny = collapsed_geometry(edge, x, y, w, h, sw, sh)
        main_frame.pack_forget()
        root.title("Lennycopy")
        # 贴边时去掉标题栏：只有这样窗口才能真正窄到 64px，
        # 否则 Windows 标题栏会把它撑到约 130px，变成一整条挡视线的黑边。
        # 先藏起来、改完、再显示，否则 Windows 上不生效；
        # 切换期间用 programmatic 挡住 Map/FocusIn，避免自己把自己弹回来。
        # 小标签只有皮卡丘本体：窗口 key 色透掉，背景就是桌面。
        dock["programmatic"] = True
        root.withdraw()
        root.overrideredirect(True)
        set_taskbar_visible(root, False)  # 贴边前先藏任务栏：窗口还藏着，任务栏不会建按钮；
        # v1.0.23 是 deiconify 之后才改样式，窗口已经显示出来了，任务栏按钮有时撤不掉。
        try:
            root.attributes("-alpha", DOCK_ALPHA)
        except Exception:
            pass
        root.geometry(f"{tw}x{th}+{nx}+{ny}")
        root.deiconify()
        set_dock_tab_transparent(root, True)  # 贴边后透掉 key 色，只留皮卡丘本体
        root.after(200, clear_programmatic)

    def cancel_hover_expand():
        """鼠标离开小标签：取消还没触发的悬停弹出。"""
        if dock["hover_after_id"] is not None:
            root.after_cancel(dock["hover_after_id"])
            dock["hover_after_id"] = None

    def schedule_hover_expand():
        """鼠标移到贴边小标签上：先等一等（路过不触发），再缓出滑出来。"""
        if not dock["collapsed"] or dock["hover_after_id"] is not None:
            return
        dock["hover_after_id"] = root.after(HOVER_DELAY_MS, hover_expand)

    def hover_expand():
        dock["hover_after_id"] = None
        if dock["collapsed"]:
            expand_from_edge()

    def finish_expand_instant():
        """动画失败时的兜底：直接恢复完整窗口，别卡在半路。"""
        dock["collapsed"] = False
        dock["away_since"] = None
        dock["animating"] = False
        dock["programmatic"] = True
        root.withdraw()
        root.overrideredirect(False)
        set_taskbar_visible(root, False)  # v1.0.33：任务栏永远不显示，弹回也不恢复
        try:
            root.attributes("-alpha", 1.0)
        except Exception:
            pass
        set_dock_tab_transparent(root, False)  # 展开了就关透明，主窗口恢复正常
        layout_tab_strip(dock["edge"])  # 小标签收起来
        main_frame.pack(fill=tk.BOTH, expand=True)
        root.title("Lennycopy")
        # 兜底恢复也要夹到屏幕内，不然半出屏的保存位置会原样恢复。
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(clamp_geometry_to_screen(
            dock["saved_geometry"] or "692x540", sw, sh))
        root.deiconify()
        apply_window_icon(root)  # 切换 overrideredirect 会重建窗口，图标要重新设
        apply_glass_effect(root)  # v1.0.40：Win11 毛玻璃 + 圆角
        root.after(200, clear_programmatic)
        root.lift()
        root.focus_force()

    def expand_from_edge():
        """从贴边小标签滑出到完整窗口（约 350ms，缓出曲线），不要一下子弹出来。
        只动位置、不改大小：窗口先瞬间放到完整尺寸、藏在贴边的那条屏外，
        再沿着贴边的方向平移滑进来。改大小每帧都要重新排版、重画全部内容，
        在 Windows 上就是卡的根——匀速、缓出、加帧都救不了；
        只动位置窗口管理器直接搬已经画好的画面，又快又顺。
        标题栏在滑出前就恢复（窗口还在屏外，看不见），滑的过程全程带标题栏，
        结尾不用再开关标题栏，位置不会跳一下。
        动画按实际耗时推进（time.perf_counter），每 16ms 约一帧对齐 60Hz。"""
        if not dock["collapsed"] or dock["animating"]:
            return
        dock["animating"] = True
        dock["collapsed"] = False
        dock["away_since"] = None
        cancel_hover_expand()
        try:
            # 弹回时先恢复不透明
            try:
                root.attributes("-alpha", 1.0)
            except Exception:
                pass
            set_dock_tab_transparent(root, False)  # 展开了就关透明，主窗口恢复正常
            layout_tab_strip(dock["edge"])
            target = dock["saved_geometry"] or "692x540"
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            # 展开后的最终位置必须夹到屏幕内：贴边前窗口可能被拖到半出屏，
            # 不夹回来，窗口就一半露在外面、一半藏在边缘里。
            # 夹好后直接写回 saved_geometry，动画终点和最终位置用同一个。
            target = clamp_geometry_to_screen(target, sw, sh)
            dock["saved_geometry"] = target
            tw, th, tx, ty = parse_geometry(target)
            # 起点：完整尺寸，藏在贴边的那条屏外，只沿贴边的方向滑进来；
            # 另一条轴直接就是最终位置，不斜着滑。
            sx, sy = slide_start_position(dock["edge"], tw, th, tx, ty, sw, sh)
            dock["programmatic"] = True
            main_frame.pack(fill=tk.BOTH, expand=True)
            root.title("Lennycopy")
            # 先把标题栏恢复（窗口藏起来改，改完放到屏外起点再显示）：
            # 标题栏在滑出前就回来，滑的过程全程带标题栏，结尾不用再开关，
            # 位置不会跳一下。改大小/开关标题栏都要先藏起来才生效。
            root.withdraw()
            root.overrideredirect(False)
            set_taskbar_visible(root, False)  # v1.0.33：任务栏永远不显示，弹回也不恢复
            root.geometry(f"{tw}x{th}+{sx}+{sy}")
            root.deiconify()
            apply_window_icon(root)  # 切换 overrideredirect 会重建窗口，图标要重新设
            apply_glass_effect(root)  # v1.0.40：Win11 毛玻璃 + 圆角
            t0 = time.perf_counter()

            def step():
                try:
                    # 按真实耗时算进度：帧晚了也不拖堂，下一帧直接补到该到的位置。
                    elapsed_ms = (time.perf_counter() - t0) * 1000
                    t = min(elapsed_ms / ANIM_DURATION_MS, 1.0)
                    # 缓出（ease-out cubic）：开头快、结尾慢收住。
                    e = 1 - (1 - t) ** 3
                    # 只动位置：宽高全程不变，不重新排版、不重画内容。
                    cx = int(round(sx + (tx - sx) * e))
                    cy = int(round(sy + (ty - sy) * e))
                    dock["programmatic"] = True
                    root.geometry(f"{tw}x{th}+{cx}+{cy}")
                    # 每帧强制重绘：只动位置画起来便宜，窗口管理器直接搬画面。
                    root.update()
                    if t >= 1.0:
                        dock["animating"] = False
                        dock["programmatic"] = True
                        # 标题栏已经在滑出前恢复了，这里不用再开关，直接收尾。
                        root.geometry(target)
                        root.after(200, clear_programmatic)
                        root.lift()
                        root.focus_force()
                        return
                    root.after(ANIM_FRAME_MS, step)
                except Exception:
                    finish_expand_instant()

            root.after(ANIM_FRAME_MS, step)
        except Exception:
            finish_expand_instant()

    def toggle_dock():
        if dock["collapsed"]:
            expand_from_edge()
        else:
            collapse_to_edge()

    def quick_add():
        """点 ＋：弹回窗口，跳到今日记录页，光标进输入框，直接就能记一笔。"""
        expand_from_edge()
        try:
            notebook.select(notes_frame)
            note_input.focus_set()
        except Exception:
            pass

    # 小标签 Label 没有 command；点一下弹回靠下面的 <Button-1> 绑定。
    # toggle_dock 留着备用（点标签展开、点别处贴边是一对操作）。

    def dock_check():
        """每 250ms 看一次：失焦 + 鼠标在窗外满 1.5 秒就贴边。
        窗口收在托盘里（看不见）时不贴边，别把藏起来的窗口又弄出来。
        弹出动画进行中也不贴边，等动画跑完再说。"""
        if dock["collapsed"] or dock["animating"] or root.state() == "iconic":
            dock["away_since"] = None
            return
        if not root.winfo_viewable():
            dock["away_since"] = None
            return
        if window_is_foreground():
            dock["away_since"] = None
            return
        px, py = root.winfo_pointerx(), root.winfo_pointery()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        if x <= px < x + w and y <= py < y + h:
            dock["away_since"] = None
            return
        now = time.monotonic()
        if dock["away_since"] is None:
            dock["away_since"] = now
        elif now - dock["away_since"] >= DOCK_IDLE_SECONDS:
            collapse_to_edge()

    layout_tab_strip("right")

    def snap_if_near_edge():
        dock["snap_after_id"] = None
        if dock["collapsed"] or root.state() in ("iconic", "zoomed"):
            return
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        nx, ny = x, y
        if abs(x) <= SNAP_DIST:
            nx = 0
        elif abs(x + w - sw) <= SNAP_DIST:
            nx = sw - w
        if abs(y) <= SNAP_DIST:
            ny = 0
        elif abs(y + h - sh) <= SNAP_DIST:
            ny = sh - h
        if (nx, ny) != (x, y):
            dock["programmatic"] = True
            root.geometry(f"+{nx}+{ny}")
            root.after(100, clear_programmatic)
        # 拖到哪条边附近，下次贴边就贴那条边（只记方向，不挪标签条——
        # 展开的窗口里已经没有标签条了，不会再把内容顶得移位）。
        edge = nearest_edge(root.winfo_rootx(), root.winfo_rooty(),
                            root.winfo_width(), root.winfo_height(), sw, sh)
        if edge != dock["edge"]:
            dock["edge"] = edge

    def on_configure(event):
        # 拖窗口时 Configure 会连续触发，等停下 300ms 再吸边，避免拖动中途乱跳
        if event.widget is not root or dock["collapsed"] or dock["programmatic"]:
            return
        if dock["snap_after_id"] is not None:
            root.after_cancel(dock["snap_after_id"])
        dock["snap_after_id"] = root.after(300, snap_if_near_edge)

    # -- 顶栏 ---------------------------------------------------------
    def toggle_topmost():
        on = not root.attributes("-topmost")
        root.attributes("-topmost", on)
        topmost_btn.config(text="窗口置顶：开" if on else "窗口置顶：关")

    def toggle_autostart():
        """点一下开/关开机自启（写注册表 Run 键），改完把按钮文字同步。"""
        target = not is_autostart_enabled()
        if set_autostart(target):
            autostart_btn.config(text="开机自启：开" if target else "开机自启：关")
            status.config(text="开机自启已开" if target else "开机自启已关")
        else:
            status.config(text="开机自启改不了（注册表写不进去）")

    def start_hotkey_thread(hotkey):
        """按给定的快捷键起一个后台线程等按键。返回 True/False（注册不上就是被占了）。"""
        parsed = parse_hotkey(hotkey)
        if parsed is None:
            return False
        if sys.platform != "win32":
            return False
        mods, vk = parsed
        t = threading.Thread(target=hotkey_loop, args=(toggle_window, mods, vk),
                             daemon=True)
        t.start()
        app.hotkey_thread = t
        # 注册在线程里立刻发生；等 200ms，看线程还活着没有——
        # 活着就是注册上了，死了就是被别的程序占了。
        time.sleep(0.2)
        return t.is_alive()

    def restart_hotkey(new_hotkey):
        """换快捷键：先停旧线程，再起新的。成功返回 True。"""
        if sys.platform != "win32":
            return False
        stop_hotkey_thread()
        if app.hotkey_thread is not None:
            app.hotkey_thread.join(timeout=1.0)
        ok = start_hotkey_thread(new_hotkey)
        if ok:
            app.hotkey_str = new_hotkey
            save_all()
        return ok

    def open_hotkey_popup():
        """改快捷键的小窗口：点进去，按下新的组合，保存。"""
        popup = tk.Toplevel(root)
        popup.title("改快捷键")
        popup.geometry("380x150")
        popup.resizable(False, False)
        popup.transient(root)
        popup.grab_set()
        pending = {"combo": None}
        ttk.Label(popup, text="按下新的快捷键组合（至少一个修饰键 + 字母/数字/F1–F12）",
                  style="Muted.TLabel").pack(padx=16, pady=(14, 6))
        entry = ttk.Entry(popup, font=("Microsoft YaHei", 12), justify="center")
        entry.pack(fill=tk.X, padx=16)
        entry.insert(0, format_hotkey(*parse_hotkey(app.hotkey_str)))
        entry.focus_set()

        def on_key(event):
            combo = capture_event_to_hotkey(event)
            if combo is None:
                return "break"
            pending["combo"] = combo
            entry.delete(0, tk.END)
            entry.insert(0, format_hotkey(*combo))
            return "break"

        def do_save():
            combo = pending["combo"]
            if combo is None:
                messagebox.showinfo("提示", "先按下新的快捷键组合。", parent=popup)
                return
            new_str = hotkey_to_string(*combo)
            if restart_hotkey(new_str):
                hotkey_btn.config(text=f"{format_hotkey(*combo)}")
                status.config(text=f"快捷键已改成 {format_hotkey(*combo)}")
                popup.destroy()
            else:
                messagebox.showwarning(
                    "改不了", "这个快捷键被别的程序占了，换一个试试。", parent=popup)

        entry.bind("<KeyPress>", on_key)
        popup.bind("<Return>", lambda e: do_save())
        popup.bind("<Escape>", lambda e: popup.destroy())
        btn_row = ttk.Frame(popup)
        btn_row.pack(pady=14)
        ttk.Button(btn_row, text="保存", command=do_save,
                   style="Accent.TButton").pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_row, text="取消",
                   command=popup.destroy).pack(side=tk.LEFT, padx=6)

    topbar = ttk.Frame(main_frame)
    topbar.pack(fill=tk.X, padx=12, pady=(10, 0))
    ttk.Label(topbar, text="Lennycopy", style="Title.TLabel").pack(side=tk.LEFT)
    # 顶栏显示版本号（v1.0.41）：一眼就能确认跑的是哪个版本，省得新版旧版分不清。
    ttk.Label(topbar, text=f"v{APP_VERSION}", style="Muted.TLabel").pack(
        side=tk.LEFT, padx=(6, 0))
    quick_add_btn = ttk.Button(topbar, text="＋ 记一笔", command=quick_add)
    quick_add_btn.pack(side=tk.RIGHT, padx=(0, 6))
    quit_btn = ttk.Button(topbar, text="退出", command=lambda: do_quit(),
                          style="Topbar.TButton")
    quit_btn.pack(side=tk.RIGHT)
    topmost_btn = ttk.Button(topbar, text="窗口置顶：开", command=toggle_topmost,
                             style="Topbar.TButton")
    topmost_btn.pack(side=tk.RIGHT, padx=(0, 6))
    autostart_btn = ttk.Button(
        topbar, text="开机自启：开" if is_autostart_enabled() else "开机自启：关",
        command=toggle_autostart, style="Topbar.TButton")
    autostart_btn.pack(side=tk.RIGHT, padx=(0, 6))
    hotkey_btn = ttk.Button(
        topbar, text=f"{format_hotkey(*parse_hotkey(app.hotkey_str))}",
        command=open_hotkey_popup, style="Topbar.TButton")
    hotkey_btn.pack(side=tk.RIGHT, padx=(0, 6))
    ttk.Separator(main_frame, orient="horizontal").pack(fill=tk.X, padx=12, pady=(8, 0))

    notebook = ttk.Notebook(main_frame)
    notebook.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
    notes_frame = ttk.Frame(notebook)
    clips_frame = ttk.Frame(notebook)
    notebook.add(notes_frame, text="今日记录")
    notebook.add(clips_frame, text="剪贴板")

    status = ttk.Label(main_frame, text="", style="Muted.TLabel", anchor=tk.W)
    status.pack(fill=tk.X, padx=12, pady=(0, 10))

    # -- 通用小部件：带细边框的白底列表 ---------------------------------
    def bordered_listbox(parent):
        """白底列表 + 1px 细边框，比默认的灰底立体边框干净。
        字号 12，行比以前高一点，不挤。"""
        wrap = ttk.Frame(parent, style="Border.TFrame")
        lb = tk.Listbox(wrap, selectmode=tk.EXTENDED, font=("Microsoft YaHei", 12),
                        bg=UI_CARD, fg=UI_FG, selectbackground=UI_ACCENT,
                        selectforeground="white", relief="flat", bd=0,
                        highlightthickness=0, activestyle="none")
        lb.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        return wrap, lb

    def stripe_listbox(lb):
        """斑马纹：奇数行浅灰、偶数行白，行和行分得清，
        不再是一堵密密麻麻的字墙。选中行的蓝色不受影响。"""
        for i in range(lb.size()):
            lb.itemconfigure(i, background=UI_BG if i % 2 else UI_CARD)

    # -- 通用小部件：标签筛选行 ---------------------------------------
    def rebuild_filter_row(frame, tags, current, on_click):
        for widget in frame.winfo_children():
            widget.destroy()
        ttk.Button(frame, text="全部",
                   style="FilterActive.TButton" if not current else "TButton",
                   command=lambda: on_click(None)).pack(side=tk.LEFT, padx=(0, 4))
        for tag in tags:
            ttk.Button(frame, text=tag,
                       style="FilterActive.TButton" if current == tag else "TButton",
                       command=lambda t=tag: on_click(t)).pack(side=tk.LEFT, padx=(0, 4))

    # -- 今日记录 -----------------------------------------------------
    def refresh_notes():
        displayed_notes.clear()
        notes_listbox.delete(0, tk.END)
        items = note_store.today()
        if state["note_filter"]:
            items = filter_by_tag(items, state["note_filter"])
        for note in items:
            displayed_notes.append(note)
            tags = note.get("tags", [])
            tag_txt = ("  【" + "、".join(tags) + "】") if tags else ""
            notes_listbox.insert(tk.END, f"{preview(note.get('text', ''))}{tag_txt}")
        stripe_listbox(notes_listbox)
        rebuild_filter_row(note_filter_row, note_store.all_tags(today_only=True),
                           state["note_filter"], on_note_filter_click)
        save_all()
        update_undo_buttons()

    def on_note_filter_click(tag):
        state["note_filter"] = None if state["note_filter"] == tag else tag
        refresh_notes()

    def do_add_note():
        text = note_input.get("1.0", "end-1c")
        if not text.strip():
            return
        # 正在改一条旧记事：把改好的内容存回那条（时间、标签不动），
        # 不再新记一条；改完回到正常记一笔的状态。
        if state["editing_note"] is not None:
            note_store.update_text(state["editing_note"], text)
            state["editing_note"] = None
            add_note_btn.config(text="记一笔")
            note_input.delete("1.0", tk.END)
            refresh_notes()
            status.config(text="已保存修改")
            return
        # 新记：输入框里的内容按行拆，每行非空的记一条
        #（直接粘贴一段内容时用得上，一行就是一条日报里的行）。
        lines = split_note_input(text)
        for line in lines:
            note_store.add(line)
        note_input.delete("1.0", tk.END)
        refresh_notes()
        status.config(text=f"已记 {len(lines)} 笔" if len(lines) > 1 else "已记一笔")

    def on_note_input_return(event):
        """输入框里按回车：记一笔，不换行（返回 "break" 拦住默认换行）；
        Shift+回车才换行。"""
        do_add_note()
        return "break"

    def start_edit_note(event=None):
        """双击一条记事（或点“编辑”）：把它的内容装进上面输入框里改，
        “记一笔”按钮变成“保存修改”，改完按回车或点按钮就存回去。
        时间、标签都保留，不用删了重记。"""
        sel = notes_listbox.curselection()
        if not sel:
            messagebox.showinfo("提示", "先在今日记录里点一条，再点编辑。")
            return
        note = displayed_notes[sel[0]]
        state["editing_note"] = note
        note_input.delete("1.0", tk.END)
        note_input.insert("1.0", note.get("text", ""))
        add_note_btn.config(text="保存修改")
        note_input.focus_set()
        note_input.tag_add("sel", "1.0", "end-1c")
        status.config(text="正在改这条：改完按回车或点“保存修改”，按 Esc 取消")

    def cancel_edit_note(event=None):
        """Esc：不改了，输入框清空，按钮变回“记一笔”。"""
        if state["editing_note"] is None:
            return
        state["editing_note"] = None
        note_input.delete("1.0", tk.END)
        add_note_btn.config(text="记一笔")
        status.config(text="已取消修改")

    def do_delete_notes():
        sel = [displayed_notes[i] for i in notes_listbox.curselection()]
        if not sel:
            status.config(text="先在今日记录里选一条，再点删除。")
            return
        # 删之前先把整份记事压进撤回栈：删错了 Ctrl+Z 一次全回来。
        undo_stack.push("notes", snapshot_notes(note_store))
        for note in sel:
            note_store.remove(note)
        refresh_notes()
        status.config(text=f"已删除 {len(sel)} 条，按 Ctrl+Z 可撤回")

    def do_tag_notes():
        tag = note_tag_entry.get().strip()
        if not tag:
            messagebox.showinfo("提示", "先输入一个标签，比如：工作、客户、待办。")
            return
        sel = [displayed_notes[i] for i in notes_listbox.curselection()]
        if not sel:
            messagebox.showinfo("提示", "先在今日记录里选一条或多条，再点打标签。")
            return
        for note in sel:
            note_store.add_tag(note, tag)
        refresh_notes()
        status.config(text=f"已给 {len(sel)} 条记事打上标签【{tag}】")

    def delete_one_note(index):
        """右键“删除这条”：只删光标下那一条，不管列表里多选了几条。
        删之前先压快照，删错了 Ctrl+Z 能回来。"""
        if index is None or index < 0 or index >= len(displayed_notes):
            return
        note = displayed_notes[index]
        if not any(n is note for n in note_store.notes):
            return
        undo_stack.push("notes", snapshot_notes(note_store))
        note_store.remove(note)
        refresh_notes()
        status.config(text="已删除 1 条，按 Ctrl+Z 可撤回")

    def delete_one_clip(index):
        """右键“删除这条”：只删光标下那一条，不管列表里多选了几条。"""
        if index is None or index < 0 or index >= len(displayed):
            return
        undo_stack.push("clips", snapshot_clips(store))
        delete_clip_at(store, displayed, index)
        refresh()
        status.config(text="已删除 1 条，按 Ctrl+Z 可撤回")

    def update_undo_buttons():
        """撤回按钮：栈里有东西才能点，没东西就灰掉，别让用户白点。"""
        state_ = "normal" if len(undo_stack) else "disabled"
        for btn in (note_undo_btn, clip_undo_btn):
            btn.config(state=state_)

    def do_undo(event=None):
        """Ctrl+Z / 点“↩ 撤回”：把最近一次删除恢复回来。
        光标在输入框里时别动删除栈——那时候 Ctrl+Z 是输入框自己的撤回
        （note_input 开了 undo=True，打字打错了按 Ctrl+Z 只撤回打字）。
        快照是删之前那一刻的整份数据，删多条也是一次全恢复。"""
        focus = root.focus_get()
        if isinstance(focus, tk.Text):
            return None  # 让 Text 自带的撤回处理，这里不碰删除栈
        item = undo_stack.pop()
        if item is None:
            status.config(text="没有可撤回的操作")
            return "break"
        kind, snapshot = item
        if kind == "notes":
            restore_notes(note_store, snapshot)
            refresh_notes()
        else:
            restore_clips(store, snapshot)
            refresh()
        update_undo_buttons()
        status.config(text="已撤回删除")
        return "break"

    def do_report():
        today = note_store.today()
        if not today:
            messagebox.showinfo("提示", "今天还没记任何事，先记一笔再生成日报。")
            return
        date_str = datetime.now().strftime("%Y-%m-%d")
        report = build_report(date_str, today)
        win = tk.Toplevel(root)
        win.title("今日日报")
        win.geometry("560x420")
        win.transient(root)
        win.configure(bg=UI_BG)
        # 注意：按钮行和提示行必须先 pack（side=BOTTOM），否则 Text
        #（默认 24 行）会占满整个 420px 窗口，按钮会被挤到 0 高度看不见。
        msg = ttk.Label(win, text="", style="Muted.TLabel", anchor=tk.W)
        msg.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=(0, 10))
        btns = ttk.Frame(win)
        btns.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=(0, 4))
        text = tk.Text(win, font=("Microsoft YaHei", 11), wrap=tk.WORD, height=12,
                       bg=UI_CARD, fg=UI_FG, relief="flat", bd=0,
                       highlightthickness=1, highlightbackground=UI_BORDER)
        text.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)
        text.insert(tk.END, report)

        def copy_report():
            app.ignore_text = report
            if write_clipboard_text(report):
                msg.config(text="已复制日报到剪贴板")
            else:
                msg.config(text="复制失败（当前系统不支持写剪贴板）")

        def save_report():
            path = report_path(date_str)
            try:
                path.write_text(report, encoding="utf-8")
                msg.config(text=f"已保存：{path}")
            except OSError as exc:
                msg.config(text=f"保存失败：{exc}")

        ttk.Button(btns, text="复制日报", style="Accent.TButton",
                   command=copy_report).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btns, text="保存为 txt",
                   command=save_report).pack(side=tk.LEFT)

    # -- 剪贴板 -------------------------------------------------------
    def refresh():
        displayed.clear()
        state["clip_sel_order"] = []  # 列表重建后选中就没了，点选顺序也清掉
        listbox.delete(0, tk.END)
        items = store.all_items()
        if state["clip_filter"]:
            items = [(t, p) for t, p in items if state["clip_filter"] in store.tags_for(t)]
        for text, pinned in items:
            displayed.append((text, pinned))
            mark = "📌 " if pinned else "　 "
            tags = store.tags_for(text)
            tag_txt = ("  【" + "、".join(tags) + "】") if tags else ""
            listbox.insert(tk.END, mark + preview(text) + tag_txt)
        stripe_listbox(listbox)
        extra = f" · 筛选：{state['clip_filter']}" if state["clip_filter"] else ""
        status.config(text=f"置顶 {len(store.pinned)} 条 · 历史 {len(store.history)} 条{extra}")
        rebuild_filter_row(clip_filter_row, store.all_clip_tags(),
                           state["clip_filter"], on_clip_filter_click)
        save_all()
        update_undo_buttons()

    def on_clip_filter_click(tag):
        state["clip_filter"] = None if state["clip_filter"] == tag else tag
        refresh()

    def on_clip_select(event=None):
        """记录点选顺序：拼接时按你点的顺序排，而不是按列表顺序。"""
        cur = set(listbox.curselection())
        state["clip_sel_order"] = [i for i in state["clip_sel_order"] if i in cur]
        for i in sorted(cur):
            if i not in state["clip_sel_order"]:
                state["clip_sel_order"].append(i)

    def selected_texts():
        """选中的条目，按你点的顺序排（拼接时就按这个顺序拼）。"""
        order = order_selection(state["clip_sel_order"], listbox.curselection())
        return [displayed[i][0] for i in order if i < len(displayed)]

    def copy_back(event=None):
        """把选中的第一条放回剪贴板。成功返回 True，失败返回 False。
        （双击 / 回车调它：只复制，不粘贴，窗口也不藏；“粘贴到当前窗口”
        按钮调它，成功了才继续往当前窗口里粘贴。）"""
        texts = selected_texts()
        if not texts:
            return False
        first = texts[0]
        if is_image_entry(first):
            # 图片条目：把图片文件再复制回剪贴板（能直接粘贴到微信/聊天框）
            path = image_path_for_entry(first)
            dib = None
            if path is not None:
                try:
                    dib = bmp_to_dib_bytes(path.read_bytes())
                except OSError:
                    dib = None
            if dib and write_clipboard_dib(dib):
                app.last_image_hash = hashlib.md5(dib).hexdigest()
                status.config(text="图片已复制回剪贴板")
                return True
            status.config(text="图片文件找不到了，复制不了")
            return False
        app.ignore_text = first
        write_clipboard_text(first)
        status.config(text="已复制回剪贴板")
        return True

    def _send_ctrl_v():
        """模拟按一下 Ctrl+V（给“粘贴到当前窗口”按钮用）。只在 Windows 上干活，
        别的平台直接返回。"""
        if sys.platform != "win32":
            return
        try:
            _user32.keybd_event(0x11, 0, 0, 0)       # Ctrl 按下
            _user32.keybd_event(0x56, 0, 0, 0)       # V 按下
            # V 按下和抬起之间留 30 毫秒：有些程序（比如 Electron 做的飞书）
            # 按键太快会漏掉，什么都没贴上。
            time.sleep(0.03)
            _user32.keybd_event(0x56, 0, 0x0002, 0)  # V 抬起
            _user32.keybd_event(0x11, 0, 0x0002, 0)  # Ctrl 抬起
        except Exception:
            pass

    def _paste_after_focus(target, tries):
        """等焦点真的切到目标窗口再按 Ctrl+V（每 100 毫秒查一次，最多等 1 秒）。
        之前是固定等 150 毫秒就按键：飞书这种 Electron 应用恢复焦点比较慢，
        按键可能落在半空——什么都没贴上，窗口还藏起来了，
        看着就像程序自己退出了。
        等不到焦点就把窗口叫回来，告诉用户手动按 Ctrl+V（内容已经在剪贴板里）。"""
        try:
            fg = _user32.GetForegroundWindow()
        except Exception:
            fg = None
        if fg == target:
            _send_ctrl_v()
            status.config(text="已粘贴到刚才的窗口")
            return
        if tries >= 10:
            show_window()
            status.config(text="没能切回刚才的窗口，已复制，按 Ctrl+V 粘贴")
            return
        try:
            _user32.SetForegroundWindow(target)
        except Exception:
            pass
        root.after(100, lambda: _paste_after_focus(target, tries + 1))

    def paste_to_foreground(event=None):
        """“粘贴到当前窗口”按钮：把选中的那条直接粘贴到你刚才打开的窗口
        （比如微信聊天框）里，不用你再手动按 Ctrl+V。
        做法：先把内容放回剪贴板 → 把焦点还给刚才的窗口（趁我们还是
        前台窗口、刚收到这次点击，这时候最容易成功）→ 藏起 clipmini
        → 等焦点真的切过去再模拟按一下 Ctrl+V。
        如果不知道刚才的窗口是哪个（比如不是用快捷键呼出的），
        就只复制到剪贴板，等你自己按 Ctrl+V。"""
        if not selected_texts():
            return
        if not copy_back():
            return
        target = getattr(app, "last_fg_hwnd", None)
        if sys.platform == "win32" and target:
            try:
                _user32.SetForegroundWindow(target)
            except Exception:
                pass
            root.withdraw()
            status.config(text="正在粘贴到刚才的窗口…")
            root.after(100, lambda: _paste_after_focus(target, 0))

    def on_clip_double_click(event):
        """双击一条：只把它复制回剪贴板，不粘贴，窗口也不藏，
        由你自己到目标窗口按 Ctrl+V 粘贴。
        （v1.0.38：v1.0.37 的单击粘贴在用户机器上贴不出去，只剩复制，
        还把窗口藏了，体验差；改回单击只选中，双击只复制。）
        点在空白处（没有条目的地方）不复制；先把点到的那行选上，
        再复制，复制读的就是当前选中。"""
        idx = listbox.nearest(event.y)
        box = listbox.bbox(idx)
        if box is None or not (box[1] <= event.y < box[1] + box[3]):
            return
        listbox.selection_clear(0, tk.END)
        listbox.selection_set(idx)
        listbox.activate(idx)
        copy_back()

    def do_pin():
        texts = selected_texts()
        if not texts:
            messagebox.showinfo("提示", "先在列表里点一条，再点置顶。")
            return
        store.toggle_pin(texts[0])
        refresh()

    def do_join():
        texts = selected_texts()
        if len(texts) < 2:
            messagebox.showinfo("提示", "拼接要选两条以上：按住 Ctrl 点选要拼的条目。")
            return
        if any(is_image_entry(t) for t in texts):
            messagebox.showinfo("提示", "选中的图片不能拼进文字里：只选文字条目再拼接。")
            return
        new_text = store.join(texts, SEPARATORS[sep_var.get()])
        app.ignore_text = new_text
        write_clipboard_text(new_text)
        refresh()
        status.config(text=f"已拼接成 1 条，放在最上面，也复制好了（{len(texts)} 条 → 1 条，按你点的顺序）")

    def do_delete():
        texts = selected_texts()
        if not texts:
            return
        # 删之前先把整份剪贴板数据压进撤回栈：删错了 Ctrl+Z 一次全回来。
        undo_stack.push("clips", snapshot_clips(store))
        for t in texts:
            store.remove(t)
        refresh()
        status.config(text=f"已删除 {len(texts)} 条，按 Ctrl+Z 可撤回")

    def do_tag_clips():
        tag = clip_tag_entry.get().strip()
        if not tag:
            messagebox.showinfo("提示", "先输入一个标签，比如：工作、客户、待办。")
            return
        texts = selected_texts()
        if not texts:
            messagebox.showinfo("提示", "先在列表里选一条或多条，再点打标签。")
            return
        for t in texts:
            store.add_tag(t, tag)
        refresh()
        status.config(text=f"已给 {len(texts)} 条打上标签【{tag}】")

    # -- 今日记录页的控件 ---------------------------------------------
    note_row = ttk.Frame(notes_frame)
    note_row.pack(fill=tk.X, padx=12, pady=(10, 4))
    # v1.0.34：输入框从单行 Entry 换成多行 Text——用户要直接粘贴一段内容
    # 进来，单行框粘贴多行会被截断。回车记一笔，Shift+回车换行。
    # v1.0.39：undo=True，输入框里打错字按 Ctrl+Z 只撤回打字，不动删除栈。
    note_input = tk.Text(note_row, font=("Microsoft YaHei", 11), wrap=tk.WORD,
                         height=3, undo=True)
    note_input.pack(side=tk.LEFT, fill=tk.X, expand=True)
    add_note_btn = ttk.Button(note_row, text="记一笔", style="Accent.TButton",
                              command=do_add_note)
    add_note_btn.pack(side=tk.LEFT, padx=(8, 0))
    note_input.bind("<Escape>", cancel_edit_note)
    ttk.Label(notes_frame, text="可直接粘贴多行内容，每行记一条；回车记一笔，Shift+回车换行；Delete 删选中，右键只删一条，Ctrl+Z 撤回",
              style="Muted.TLabel").pack(fill=tk.X, padx=12, pady=(0, 2))

    notes_wrap, notes_listbox = bordered_listbox(notes_frame)
    notes_wrap.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)
    notes_listbox.bind("<Double-Button-1>", start_edit_note)

    note_btns = ttk.Frame(notes_frame)
    note_btns.pack(fill=tk.X, padx=12, pady=4)
    ttk.Button(note_btns, text="✏️ 编辑",
               command=start_edit_note).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Button(note_btns, text="删除选中",
               command=do_delete_notes).pack(side=tk.LEFT, padx=(0, 6))
    # v1.0.39：撤回按钮（删错了点一下就回来；栈空时灰掉）。
    note_undo_btn = ttk.Button(note_btns, text="↩ 撤回",
                               command=do_undo, state="disabled")
    note_undo_btn.pack(side=tk.LEFT, padx=(0, 6))
    ttk.Button(note_btns, text="生成今日日报", style="Accent.TButton",
               command=do_report).pack(side=tk.LEFT)

    note_tag_row = ttk.Frame(notes_frame)
    note_tag_row.pack(fill=tk.X, padx=12, pady=4)
    ttk.Label(note_tag_row, text="标签：").pack(side=tk.LEFT)
    note_tag_entry = ttk.Entry(note_tag_row, width=12)
    note_tag_entry.pack(side=tk.LEFT)
    ttk.Button(note_tag_row, text="打标签",
               command=do_tag_notes).pack(side=tk.LEFT, padx=(8, 0))
    ttk.Label(note_tag_row, text="打标签会给选中的全部条目加上",
              style="Muted.TLabel").pack(side=tk.LEFT, padx=(8, 0))

    note_filter_row = ttk.Frame(notes_frame)
    note_filter_row.pack(fill=tk.X, padx=12, pady=(0, 6))

    # -- 剪贴板页的控件 -----------------------------------------------
    clip_top = ttk.Frame(clips_frame)
    clip_top.pack(fill=tk.X, padx=12, pady=(10, 4))
    ttk.Label(clip_top, text="复制后自动记录 · 双击一条复制到剪贴板（再自己按 Ctrl+V 粘贴） · 单击选中 · Ctrl+单击多选（置顶 / 拼接 / 打标签） · Delete 删选中，右键只删一条，Ctrl+Z 撤回",
              style="Muted.TLabel").pack(side=tk.LEFT)

    clip_wrap, listbox = bordered_listbox(clips_frame)
    clip_wrap.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

    sep_var = tk.StringVar(value="换行")

    btns = ttk.Frame(clips_frame)
    btns.pack(fill=tk.X, padx=12, pady=4)
    ttk.Button(btns, text="📌 置顶 / 取消置顶",
               command=do_pin).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Button(btns, text="⧉ 拼接选中项", style="Accent.TButton",
               command=do_join).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Button(btns, text="粘贴到当前窗口",
               command=paste_to_foreground).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Label(btns, text="分隔符：").pack(side=tk.LEFT)
    ttk.Combobox(btns, textvariable=sep_var, values=list(SEPARATORS.keys()),
                 state="readonly", width=8).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Button(btns, text="删除",
               command=do_delete).pack(side=tk.LEFT, padx=(0, 6))
    # v1.0.39：撤回按钮（删错了点一下就回来；栈空时灰掉）。
    clip_undo_btn = ttk.Button(btns, text="↩ 撤回",
                               command=do_undo, state="disabled")
    clip_undo_btn.pack(side=tk.LEFT)

    clip_tag_row = ttk.Frame(clips_frame)
    clip_tag_row.pack(fill=tk.X, padx=12, pady=4)
    ttk.Label(clip_tag_row, text="标签：").pack(side=tk.LEFT)
    clip_tag_entry = ttk.Entry(clip_tag_row, width=12)
    clip_tag_entry.pack(side=tk.LEFT)
    ttk.Button(clip_tag_row, text="打标签",
               command=do_tag_clips).pack(side=tk.LEFT, padx=(8, 0))

    clip_filter_row = ttk.Frame(clips_frame)
    clip_filter_row.pack(fill=tk.X, padx=12, pady=(0, 6))

    # -- 绑定 ---------------------------------------------------------
    # 单击只选中（Listbox 默认行为，不绑额外处理，不粘贴、不藏窗口）；
    # Ctrl/Shift+单击是多选，留给置顶 / 拼接 / 打标签。
    # 双击 / 回车 = 只复制回剪贴板，窗口不藏，由用户自己按 Ctrl+V 粘贴
    # （v1.0.38）。想直接粘贴就点“粘贴到当前窗口”按钮。
    listbox.bind("<Double-Button-1>", on_clip_double_click)
    listbox.bind("<Return>", copy_back)
    listbox.bind("<<ListboxSelect>>", on_clip_select)
    note_input.bind("<Return>", on_note_input_return)

    # v1.0.39：Delete 键删选中；右键只删光标下那一条（不管多选了几条）；
    # Ctrl+Z 撤回最近一次删除（光标在输入框里时是输入框自己的打字撤回）。
    notes_listbox.bind("<Delete>", lambda e: do_delete_notes())
    listbox.bind("<Delete>", lambda e: do_delete())
    root.bind("<Control-z>", do_undo)

    notes_menu = tk.Menu(root, tearoff=0)
    notes_menu.add_command(label="删除这条",
                           command=lambda: delete_one_note(state.get("notes_rclick")))
    clips_menu = tk.Menu(root, tearoff=0)
    clips_menu.add_command(label="删除这条",
                           command=lambda: delete_one_clip(state.get("clips_rclick")))

    def on_notes_right_click(event):
        idx = notes_listbox.nearest(event.y)
        if idx < 0 or idx >= notes_listbox.size():
            return
        state["notes_rclick"] = idx
        notes_listbox.selection_clear(0, tk.END)
        notes_listbox.selection_set(idx)
        notes_menu.tk_popup(event.x_root, event.y_root)

    def on_clips_right_click(event):
        idx = listbox.nearest(event.y)
        if idx < 0 or idx >= listbox.size():
            return
        state["clips_rclick"] = idx
        listbox.selection_clear(0, tk.END)
        listbox.selection_set(idx)
        clips_menu.tk_popup(event.x_root, event.y_root)

    notes_listbox.bind("<Button-3>", on_notes_right_click)
    listbox.bind("<Button-3>", on_clips_right_click)

    for widget in (tab_frame, tab_btn):
        widget.bind("<Enter>", lambda e: schedule_hover_expand())
        # 点一下小标签也弹出来：悬停 350ms 才弹容易误触，但点一下是明确的动作。
        widget.bind("<Button-1>", lambda e: expand_from_edge())
    # 鼠标离开整个窗口：取消还没触发的悬停弹出
    root.bind("<Leave>", lambda e: cancel_hover_expand())
    # 注意：不要再绑 <FocusIn>/<Map> 自动弹回——v1.0.24 之前就是这么绑的，
    # 贴边的窗口拿到焦点（Alt+Tab 切到它、别的窗口关掉后焦点落回来、窗口
    # 被重新显示）就会自己弹出来，用户什么都没干，窗口却“随时自己弹出”。
    # 弹回只认明确的动作：点小标签、悬停 350ms、快捷键、托盘。
    root.bind("<Configure>", on_configure)

    # -- 后台监听剪贴板 -------------------------------------------------
    def poll():
        # 不管中间哪一步出什么错，都要把下一次 poll 约好，
        # 否则剪贴板监听和贴边检查会一起停掉。
        try:
            # 记一下“刚才在用哪个窗口”：只要前台窗口不是 clipmini 自己，
            # 就记下来。双击粘贴的时候要把焦点还给它，再模拟 Ctrl+V。
            if sys.platform == "win32":
                try:
                    fg = _user32.GetForegroundWindow()
                    if fg and fg != root.winfo_id():
                        app.last_fg_hwnd = fg
                except Exception:
                    pass
            # 直接读剪贴板、跟上次读到的比：不依赖剪贴板序号，
            # 序号那套在个别机器上可能一直不变，导致永远收不到。
            text = read_clipboard_text()
            if text is None:
                # 剪贴板正被别的程序占用，打不开：下次再试。
                # 只记第一次和每隔 10 秒一次，免得日志被刷爆。
                now = time.monotonic()
                if now - app.last_open_fail_log > 10:
                    app.last_open_fail_log = now
                    debug_log("剪贴板打不开（正被别的程序占用），下次重试")
            elif text:
                new = is_new_clip(text, app.ignore_text, app.last_clip_text)
                app.last_clip_text = text
                app.last_image_hash = None  # 剪贴板换成文本了，图片指纹清掉
                if text == app.ignore_text:
                    app.ignore_text = None  # 是我们自己刚写进去的，不收录
                elif new:
                    if store.add(text):
                        refresh()
                        status.config(text=f"剪贴板已记录：{preview(text)}")
                        debug_log(f"收到剪贴板（{len(text)} 字）：{preview(text)}")
            else:
                # 剪贴板里没有文本：可能是微信截图（图片）——
                # 截图进剪贴板是位图格式，不是文本，只读文本的程序收不到。
                app.last_clip_text = ""
                dib = read_clipboard_dib()
                if dib:
                    h = hashlib.md5(dib).hexdigest()
                    if h != app.last_image_hash:
                        app.last_image_hash = h
                        entry = save_clipboard_image(dib)
                        if entry and store.add(entry):
                            refresh()
                            status.config(text=f"剪贴板已记录图片：{entry}")
                            debug_log(f"收到剪贴板图片：{entry}")
            dock_check()
        except Exception:
            pass
        finally:
            root.after(250, poll)

    def show_window():
        root.after(0, lambda: (root.deiconify(), expand_from_edge(), root.lift(), root.focus_force()))

    def toggle_window():
        """快捷键开关窗口：按一次出来，再按一次藏起来。
        展开着就藏到托盘（和点 X 一个效果）；藏着、贴边或最小化就弹出来。
        快捷键线程里调进来，切回主线程再动窗口（Tk 不是线程安全的）。
        注意：粘贴失败兜底（_paste_after_focus）调的还是 show_window，
        那里只要“出来”，不能跟着开关——别把两个混了。"""
        def _toggle():
            action = hotkey_toggle_action(dock["collapsed"],
                                          bool(root.winfo_viewable()),
                                          dock["animating"])
            if action == "hide":
                root.withdraw()
            elif action == "show":
                root.deiconify()
                expand_from_edge()
                root.lift()
                root.focus_force()
        root.after(0, _toggle)

    def on_close():
        """点 X 不退出，藏到托盘里继续跑（托盘图标在任务栏右下角，靠近时钟的地方）。
        双击托盘图标回来，快捷键 Ctrl+Alt+V 也能叫回来；右键托盘图标 → 退出，才是真的退出。
        v1.0.33 起任务栏上不再有本软件的图标，回来只能走托盘、快捷键、贴边小标签。"""
        root.withdraw()

    def do_quit():
        """真正退出：先让托盘线程删图标、退出，再关窗口。"""
        try:
            stop_tray_thread()
        except Exception:
            pass
        try:
            stop_hotkey_thread()
        except Exception:
            pass
        root.destroy()

    def tray_show():
        # 托盘线程里调进来：切回主线程再动窗口
        root.after(0, lambda: (root.deiconify(), expand_from_edge(),
                                root.lift(), root.focus_force()))

    def tray_quit():
        root.after(0, do_quit)

    root.protocol("WM_DELETE_WINDOW", on_close)

    refresh()
    refresh_notes()
    debug_log(f"启动 clipmini，平台 {sys.platform}，剪贴板序号初始值 {clipboard_seq()}")
    root.after(250, poll)
    if sys.platform == "win32":
        if not start_hotkey_thread(app.hotkey_str):
            debug_log(f"快捷键 {app.hotkey_str} 注册不上（被别的程序占了），先用默认的")
            if app.hotkey_str != HOTKEY_DEFAULT:
                if start_hotkey_thread(HOTKEY_DEFAULT):
                    app.hotkey_str = HOTKEY_DEFAULT
                    save_all()
        app.tray_thread = threading.Thread(target=tray_icon_thread,
                                           args=(tray_show, tray_quit),
                                           daemon=True)
        app.tray_thread.start()
    if sys.platform == "win32":
        # v1.0.33：启动就藏任务栏——任务栏永远不显示图标，只留托盘图标。
        # 用户 2026-12-02 说点任务栏图标主窗口出不来，要求直接去掉它。
        # 回来靠托盘图标双击/右键“显示窗口”、快捷键 Ctrl+Alt+V、点贴边小标签。
        set_taskbar_visible(root, False)
    if recovered:
        # 主文件坏了，刚才是从 .bak 备份恢复的：告诉用户一声，别让他以为数据丢过。
        status.config(text="数据文件损坏，已从备份恢复")
        root.after(500, lambda: messagebox.showinfo(
            "Lennycopy",
            "数据文件损坏，已从备份恢复。\n今天的记录和剪贴板都在，不用担心。"))
    root.mainloop()


if __name__ == "__main__":
    main()
