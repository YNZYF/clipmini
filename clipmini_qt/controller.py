from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
import struct
import hashlib
import sys
import time

from PySide6.QtCore import QObject, Signal, Slot, Property, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QImage, QDesktopServices, QCursor

from .clip_rules import sensitive, classify
import cloud_sync
import image_cache
import journal
import productivity
from .diagnostics import failure
from .features import Features
from .memory import Memory
from .focus import Focus
from .assistant import Assistant
from .desktop import DesktopGlass
from .desktop_pins import DesktopPins
from .platform_services import Services
import search_center


class Controller(QObject):
    changed = Signal()
    clipsChanged = Signal()
    tasksChanged = Signal()
    taskCatalogChanged = Signal()
    clipArrived = Signal(str)
    copySucceeded = Signal()
    textChanged = Signal()
    statusChanged = Signal()
    dailyReady = Signal(str)
    notification = Signal(str, str)
    inboxChanged = Signal()
    offerAI = Signal(bool,str,"QVariantMap")

    def offer_capture(self,image,text):
        if self.assistant.panelOpen or self.assistant.busy or self.paused:return
        if not self.tools.prefs["image_bar" if image else "text_bar"]:return
        if not image and len(text)>12000:return
        pos=QCursor.pos()
        area=self.tools.screenAt(pos.x(),pos.y())
        self.offerAI.emit(image,text,dict(area,cx=pos.x(),cy=pos.y()))

    @Property("QVariantList",notify=inboxChanged)
    def inbox(self):
        data=self.work.data
        dismissed=data.get("dismissed",{})
        rows=[]
        for task in data["tasks"]:
            if task["completed"]: continue
            key=task["id"]
            opt=data["task_options"].get(key,{})
            stamp=opt.get("delivered")
            if stamp and stamp==productivity.occurrence(task,opt) and dismissed.get(key)!=stamp:
                rows.append(dict(id=key,text=task["text"],due=task["due"],clock=opt["reminder"],stamp=stamp))
        return sorted(rows,key=lambda t:t["stamp"],reverse=True)

    @Slot(result="QVariantList")
    def agenda(self):
        today=date.today()
        limit=str(today+timedelta(days=7))
        current=str(today)
        tomorrow=str(today+timedelta(days=1))
        data=self.work.data
        pages={p["id"]:p["title"] for p in self.pages}
        rows=[]
        for task in data["tasks"]:
            due=task["due"]
            if task["completed"] or not due or due>limit: continue
            opt=data["task_options"].get(task["id"],{})
            label="逾期 "+due[5:] if due<current else "今天" if due==current else "明天" if due==tomorrow else due[5:]
            rows.append(dict(id=task["id"],text=task["text"],dateLabel=label,due=due,
                             clock=opt.get("reminder",""),pageTitle=pages.get(task.get("page") or "@tasks","待办事项"),
                             late=due<current,stamp=""))
        return sorted(rows,key=lambda r:(r["due"],r["clock"] or "24:00"))

    @Slot(str,str)
    def acknowledge(self,key,stamp):
        def apply():
            d=self.work.data
            dismissed=dict(d.get("dismissed",{}))
            dismissed[key]=stamp
            self.work.store.commit(dict(d,dismissed=dismissed))
        self.mutate("reminder.acknowledge",apply,False)

    @Slot(int,result="QVariantMap")
    def dueIn(self,minutes):
        when=datetime.now()+timedelta(minutes=minutes)
        if when.microsecond: when+=timedelta(seconds=1)
        return dict(day=when.date().isoformat(),clock=when.strftime("%H:%M:%S"))

    @Slot(str,str,int,result=str)
    def remindAt(self,day,clock,lead):
        if not clock.strip(): return "未设置提醒"
        try:
            due=datetime.strptime((day.strip() or journal.today())+" "+clock.strip(),"%Y-%m-%d %H:%M:%S" if clock.count(":")==2 else "%Y-%m-%d %H:%M")
            stamp=due-timedelta(minutes=lead)
            if stamp<=datetime.now():return "提醒时间已过，保存后将立即提醒"
            return stamp.strftime("%m 月 %d 日  %H:%M:%S 提醒")
        except (ValueError,OverflowError): return "日期或时间格式不正确"
    # QML forms are independent: no editing flag can block navigation or close.
    def __init__(self, workspace, folder, log, account_api=False):
        super().__init__()
        self.work, self.folder, self.log = workspace, folder, log
        self._draft = workspace.note_text()
        self._pending = False
        self._status = "本机已保存"
        self._sync = "未配对 · 本地模式"
        self._error = ""
        self.timer = QTimer(self, interval=450, singleShot=True)
        self.timer.timeout.connect(self.flush)
        self.cloud = cloud_sync.SyncLoop(workspace.data.get("sync", {}), workspace.snapshot,
                                         self.apply_cloud, self.sync_status)
        self.saved_pair = self.cloud.pair
        if self.privacyMode != "sync":
            self.cloud.pause()
            self._sync = "离线版 · 仅本机" if self.offline else "本机版 · 未同步"
        elif self.cloud.pair and workspace.data.get("qt_sync_enabled") and self.pair_matches():
            self.cloud.schedule(0)
        elif self.cloud.pair:
            self.cloud.pair = None
            self.sync_status("已配对 · 同步未启用" if self.pair_matches() else "请重新导入本目录的配对文件")
        self.poll = QTimer(self, interval=1000)
        self.poll.timeout.connect(self.tick)
        self.poll.start()
        self.clipboard = QGuiApplication.clipboard()
        self.clipboard.dataChanged.connect(self.capture)
        self._ignore_clip = False
        self._native_clip_sequence = None
        self._native_clip_owner = None
        self._last_cleanup = 0
        self._scan = None
        self.cleanupTimer = QTimer(self,interval=20,singleShot=True)
        self.cleanupTimer.timeout.connect(self.cleanupBatch)
        self._next_second = 0
        self._minute = None
        self._projection_state=self._projection_values()
        self.changed.connect(self._refresh_projections)
        self._retry_cloud = 0
        self._calendar_day = journal.today()
        self._tools = Features(self)
        self._memory = Memory(self)
        self._desktop_pins = DesktopPins(self)
        self._focus=Focus(self)
        self._assistant = Assistant(self, account_api=account_api)
        from .notebook import Notebook
        self._book=Notebook(self)
        self._services = Services(self)
        from .conversion.manager import ConversionManager
        self._conversion=ConversionManager(self)
        self._desktop = DesktopGlass(self)
        self._backup_at = 0
        self._undo = {"tasks": [], "clips": []}
        self._drafts = {}
        self.draftTimer = QTimer(self, interval=320, singleShot=True)
        self.draftTimer.timeout.connect(self.persistDrafts)

    def _projection_values(self):
        d=self.work.data
        # Store commits replace their validated snapshot; field tuples
        # compare exact values even when unchanged fields are freshly copied.
        return ((d["history"],d["pinned"],d.get("clip_slots"),d.get("clip_tags"),d.get("image_cleanup")),
                (self.work.kind,self.work.page,d["tasks"],d["task_options"],d.get("row_pins")),
                (d["tasks"],d["task_options"],d.get("dismissed"),d.get("repeat_sent")))

    def _refresh_projections(self):
        current=self._projection_values()
        old=self._projection_state
        self._projection_state=current
        if current[0]!=old[0]:self.clipsChanged.emit()
        if current[1]!=old[1]:self.tasksChanged.emit()
        if current[2]!=old[2]:
            self.taskCatalogChanged.emit()
            self.invalidateReminders()
            self.inboxChanged.emit()

    @Slot(str,"QVariantMap")
    def stageDraft(self,page,value):
        if not page: return
        self._drafts[page] = value if value.get("quick") or value.get("text") or value.get("due") or value.get("clock") else {}
        self.draftTimer.start()

    @Slot(str,result="QVariantMap")
    def readDraft(self,page):
        if not page: return {}
        if page in self._drafts: return self._drafts[page]
        return self.work.store.read_draft(page)

    @Slot(result=bool)
    def persistDrafts(self):
        self.draftTimer.stop()
        if not self._drafts: return True
        try:
            self.work.store.save_drafts(self._drafts)
            self._drafts.clear()
            return True
        except Exception as exc:
            self.failed("draft.persist",exc)
            return False

    @Property(QObject,constant=True)
    def conversion(self):return self._conversion

    @Property(QObject,constant=True)
    def assistant(self): return self._assistant

    @Property(QObject,constant=True)
    def focusClock(self):return self._focus

    @Property(QObject,constant=True)
    def tools(self): return self._tools

    @Property(QObject,constant=True)
    def memory(self):return self._memory

    @Property(QObject,constant=True)
    def desktopPins(self): return self._desktop_pins

    @Property(QObject,constant=True)
    def desktop(self): return self._desktop

    @Property(QObject,constant=True)
    def services(self): return self._services

    @Property("QVariantList", notify=changed)
    def pages(self): return self.work.pages()
    @Property(str, notify=changed)
    def pageId(self): return self.work.page or ("@tasks" if self.work.kind=="tasks" else "")
    @Property(str, notify=changed)
    def kind(self): return self.work.kind
    @Property(str, notify=changed)
    def day(self): return self.work.day
    @Property(str, notify=textChanged)
    def noteText(self): return self._draft
    @Property(str, notify=statusChanged)
    def status(self): return self._status
    @Property(str, notify=statusChanged)
    def syncStatus(self): return self._sync
    @Property(str, notify=statusChanged)
    def errorText(self): return self._error
    @Property("QVariantList", notify=tasksChanged)
    def tasks(self):
        opts = self.work.data["task_options"]
        return [dict(t, options=opts.get(t["id"],{}), clock=opts.get(t["id"],{}).get("reminder",""),
                     lead=opts.get(t["id"],{}).get("lead_minutes",0))
                for t in sorted(self.work.rows(), key=lambda t: (t["id"] not in self.work.data.get("row_pins",[]),t.get("position",10**9),bool(t["completed"]),t["due"] or "9999"))] if self.kind=="tasks" else []
    def _ordered_clips(self):
        data=self.work.data
        slots=data.get("clip_slots",[])
        count=len(data["history"])+len(data["pinned"])
        positions={i for i in slots if type(i) is int and 0<=i<count} if isinstance(slots,list) else set()
        if len(positions)!=len(data["pinned"]):positions=set(range(len(data["pinned"])))
        fixed,normal=iter(data["pinned"]),iter(data["history"])
        return ((next(fixed if i in positions else normal),i in positions) for i in range(count))

    @Property("QVariantList", notify=clipsChanged)
    def clips(self):
        tags=self.work.data.get("clip_tags",{})
        return [dict(text=t,pinned=pinned,image=self.image_url(t),category=search_center.clip_kind(t),
                     detail=classify(t),tags=tags.get(t,[])) for t,pinned in self._ordered_clips()]

    @Slot(str,result="QVariantList")
    def searchClipPositions(self,query):
        terms=query.lower().split()
        if not terms:return list(range(len(self.work.data["history"])+len(self.work.data["pinned"])))
        tags=self.work.data.get("clip_tags",{})
        # Searching needs only text and tags, not image paths, category
        # classification and an entire QVariant projection for every keystroke.
        found=[]
        for i,(value,_) in enumerate(self._ordered_clips()):
            body=(value+" "+" ".join(tags.get(value,[]))).lower()
            if all(word in body for word in terms):found.append(i)
        return found

    @Property(bool, notify=changed)
    def paused(self): return bool(self.work.data.get("capture_paused"))

    @Property(str,notify=changed)
    def resumeTime(self):
        until=self.work.data.get("capture_resume")
        if self.paused and type(until) is int and 0<until<32503680000:
            return datetime.fromtimestamp(until).strftime("%H:%M:%S")
        return ""
    @Property(int, notify=changed)
    def retention(self): return image_cache.settings(self.work.data.get("image_cleanup"))["days"]

    def set_error(self, message):
        self._error = message
        self.statusChanged.emit()

    def sync_status(self, message):
        self._sync = message
        self.statusChanged.emit()
        if "异常" in message or "HTTP" in message or "失败" in message:
            self.log.warning("sync status: %s", message)

    def failed(self, event, exc):
        failure(self.log,event,exc)
        self.set_error("操作未保存，请检查输入或磁盘权限")

    def mutate(self, event, callback, cloud=True):
        if not self.flush():
            return False
        try:
            keys = ("tasks","task_options","row_pins") if event in ("task.delete","task.toggle","task.save","task.date","task.details") else ("history","pinned","clip_tags","clip_slots") if event in ("clipboard.delete","clip.join","clipboard.order","clipboard.pin") else ()
            before = {k:self.work.data.get(k,[] if k in ("row_pins","clip_slots") else {}) for k in keys}
            callback()
            if keys:
                history=self._undo["tasks" if "tasks" in keys else "clips"]
                history.append((before,journal.digest({k:self.work.data.get(k,{}) for k in keys})))
                del history[:-15]
            self._draft = self.work.note_text()
            self.textChanged.emit()
            self.changed.emit()
            self.set_error("")
            self.log.info("%s success",event)
            if cloud:
                self.cloud.schedule()
            return True
        except (ValueError, TypeError) as exc:
            failure(self.log,event,exc)
            # Only explicit safe validation messages leave Python.
            self.set_error("请检查名称、日期或提醒设置")
        except Exception as exc:
            self.failed(event,exc)
        return False

    @Slot(str)
    def editNote(self, text):
        if self.kind != "notes" or text == self._draft:
            return
        self._draft, self._pending = text, True
        self._status = "正在保存…"
        self.textChanged.emit()
        self.statusChanged.emit()
        self.timer.start()

    @Slot(result=bool)
    def flush(self):
        self.timer.stop()
        if not self.persistDrafts(): return False
        if not self._pending:
            return True
        try:
            self.work.write(self._draft)
            self._pending = False
            self._status = "本机已保存"
            self.statusChanged.emit()
            self.cloud.schedule()
            return True
        except Exception as exc:
            self._status = "本机保存失败 · 内容仍在编辑器"
            self.failed("note.save",exc)
            return False

    @Slot(str, result=bool)
    def selectPage(self, ident):
        if ident == self.pageId: return self.flush()
        return self.mutate("page.select", lambda:self.work.select(ident), False)
    @Slot(str,str,result=bool)
    def newPage(self, kind, title):
        return self.mutate("page.create",lambda:self.work.new_page(kind,title))
    @Slot(int)
    def shiftDay(self, delta):
        self.mutate("day.select",lambda:setattr(self.work,"day",(date.fromisoformat(self.day)+timedelta(days=delta)).isoformat()),False)
    @Slot(int,result=str)
    def dateOffset(self, delta): return (date.today()+timedelta(days=delta)).isoformat()
    @Slot()
    def today(self):
        self.mutate("day.today",lambda:setattr(self.work,"day",journal.today()),False)
    @Slot()
    def undoNote(self):
        self.mutate("note.undo", self.work.undo)
    @Slot(str,str,str,str,int,result=bool)
    def saveTask(self,ident,text,due,clock,lead):
        try:
            due = journal.parse_due(due)
        except ValueError:
            self.set_error("日期请用年-月-日，也可以点今天或明天")
            return False
        if clock:
            try:
                fmt="%H:%M:%S" if clock.count(":")==2 else "%H:%M"
                clock = datetime.strptime(clock.strip(),fmt).strftime(fmt)
            except ValueError:
                self.set_error("时间请用 24 小时制，例如 14:30")
                return False
            due = due or journal.today()
        return self.mutate("task.save",lambda:self.work.save_task(ident,text,due,clock,lead if clock else 0))
    @Slot(str,result=bool)
    def toggleTask(self, ident):
        return self.mutate("task.toggle",lambda:self.work.toggle_task(ident))
    @Slot(str)
    def deleteTask(self, ident):
        self.mutate("task.delete",lambda:self.work.delete_task(ident))

    def apply_cloud(self, doc, changed, conflicts):
        try:
            if conflicts:
                productivity.write_backup(self.tools.folder,self.tools.payload(),manual=True)
            self.work.apply_cloud(doc, self.cloud.state, conflicts)
        except Exception:
            # SyncLoop advanced its baseline before durable apply. Restore last saved baseline.
            self.cloud.state = self.work.data.get("sync", {})
            self.cloud.schedule(45)
            raise
        if changed:
            self._draft = self.work.note_text()
            self.textChanged.emit()
            self.changed.emit()
        if conflicts:
            self.set_error("云端存在同时修改，已保留冲突记录")

    @staticmethod
    def pair_id(value):
        # Bind a database to the selected Worker and encryption key. Token rotation is safe.
        return hashlib.sha256((value["url"]+"\n"+value["encryption"]).encode()).hexdigest()

    def pair_matches(self):
        return bool(self.saved_pair and self.work.data.get("qt_pair_id")==self.pair_id(self.saved_pair))

    @Property(str,notify=changed)
    def privacyMode(self):
        mode=self.work.data.get("privacy_mode","local")
        return mode if mode in ("sync","local","offline") else "offline"

    @Property(bool,notify=changed)
    def offline(self):
        return self.privacyMode=="offline"

    @Slot(str,result=bool)
    def setPrivacyMode(self,mode):
        if mode not in ("sync","local","offline"): return False
        if mode==self.privacyMode: return True
        if mode=="offline" and self.services.busy:
            self.set_error("正在检查或下载更新，请稍后再切换离线版")
            return False
        enable=mode=="sync" and self.pair_matches()
        if not self.tools.change("privacy.mode",lambda d:d.update(privacy_mode=mode,qt_sync_enabled=enable)):
            return False
        self.cloud.pause()
        if self.offline:
            self.assistant.cancel()
            self.sync_status("离线版 · 仅本机")
        elif enable:
            self.cloud.pair=self.saved_pair
            self.cloud.schedule(0)
        else:
            self.sync_status("同步版 · 请导入配对" if mode=="sync" else "本机版 · 未同步")
        self.services.refreshNetwork()
        return True

    @Property(str,constant=True)
    def installerUrl(self):
        from updater import MIRROR
        return MIRROR+"/download"

    @Slot()
    def copyInstallerUrl(self):
        self.writeClipboard(self.installerUrl)

    @Slot(result=bool)
    def downloadInstaller(self):
        return not self.offline and QDesktopServices.openUrl(QUrl(self.installerUrl))

    @Slot()
    def syncNow(self):
        if self.privacyMode!="sync": return
        if not self.flush(): return
        if not self.pair_matches():
            self.sync_status("请先导入配对文件")
            return
        try:
            self.work.store.commit(dict(self.work.data,qt_sync_enabled=True))
            self.cloud.pair = self.saved_pair
            self.cloud.schedule(0)
        except Exception as exc: self.failed("sync.enable",exc)
    @Slot(QUrl,result=bool)
    def pairFile(self, url):
        if self.privacyMode!="sync": return False
        def pair():
            if self.cloud.busy:
                raise ValueError("Sync busy")
            if not url.isLocalFile() or url.host():raise ValueError
            path=Path(url.toLocalFile())
            if not path.is_file() or path.is_symlink():raise ValueError
            with path.open("rb") as f:raw=f.read(16385)
            if len(raw)>16384:raise ValueError
            value = cloud_sync.read_pair(raw)
            identity=self.pair_id(value)
            previous=self.work.data.get("qt_pair_id")
            if not previous and self.saved_pair:previous=self.pair_id(self.saved_pair)
            baseline=self.work.data.get("sync",{}) if identity==previous else {}
            cloud_sync.store_pair(value)
            self.work.store.commit(dict(self.work.data,qt_sync_enabled=True,
                                        qt_pair_id=identity,sync=baseline))
            self.saved_pair = value
            self.cloud.state = baseline
            self.cloud.pair = value
            self.cloud.schedule(0)
        return self.mutate("sync.pair",pair,False)

    def image_path(self,text):
        prefix = "[图片] "
        if not text.startswith(prefix): return None
        name = text[len(prefix):]
        if not image_cache.NAME.fullmatch(name): return None
        p = self.folder/"clipmini-v3-images"/name
        return p if p.is_file() and not p.is_symlink() else None

    def image_url(self,text):
        p = self.image_path(text)
        return QUrl.fromLocalFile(str(p)).toString() if p else ""

    @Property(QObject,constant=True)
    def notebook(self):return self._book

    def ignoreNativeClipboard(self,sequence,owner=None):
        # Windows may notify after native SetClipboardData, and synthesize
        # another clipboard format on demand. Only our exact sequence or
        # continued native panel ownership suppresses capture; other writers
        # are processed normally, not ignored for an arbitrary time window.
        self._native_clip_sequence=sequence
        self._native_clip_owner=owner

    def capture(self):
        if self._native_clip_sequence is not None:
            from .clip_target import clipboard_sequence,clipboard_owner
            current=clipboard_sequence()
            if current==self._native_clip_sequence or (self._native_clip_owner is not None and clipboard_owner()==self._native_clip_owner):
                self._native_clip_sequence=current
                return
            self._native_clip_sequence=None
            self._native_clip_owner=None
        if getattr(self,"_book",None) and self._book.busy:return
        if self.paused or self._ignore_clip or self.assistant.configuring: return
        try:
            mime = self.clipboard.mimeData()
            is_image=bool(mime and mime.hasImage())
            if is_image:
                original=self.clipboard.image()
                w,h=original.width(),original.height()
                stride=(w*3+3)&~3
                size=stride*h
                if original.isNull() or size>64*1024*1024: return
                # Let Qt swizzle channels; stream rows instead of allocating another full BMP.
                image=original.convertToFormat(QImage.Format.Format_BGR888)
                if image.isNull(): return
                raw=image.constBits()
                pitch=image.bytesPerLine()
                padding=bytes(stride-w*3)
                stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
                folder=self.folder/"clipmini-v3-images"
                folder.mkdir(exist_ok=True)
                for i in range(100):
                    name=stamp+(f"-{i}" if i else "")+".bmp"
                    try:
                        with (folder/name).open("xb") as f:
                            f.write(struct.pack("<2sIHHIIiiHHIIiiII",b"BM",54+size,0,0,54,40,w,h,1,24,0,size,0,0,0,0))
                            for y in range(h-1,-1,-1):
                                f.write(raw[y*pitch:y*pitch+w*3])
                                if padding: f.write(padding)
                        break
                    except FileExistsError: continue
                else: return
                text="[图片] "+name
            elif mime and mime.hasText(): text=mime.text()
            else: return
            if not text.strip() or len(text)>2_000_000 or text.strip().startswith("sk-") or self.assistant.containsKey(text): return
            if not is_image and self.tools.prefs["sensitive_filter"] and sensitive(text):return
            tags=[] if is_image else self.tools.classifyClip(text)
            if tags is None:return
            if self.work.store.capture(text,tags):
                self.changed.emit()
                self.clipArrived.emit(text)
            self.offer_capture(is_image,text)
        except Exception as exc: self.failed("clipboard.capture",exc)

    @Slot(str,result=bool)
    def copyClip(self,text):
        p=self.image_path(text)
        value=QImage(str(p)) if p else text
        self.writeClipboard(value)
        ok=(not value.isNull() and self.clipboard.mimeData().hasImage()) if p else self.clipboard.text()==text
        if ok:self.copySucceeded.emit()
        return ok

    @Slot(str)
    def copyPlain(self,text):
        self.clipboard.setText(text)

    def writeClipboard(self,value):
        self._ignore_clip=True
        try:
            if isinstance(value,QImage):self.clipboard.setImage(value)
            else:self.clipboard.setText(value)
        finally: QTimer.singleShot(100,lambda:setattr(self,"_ignore_clip",False))

    @Slot(str)
    def pinClip(self,text):
        def change():
            d=deepcopy(self.work.data)
            d.pop("clip_slots",None)
            src,dst=("pinned","history") if text in d["pinned"] else ("history","pinned")
            if text in d[src]:
                d[src].remove(text); d[dst].insert(0,text)
            self.work.store.commit(d)
        self.mutate("clipboard.pin",change,False)
    @Slot(str)
    def deleteClip(self,text):
        def change():
            d=deepcopy(self.work.data)
            for k in ("pinned","history"): d[k]=[v for v in d[k] if v!=text]
            d.get("clip_tags",{}).pop(text,None)
            self.work.store.commit(d)
        self.mutate("clipboard.delete",change,False)
    @Slot()
    def pauseCapture(self):
        self.pauseFor(0 if self.paused else -1)

    @Slot(int)
    def pauseFor(self,minutes):
        if minutes not in (-1,0,5,15,60):return
        def change():
            d=dict(self.work.data,capture_paused=minutes!=0)
            d.pop("capture_resume",None)
            if minutes>0:d["capture_resume"]=int(time.time())+minutes*60+1
            self.work.store.commit(d)
        if self.mutate("clipboard.pause",change,False) and minutes==0:
            self.tools.message.emit("已恢复记录，仅记录接下来复制的内容")
    @Slot(int)
    def setRetention(self,days):
        def change():
            d=deepcopy(self.work.data); d["image_cleanup"]={"days":days,"last":0}
            self.work.store.commit(d); self._last_cleanup=0
        self.mutate("clipboard.retention",change,False)
    @Slot()
    def openLogs(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder/"clipmini-v3.log")))

    def invalidateReminders(self):
        self._next_second = 0
        self._minute = None

    def tick(self):
        try:
            self.focusClock.tick()
            if self._pending and not self.flush(): return
            until=self.work.data.get("capture_resume")
            if self.paused and type(until) is int and 0<until<=time.time():
                self.pauseFor(0)
            current = journal.today()
            if self._calendar_day != current:
                if self.work.day == self._calendar_day: self.today()
                self._calendar_day = current
                self.inboxChanged.emit()
            if self.privacyMode=="sync" and time.monotonic() >= self._retry_cloud:
                try:
                    self.cloud.tick()
                except Exception as exc:
                    self._retry_cloud = time.monotonic()+30
                    failure(self.log,"sync.tick",exc)
                    self.sync_status("同步异常 · 30 秒后重试")
            if time.monotonic()>=self._backup_at:
                self._backup_at=time.monotonic()+900
                try: self.tools.scheduleAutomatic()
                except Exception as exc: failure(self.log,"backup",exc)
            now=datetime.now()
            report=self.tools.prefs["report_time"]
            if (report and now.strftime("%H:%M")>=report and self.work.data.get("last_report")!=current
                    and not self.assistant.panelOpen and not self.assistant.busy):
                material=self.tools.material(current)
                if material and self.tools.change("report.preview",lambda d:d.update(last_report=current)):
                    self.dailyReady.emit(material)
            minute=now.replace(second=0,microsecond=0)
            # Recalculate once per minute, or on the next sub-minute deadline.
            scan=self._minute!=minute or (self._next_second and now.second>=self._next_second)
            pending=[] if not scan else list(productivity.reminders(
                self.work.data["tasks"],self.work.data["task_options"],now))
            if scan:
                prefix=now.strftime("%Y-%m-%dT%H:%M:")
                self._next_second=min((int(stamp[-2:]) for task in self.work.data["tasks"]
                    if not task["completed"] and (stamp:=productivity.occurrence(task,self.work.data["task_options"].get(task["id"],{}))).startswith(prefix)
                    and int(stamp[-2:])>now.second),default=0)
            interval=self.tools.prefs["nag_minutes"]
            if interval in (5,15,30,60) and self._minute!=minute:
                prior=self.work.data.get("repeat_sent",{})
                for t in self.inbox:
                    last=prior.get(t["id"],{})
                    stamp=last.get("time") if last.get("stamp")==t["stamp"] else t["stamp"]
                    if stamp and stamp<=(minute-timedelta(minutes=interval)).isoformat(timespec="minutes"):
                        pending.append((t,t["stamp"]))
            if pending:
                d=deepcopy(self.work.data)
                for t,stamp in pending:
                    d["task_options"][t["id"]]["delivered"]=stamp
                    d.setdefault("repeat_sent",{})[t["id"]]=dict(stamp=stamp,time=minute.isoformat(timespec="minutes"))
                active={t["id"] for t in d["tasks"] if not t["completed"]}
                d["repeat_sent"]={k:v for k,v in d["repeat_sent"].items() if k in active}
                self.work.store.commit(d)
                self.inboxChanged.emit()
                if len(pending)==1:
                    self.notification.emit("待办提醒",pending[0][0]["text"])
                else:
                    self.notification.emit("待办提醒",f"有 {len(pending)} 项待办需要处理，请打开轻延查看")
                self.log.info("reminder delivered count=%d",len(pending))
            self._minute=minute
            if time.monotonic()-self._last_cleanup>60 or not self._last_cleanup:
                self._last_cleanup=time.monotonic()
                self.clean_images()
        except Exception as exc: self.failed("background.tick",exc)

    @Slot()
    @Slot(str)
    def undoAction(self,scope="tasks"):
        history=self._undo.get(scope)
        if not history:
            self.tools.message.emit("没有可撤回的操作")
            return
        before,expected=history[-1]
        if expected!=journal.digest({k:self.work.data.get(k,{}) for k in before}):
            self.set_error("数据已变化，无法安全撤回")
            return
        if self.mutate("action.undo",lambda:self.work.store.commit({**self.work.data,**before}),"tasks" in before):
            history.pop()

    def clean_images(self):
        if self._scan is not None: return
        cfg=image_cache.settings(self.work.data.get("image_cleanup"))
        now=time.time()
        if not image_cache.due(cfg,now): return
        self._scan_days=cfg["days"]
        self._removed=self._skipped=0
        self._scan=image_cache.scan(self.folder/"clipmini-v3-images",self._scan_days,
            lambda name:"[图片] "+name in self.work.data["pinned"],now)
        self.cleanupTimer.start()

    @Slot()
    def stopCleanup(self):
        self.cleanupTimer.stop()
        if self._scan is not None:
            self._scan.close()
            self._scan=None

    def cleanupBatch(self):
        if self._scan is None: return
        if self.retention!=self._scan_days:
            self.stopCleanup()
            self._last_cleanup=0
            return
        expired=set()
        deadline=time.monotonic()+.005
        finished=False
        try:
            for _ in range(16):
                name=next(self._scan,StopIteration)
                if name is StopIteration:
                    finished=True
                    break
                if name is False: self._skipped+=1
                elif isinstance(name,str): expired.add("[图片] "+name)
                if time.monotonic()>=deadline: break
        except Exception as exc:
            failure(self.log,"images.scan",exc)
            self.stopCleanup()
        # Merge each slice into current state. No stale snapshot across UI events.
        try:
            self._removed+=len(expired)
            data=self.work.data
            changed=bool(expired.intersection(data["history"]) or expired.intersection(data.get("clip_tags",{})))
            if changed or finished:
                d=data.copy()
                if changed:
                    d["history"]=[t for t in data["history"] if t not in expired]
                    d["clip_tags"]={k:v for k,v in data.get("clip_tags",{}).items() if k not in expired}
                if finished:
                    d["image_cleanup"]=dict(days=self._scan_days,last=int(time.time()),count=self._removed)
                    self.log.info("images cleanup removed=%d skipped=%d",self._removed,self._skipped)
                    self.stopCleanup()
                self.work.store.commit(d)
                if changed: self.changed.emit()
            if self._scan is not None: self.cleanupTimer.start()
        except Exception as exc:
            self.stopCleanup()
            self.failed("images.cleanup",exc)
