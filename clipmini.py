"""Lennycopy for Windows. Local-first journal, tasks and clipboard."""
from copy import deepcopy
from datetime import date, timedelta
import journal
import productivity
import calendar_ui
import floating
import glass_ui
import image_cache
import updater
import search_center
import workspace_ui as ui
import cloud_sync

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
        hwnd = _user32.GetParent(root.winfo_id()) or root.winfo_id()
        mica = ctypes.c_int(3)  # DWMSBT_TRANSIENTWINDOW（Desktop Acrylic）
        _dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(mica),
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

APP_VERSION = "2.1.0"  # 界面顶栏显示这个版本号，方便确认跑的是哪个版本

HOVER_DELAY_MS = 350
UI_BG, UI_CARD, UI_FG, UI_MUTED = ui.BG, ui.PAPER, ui.INK, ui.MUTED
UI_ACCENT, UI_ACCENT_HOVER, UI_BORDER = ui.BLUE, ui.HOVER, ui.LINE
ANIM_DURATION_MS = 245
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
        """Legacy clipboard-only saves must preserve journal, tasks and sync metadata."""
        data, _ = read_json_with_backup(DATA_FILE)
        if data is None:
            if DATA_FILE.exists() or Path(str(DATA_FILE) + ".bak").exists():
                raise ValueError("无法读取已有数据")
            data = {}
        data.update(self.save_dict())
        backup_data_file(DATA_FILE)
        atomic_write_text(DATA_FILE, json.dumps(data, ensure_ascii=False, indent=2))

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
        note = {"id": journal.identifier(), "date": date or now.strftime("%Y-%m-%d"),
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
        """转成能写进 clipmini.json 的 notes 列表（保留稳定 ID）。"""
        out = []
        for note in self.notes:
            tags = note.get("tags", [])
            out.append({**journal.page_fields(note), "id": note["id"], "date": note.get("date", "") if isinstance(note.get("date"), str) else "",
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
                notes.append({**journal.page_fields(item), "id": item.get("id") if isinstance(item.get("id"), str) else "",
                              "date": item.get("date") if isinstance(item.get("date"), str) else "",
                              "time": item.get("time") if isinstance(item.get("time"), str) else "",
                              "text": text,
                              "tags": [t for t in tags if isinstance(t, str)] if isinstance(tags, list) else []})
        self.notes = journal.migrate(notes)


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

    def protects_clip(self, entry):
        return any(text == entry for kind, records in self._items if kind == "clips"
                   for _, _, text, _ in records)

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


def deleted_clips(store, selected):
    wanted = set(selected)
    return [(pinned, i, text, store.tags_for(text))
            for pinned, group in ((True, store.pinned), (False, store.history))
            for i, text in enumerate(group) if text in wanted]


def undo_clips(store, removed):
    for pinned, index, text, tags in removed:
        if text not in store.pinned and text not in store.history:
            group = store.pinned if pinned else store.history
            group.insert(index, text)
        for tag in tags:
            store.add_tag(text, tag)
    del store.history[MAX_HISTORY:]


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
        if not valid_data(json.loads(text)):
            return
    except (OSError, ValueError):
        return
    try:
        atomic_write_text(path.with_name(path.name + ".bak"), text)
    except OSError:
        pass


def valid_data(data):
    if not isinstance(data, dict):
        return False
    notes, tasks = data.get("notes", []), data.get("tasks", [])
    if not isinstance(notes, list) or not isinstance(tasks, list):
        return False
    try:
        journal.check_pages(data.get("pages", []))
        for task in tasks:
            journal.check_task(task)
    except (TypeError, ValueError):
        return False
    return all(isinstance(row, dict) and isinstance(row.get("text"), str) for row in notes)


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
        if valid_data(data):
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
    return app_data_dir() / f"今日日报-{date_str}.txt"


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
    _user32.GetParent.restype = ctypes.c_void_p
    _user32.GetParent.argtypes = [ctypes.c_void_p]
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
    if not DATA_FILE.exists() and not Path(str(DATA_FILE) + ".bak").exists():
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

    root = tk.Tk()
    prefs = saved.get("floating", {})
    prefs = glass_ui.floating_preferences(prefs)
    cleanup = image_cache.settings(saved.get("image_cleanup"))
    auto_update = tk.BooleanVar(value=saved.get("auto_update", True))
    capture = productivity.CaptureGate(saved.get("capture_paused", False), clipboard_seq())
    capture_label = tk.StringVar(value="恢复剪贴板记录" if capture.paused else "暂停剪贴板记录")
    use_float = tk.BooleanVar(value=prefs.get("enabled", True))
    if use_float.get():
        root.withdraw()
    root.title("Lennycopy")
    apply_window_icon(root)
    apply_glass_effect(root)
    root.geometry(f"{min(1040, root.winfo_screenwidth())}x{min(710, root.winfo_screenheight()-66)}")
    debug_log(f"主窗口已创建，版本 {APP_VERSION}")
    root.attributes("-topmost", True)
    ui.style_app(root)

    # Don't replace a corrupt file with an empty one during the first clipboard poll.
    if (DATA_FILE.exists() or Path(str(DATA_FILE)+".bak").exists()) and read_json_with_backup(DATA_FILE)[0] is None:
        messagebox.showerror("无法读取本地记录", f"主文件和备份都无法读取，已停止写入。请先保留原文件。\n{DATA_FILE}")
        root.destroy()
        return
    tasks = journal.migrate([journal.check_task(t) for t in saved.get("tasks", [])])
    pages = journal.check_pages(saved.get("pages", []))
    snippets = productivity.snippets(saved.get("snippets"))
    task_options = productivity.options(saved.get("task_options"))
    backup_folder = DATA_FILE.parent / "lenny-backups"
    backup_mark = None
    backup_at = -900
    disk_text = tk.StringVar(value="本机已保存")
    sync_text = tk.StringVar(value="连接云端")

    def sync_status(value):
        if "HTTP" in value or "失败" in value or "异常" in value or "重试" in value:
            debug_log("同步状态 " + value)
        sync_text.set(value)
    disk_error = False

    def save_all():
        nonlocal disk_error
        try:
            save_data_file(DATA_FILE, store, note_store,
                           {"hotkey": app.hotkey_str, "tasks": tasks, "sync": cloud.state,
                            "floating": prefs, "pages": pages, "image_cleanup": cleanup,
                            "auto_update": auto_update.get(), "snippets": snippets,
                            "task_options": task_options, "capture_paused": capture.paused})
        except OSError as exc:
            disk_text.set("本机写入失败")
            if not disk_error:
                disk_error = True
                root.after_idle(lambda msg=str(exc): messagebox.showerror(
                    "本机写入失败", f"请勿关闭软件。检查目录权限和磁盘空间后将自动重试。\n{msg}"))
            return False
        disk_error = False
        disk_text.set("本机已保存")
        automatic_backup()
        return True

    def toggle_capture():
        capture.set_paused(not capture.paused, clipboard_seq())
        capture_label.set("恢复剪贴板记录" if capture.paused else "暂停剪贴板记录")
        app.last_clip_text = None
        app.last_image_hash = None
        app.ignore_text = None
        save_all()
        status.config(text="已暂停自动收录，手动复制仍可用" if capture.paused else "已恢复，将从下一次新复制开始记录")

    def snapshot():
        return journal.document(note_store.dump(), tasks, pages)

    def backup_payload():
        return productivity.payload(snapshot(), snippets, task_options)

    def automatic_backup(force=False):
        nonlocal backup_mark, backup_at
        now = time.monotonic()
        if not force and now - backup_at < 900:
            return
        backup_at = now
        try:
            data = backup_payload()
            marker = (journal.today(), journal.digest(data))
            if marker != backup_mark:
                productivity.write_backup(backup_folder, data)
                backup_mark = marker
        except (OSError, ValueError) as exc:
            debug_log("自动备份失败：" + str(exc))

    def manual_backup():
        mini.flush()
        try:
            path = productivity.write_backup(backup_folder, backup_payload(), manual=True)
            messagebox.showinfo("备份完成", f"已保存到：{path}", parent=settings)
        except (OSError, ValueError) as exc:
            messagebox.showerror("备份失败", str(exc), parent=settings)

    def restore_backup():
        from tkinter import filedialog
        if update_blocked():
            messagebox.showwarning("暂时不能恢复", update_blocked(), parent=settings)
            return
        name = filedialog.askopenfilename(parent=settings, initialdir=backup_folder,
                                          filetypes=[("Lenny 备份","*.json")])
        if not name:
            return
        try:
            incoming = productivity.read_backup(name)
            before = backup_payload()
            merged = productivity.merge_missing(before, incoming)
            count = sum(len(merged["journal"].get(k, []))-len(before["journal"].get(k, []))
                        for k in ("notes", "tasks", "pages")) + len(merged["snippets"])-len(snippets)
            if not messagebox.askyesno("合并恢复", f"将补回 {count} 项缺失内容。同 ID 保留本机版本，恢复的记录会同步云端。继续？", parent=settings):
                return
            productivity.write_backup(backup_folder, before, manual=True)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            messagebox.showerror("无法恢复", str(exc), parent=settings)
            return
        note_store.notes[:] = merged["journal"]["notes"]
        tasks[:] = merged["journal"]["tasks"]
        pages[:] = merged["journal"].get("pages", [])
        snippets[:] = merged["snippets"]
        task_options.clear()
        task_options.update(merged["task_options"])
        refresh_notes()
        refresh_tasks()
        refresh_snippets()
        mini.refresh()
        if save_all():
            cloud.schedule()
            messagebox.showinfo("恢复完成", "已合并到本机记录。", parent=settings)

    def apply_remote(doc, changed, conflicts):
        if changed:
            note_store.notes[:] = doc["notes"]
            old_dates={t["id"]:t["due"] for t in tasks}
            for t in doc["tasks"]:
                ident=t["id"]
                if ident in old_dates and old_dates[ident]!=t["due"] and ident in task_options:
                    opt=task_options[ident]
                    task_options[ident]=productivity.reset_schedule(opt,t["due"])
            tasks[:] = doc["tasks"]
            pages[:] = doc.get("pages", [])
            refresh_notes()
            refresh_tasks()
            mini.refresh()
        save_all()
        if conflicts:
            status.config(text="检测到同时修改，已保留冲突内容，请核对。")
        elif changed:
            status.config(text="已合并云端记录和待办")

    cloud = cloud_sync.SyncLoop(saved.get("sync") or {}, snapshot, apply_remote, sync_status)

    def restore_minimized():
        if use_float.get() and mini.state == "off" and root.state() == "iconic":
            # Minimize bypasses WM_DELETE_WINDOW. With a hidden taskbar icon
            # this previously left both surfaces inaccessible.
            if task_edit is None and state["editing_note"] is None:
                leave_main()
            else:
                root.deiconify()

    def maintenance():
        nonlocal last_day
        try:
            now = journal.today()
            if now != last_day:
                mini.flush()
                if day.get() == last_day and state["editing_note"] is None:
                    show_day(now)
                last_day = now
                refresh_tasks()
                mini.refresh()
            restore_minimized()
            automatic_backup()
            check_reminders()
            if disk_error:
                save_all()
            if state["editing_note"] is None and task_edit is None and not root.grab_current():
                # Do not apply an incoming snapshot over unsaved keystrokes.
                if not mini.dirty():
                    cloud.tick()
        finally:
            root.after(1000, maintenance)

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
    clip_undo_stack = UndoStack()
    note_changes, task_changes = journal.Changes(), journal.Changes()
    day = tk.StringVar(value=journal.today())
    last_day = journal.today()
    mode = tk.StringVar(value="待处理")
    task_edit = None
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
                return _user32.GetForegroundWindow() in (root.winfo_id(), _user32.GetParent(root.winfo_id()))
            except Exception:
                return True
        return root.focus_displayof() is not None

    def collapse_to_edge():
        if use_float.get():
            leave_main()
            return
        if dock["collapsed"] or dock["animating"] or not root.winfo_viewable():
            return
        dock["animating"] = True
        dock["programmatic"] = True
        initial = root.geometry()
        w, h, x, y = parse_geometry(initial)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        edge = nearest_edge(x, y, w, h, sw, sh)
        sx, sy = slide_start_position(edge, w, h, x, y, sw, sh)
        def draw(p):
            root.attributes("-alpha", 1 - .75 * p)
            root.geometry(f"+{round(x+(sx-x)*p)}+{round(y+(sy-y)*p)}")
        def finish():
            dock["animating"] = False
            root.attributes("-alpha", 1)
            if root.winfo_viewable():
                park_window(initial, edge, x, y, w, h, sw, sh)
            else:
                root.geometry(initial)
                clear_programmatic()
        ui.animate(main_frame, 165, draw, finish)

    def park_window(initial, edge, x, y, w, h, sw, sh):
        if dock["collapsed"] or dock["animating"]:
            return
        dock["saved_geometry"] = initial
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
        """从贴边小标签滑出到完整窗口。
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
            root.attributes("-alpha", .4)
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
                    root.attributes("-alpha", .4 + .6 * e)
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
            if state["editing_note"] is None:
                show_day(journal.today())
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
        if state["editing_note"] is not None or task_edit is not None:
            dock["away_since"] = None
            return
        if window_is_foreground() or any(isinstance(w, tk.Toplevel) and w.winfo_viewable()
                                         for w in root.winfo_children()):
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
        popup.geometry("470x185")
        ui.reveal(popup)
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

    def import_pair():
        from tkinter import filedialog
        path = filedialog.askopenfilename(parent=settings, title="选择私人配对文件",
                                           filetypes=[("Clipmini", "*.json *.clipmini")])
        if not path:
            return
        try:
            pair = cloud_sync.read_pair(Path(path).read_text(encoding="utf-8-sig"))
            if cloud.busy:
                messagebox.showinfo("请稍后", "同步尚未结束，请稍后重试。", parent=settings)
                return
            if not messagebox.askokcancel("开启加密同步",
                    "上传并合并所有日期的记录、标签和待办。剪贴板与截图留在本机。\n" +
                    pair["url"].split("/")[2], parent=settings):
                return
            cloud_sync.store_pair(pair)
        except (ValueError, OSError, KeyError):
            messagebox.showerror("无法配对", "请在 Windows 上选择有效的配对文件。", parent=settings)
            return
        if cloud.pair and (pair["encryption"] != cloud.pair["encryption"] or pair["url"] != cloud.pair["url"]):
            cloud.state = {}
        cloud.pair = pair
        cloud.schedule(0)
        save_all()
        settings.withdraw()

    def disconnect():
        if cloud.busy:
            messagebox.showinfo("同步中", "请稍后再断开。", parent=settings)
            return
        if not cloud.pair or not messagebox.askyesno("断开同步", "移除本机凭据并保留两端已有数据？",
                                                    parent=settings):
            return
        try:
            cloud_sync.credential_file().unlink(missing_ok=True)
        except OSError:
            messagebox.showerror("无法移除凭据", "请检查目录权限。", parent=settings)
            return
        cloud.pair = None
        sync_text.set("连接云端")

    def open_settings():
        for key,(var,mapping) in float_values.items():
            var.set(next(k for k,v in mapping.items() if v==prefs[key]))
        settings.deiconify()
        settings.lift()
        ui.reveal(settings)

    settings = tk.Toplevel(root)
    settings.title("设置与同步")
    settings.configure(bg=UI_BG)
    settings.transient(root)
    settings.withdraw()
    settings.geometry("620x610")
    settings.protocol("WM_DELETE_WINDOW", settings.withdraw)
    settings.bind("<Escape>", lambda e: settings.withdraw())
    updates = ttk.Frame(settings, padding=(18,12))
    updates.pack(fill="x")
    update_text = tk.StringVar(value="GitHub 正式版")
    def configure_updates():
        save_all()
        manager.schedule(1500)
    ttk.Checkbutton(updates, text="自动检查更新", variable=auto_update,
                    command=configure_updates).pack(side="left")
    update_btn = ttk.Button(updates, text="检查更新")
    update_btn.pack(side="right")
    ttk.Label(updates, textvariable=update_text, style="Muted.TLabel", wraplength=220).pack(side="left", padx=6)
    scroll = ttk.Scrollbar(settings, orient="vertical")
    scroll.pack(side="right", fill="y")
    settings_canvas = tk.Canvas(settings, bg=UI_BG, highlightthickness=0, yscrollcommand=scroll.set)
    settings_canvas.pack(fill="both", expand=True)
    scroll.configure(command=settings_canvas.yview)
    panel = ttk.Frame(settings_canvas, padding=22)
    panel_window = settings_canvas.create_window(0,0,window=panel,anchor="nw")
    panel.bind("<Configure>", lambda e: settings_canvas.configure(scrollregion=settings_canvas.bbox("all")))
    settings_canvas.bind("<Configure>", lambda e: settings_canvas.itemconfigure(panel_window,width=e.width))
    settings.bind("<MouseWheel>", lambda e: settings_canvas.yview_scroll(-int(e.delta/120), "units"))
    ui.title_line(panel, "桌面偏好")
    topbar = ttk.Frame(panel)
    topbar.pack(fill="x")
    topmost_btn = ttk.Button(topbar, text="窗口置顶：开", command=toggle_topmost)
    topmost_btn.pack(side="left")
    autostart_btn = ttk.Button(topbar, text="开机自启：开" if is_autostart_enabled() else "开机自启：关",
                               command=toggle_autostart)
    autostart_btn.pack(side="left", padx=8)
    hotkey_btn = ttk.Button(topbar, text=format_hotkey(*parse_hotkey(app.hotkey_str)), command=open_hotkey_popup)
    hotkey_btn.pack(side="left")
    def set_float_mode():
        prefs["enabled"] = use_float.get()
        save_all()

    ttk.Checkbutton(panel, text="启动和收起时只显示「日报」侧签",
                    variable=use_float, command=set_float_mode).pack(anchor="w", pady=(14, 0))
    ttk.Separator(panel).pack(fill="x",pady=12)
    ui.title_line(panel,"悬浮窗外观与交互")
    floating_controls=ttk.Frame(panel)
    floating_controls.pack(fill="x",pady=(0,8))
    float_values={}
    def change_float_settings(*_):
        values={key: mapping[var.get()] for key,(var,mapping) in float_values.items()}
        values["reduced_motion"]=reduce_float_motion.get()
        values["keep_editing"]=protect_float_edit.get()
        mini.configure_preferences(**values)
    def float_choice(index,label,key,mapping):
        ttk.Label(floating_controls,text=label).grid(row=index,column=0,sticky="w",pady=4)
        var=tk.StringVar(value=next(k for k,v in mapping.items() if v==prefs[key]))
        field=ttk.Combobox(floating_controls,textvariable=var,values=list(mapping),state="readonly",width=20)
        field.grid(row=index,column=1,sticky="w",padx=(12,0))
        field.bind("<<ComboboxSelected>>",change_float_settings)
        float_values[key]=(var,mapping)
    float_choice(0,"玻璃配色","appearance",{x:x for x in glass_ui.PALETTES})
    float_choice(1,"贴边方向","edge",glass_ui.EDGE_CHOICES)
    float_choice(2,"展开方式","activation",{x:x for x in ("悬停或点击","仅点击")})
    float_choice(3,"悬停灵敏度","hover_ms",glass_ui.HOVER_CHOICES)
    float_choice(4,"自动收起延时","hide_ms",glass_ui.HIDE_CHOICES)
    float_choice(5,"展开透明度","opacity",glass_ui.ALPHA_CHOICES)
    reduce_float_motion=tk.BooleanVar(value=prefs["reduced_motion"])
    protect_float_edit=tk.BooleanVar(value=prefs["keep_editing"])
    ttk.Checkbutton(panel,text="减少悬浮窗动态效果",variable=reduce_float_motion,command=change_float_settings).pack(anchor="w")
    ttk.Checkbutton(panel,text="编辑时保持展开，切换到其他软件后自动收起",variable=protect_float_edit,command=change_float_settings).pack(anchor="w",pady=(4,0))
    ttk.Separator(panel).pack(fill="x",pady=12)
    retention = tk.StringVar(value=next(k for k,v in image_cache.OPTIONS.items() if v == cleanup["days"]))
    cleanup_info = tk.StringVar()
    active_scan = None
    cleanup_timer = None
    removed = errors = 0

    def cleanup_summary():
        if not cleanup["days"]:
            cleanup_info.set("已关闭自动清理，截图只存本机。")
        elif cleanup["last"]:
            stamp = time.strftime("%m/%d %H:%M", time.localtime(cleanup["last"]))
            cleanup_info.set(f"上次清理 {stamp} · 已删除 {cleanup['count']} 张 · 置顶图片保留")
        else:
            cleanup_info.set("每天检查一次，删除过期截图及对应历史，保留置顶图片。")

    def schedule_cleanup(delay):
        nonlocal cleanup_timer
        if cleanup_timer is not None:
            root.after_cancel(cleanup_timer)
        cleanup_timer = root.after(delay, clean_images) if cleanup["days"] else None

    def protected_image(name):
        entry = IMAGE_ENTRY_PREFIX + name
        return entry in store.pinned or clip_undo_stack.protects_clip(entry)

    def clean_images():
        nonlocal active_scan, cleanup_timer, removed, errors
        cleanup_timer = None
        now = time.time()
        if not cleanup["days"]:
            return
        if disk_error or recovered:
            cleanup_info.set("本地数据尚未确认，已暂停清理。")
            schedule_cleanup(60000)
            return
        if active_scan is None:
            if not image_cache.due(cleanup, now):
                schedule_cleanup(60000)
                return
            active_scan = image_cache.scan(IMAGE_DIR, cleanup["days"], protected_image, now)
            removed = errors = 0
        dirty = False
        deadline = time.monotonic() + .008
        try:
            for _ in range(64):
                name = next(active_scan)
                if name:
                    entry = IMAGE_ENTRY_PREFIX + name
                    dirty |= entry in store.history
                    store.remove(entry)
                    removed += 1
                elif name is False:
                    errors += 1
                if time.monotonic() >= deadline:
                    break
        except (StopIteration, OSError) as exc:
            active_scan = None
            errors += int(isinstance(exc, OSError))
        if dirty:
            if state["clip_filter"] not in store.all_clip_tags():
                state["clip_filter"] = None
            refresh()
        if active_scan is not None:
            cleanup_info.set(f"正在清理 · 已删除 {removed} 张")
            schedule_cleanup(40)
            return
        cleanup.update(last=int(now), count=removed)
        save_all()
        cleanup_summary()
        if errors:
            cleanup_info.set(f"已清理 {removed} 张 · {errors} 项无法访问，下次重试")
        schedule_cleanup(60000)

    def change_retention(event=None):
        nonlocal active_scan
        days = image_cache.OPTIONS[retention.get()]
        if days == cleanup["days"]:
            return
        if active_scan is not None:
            active_scan.close()
            active_scan = None
        cleanup.update(days=days, last=0, count=0)
        save_all()
        cleanup_summary()
        schedule_cleanup(60000)

    cache_row = ttk.Frame(panel)
    cache_row.pack(fill="x", pady=(12,4))
    ttk.Label(cache_row, text="未置顶截图保留").pack(side="left", padx=(0,10))
    cache_choice = ttk.Combobox(cache_row, textvariable=retention, width=13, state="readonly",
                                values=list(image_cache.OPTIONS))
    cache_choice.pack(side="left")
    cache_choice.bind("<<ComboboxSelected>>", change_retention)
    ttk.Label(panel, textvariable=cleanup_info, style="Muted.TLabel").pack(anchor="w")
    cleanup_summary()
    ttk.Separator(panel).pack(fill="x", pady=12)
    heading = ui.title_line(panel, "Cloudflare")
    ttk.Label(panel, textvariable=sync_text, style="Count.TLabel", wraplength=500).pack(anchor="w", pady=(0,6))
    ttk.Label(panel, text="加密同步全部记录、标签和待办。剪贴板和截图仅存本机。\n换电脑时请使用同一份私人配对文件。",
              style="Muted.TLabel", wraplength=450).pack(anchor="w", pady=(0, 12))
    links = ttk.Frame(panel)
    links.pack(fill="x")
    ttk.Button(links, text="导入配对文件", command=import_pair, style="Accent.TButton").pack(side="left")
    ttk.Button(links, text="立即同步", command=lambda: cloud.schedule(0) if cloud.pair else import_pair()).pack(side="left", padx=8)
    ttk.Button(links, text="断开", command=disconnect).pack(side="left")
    ttk.Separator(panel).pack(fill="x", pady=10)
    ui.title_line(panel, "本地备份")
    ttk.Label(panel, text="每日保留最近 30 份记录、待办、页面和常用内容快照。明文保存在本机，不含配对密钥、剪贴板或截图。",
              style="Muted.TLabel", wraplength=480).pack(anchor="w", pady=(0,8))
    backup_actions = ttk.Frame(panel)
    backup_actions.pack(fill="x")
    ttk.Button(backup_actions, text="立即备份", command=manual_backup).pack(side="left")
    ttk.Button(backup_actions, text="合并恢复", command=restore_backup).pack(side="left", padx=8)
    ttk.Label(panel,text=str(backup_folder),style="Muted.TLabel",wraplength=480).pack(anchor="w",pady=8)
    ttk.Label(panel, text=f"Lenny  v{APP_VERSION}", style="Muted.TLabel").pack(side="left")
    ttk.Button(panel, text="退出程序", style="Danger.TButton",
               command=lambda: do_quit()).pack(side="right")

    footer = ttk.Frame(main_frame)
    footer.pack(side="bottom", fill="x", padx=14, pady=(4, 7))
    ttk.Button(footer, text="悬浮便签", style="Topbar.TButton",
               command=lambda: leave_main(True)).pack(side="left", padx=(0,8))
    ttk.Button(footer, textvariable=capture_label, style="Topbar.TButton", command=toggle_capture).pack(side="left",padx=(0,8))
    ttk.Button(footer, textvariable=sync_text, style="Topbar.TButton",
               command=open_settings).pack(side="right")
    ttk.Label(footer, textvariable=disk_text, style="Muted.TLabel").pack(side="right", padx=10)
    status = ttk.Label(footer, text="就绪", style="Muted.TLabel", anchor="w")
    status.pack(fill="x", expand=True, side="left")
    notebook = ui.Workspace(main_frame, f"v{APP_VERSION}", open_settings, quick_add)
    notebook.pack(fill="both", expand=True)
    notes_frame = notebook.add("今日记录")
    tasks_frame = notebook.add("待办事项")
    clips_frame = notebook.add("剪贴板")
    snippets_frame = notebook.add("常用内容")
    clip_query = tk.StringVar()
    clip_category = tk.StringVar(value="全部")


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
        items = note_store.today(day.get())
        tags = note_store.all_tags(today_only=True, date=day.get())
        if state["note_filter"] not in tags:
            state["note_filter"] = None
        if state["note_filter"]:
            items = filter_by_tag(items, state["note_filter"])
        for i, note in enumerate(items, 1):
            displayed_notes.append(note)
            labels = "   " + "  ".join("#" + t for t in note["tags"]) if note["tags"] else ""
            notes_listbox.insert(tk.END, f"  {i:02}    {preview(note.get('text', ''))}{labels}")
        ui.finish_list(notes_listbox)
        rebuild_filter_row(note_filter_row, tags, state["note_filter"], on_note_filter_click)
        dates_seen = {journal.today(), day.get()}
        for record in note_store.notes:
            try:
                date.fromisoformat(record["date"])
            except ValueError:
                continue
            dates_seen.add(record["date"])
        date_pick["values"] = sorted(dates_seen, reverse=True)
        title.config(text="今日记录" if day.get() == journal.today() else "历史记录")
        count.config(text=f"{len(items)} 条")
        update_undo_buttons()

    def show_day(value):
        if state["editing_note"] is not None:
            day.set(state["editing_note"]["date"])
            status.config(text="请先保存修改，或按 Esc 取消编辑")
            return
        day.set(value)
        state["note_filter"] = None
        refresh_notes()
        status.config(text=f"正在查看 {value}，新增记录也会记到这一天")

    def move_day(step):
        show_day(min(date.today(), date.fromisoformat(day.get()) + timedelta(days=step)).isoformat())

    def on_note_filter_click(tag):
        state["note_filter"] = None if state["note_filter"] == tag else tag
        refresh_notes()

    def changed(before, action, task=False):
        if before == (tasks if task else note_store.notes):
            status.config(text="内容未变化")
            return
        if task:
            generated=productivity.advance_repeating(before,tasks,task_options)
            task_changes.remember(before, tasks, action, mode.get())
            refresh_tasks()
            ui.feedback(task_listbox, action == "删除")
        else:
            note_changes.remember(before, note_store.notes, action, day.get())
            refresh_notes()
            ui.feedback(notes_listbox, action == "删除")
        save_all()
        cloud.schedule()
        status.config(text=f"已{action}，按 Ctrl+Z 可撤回"+(f" · 已生成 {len(generated)} 项下次循环" if task and generated else ""))

    def clear_input(field):
        field.delete("1.0", tk.END)
        field.edit_reset()

    def do_add_note():
        text = note_input.get("1.0", "end-1c")
        if not text.strip():
            return
        before = deepcopy(note_store.notes)
        if state["editing_note"] is not None:
            if not note_store.update_text(state["editing_note"], text):
                status.config(text="原记录已变动，请保留输入内容")
                return
            action = "修改"
            state["editing_note"] = None
            add_note_btn.config(text="记一笔")
        else:
            for line in split_note_input(text):
                note_store.add(line, date=day.get())
            action = "新增"
        clear_input(note_input)
        state["note_filter"] = None
        changed(before, action)
        notes_listbox.see(tk.END)

    def on_note_input_return(event):
        do_add_note()
        return "break"

    def start_edit_note(event=None):
        if event and not hit(notes_listbox, notes_listbox.nearest(event.y), event.y):
            return
        sel = notes_listbox.curselection()
        if not sel:
            status.config(text="请先选中一条记录")
            return
        if note_input.get("1.0", "end-1c").strip():
            status.config(text="输入框有草稿，请先保存或清空")
            return
        note = displayed_notes[sel[0]]
        state["editing_note"] = note
        note_input.insert("1.0", note["text"])
        note_input.edit_reset()
        add_note_btn.config(text="保存修改")
        note_input.focus_set()
        note_input.tag_add("sel", "1.0", "end-1c")
        status.config(text="回车保存修改，Esc 取消")

    def cancel_edit_note(event=None):
        if state["editing_note"] is not None:
            state["editing_note"] = None
            clear_input(note_input)
            add_note_btn.config(text="记一笔")
            status.config(text="已取消修改")

    def delete_notes(sel):
        if state["editing_note"] is not None or not sel:
            status.config(text="请结束编辑并选中要删除的记录")
            return
        before = deepcopy(note_store.notes)
        for note in sel:
            note_store.remove(note)
        changed(before, "删除")
        notes_listbox.focus_set()

    def do_delete_notes():
        delete_notes([displayed_notes[i] for i in notes_listbox.curselection()])

    def delete_one_note(index):
        if index is not None and 0 <= index < len(displayed_notes):
            delete_notes([displayed_notes[index]])

    def do_tag_notes():
        tag = note_tag_entry.get().strip()
        sel = notes_listbox.curselection()
        if not tag or not sel:
            status.config(text="选中记录并输入标签")
            return
        before = deepcopy(note_store.notes)
        for i in sel:
            note_store.add_tag(displayed_notes[i], tag)
        note_tag_entry.delete(0, "end")
        changed(before, "加标签")

    def delete_one_clip(index):
        """右键“删除这条”：只删光标下那一条，不管列表里多选了几条。"""
        if index is None or index < 0 or index >= len(displayed):
            return
        clip_undo_stack.push("clips", deleted_clips(store, [displayed[index][0]]))
        delete_clip_at(store, displayed, index)
        refresh()
        status.config(text="已删除 1 条，按 Ctrl+Z 可撤回")

    def update_undo_buttons():
        for btn, active in ((note_undo_btn, note_changes.stack), (task_undo_btn, task_changes.stack),
                            (clip_undo_btn, len(clip_undo_stack))):
            btn.configure(state="normal" if active else "disabled")

    def typing_undo(event):
        # Run before the Tk Text class binding. Never apply both undos to one key.
        try:
            event.widget.edit_undo()
        except tk.TclError:
            if not event.widget.get("1.0", "end-1c"):
                do_undo()
        return "break"

    def do_undo(event=None):
        if event and (event.widget.winfo_toplevel() is not root
                      or isinstance(event.widget, (tk.Text, ttk.Entry, tk.Entry))):
            return
        page = notebook.select()
        if page is clips_frame:
            item = clip_undo_stack.pop()
            if item:
                undo_clips(store, item[1])
                state["clip_filter"] = None
                refresh()
                status.config(text="已撤回删除")
            return "break"
        if page is snippets_frame:
            return "break"
        is_task = page is tasks_frame
        if (task_edit if is_task else state["editing_note"]) is not None:
            status.config(text="请先结束编辑，再撤回已提交的操作")
            return "break"
        try:
            title_, previous = (task_changes if is_task else note_changes).undo(
                tasks if is_task else note_store.notes)
        except ValueError as exc:
            status.config(text=str(exc))
            update_undo_buttons()
            return "break"
        if title_:
            if is_task:
                mode.set(previous)
                refresh_tasks()
                ui.feedback(task_listbox)
            else:
                show_day(previous)
                ui.feedback(notes_listbox)
            save_all()
            cloud.schedule()
            status.config(text=f"已撤回{title_}")
        return "break"

    def do_report():
        date_str = day.get()
        today = note_store.today(date_str)
        def daily_report():
            done = productivity.completed_for_report(tasks, today, date_str, date_str)
            return build_report(date_str, today) + ("\n\n已完成待办\n" + "\n".join("✓ "+t["text"] for t in done) if done else "")
        report = daily_report()
        win = tk.Toplevel(root)
        win.title("工作日报  ·  " + date_str)
        ui.reveal(win)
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
        report_kind = "日报"
        def period_report(period):
            nonlocal report_kind
            report_kind = period
            end = date.fromisoformat(date_str)
            start = end - timedelta(days=end.weekday()) if period=="周报" else end.replace(day=1)
            lines = [f"工作{period}  {start.isoformat()} ~ {end.isoformat()}", ""]
            cursor = start
            while cursor <= end:
                records = note_store.today(cursor.isoformat())
                if records:
                    lines.append(cursor.isoformat())
                    lines.extend(n["text"] for n in records)
                    lines.append("")
                cursor += timedelta(days=1)
            done = productivity.completed_for_report(tasks, note_store.notes, start.isoformat(), end.isoformat())
            if done:
                lines += ["已完成待办"] + ["✓ "+t["text"] for t in done]
            text.delete("1.0","end")
            text.insert("1.0","\n".join(lines))

        def copy_report():
            report = text.get("1.0", "end-1c")
            app.ignore_text = report
            if write_clipboard_text(report):
                msg.config(text="已复制日报到剪贴板")
            else:
                msg.config(text="复制失败（当前系统不支持写剪贴板）")

        def save_report():
            path = report_path(date_str) if report_kind=="日报" else app_data_dir()/f"工作{report_kind}-{date_str}.txt"
            try:
                atomic_write_text(path, text.get("1.0", "end-1c"))
                msg.config(text=f"已保存：{path}")
            except OSError as exc:
                msg.config(text=f"保存失败：{exc}")

        def reset_report():
            nonlocal report_kind
            report_kind = "日报"
            text.delete("1.0", "end")
            text.insert("1.0", daily_report())
        ttk.Button(btns, text="复制", style="Accent.TButton",
                   command=copy_report).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btns, text="当天",command=reset_report).pack(side="right",padx=4)
        ttk.Button(btns, text="本周",command=lambda:period_report("周报")).pack(side="right",padx=4)
        ttk.Button(btns, text="本月",command=lambda:period_report("月报")).pack(side="right",padx=4)
        ttk.Button(btns, text="保存为 txt",
                   command=save_report).pack(side=tk.LEFT)

    # -- 剪贴板 -------------------------------------------------------
    def refresh(persist=True):
        displayed.clear()
        state["clip_sel_order"] = []  # 列表重建后选中就没了，点选顺序也清掉
        listbox.delete(0, tk.END)
        items = store.all_items()
        if state["clip_filter"]:
            items = [(t, p) for t, p in items if state["clip_filter"] in store.tags_for(t)]
        items = [(t,p) for t,p in items if search_center.matches_clip(
                    t,p,clip_category.get(),clip_query.get(),store.tags_for(t))]
        for text, pinned in items:
            displayed.append((text, pinned))
            mark = "📌 " if pinned else "　 "
            tags = store.tags_for(text)
            tag_txt = ("  【" + "、".join(tags) + "】") if tags else ""
            listbox.insert(tk.END, mark + preview(text) + tag_txt)
        ui.finish_list(listbox)
        extra = f" · 筛选：{state['clip_filter']}" if state["clip_filter"] else ""
        clip_count.config(text=f"置顶 {len(store.pinned)}  ·  历史 {len(store.history)}{extra}")
        rebuild_filter_row(clip_filter_row, store.all_clip_tags(),
                           state["clip_filter"], on_clip_filter_click)
        if persist:
            save_all()
        update_undo_buttons()
        preview_clip()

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
        preview_clip()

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
            leave_main()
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
        # 删之前只保存所选条目：删错了 Ctrl+Z 一次全回来。
        clip_undo_stack.push("clips", deleted_clips(store, texts))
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

    def row(parent, pady=4):
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=pady)
        return frame

    def button(parent, text, command, style="TButton", side="left"):
        b = ttk.Button(parent, text=text, command=command, style=style)
        b.pack(side=side, padx=(0, 6))
        return b

    def hit(box, idx, y):
        bounds = box.bbox(idx) if 0 <= idx < box.size() else None
        return bounds and bounds[1] <= y < bounds[1] + bounds[3]

    def input_style(field):
        field.config(bg=UI_CARD, fg=UI_FG, insertbackground=UI_ACCENT, padx=12, pady=9,
                     bd=0, relief="flat", highlightthickness=1, highlightbackground=UI_BORDER,
                     highlightcolor=UI_ACCENT, selectbackground="#ccdbff", selectforeground=UI_FG)
        field.pack(side="left", fill="both", expand=True)

    def hint(parent, text):
        ttk.Label(parent, text=text, style="Muted.TLabel").pack(anchor="w", pady=(1, 6))

    def tag_field(parent, action):
        bar = row(parent, (6, 0))
        entry = ttk.Entry(bar, width=12)
        entry.pack(side="right")
        entry.bind("<Return>", lambda e: action())
        button(bar, "加标签", action, side="right")
        filters = ttk.Frame(bar)
        filters.pack(fill="x", expand=True, side="left")
        return filters, entry

    head = row(notes_frame, (0, 10))
    title = ttk.Label(head, text="今日记录", style="Title.TLabel")
    title.pack(side="left")
    count = ttk.Label(head, style="Count.TLabel")
    count.pack(side="left", padx=10)
    button(head, "今天", lambda: show_day(journal.today()), side="right")
    button(head,"日历",lambda:show_calendar(root),side="right")
    button(head, "›", lambda: move_day(1), side="right")
    date_pick = ttk.Combobox(head, textvariable=day, state="readonly", width=12)
    date_pick.pack(side="right", padx=(0, 6))
    date_pick.bind("<<ComboboxSelected>>", lambda e: show_day(day.get()))
    button(head, "‹", lambda: move_day(-1), side="right")
    note_row = row(notes_frame)
    note_input = tk.Text(note_row, font=(ui.FONT, 11), wrap=tk.WORD, height=3, undo=True)
    input_style(note_input)
    add_note_btn = ttk.Button(note_row, text="记一笔", style="Accent.TButton", command=do_add_note)
    add_note_btn.pack(side="left", padx=(10, 0), fill="y")
    note_input.bind("<Escape>", cancel_edit_note)
    hint(notes_frame, "回车记录   /   Shift + 回车换行   /   多行粘贴自动分条")
    note_btns = row(notes_frame, (2, 6))
    button(note_btns, "编辑", start_edit_note)
    button(note_btns, "删除", do_delete_notes, "Danger.TButton")
    button(note_btns, "转为待办", lambda: note_to_task())
    note_undo_btn = ttk.Button(note_btns, text="↩ 撤回", command=do_undo, state="disabled")
    note_undo_btn.pack(side="left")
    button(note_btns, "生成日报", do_report, "Accent.TButton", "right")
    notes_wrap, notes_listbox = ui.list_panel(notes_frame, "这一天还没有记录\n在上方写下第一笔")
    note_filter_row, note_tag_entry = tag_field(notes_frame, do_tag_notes)
    notes_wrap.pack(fill="both", expand=True, pady=6, before=note_filter_row.master)
    notes_listbox.bind("<Double-Button-1>", start_edit_note)

    visible_tasks = []
    task_query = tk.StringVar()
    task_day_filter = tk.StringVar()
    due = tk.StringVar()
    priority = tk.StringVar(value="普通")
    reminder = tk.StringVar()
    lead_value = tk.StringVar(value="0")
    lead_unit = tk.StringVar(value="分钟")

    def to_minutes(value, unit):
        try:
            amount=int(value.strip() or "0")
            minutes=amount*{"分钟":1,"小时":60,"天":1440}[unit]
            if not 0<=minutes<=43200:
                raise ValueError
            return minutes
        except (ValueError,KeyError):
            raise ValueError("提前量请填 0 到 30 天内的整数")

    def set_lead(value_var, unit_var, minutes):
        unit,scale=("天",1440) if minutes and minutes%1440==0 else ("小时",60) if minutes and minutes%60==0 else ("分钟",1)
        value_var.set(str(minutes//scale))
        unit_var.set(unit)

    reminder_popup = None
    reminder_at = -10
    def check_reminders():
        nonlocal reminder_popup, reminder_at
        now = time.monotonic()
        if root.grab_current() or now - reminder_at < 5 or (reminder_popup is not None and reminder_popup.winfo_exists()):
            return
        reminder_at = now
        pending = [(task["id"], stamp) for task,stamp in productivity.reminders(tasks,task_options,datetime.now())]
        if not pending:
            return
        reminder_popup = win = tk.Toplevel(root)
        win.title("待办提醒")
        win.geometry("480x350")
        win.attributes("-topmost", True)
        shell = ttk.Frame(win,padding=18)
        shell.pack(fill="both",expand=True)
        ui.title_line(shell,"待办提醒")
        ttk.Label(shell,text="到期或达到提前提醒时间的事项",style="Muted.TLabel").pack(anchor="w")
        wrap,box=ui.list_panel(shell,"")
        wrap.pack(fill="both",expand=True,pady=10)
        info=ttk.Label(shell,text="",style="Muted.TLabel",wraplength=440)
        info.pack(fill="x")
        def current(ident,stamp):
            task=next((t for t in tasks if t["id"]==ident),None)
            opt=task_options.get(ident,{})
            if task and not task["completed"] and productivity.occurrence(task,opt)==stamp:
                return task,opt
            return None
        def redraw():
            box.delete(0,"end")
            pending[:]=[(ident,stamp) for ident,stamp in pending if current(ident,stamp)]
            if not pending:
                win.destroy()
                return
            for ident,stamp in pending:
                task,opt=current(ident,stamp)
                box.insert("end",f"{task['due']} {opt['reminder']}  ·  {preview(task['text'])}")
            ui.finish_list(box)
            box.selection_set(0)
        def act(action,all_items=False):
            indices=list(range(len(pending))) if all_items else list(box.curselection())
            if not indices:
                info.config(text="请先选中一项")
                return
            if action=="done" and task_edit is not None:
                info.config(text="请先保存主窗口中的待办修改")
                return
            if action=="done":
                mini.flush()
            before=deepcopy(tasks)
            for i in reversed(indices):
                ident,stamp=pending.pop(i)
                pair=current(ident,stamp)
                if not pair:
                    continue
                task,opt=pair
                if action=="done":
                    if not confirm_complete(ident,win):
                        pending.insert(i,(ident,stamp))
                        continue
                    task["completed"]=journal.today()
                    opt["delivered"]=stamp
                elif action=="ack":
                    opt["delivered"]=stamp
                else:
                    task_options[ident]=productivity.snooze(opt,datetime.now(),int(action))
            if before!=tasks:
                changed(before,"完成",True)
                mini.refresh()
            else:
                save_all()
            redraw()
        actions=ttk.Frame(shell)
        actions.pack(fill="x")
        ttk.Button(actions,text="完成",style="Accent.TButton",command=lambda:act("done")).pack(side="left")
        ttk.Button(actions,text="知道了",command=lambda:act("ack")).pack(side="left",padx=4)
        delay=tk.StringVar(value="10")
        ttk.Combobox(actions,textvariable=delay,values=("5","10","30","60"),width=4,state="readonly").pack(side="left",padx=(6,3))
        ttk.Button(actions,text="分钟后提醒",command=lambda:act(delay.get())).pack(side="left")
        ttk.Button(shell,text="全部知道了",command=lambda:act("ack",True)).pack(anchor="e",pady=(8,0))
        win.protocol("WM_DELETE_WINDOW",lambda:act("10",True))
        redraw()
        if win.winfo_exists():
            win.bell()

    def edit_task_reminder(ident, parent=None):
        task=next((t for t in tasks if t["id"]==ident),None)
        if not task or task["completed"] or task_edit is not None:
            messagebox.showinfo("提醒设置","请选择未完成的事项，并先结束主窗口中的编辑。",parent=parent or root)
            return
        old=task_options.get(ident,{})
        win=tk.Toplevel(parent or root)
        win.title("设置待办提醒")
        win.geometry("450x410")
        win.attributes("-topmost",True)
        shell=ttk.Frame(win,padding=18)
        shell.pack(fill="both",expand=True)
        ui.title_line(shell,"设置提醒")
        ttk.Label(shell,text=task["text"],wraplength=370).pack(anchor="w",pady=(0,12))
        when=tk.StringVar(value=task["due"] or journal.today())
        clock=tk.StringVar(value=old.get("reminder") or "09:00")
        amount,unit=tk.StringVar(),tk.StringVar()
        set_lead(amount,unit,old.get("lead_minutes",0))
        enabled=tk.BooleanVar(value=True)
        ttk.Checkbutton(shell,text="启用本机提醒",variable=enabled).pack(anchor="w")
        fields=ttk.Frame(shell)
        fields.pack(fill="x",pady=8)
        for i,(label,var,width) in enumerate((("截止日期",when,14),("截止时间",clock,9))):
            ttk.Label(fields,text=label).grid(row=i,column=0,sticky="w",pady=4)
            ttk.Entry(fields,textvariable=var,width=width).grid(row=i,column=1,sticky="w",padx=8)
        ttk.Label(fields,text="提前").grid(row=2,column=0,sticky="w",pady=4)
        ttk.Entry(fields,textvariable=amount,width=8).grid(row=2,column=1,sticky="w",padx=8)
        ttk.Combobox(fields,textvariable=unit,values=("分钟","小时","天"),state="readonly",width=5).grid(row=2,column=2,sticky="w")
        repeat=tk.StringVar(value=old.get("repeat","不重复"))
        ttk.Label(fields,text="重复").grid(row=3,column=0,sticky="w",pady=4)
        ttk.Combobox(fields,textvariable=repeat,values=productivity.REPEATS,state="readonly",width=12).grid(row=3,column=1,sticky="w",padx=8,columnspan=2)
        summary=ttk.Label(shell,text="",style="Muted.TLabel",wraplength=400)
        summary.pack(fill="x",pady=8)
        def values():
            end=journal.parse_due(when.get())
            time_=clock.get().strip() if enabled.get() else ""
            lead=to_minutes(amount.get(),unit.get()) if time_ else 0
            opt=productivity.schedule_option(task,old,end,old.get("priority","普通"),time_,lead)
            return end,productivity.configure_repeat(opt,repeat.get(),end)
        def preview_time(*_):
            try:
                end,opt=values()
                stamp=productivity.occurrence({"due":end},opt)
                summary.config(text=("实际提醒："+stamp.replace("T"," ") if stamp else "关闭提醒，仍保留截止日期")+("\n完成后自动创建下一次 "+repeat.get() if repeat.get()!="不重复" else ""))
            except ValueError as exc:
                summary.config(text=str(exc))
        def commit():
            try:
                end,opt=values()
            except ValueError as exc:
                summary.config(text=str(exc))
                return
            before=deepcopy(tasks)
            task["due"]=end
            task_options[ident]=opt
            if before!=tasks:
                changed(before,"修改提醒",True)
            else:
                refresh_tasks()
                save_all()
            win.destroy()
        row_=ttk.Frame(shell)
        row_.pack(side="bottom",fill="x")
        ttk.Button(row_,text="取消",command=win.destroy).pack(side="right",padx=5)
        ttk.Button(row_,text="保存提醒",style="Accent.TButton",command=commit).pack(side="right")
        for var in (when,clock,amount,unit,enabled,repeat):
            var.trace_add("write",preview_time)
        preview_time()
        win.bind("<Escape>",lambda e:win.destroy())
        win.grab_set()
        win.wait_window()

    def confirm_complete(ident, parent=None):
        done,total=productivity.checklist_status(task_options.get(ident,{}))
        return done==total or messagebox.askyesno("子任务尚未完成",
            f"还有 {total-done} 项子任务未勾选，仍完成这项待办吗？",parent=parent or root)

    def edit_task_checklist(ident,parent=None):
        from tkinter import simpledialog
        task=next((t for t in tasks if t["id"]==ident),None)
        if not task or task_edit is not None:
            return
        opt=task_options.get(ident,{})
        items=deepcopy(opt.get("checklist",[]))
        win=tk.Toplevel(parent or root)
        win.title("子任务")
        win.geometry("465x420")
        win.attributes("-topmost",True)
        shell=ttk.Frame(win,padding=16)
        shell.pack(fill="both",expand=True)
        heading=ui.title_line(shell,"子任务")
        counter=ttk.Label(heading,style="Count.TLabel")
        counter.pack(side="right")
        ttk.Label(shell,text=task["text"],wraplength=420).pack(anchor="w",pady=(0,8))
        addrow=ttk.Frame(shell)
        addrow.pack(fill="x")
        entry=ttk.Entry(addrow)
        entry.pack(side="left",fill="x",expand=True,padx=(0,5))
        wrap,box=ui.list_panel(shell,"输入并添加子任务")
        wrap.pack(fill="both",expand=True,pady=8)
        def redraw(selected=None):
            box.delete(0,"end")
            for item in items:
                box.insert("end",("☑  " if item["done"] else "☐  ")+item["text"])
            ui.finish_list(box)
            if selected is not None and items:
                box.selection_set(min(selected,len(items)-1))
            counter.config(text=f"{sum(t['done'] for t in items)} / {len(items)}")
        def add(event=None):
            text=entry.get().strip()
            if text and len(items)<100:
                items.append(dict(id=journal.identifier(),text=text,done=False))
                entry.delete(0,"end")
                redraw(len(items)-1)
            return "break"
        def toggle(event=None):
            indexes=box.curselection()
            if indexes:
                for i in indexes:
                    items[i]["done"]=not items[i]["done"]
                redraw(indexes[0])
            return "break"
        def edit():
            sel=box.curselection()
            if len(sel)==1:
                value=simpledialog.askstring("编辑子任务","名称",initialvalue=items[sel[0]]["text"],parent=win)
                if value and value.strip():
                    items[sel[0]]["text"]=value.strip()
                    redraw(sel[0])
        def remove():
            for i in reversed(box.curselection()):
                items.pop(i)
            redraw()
        def commit():
            updated=deepcopy(task_options.get(ident,productivity.option()))
            if items:
                updated["checklist"]=items
            else:
                updated.pop("checklist",None)
            task_options[ident]=updated
            refresh_tasks()
            save_all()
            win.destroy()
        ttk.Button(addrow,text="添加",command=add).pack(side="right")
        entry.bind("<Return>",add)
        box.bind("<Double-Button-1>",toggle)
        box.bind("<space>",toggle)
        row_=ttk.Frame(shell)
        row_.pack(fill="x")
        for label,func in (("勾选/取消",toggle),("编辑",edit),("删除",remove)):
            ttk.Button(row_,text=label,command=func).pack(side="left",padx=(0,4))
        ttk.Button(row_,text="保存",style="Accent.TButton",command=commit).pack(side="right")
        win.bind("<Escape>",lambda e:win.destroy())
        redraw()
        win.grab_set()
        entry.focus_force()
        win.wait_window()


    def refresh_tasks():
        base=[t for t in tasks if t["due"]==task_day_filter.get()] if task_day_filter.get() else journal.task_list(tasks, mode.get(), journal.today())
        visible_tasks[:] = [t for t in base
                             if all(term in t["text"].casefold() for term in task_query.get().casefold().split())]
        if mode.get() != "已完成":
            visible_tasks.sort(key=lambda t: productivity.PRIORITIES.index(task_options.get(t["id"], {}).get("priority","普通")))
        task_listbox.delete(0, "end")
        for i, task in enumerate(visible_tasks):
            done, end = task["completed"], task["due"]
            mark = "☑" if done else "☐"
            label = f"完成于 {done}" if done else end or "未设日期"
            late = not done and end and end < journal.today()
            if late:
                label = "逾期 " + label
            opt = task_options.get(task["id"], {})
            flag = opt.get("priority", "普通")
            alarm = opt.get("reminder", "")
            lead=opt.get("lead_minutes",0)
            lead_text=(f"{lead//1440}天" if lead%1440==0 else f"{lead//60}小时" if lead%60==0 else f"{lead}分") if lead else ""
            notice=(" · "+alarm+ (" 前"+lead_text if lead_text else "")) if alarm and end else ""
            done_child,total_child=productivity.checklist_status(opt)
            extras=(" · "+opt["repeat"] if opt.get("repeat") else "")+(f" · 子任务 {done_child}/{total_child}" if total_child else "")
            task_listbox.insert("end", f"  {mark}    {label}  {flag}{notice}{extras}    {preview(task['text'])}")
            if late or done:
                task_listbox.itemconfigure(i, fg="#ae3952" if late else UI_MUTED)
        ui.finish_list(task_listbox)
        total = len(tasks)
        finished = sum(bool(t["completed"]) for t in tasks)
        progress.config(value=finished, maximum=max(1, total))
        task_count.config(text=f"完成 {finished} / {total}")
        notebook.nav[1].config(text=f"待办事项   {total - finished}")
        update_undo_buttons()

    def reset_task(event=None):
        nonlocal task_edit
        task_edit = None
        clear_input(task_input)
        task_save.config(text="添加待办")
        due.set("")
        priority.set("普通")
        reminder.set("")
        lead_value.set("0")
        lead_unit.set("分钟")

    def save_task():
        text = task_input.get("1.0", "end-1c").strip()
        if not text:
            status.config(text="请填写待办事项")
            return "break"
        before = deepcopy(tasks)
        try:
            row_ = journal.new_task(text, due.get())
        except ValueError:
            status.config(text="日期请用 2026-12-18 这样的格式，或留空")
            return "break"
        try:
            clock=reminder.get().strip()
            lead=to_minutes(lead_value.get(),lead_unit.get()) if clock else 0
            opt=productivity.schedule_option(task_edit or {},task_options.get(task_edit["id"],{}) if task_edit else {},
                                             row_["due"],priority.get(),clock,lead)
        except ValueError as exc:
            status.config(text=str(exc))
            return "break"
        if task_edit is not None:
            key=task_edit["id"]
            task_edit.update(text=text, due=row_["due"])
            action = "修改"
        else:
            tasks.append(row_)
            key = row_["id"]
            mode.set("待处理")
            task_day_filter.set("")
            task_query.set("")
            action = "新增"
        task_options[key] = opt
        reset_task()
        if before == tasks:
            refresh_tasks()
            save_all()
            status.config(text="已保存优先级和提醒")
        else:
            changed(before, action, True)
        return "break"

    def task_action(action, index=None):
        nonlocal task_edit
        sel = task_listbox.curselection() if index is None else [index]
        if not sel or task_edit is not None:
            status.config(text="请结束编辑并选中待办事项")
            return
        chosen = [visible_tasks[i] for i in sel]
        item = chosen[0]
        if action == "编辑":
            if task_input.get("1.0", "end-1c").strip():
                status.config(text="请先保存输入框中的草稿")
                return
            task_edit = item
            task_input.insert("1.0", item["text"])
            task_input.edit_reset()
            task_input.focus_set()
            due.set(item["due"])
            opt = task_options.get(item["id"], {})
            priority.set(opt.get("priority", "普通"))
            reminder.set(opt.get("reminder", ""))
            set_lead(lead_value,lead_unit,opt.get("lead_minutes",0))
            task_save.config(text="保存修改")
            status.config(text="修改事项或日期，Esc 取消")
            return
        if action == "记入日报":
            if not all(t["completed"] for t in chosen) or state["editing_note"] is not None:
                status.config(text="请结束记录编辑，并选择已完成事项")
                return
            before = deepcopy(note_store.notes)
            show_day(journal.today())
            existing = {" ".join(n["text"].split()).casefold() for n in note_store.today(journal.today())}
            for task in chosen:
                key = " ".join(task["text"].split()).casefold()
                if key not in existing:
                    note_store.add(task["text"])
                    existing.add(key)
            changed(before, "记入日报")
            notebook.select(notes_frame)
            return
        if action!="删除" and any(not t["completed"] and not confirm_complete(t["id"],root) for t in chosen):
            return
        before = deepcopy(tasks)
        if action == "删除":
            for task in chosen:
                tasks.remove(task)
        else:
            action = "重新打开" if item["completed"] else "完成"
            for task in chosen:
                task["completed"] = "" if task["completed"] else journal.today()
        changed(before, action, True)

    def task_click(e):
        idx = task_listbox.nearest(e.y)
        if e.x < 43 and hit(task_listbox, idx, e.y):
            task_action("切换", idx)
            return "break"

    head_tasks = ui.title_line(tasks_frame, "待办事项")
    ttk.Button(head_tasks,text="日历",command=lambda:show_calendar(root)).pack(side="right",padx=6)
    task_count = ttk.Label(head_tasks, style="Count.TLabel")
    task_count.pack(side="right")
    progress = ttk.Progressbar(tasks_frame)
    progress.pack(fill="x", pady=(0, 9))
    composer = row(tasks_frame)
    task_input = tk.Text(composer, font=(ui.FONT, 11), wrap="word", height=2, undo=True)
    input_style(task_input)
    task_input.bind("<Return>", lambda e: save_task())
    task_input.bind("<Escape>", reset_task)
    task_save = button(composer, "添加待办", save_task, "Accent.TButton", "right")
    dates = row(tasks_frame)
    ttk.Label(dates, text="截止日期  ").pack(side="left")
    ttk.Entry(dates, textvariable=due, width=13).pack(side="left", padx=(0, 8))
    button(dates, "今天", lambda: due.set(journal.today()))
    button(dates, "明天", lambda: due.set((date.today() + timedelta(days=1)).isoformat()))
    button(dates, "不限", lambda: due.set(""))
    planning = row(tasks_frame)
    ttk.Label(planning,text="优先级").pack(side="left",padx=(0,6))
    ttk.Combobox(planning,textvariable=priority,values=productivity.PRIORITIES,state="readonly",width=7).pack(side="left")
    ttk.Label(planning,text="截止时间 HH:MM").pack(side="left",padx=(12,6))
    ttk.Entry(planning,textvariable=reminder,width=8).pack(side="left")
    ttk.Label(planning,text="提前").pack(side="left",padx=(8,4))
    ttk.Entry(planning,textvariable=lead_value,width=4).pack(side="left")
    ttk.Combobox(planning,textvariable=lead_unit,values=("分钟","小时","天"),state="readonly",width=5).pack(side="left",padx=3)
    modes = row(tasks_frame)
    for label in ("待处理", "今天", "未来7天", "未排期", "已完成"):
        ttk.Radiobutton(modes, text=label, variable=mode, value=label,
                        command=lambda:(task_day_filter.set(""),refresh_tasks())).pack(side="left", padx=(0, 15))
    find_tasks = row(tasks_frame)
    ttk.Label(find_tasks,text="筛选").pack(side="left",padx=(0,8))
    ttk.Entry(find_tasks,textvariable=task_query).pack(side="left",fill="x",expand=True)
    button(find_tasks,"清除",lambda:task_query.set(""),side="right")
    ttk.Label(find_tasks,textvariable=task_day_filter,style="Count.TLabel").pack(side="left",padx=5)
    button(find_tasks,"取消日期",lambda:(task_day_filter.set(""),refresh_tasks()),side="right")
    hint(tasks_frame, "勾选完成 · 右键快速改期 · 今天包含逾期事项")
    task_wrap, task_listbox = ui.list_panel(tasks_frame, "这里暂时没有待办")
    task_wrap.pack(fill="both", expand=True)
    task_listbox.bind("<Button-1>", task_click)
    task_listbox.bind("<Double-Button-1>", lambda e: task_action("编辑") if e.x >= 43 else "break")
    task_listbox.bind("<space>", lambda e: (task_action("切换"), "break")[1])
    task_listbox.bind("<Delete>", lambda e: task_action("删除"))
    actions = row(tasks_frame, (9, 4))
    for label in ("完成 / 重开", "编辑", "删除", "记入日报"):
        button(actions, label, lambda title=label: task_action(title),
               "Danger.TButton" if label == "删除" else "TButton")
    task_undo_btn = button(actions, "↩ 撤回", do_undo, side="right")
    task_query.trace_add("write",lambda *_: refresh_tasks())

    def reschedule_tasks(when):
        chosen = [visible_tasks[i] for i in task_listbox.curselection()]
        if task_edit is not None or not chosen or any(t["completed"] for t in chosen):
            status.config(text="请选择未完成的待办并结束当前编辑")
            return
        before = deepcopy(tasks)
        for item in chosen:
            if item["due"]!=when:
                opt=task_options.get(item["id"],{})
                task_options[item["id"]]=productivity.reset_schedule(opt,when)
                item["due"] = when
        changed(before,"改期",True)

    task_menu = tk.Menu(root,tearoff=0)
    task_menu.add_command(label="安排到今天",command=lambda:reschedule_tasks(journal.today()))
    task_menu.add_command(label="安排到明天",command=lambda:reschedule_tasks((date.today()+timedelta(days=1)).isoformat()))
    task_menu.add_command(label="取消排期",command=lambda:reschedule_tasks(""))
    task_menu.add_separator()
    task_menu.add_command(label="编辑详情",command=lambda:task_action("编辑"))
    def remind_main_selected():
        sel=task_listbox.curselection()
        if len(sel)==1:
            edit_task_reminder(visible_tasks[sel[0]]["id"],root)
        else:
            status.config(text="请选中一项待办")
    task_menu.add_command(label="提醒 / 循环设置",command=remind_main_selected)
    def checklist_main_selected():
        sel=task_listbox.curselection()
        if len(sel)==1:
            edit_task_checklist(visible_tasks[sel[0]]["id"],root)
        else:
            status.config(text="请选中一项待办")
    task_menu.add_command(label="子任务",command=checklist_main_selected)
    button(actions,"子任务",checklist_main_selected)
    def task_context(event):
        index = task_listbox.nearest(event.y)
        if hit(task_listbox,index,event.y):
            if index not in task_listbox.curselection():
                task_listbox.selection_clear(0,"end")
                task_listbox.selection_set(index)
            task_menu.tk_popup(event.x_root,event.y_root)
    task_listbox.bind("<Button-3>", task_context)


    def begin_task_draft(text):
        if task_edit is not None or task_input.get("1.0","end-1c").strip():
            status.config(text="待办中已有草稿，请先保存或取消")
            return False
        notebook.select(tasks_frame)
        task_input.insert("1.0",text)
        task_input.focus_set()
        status.config(text="已填入待办草稿，可设置日期和优先级后保存")
        return True

    def note_to_task():
        if state["editing_note"] is not None:
            status.config(text="请先结束记录编辑")
            return
        chosen = [displayed_notes[i] for i in notes_listbox.curselection()]
        if len(chosen) == 1:
            begin_task_draft(chosen[0]["text"])
        else:
            status.config(text="请选择一条记录")

    def transfer_clip(kind):
        selected = selected_texts()
        if len(selected) != 1 or is_image_entry(selected[0]):
            status.config(text="请选择一条文字内容")
            return
        content = selected[0]
        if kind == "tasks":
            begin_task_draft(content)
        elif kind == "notes":
            if state["editing_note"] is not None or note_input.get("1.0","end-1c").strip():
                status.config(text="记录中已有草稿，请先保存或取消")
                return
            quick_add()
            note_input.insert("1.0",content)
            status.config(text="已填入今日记录草稿，保存后同步")
        else:
            edit_snippet(initial=content)

    def preview_clip():
        texts = selected_texts()
        preview_image.configure(image="", text="")
        preview_image.image = None
        preview_detail.configure(text="")
        preview_text.configure(text="选择一条内容进行预览")
        if not texts:
            return
        text = texts[0]
        if is_image_entry(text):
            path = image_path_for_entry(text)
            try:
                from PIL import Image, ImageTk
                if not path or not path.is_file() or path.is_symlink():
                    raise OSError
                with Image.open(path) as image:
                    size = image.size
                    if size[0]*size[1] > 40_000_000:
                        raise ValueError("image too large")
                    image.thumbnail((216, 132))
                    photo = ImageTk.PhotoImage(image)
                preview_image.image = photo
                preview_image.configure(image=photo)
                preview_text.configure(text=path.name)
                preview_detail.configure(text=f"{size[0]} × {size[1]} px  ·  {path.stat().st_size/1024:.0f} KB")
            except (OSError, ValueError, Image.DecompressionBombError):
                preview_text.configure(text="图片文件不可用")
        else:
            preview_text.configure(text=text[:1200])
            preview_detail.configure(text=f"{len(text)} 字  ·  {search_center.clip_kind(text)}")

    def export_picture():
        texts = selected_texts()
        if not texts or not is_image_entry(texts[0]):
            return
        path = image_path_for_entry(texts[0])
        if not path or not path.is_file():
            return
        from tkinter import filedialog
        name = filedialog.asksaveasfilename(parent=root, defaultextension=".bmp",
                    initialfile=path.name,filetypes=[("BMP 图片","*.bmp")])
        if name:
            try:
                import shutil
                shutil.copyfile(path,name)
                status.config(text="图片已另存")
            except OSError:
                status.config(text="另存失败，请检查目录权限")

    clip_top = ui.title_line(clips_frame, "剪贴板")
    clip_count = ttk.Label(clip_top, style="Count.TLabel")
    clip_count.pack(side="right")
    hint(clips_frame, "仅保存在本机   /   双击复制   /   按住 Ctrl 多选，按选择顺序拼接")
    filter_bar = row(clips_frame)
    ttk.Combobox(filter_bar,textvariable=clip_category,values=search_center.CATEGORIES,
                 width=8,state="readonly").pack(side="left",padx=(0,8))
    ttk.Entry(filter_bar,textvariable=clip_query).pack(side="left",fill="x",expand=True)
    ttk.Label(filter_bar,text="筛选内容",style="Muted.TLabel").pack(side="left",padx=6)
    button(filter_bar,"清除",lambda:clip_query.set(""),side="right")
    btns = row(clips_frame)
    button(btns, "置顶 / 取消", do_pin)
    button(btns, "粘贴到窗口", paste_to_foreground)
    button(btns, "删除", do_delete, "Danger.TButton")
    clip_undo_btn = ttk.Button(btns, text="↩ 撤回", command=do_undo, state="disabled")
    clip_undo_btn.pack(side="left")
    sep_var = tk.StringVar(value="换行")
    combine = row(clips_frame)
    ttk.Label(combine, text="分隔符  ").pack(side="left")
    ttk.Combobox(combine, textvariable=sep_var, values=list(SEPARATORS.keys()),
                 state="readonly", width=9).pack(side="left", padx=(0, 8))
    button(combine, "拼接并复制", do_join, "Accent.TButton")
    clip_split = ttk.Frame(clips_frame)
    clip_split.pack(fill="both",expand=True,pady=8)
    clip_wrap, listbox = ui.list_panel(clip_split, "复制文字或截图后会出现在这里")
    clip_wrap.pack(side="left",fill="both",expand=True)
    preview_panel = ttk.Frame(clip_split,style="Paper.TFrame",padding=12,width=245)
    preview_panel.pack(side="right",fill="y",padx=(10,0))
    preview_panel.pack_propagate(False)
    ttk.Button(preview_panel,text="图片另存为",command=export_picture).pack(side="bottom",fill="x")
    ttk.Button(preview_panel,text="复制内容",style="Accent.TButton",command=copy_back).pack(side="bottom",fill="x",pady=6)
    ttk.Label(preview_panel,text="内容预览",style="Count.TLabel",background=UI_CARD).pack(anchor="w")
    preview_image = ttk.Label(preview_panel,background=UI_CARD)
    preview_image.pack(pady=(10,0))
    preview_text = ttk.Label(preview_panel,background=UI_CARD,wraplength=220,justify="left")
    preview_text.pack(fill="x",pady=8)
    preview_detail = ttk.Label(preview_panel,style="Muted.TLabel",background=UI_CARD,wraplength=220)
    preview_detail.pack(anchor="w")
    clip_filter_row, clip_tag_entry = tag_field(clips_frame, do_tag_clips)
    clip_category.trace_add("write",lambda *_:refresh(False))
    clip_query.trace_add("write",lambda *_:refresh(False))

    snippet_query = tk.StringVar()
    visible_snippets = []
    sh = ui.title_line(snippets_frame, "常用内容")
    snippet_count = ttk.Label(sh, style="Count.TLabel")
    snippet_count.pack(side="right")
    hint(snippets_frame, "保存常用话术、地址、链接与模板 · 不受剪贴板历史清理影响 · 仅存本机")
    tools_row = row(snippets_frame)
    ttk.Entry(tools_row,textvariable=snippet_query).pack(side="left",fill="x",expand=True)
    button(tools_row, "清除搜索", lambda:snippet_query.set(""),side="right")
    wrap, snippet_list = ui.list_panel(snippets_frame, "还没有常用内容")
    wrap.pack(fill="both",expand=True,pady=8)
    snippet_preview = tk.Text(snippets_frame,height=5,font=(ui.FONT,11),wrap="word",
                              bg=UI_CARD,fg=UI_FG,relief="flat",padx=10,pady=10,state="disabled")
    snippet_preview.pack(fill="x")
    def selected_snippet():
        sel = snippet_list.curselection()
        return visible_snippets[sel[0]] if sel else None

    def preview_snippet(event=None):
        item = selected_snippet()
        snippet_preview.config(state="normal")
        snippet_preview.delete("1.0","end")
        if item:
            snippet_preview.insert("1.0",item["text"])
        snippet_preview.config(state="disabled")

    def refresh_snippets(*_):
        terms = snippet_query.get().casefold().split()
        visible_snippets[:] = [x for x in snippets if all(
            t in (x["title"]+" "+x["group"]+" "+x["text"]).casefold() for t in terms)]
        snippet_list.delete(0,"end")
        for item in visible_snippets:
            snippet_list.insert("end", f"  {item['group'] or '未分类'}   ·   {item['title']}")
        ui.finish_list(snippet_list)
        snippet_count.config(text=f"{len(snippets)} 项")
        preview_snippet()

    def edit_snippet(item=None, initial=""):
        win = tk.Toplevel(root)
        win.title("编辑常用内容" if item else "新增常用内容")
        win.geometry("520x420")
        win.transient(root)
        ui.reveal(win)
        panel = ttk.Frame(win,padding=18)
        panel.pack(fill="both",expand=True)
        title = tk.StringVar(value=item["title"] if item else preview(initial)[:60])
        group = tk.StringVar(value=item["group"] if item else "")
        ttk.Label(panel,text="名称").pack(anchor="w")
        ttk.Entry(panel,textvariable=title).pack(fill="x",pady=(2,8))
        ttk.Label(panel,text="分类（可自定义）").pack(anchor="w")
        ttk.Entry(panel,textvariable=group).pack(fill="x",pady=(2,8))
        editor = tk.Text(panel, wrap="word",font=(ui.FONT,11),undo=True,height=7)
        editor.insert("1.0",item["text"] if item else initial)
        editor.pack(fill="both",expand=True)
        def commit():
            body = editor.get("1.0","end-1c")
            if not body.strip() or not title.get().strip():
                messagebox.showwarning("内容不完整","请输入名称和内容。",parent=win)
                return
            value = dict(id=item["id"] if item else journal.identifier(),
                         title=title.get().strip(),group=group.get().strip(),text=body)
            if item:
                if item not in snippets:
                    return
                item.update(value)
            else:
                snippets.append(value)
            refresh_snippets()
            save_all()
            win.destroy()
        ttk.Button(panel,text="保存",style="Accent.TButton",command=commit).pack(side="right",pady=10)
        ttk.Button(panel,text="取消",command=win.destroy).pack(side="right",pady=10,padx=8)
        win.grab_set()

    def edit_selected_snippet():
        item = selected_snippet()
        if item:
            edit_snippet(item)
        else:
            status.config(text="请先选择常用内容")

    def copy_snippet(event=None):
        item = selected_snippet()
        if item:
            app.ignore_text = item["text"]
            if write_clipboard_text(item["text"]):
                status.config(text="已复制常用内容")
            else:
                status.config(text="复制失败")
        return "break"

    def delete_snippet():
        item = selected_snippet()
        if item and messagebox.askyesno("删除常用内容", f"删除「{item['title']}」？",parent=root):
            snippets.remove(item)
            refresh_snippets()
            save_all()

    def collect_clip():
        sel = selected_texts()
        if len(sel) != 1 or is_image_entry(sel[0]):
            status.config(text="请选择一条文字内容")
            return
        edit_snippet(initial=sel[0])

    snippet_actions = row(snippets_frame)
    button(snippet_actions,"新增",edit_snippet,"Accent.TButton")
    button(snippet_actions,"编辑",edit_selected_snippet)
    button(snippet_actions,"删除",delete_snippet,"Danger.TButton")
    button(snippet_actions,"复制内容",copy_snippet,"Accent.TButton","right")
    snippet_query.trace_add("write",refresh_snippets)
    snippet_list.bind("<<ListboxSelect>>",preview_snippet)
    snippet_list.bind("<Double-Button-1>",copy_snippet)
    snippet_list.bind("<Return>",copy_snippet)
    transfer = ttk.Menubutton(preview_panel,text="转存到…")
    transfer_menu = tk.Menu(transfer,tearoff=0)
    for label,kind in (("今日记录","notes"),("待办事项","tasks"),("常用内容","snippets")):
        transfer_menu.add_command(label=label,command=lambda k=kind:transfer_clip(k))
    transfer.configure(menu=transfer_menu)
    transfer.pack(side="bottom",fill="x")

    def open_search(event=None):
        if state["editing_note"] is not None or task_edit is not None:
            status.config(text="请先保存当前修改")
            return "break"
        win = tk.Toplevel(root)
        win.title("搜索工作台")
        win.transient(root)
        win.geometry("690x460")
        win.attributes("-topmost", True)
        ui.reveal(win)
        shell = ttk.Frame(win,padding=20)
        shell.pack(fill="both",expand=True)
        query = tk.StringVar()
        ttk.Label(shell,text="搜索全部内容",style="Title.TLabel").pack(anchor="w",pady=(0,10))
        field = ttk.Entry(shell,textvariable=query,font=(ui.FONT,14))
        field.pack(fill="x",pady=(0,8))
        ttk.Label(shell,text="关键词、日期、#标签  ·  ↑ ↓ 选择，Enter 打开",style="Muted.TLabel").pack(anchor="w")
        wrap, results_box = ui.list_panel(shell,"找不到匹配内容")
        wrap.pack(fill="both",expand=True,pady=10)
        results = []
        def find(*_):
            results[:] = search_center.search(query.get(),note_store.notes,tasks,store.all_items(),store.tags_for,pages=pages,snippets=snippets)
            results_box.delete(0,"end")
            for hit_ in results:
                results_box.insert("end",f"  {hit_.kind}   {preview(hit_.title)}   ·   {hit_.detail}")
            ui.finish_list(results_box)
            if results:
                results_box.selection_set(0)
        def move(delta):
            if results:
                index = max(0,min(len(results)-1,(results_box.curselection() or (0,))[0]+delta))
                results_box.selection_clear(0,"end")
                results_box.selection_set(index)
                results_box.see(index)
            return "break"
        def choose(event=None):
            selection = results_box.curselection()
            if not selection:
                return "break"
            hit_ = results[selection[0]]
            win.destroy()
            if hit_.kind=="记录":
                n=next((n for n in note_store.notes if n["id"]==hit_.value),None)
                if n:
                    notebook.select(notes_frame)
                    show_day(n["date"])
                    if n in displayed_notes:
                        index=displayed_notes.index(n)
                        notes_listbox.selection_set(index)
                        notes_listbox.see(index)
            elif hit_.kind=="待办":
                t=next((t for t in tasks if t["id"]==hit_.value),None)
                if t:
                    notebook.select(tasks_frame)
                    task_day_filter.set("")
                    task_query.set("")
                    mode.set("已完成" if t["completed"] else "待处理")
                    refresh_tasks()
                    if t in visible_tasks:
                        index=visible_tasks.index(t)
                        task_listbox.selection_set(index)
                        task_listbox.see(index)
            elif hit_.kind=="常用":
                notebook.select(snippets_frame)
                snippet_query.set("")
                for index,item in enumerate(visible_snippets):
                    if item["id"] == hit_.value:
                        snippet_list.selection_set(index)
                        snippet_list.see(index)
                        preview_snippet()
                        break
            else:
                notebook.select(clips_frame)
                state["clip_filter"]=None
                clip_category.set("全部")
                clip_query.set("")
                refresh()
                index=next((i for i,(t,p) in enumerate(displayed) if t==hit_.value),None)
                if index is not None:
                    listbox.selection_set(index)
                    listbox.see(index)
                    preview_clip()
            return "break"
        query.trace_add("write",find)
        find()
        field.bind("<Down>",lambda e:move(1))
        field.bind("<Up>",lambda e:move(-1))
        win.bind("<Escape>",lambda e:win.destroy())
        win.bind("<Return>",choose)
        results_box.bind("<Double-Button-1>",choose)
        ttk.Button(shell,text="打开选中",style="Accent.TButton",command=choose).pack(side="right")
        field.focus_force()
        return "break"

    notebook.search_btn.configure(command=open_search)
    root.bind("<Control-k>",open_search)

    # -- 绑定 ---------------------------------------------------------
    # 单击只选中（Listbox 默认行为，不绑额外处理，不粘贴、不藏窗口）；
    # Ctrl/Shift+单击是多选，留给置顶 / 拼接 / 打标签。
    # 双击 / 回车 = 只复制回剪贴板，窗口不藏，由用户自己按 Ctrl+V 粘贴
    # （v1.0.38）。想直接粘贴就点“粘贴到当前窗口”按钮。
    listbox.bind("<Double-Button-1>", on_clip_double_click)
    listbox.bind("<Return>", copy_back)
    listbox.bind("<<ListboxSelect>>", on_clip_select)
    note_input.bind("<Return>", on_note_input_return)
    note_input.bind("<Shift-Return>", lambda e: None)
    note_input.bind("<Control-z>", typing_undo)
    task_input.bind("<Control-z>", typing_undo)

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
        if not hit(notes_listbox, idx, event.y):
            return
        state["notes_rclick"] = idx
        notes_listbox.selection_clear(0, tk.END)
        notes_listbox.selection_set(idx)
        notes_menu.tk_popup(event.x_root, event.y_root)

    def on_clips_right_click(event):
        idx = listbox.nearest(event.y)
        if not hit(listbox, idx, event.y):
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
                    if fg and not any(fg in (w.winfo_id(), _user32.GetParent(w.winfo_id()))
                                      for w in (root, mini.panel, mini.tab, settings)):
                        app.last_fg_hwnd = fg
                except Exception:
                    pass
            # 直接读剪贴板、跟上次读到的比：不依赖剪贴板序号，
            # 序号那套在个别机器上可能一直不变，导致永远收不到。
            if not capture.allows(clipboard_seq()):
                dock_check()
                return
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
                        if notebook.select() is clips_frame:
                            status.config(text="已加入剪贴板历史")
                        debug_log(f"收到剪贴板（{len(text)} 字）")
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

    def mini_rows(page, date_str):
        source = tasks if page["kind"] == "tasks" else note_store.notes
        return journal.page_rows(source, page, date_str)

    def mini_commit(page, date_str, previous, replacement):
        is_task = page["kind"] == "tasks"
        source = tasks if is_task else note_store.notes
        before = list(source)
        # Keep the order and identity of unrelated entries, even on other pages.
        old_ids = {r["id"] for r in previous}
        new = iter(replacement)
        source[:] = [item for r in source
                     if (item := next(new, None) if r["id"] in old_ids else r) is not None]
        source.extend(new)
        if source == before:
            return
        if is_task:
            generated=productivity.advance_repeating(before,source,task_options)
            task_changes.remember(before, source, "便签修改", mode.get())
            refresh_tasks()
        else:
            note_changes.remember(before, source, "便签修改", date_str)
            refresh_notes()
        save_all()
        cloud.schedule()
        if is_task and generated:
            return journal.page_rows(source,page,date_str)

    def pages_changed():
        save_all()
        cloud.schedule()

    def show_calendar(parent=None):
        def records(when):
            if parent is mini.panel:
                mini.goto_date(when)
            else:
                notebook.select(notes_frame)
                show_day(when)
        def schedule(when):
            if parent is mini.panel:
                open_main("tasks")
            notebook.select(tasks_frame)
            task_query.set("")
            task_day_filter.set(when)
            refresh_tasks()
        calendar_ui.open_calendar(parent or root,note_store.notes,tasks,records,schedule,
                                  mini.current_day() if parent is mini.panel else (task_day_filter.get() or journal.today()) if notebook.select() is tasks_frame else day.get())

    def open_main(view=None):
        mini.flush()
        mini.hide()
        dock["away_since"] = None
        root.deiconify()
        expand_from_edge()
        root.lift()
        root.focus_force()
        if view == "settings":
            open_settings()
        elif view == "notes":
            quick_add()
        elif view and view.startswith("notes:"):
            notebook.select(notes_frame)
            show_day(view.split(":",1)[1])
            note_input.focus_set()
        elif view == "search":
            open_search()
        elif view:
            notebook.select({"tasks":tasks_frame,"clips":clips_frame,"snippets":snippets_frame}.get(view,clips_frame))

    def leave_main(expand=False):
        if task_edit is not None:
            if not messagebox.askyesno("尚在编辑", "保存当前待办再收起窗口吗？", parent=root):
                return
            save_task()
            if task_edit is not None:
                return
        if state["editing_note"] is not None:
            if not messagebox.askyesno("尚在编辑", "保存当前修改再收起窗口吗？", parent=root):
                return
            do_add_note()
            if state["editing_note"] is not None:
                return
        settings.withdraw()
        root.withdraw()
        if expand or use_float.get():
            mini.show()
            if expand:
                mini.expand(focus=True)

    def show_window():
        root.after(0, open_main)

    def toggle_window():
        """Keep the configured shortcut as explicit access to the full workspace."""
        def _toggle():
            if root.grab_current() or mini.popup:
                return
            action = hotkey_toggle_action(dock["collapsed"], bool(root.winfo_viewable()),
                                          dock["animating"])
            if action == "hide":
                leave_main()
            elif action == "show":
                open_main()
        root.after(0, _toggle)

    def on_close():
        leave_main()

    def do_quit():
        """Exit only after the pending draft and data have reached disk."""
        mini.flush()
        if not save_all() and not messagebox.askyesno("尚未保存", "写入失败，退出可能丢失修改。仍要退出吗？"):
            return
        automatic_backup(force=True)
        manager.closed = True
        manager.clear()
        stop_app()

    def stop_app():
        try:
            stop_tray_thread()
        except Exception:
            pass
        try:
            stop_hotkey_thread()
        except Exception:
            pass
        ui.cancel_pending(root)
        root.destroy()

    def tray_show():
        # 托盘线程里调进来：切回主线程再动窗口
        root.after(0, open_main)

    def tray_quit():
        root.after(0, do_quit)

    mini = floating.FloatingJournal(root, prefs, pages, mini_rows, mini_commit,
                                    pages_changed, open_main, save_all, sync_text, disk_text,
                                    toggle_capture=toggle_capture, capture_label=capture_label,
                                    edit_reminder=edit_task_reminder,task_details=lambda ident:task_options.get(ident,{}),
                                    edit_checklist=edit_task_checklist,confirm_complete=confirm_complete,open_calendar=show_calendar)
    def update_blocked():
        if cloud.busy or root.grab_current() or mini.popup:
            return "等待当前操作完成"
        if (state["editing_note"] is not None or task_edit is not None or
                note_input.get("1.0", "end-1c") or task_input.get("1.0", "end-1c") or due.get() or reminder.get() or lead_value.get() not in ("0","")):
            return "请先保存或取消正在编辑的内容"
        if any(isinstance(w, tk.Toplevel) and w not in (mini.panel, mini.tab, settings)
               for w in root.winfo_children()):
            return "请先关闭日报或其他弹窗"
        if mini.dirty() or mini.drag or mini.state in ("opening", "closing"):
            return "等待便签保存"
        return ""

    def save_for_update():
        mini.flush()
        ok = save_all()
        if ok:
            automatic_backup(force=True)
        return ok

    manager = updater.Controller(root, APP_VERSION, auto_update, update_text, update_btn,
                                 update_blocked, save_for_update, stop_app)
    def check_updates_main():
        open_settings()
        manager.click()
    notebook.update_btn.configure(command=check_updates_main)
    root.protocol("WM_DELETE_WINDOW", on_close)

    refresh_notes()
    refresh_tasks()
    refresh_snippets()
    refresh()
    if use_float.get():
        mini.show()
    else:
        note_input.focus_set()
    schedule_cleanup(60000)
    root.after(400, maintenance)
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
            "数据文件损坏，已从备份恢复。\n备份可能不含最后一次修改，请核对记录。"))
    if manager.frozen:
        updater.acknowledge(root, manager.exe, sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    if getattr(sys, "frozen", False) and len(sys.argv) == 3 and sys.argv[1] == updater.INSTALL:
        try:
            updater.install(Path(sys.executable).resolve(), sys.argv[2])
        except (ValueError, OSError):
            from tkinter import messagebox
            messagebox.showerror("更新未完成", "请检查程序目录权限。已保留原程序，请手动重新打开。")
    else:
        main()
