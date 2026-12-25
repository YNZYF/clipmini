"""Device-only notebook. Capture only after an explicit hotkey."""
import ctypes, json, uuid, time
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl, QTimer, QSaveFile, QIODevice
from PySide6.QtGui import QDesktopServices
from .clip_rules import sensitive

class Notebook(QObject):
    changed=Signal()
    selected=Signal(int,str)
    notice=Signal(str)
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.serial=0
        self.selected.connect(self.finishSelection)
        self.base=host.folder/"qingyan-notebook"
        self.busy=False
        self.items={}
        for p in self.base.glob("*.json"):
            try:
                row=json.loads(p.read_text("utf-8"))
                if row["uid"]==p.stem:self.items[p.stem]=row
            except (OSError,ValueError,KeyError,TypeError):
                host.log.warning("Unreadable notebook item")

    @Property("QVariantList",notify=changed)
    def rows(self):
        return sorted(self.items.values(),key=lambda r:(r["star"],r["stamp"]),reverse=True)

    @Slot("QVariantMap",result=str)
    def put(self,data):
        uid=data.get("uid") or uuid.uuid4().hex
        if data.get("uid") and uid not in self.items:return ""
        row=dict(uid=uid,hue=-1,floats=[],rich="",book=False,star=False,trash=False,title="",body="",group="",tags="",kind="文字",links=[],stamp=0)
        row.update({k:v for k,v in data.items() if k in row and k!="uid"})
        row["stamp"]=int(time.time()*1000)
        try:
            self.base.mkdir(parents=True,exist_ok=True)
            raw=json.dumps(row,ensure_ascii=False).encode()
            out=QSaveFile(str(self.base/(uid+".json")))
            if not out.open(QIODevice.WriteOnly) or out.write(raw)!=len(raw) or not out.commit():raise OSError()
        except (OSError,ValueError,TypeError):
            self.notice.emit("保存失败，请检查本机磁盘")
            return ""
        self.items[uid]=row
        self.changed.emit()
        return uid

    @Slot(str,result=bool)
    def reveal(self,url):
        u=QUrl(url)
        if u.scheme() in ("http","https") or (u.isLocalFile() and Path(u.toLocalFile()).exists()):
            return QDesktopServices.openUrl(u)
        return False

    @Slot("QVariantList",result="QVariantList")
    def files(self,urls):
        result=[]
        for raw in urls:
            u=QUrl(raw)
            if u.isLocalFile() and not u.host():
                p=Path(u.toLocalFile())
                result.append(dict(name=p.name or str(p),url=u.toString(),image=p.suffix.lower() in (".jpg",".png",".jpeg",".webp",".bmp")))
            elif u.scheme() in ("https","http"):
                result.append(dict(name=u.toString(),url=u.toString(),image=False))
        return result

    @Slot(result=bool)
    def collect(self):
        return self.ingest(self.host.clipboard.mimeData())

    def ingest(self,mime):
        cb=self.host.clipboard
        if not mime:return False
        links=self.files(mime.urls()) if mime.hasUrls() else []
        body=mime.text() if mime.hasText() else ""
        if links and any(QUrl(a["url"]).isLocalFile() for a in links):
            kind="文件"
            body=""
        elif mime.hasImage():
            img=cb.image()
            if img.isNull() or img.sizeInBytes()>128*1024*1024:return False
            try:self.base.mkdir(parents=True,exist_ok=True)
            except OSError:return False
            p=self.base/(uuid.uuid4().hex+".png")
            if not img.save(str(p),"PNG"):return False
            links=[dict(name="收集的图片",url=QUrl.fromLocalFile(str(p)).toString(),image=True)]+links
            kind="图片"
            body=""
        elif body.strip() or links:
            if self.host.tools.prefs["sensitive_filter"] and sensitive(body):
                self.notice.emit("敏感内容未收集")
                return False
            url=QUrl(body.strip())
            if not links and url.scheme() in ("http","https") and url.host() and not any(c.isspace() for c in body.strip()):
                links=self.files([url])
            kind="链接" if links else "文字"
        else:return False
        key=self.put(dict(body=body,title=links[0]["name"] if links else "",links=links,kind=kind))
        if key:self.notice.emit("已收集到灵机一动 · "+kind)
        return bool(key)

    @Slot(str,result=str)
    def iconFor(self,url):
        from PySide6.QtCore import QFileInfo,QBuffer
        from PySide6.QtWidgets import QFileIconProvider
        u=QUrl(url)
        if not u.isLocalFile() or u.host():return ""
        if not hasattr(self,"icons"):self.icons={}
        if url not in self.icons:
            icon=QFileIconProvider().icon(QFileInfo(u.toLocalFile()))
            buf=QBuffer()
            buf.open(QIODevice.WriteOnly)
            if not icon.pixmap(64,64).save(buf,"PNG"):return ""
            if len(self.icons)>=200:self.icons.pop(next(iter(self.icons)))
            self.icons[url]="data:image/png;base64,"+bytes(buf.data().toBase64()).decode()
        return self.icons[url]

    @Slot(str,result=str)
    def legacy(self,value):
        import re
        from PySide6.QtGui import QTextDocument
        doc=QTextDocument()
        if re.search(r"(?m)^(?:#{1,6} |[-*] |\|.*\|)|\*\*[^\n]+\*\*",value):
            doc.setMarkdown(value.replace("<","&lt;").replace("![","["))
        else:doc.setPlainText(value)
        return doc.toHtml()

    @Slot(QObject,result=str)
    def plain(self,quick):
        return quick.textDocument().toPlainText()

    @Slot(QObject,int,int,str,result=int)
    def style(self,quick,a,b,action):
        from PySide6.QtGui import QTextCursor,QTextCharFormat,QTextListFormat,QTextTableFormat,QFont,QTextLength
        doc=quick.textDocument()
        c=QTextCursor(doc)
        c.setPosition(a)
        c.setPosition(b,QTextCursor.KeepAnchor)
        c.beginEditBlock()
        if action in ("列表","编号"):
            if c.currentList():
                fmt=c.blockFormat()
                fmt.setObjectIndex(-1)
                fmt.setIndent(0)
                c.setBlockFormat(fmt)
            else:c.createList(QTextListFormat.ListDecimal if action=="编号" else QTextListFormat.ListDisc)
        elif action=="清单":
            c.movePosition(QTextCursor.StartOfBlock)
            c.movePosition(QTextCursor.Right,QTextCursor.KeepAnchor,min(2,c.block().length()-1))
            if c.selectedText() in ("☐ ","☑ "):c.insertText("☐ " if c.selectedText()=="☑ " else "☑ ")
            else:
                c.movePosition(QTextCursor.StartOfBlock)
                c.insertText("☐ ")
        elif action=="表格":
            fmt=QTextTableFormat()
            fmt.setCellPadding(6)
            fmt.setCellSpacing(0)
            fmt.setBorder(0.6)
            fmt.setWidth(QTextLength(QTextLength.PercentageLength,95))
            table=c.insertTable(3,2,fmt)
            c=table.cellAt(0,0).firstCursorPosition()
        else:
            if not c.hasSelection():c.select(QTextCursor.BlockUnderCursor)
            old=c.charFormat()
            fmt=QTextCharFormat()
            if action=="粗体":fmt.setFontWeight(QFont.Normal if old.fontWeight()>=600 else QFont.Bold)
            elif action=="斜体":fmt.setFontItalic(not old.fontItalic())
            elif action=="下划线":fmt.setFontUnderline(not old.fontUnderline())
            elif action=="划线":fmt.setFontStrikeOut(not old.fontStrikeOut())
            else:
                fmt.setFontPointSize(19 if action=="标题" else 12)
                fmt.setFontWeight(QFont.Bold if action=="标题" else QFont.Normal)
            c.mergeCharFormat(fmt)
        c.endEditBlock()
        return c.position()

    @Slot(int,str)
    def finishSelection(self,serial,value):
        from .selection import foreground
        from PySide6.QtCore import QMimeData
        if serial!=self.serial or not self.busy:return
        self.serial+=1
        self.busy=False
        if foreground()!=self.target:return
        if value.strip():
            mime=QMimeData()
            mime.setText(value)
            self.ingest(mime)
        else:self.notice.emit("未收集到选区，请确认应用允许复制")

    @Slot(QObject,int,int,int,str,result=int)
    def insertPhoto(self,quick,a,b,limit,src):
        from PySide6.QtGui import QImageReader,QTextCursor,QTextImageFormat
        if src:
            url=QUrl(src)
            if not url.isLocalFile() or url.host():return -1
            reader=QImageReader(url.toLocalFile())
            reader.setAutoTransform(True)
            size=reader.size()
            if not size.isValid() or size.width()*size.height()>32000000:return -1
            img=reader.read()
        else:img=self.host.clipboard.image()
        if img.isNull() or img.sizeInBytes()>128*1024*1024:return -1
        try:self.base.mkdir(parents=True,exist_ok=True)
        except OSError:return -1
        path=self.base/(uuid.uuid4().hex+".png")
        if not img.save(str(path),"PNG"):return -1
        fmt=QTextImageFormat()
        fmt.setName(QUrl.fromLocalFile(str(path)).toString())
        w=min(max(40,limit),img.width(),440)
        fmt.setWidth(w)
        fmt.setHeight(max(1,round(w*img.height()/img.width())))
        c=QTextCursor(quick.textDocument())
        c.setPosition(a)
        c.setPosition(b,QTextCursor.KeepAnchor)
        c.insertImage(fmt)
        return c.position()

    # Only the editor carries exclusion margins. Never persist them in the note.
    _flow=0x100000+261
    def _margins(self,doc,boxes,span):
        from PySide6.QtGui import QTextCursor
        editor=QTextCursor(doc)
        block=doc.begin()
        changed=False
        while block.isValid():
            fmt=block.blockFormat()
            old=(fmt.leftMargin(),fmt.rightMargin(),fmt.topMargin())
            base=fmt.property(self._flow)
            left,right,top=base or old
            if boxes and not QTextCursor(block).currentTable():
                rect=doc.documentLayout().blockBoundingRect(block)
                y=rect.top()+top-old[2]
                end=y+max(20,rect.height())
                for box in boxes:
                    if box['y']+box['h']+7<=y or box['y']-7>=end:continue
                    gapL=box['x']-left-11
                    gapR=span-box['x']-box['w']-right-11
                    if max(gapL,gapR)<65:
                        top+=max(0,box['y']+box['h']+9-y)
                        break
                    if gapL>gapR:right=span-box['x']+11
                    else:left=box['x']+box['w']+11
            if (left,right,top)!=old:
                if not changed:
                    editor.joinPreviousEditBlock()
                    changed=True
                if not base:fmt.setProperty(self._flow,list(old))
                elif [left,right,top]==list(base):fmt.clearProperty(self._flow)
                fmt.setLeftMargin(left)
                fmt.setRightMargin(right)
                fmt.setTopMargin(top)
                editor.setPosition(block.position())
                editor.setBlockFormat(fmt)
            block=block.next()
        if changed:editor.endEditBlock()

    @Slot(QObject,"QVariantList",int)
    def flow(self,quick,boxes,span):
        if span<80:return
        self._margins(quick.textDocument(),[b for b in boxes if b.get("wrap",True)],span)

    @Slot(QObject,result=str)
    def cleanHtml(self,quick):
        doc=quick.textDocument().clone()
        self._margins(doc,[],0)
        return doc.toHtml()

    @Slot(result=bool)
    def clipboardPhoto(self):
        m=self.host.clipboard.mimeData()
        return bool(m and m.hasImage())

    @Slot(QObject,result="QVariantList")
    def pictures(self,quick):
        doc=quick.textDocument()
        block=doc.begin()
        result=[]
        while block.isValid():
            it=block.begin()
            while not it.atEnd():
                f=it.fragment()
                if f.isValid() and f.charFormat().isImageFormat():
                    fmt=f.charFormat().toImageFormat()
                    if fmt.width()>0 and fmt.height()>0:
                        for pos in range(f.position(),f.position()+f.length()):
                            result.append(dict(pos=pos,w=fmt.width(),h=fmt.height(),url=fmt.name()))
                it+=1
            block=block.next()
        return result

    @Slot(QObject,int,int,int,result=int)
    def adjustPhoto(self,quick,pos,dest,width):
        from PySide6.QtGui import QTextCursor
        doc=quick.textDocument()
        if not 0<=pos<doc.characterCount()-1:return -1
        c=QTextCursor(doc)
        c.setPosition(pos)
        c.setPosition(pos+1,QTextCursor.KeepAnchor)
        if not c.charFormat().isImageFormat():return -1
        fmt=c.charFormat().toImageFormat()
        c.beginEditBlock()
        if width>0:
            fmt.setHeight(max(1,round(fmt.height()*width/max(1,fmt.width()))))
            fmt.setWidth(width)
            c.setCharFormat(fmt)
        elif dest<0:c.removeSelectedText()
        elif dest not in (pos,pos+1):
            c.removeSelectedText()
            c.setPosition(min(doc.characterCount()-1,dest-int(dest>pos)))
            c.insertImage(fmt)
        c.endEditBlock()
        return c.position()

    def start(self):
        if self.busy or self.host.assistant.configuring:return
        from .selection import foreground,read_selection
        from ctypes import wintypes
        from .platform_services import Keys
        import threading
        target=self.target=foreground()
        if not target[0]:return
        user=ctypes.windll.user32
        cls=ctypes.create_unicode_buffer(256)
        user.GetClassNameW(wintypes.HWND(target[0]),cls,256)
        trigger=Keys.parse(self.host.services.sparkHotkey)[2]
        self.busy=True
        self.serial+=1
        serial=self.serial
        def fallback():
            def read():
                try:value=read_selection(target)
                except Exception:value=""
                try:self.selected.emit(serial,value or "")
                except RuntimeError:pass
            threading.Thread(target=read,daemon=True).start()
            QTimer.singleShot(1600,lambda:self.finishSelection(serial,""))
        if cls.value in ("ConsoleWindowClass","CASCADIA_HOSTING_WINDOW_CLASS","mintty"):
            fallback()
            return
        def wait(n):
            if foreground()!=target:
                self.busy=False
                return
            if any(user.GetAsyncKeyState(k)&0x8000 for k in (17,18,16,trigger,91,92)):
                if n:QTimer.singleShot(30,lambda:wait(n-1))
                else:fallback()
                return
            seq=user.GetClipboardSequenceNumber()
            for key,scan,flag in ((17,29,0),(67,46,0),(67,46,2),(17,29,2)):
                user.keybd_event(key,scan,flag,0)
            def check(left):
                if foreground()!=target:
                    self.busy=False
                    return
                if user.GetClipboardSequenceNumber()!=seq:
                    user.GetClipboardOwner.restype=wintypes.HWND
                    owner=user.GetClipboardOwner()
                    pid=wintypes.DWORD()
                    if owner:user.GetWindowThreadProcessId(wintypes.HWND(owner),ctypes.byref(pid))
                    if owner and pid.value!=target[1]:
                        fallback()
                        return
                    mime=self.host.clipboard.mimeData()
                    if mime and (mime.hasUrls() or mime.hasImage() or mime.hasText()):
                        try:
                            if not self.ingest(mime):self.notice.emit("未保存，请检查内容或磁盘空间")
                        finally:self.busy=False
                        return
                if left:QTimer.singleShot(55,lambda:check(left-1))
                else:fallback()
            QTimer.singleShot(75,lambda:check(14))
        wait(75)
