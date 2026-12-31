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
        self._items=None
        self._catalog=None

    @staticmethod
    def _index(row):
        # Retain only the searchable plain text and compact wall metadata.
        # The rich document and image positions stay in their original file.
        defaults=dict(uid="",hue=-1,book=False,star=False,trash=False,title="",group="",tags="",kind="文字",links=[],stamp=0)
        return dict({k:row.get(k,v) for k,v in defaults.items()},body=row.get("body") or "",
                    hasPictures=bool(row.get("floats") or "<img" in row.get("rich","")))

    def _read(self,p):
        try:
            row=json.loads(p.read_text("utf-8"))
            if row["uid"]==p.stem:return row
        except (OSError,ValueError,KeyError,TypeError):
            self.host.log.warning("Unreadable notebook item")
        return {}

    @property
    def items(self):
        if self._items is None:
            rows={}
            for p in self.base.glob("*.json"):
                row=self._read(p)
                if row:rows[p.stem]=self._index(row)
            self._items=rows
        return self._items

    @Property("QVariantList",notify=changed)
    def rows(self):
        # Compatibility for full-record consumers; normal wall uses catalog.
        return [r for p in self.catalog if (r:=self.row(p["uid"]))]

    @Property("QVariantList",notify=changed)
    def catalog(self):
        if self._catalog is None:
            rows=sorted(self.items.values(),key=lambda r:(r["star"],r["stamp"]),reverse=True)
            self._catalog=[dict(r,body=r["body"][:192]) for r in rows]
        return self._catalog

    @Slot(str,result="QVariantMap")
    def row(self,uid):
        if uid not in self.items:return {}
        return self._read(self.base/(uid+".json"))

    @Slot(str,bool,result="QStringList")
    def matchingIds(self,query,basic=False):
        needle=query.strip().lower()
        if not needle:return list(self.items)
        def text(r):
            fields=[r.get("title",""),r.get("body",""),r.get("tags","")]
            if not basic:fields.extend([r.get("group","")," ".join(l.get("name","") for l in r.get("links",[]))])
            return " ".join(fields).lower()
        return [r["uid"] for r in self.items.values() if needle in text(r)]

    def search_results(self,query,kind="",limit=40):
        if not query.strip():return []
        from datetime import date,datetime,timedelta
        from search_center import Result,excerpt
        terms=query.casefold().split();days=set()
        today=date.today()
        for token,day in (("今天",today),("昨天",today-timedelta(days=1))):
            if token in terms:terms.remove(token);days.add(day.isoformat())
        if "本周" in terms:
            terms.remove("本周");days.update((today-timedelta(days=i)).isoformat() for i in range(today.weekday()+1))
        result=[]
        for r in sorted(self.items.values(),key=lambda r:r["stamp"],reverse=True):
            if r["trash"]:continue
            category="备忘录" if r["book"] else "灵机一动"
            if kind and kind!=category:continue
            try:day=datetime.fromtimestamp(r["stamp"]/1000).date().isoformat()
            except (ValueError,OSError,OverflowError):day=""
            if days and day not in days:continue
            names=" ".join(l.get("name","") for l in r.get("links",[]))
            combined=" ".join((r["title"],r["body"],r["group"],r["tags"],names,day)).casefold()
            if not all(t in combined for t in terms):continue
            result.append(Result(category,excerpt(r["title"] or r["body"] or names or "未命名",query,144),
                                 " · ".join(x for x in (day,r["group"],r["tags"]) if x),r["uid"],
                                 excerpt((r["body"]+" "+names).strip(),query,132)))
            if len(result)>=limit:break
        return result

    @Slot(str,"QVariantMap",result=bool)
    def patch(self,uid,changes):
        prior=self.row(uid)
        return bool(prior and self.put(dict(prior,**changes)))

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
        self.items[uid]=self._index(row)
        self._catalog=None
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
        doc=quick.textDocument()
        return self._strip(doc.clone()).toPlainText() if self._runs(doc) else doc.toPlainText()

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

    # Reserve horizontal runs only in the live editor. The clean document has
    # no layout tokens, hard breaks, paragraph indents or changes to rich spans.
    _gap="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNgYAAAAAMAASsJTYQAAAAASUVORK5CYII="

    @Slot(QObject,bool,result=bool)
    def noteLayout(self,quick,enabled):
        # A full replacement of a large plain-text document can generate
        # repeated layout passes before all paragraph metrics are assigned.
        # Call only for one synchronous bulk transaction, never while typing.
        doc=quick.textDocument()
        if not hasattr(doc,"setLayoutEnabled"):return False
        doc.setLayoutEnabled(enabled)
        return True

    @Slot(QObject,int,int)
    def spaceEntries(self,quick,percent,gap):
        from PySide6.QtGui import QTextCursor,QTextBlockFormat
        doc=quick.textDocument()
        if doc.isEmpty():return
        block=doc.begin()
        cursor=QTextCursor(doc)
        started=False
        while block.isValid():
            fmt=block.blockFormat()
            if fmt.lineHeight()!=percent or fmt.bottomMargin()!=gap:
                if not started:
                    cursor.joinPreviousEditBlock()
                    started=True
                cursor.setPosition(block.position())
                fmt.setBottomMargin(gap)
                fmt.setLineHeight(percent,QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
                cursor.setBlockFormat(fmt)
            block=block.next()
        if started:cursor.endEditBlock()

    def _runs(self,doc):
        result=[]
        block=doc.begin()
        while block.isValid():
            it=block.begin()
            while not it.atEnd():
                frag=it.fragment()
                if frag.isValid() and frag.charFormat().isImageFormat():
                    fmt=frag.charFormat().toImageFormat()
                    if fmt.name()==self._gap:
                        result.extend((pos,fmt.width(),fmt.height()) for pos in range(frag.position(),frag.position()+frag.length()))
                it+=1
            block=block.next()
        return result

    def _strip(self,doc):
        from PySide6.QtGui import QTextCursor
        cur=QTextCursor(doc)
        for pos,_,_ in reversed(self._runs(doc)):
            cur.setPosition(pos)
            cur.deleteChar()
        return doc

    def _insert(self,cur,pos,w,h):
        from PySide6.QtGui import QTextImageFormat
        f=QTextImageFormat()
        f.setName(self._gap)
        f.setWidth(w)
        f.setHeight(h)
        cur.setPosition(pos)
        cur.insertImage(f)

    def _fit(self,doc,boxes,span):
        from PySide6.QtGui import QTextCursor
        if not boxes:return []
        doc.setUndoRedoEnabled(False)
        doc.setTextWidth(span)
        cur=QTextCursor(doc)
        layout=doc.documentLayout()
        bottom=max(b["y"]+b["h"]+6 for b in boxes)
        block=doc.begin()
        plan=[]
        while block.isValid():
            if layout.blockBoundingRect(block).top()>=bottom:break
            if block.length()<2 or QTextCursor(block).currentTable():
                block=block.next()
                continue
            i=0
            while len(plan)<1024:
                rect=layout.blockBoundingRect(block)
                lines=block.layout()
                if i>=lines.lineCount():break
                line=lines.lineAt(i)
                y=rect.y()+line.y()
                if y>=bottom:return plan
                limit=rect.x()+line.x()+line.width()
                left=rect.x()+line.x()
                bands=[]
                for b in boxes:
                    if b["y"]-5>=y+line.height() or b["y"]+b["h"]+5<=y:continue
                    lo=max(left,b["x"]-10)
                    hi=min(limit,b["x"]+b["w"]+10)
                    if hi>lo:bands.append((lo,hi))
                merged=[]
                for lo,hi in sorted(bands):
                    if merged and lo-merged[-1][1]<28:
                        merged[-1][1]=max(hi,merged[-1][1])
                    else:merged.append([lo,hi])
                for lo,hi in merged:
                    rect=layout.blockBoundingRect(block)
                    if i>=block.layout().lineCount():break
                    line=block.layout().lineAt(i)
                    start=line.textStart()
                    end=start+line.textLength()
                    if lo-left<26:lo=left
                    if limit-hi<26:hi=limit
                    if lo>=rect.x()+line.naturalTextRect().right() and lo>left:break
                    at=max(start,line.xToCursor(lo-rect.x()))
                    if at>=end and end>=block.length()-1:break
                    x=rect.x()+line.cursorToX(at)[0]
                    if x>lo and at>start:
                        at=block.layout().previousCursorPosition(at)
                        x=rect.x()+line.cursorToX(at)[0]
                    width=int(min(hi,limit)-x)
                    if width<1:continue
                    h=max(1,round(line.ascent())) if at==start and hi>=limit-1 else 1
                    pos=block.position()+at
                    self._insert(cur,pos,width,h)
                    plan.append((pos,width,h))
                i+=1
            block=block.next()
        return plan

    @Slot(QObject,"QVariantList",int)
    def flow(self,quick,boxes,span):
        from PySide6.QtGui import QTextCursor
        if span<80:return
        doc=quick.textDocument()
        old=self._runs(doc)
        active=[b for b in boxes if b.get("wrap",True)]
        if not old and not active:return
        tmp=self._strip(doc.clone())
        plan=self._fit(tmp,active,span)
        if old==plan:return
        same=0
        while same<min(len(plan),len(old)) and plan[same]==old[same]:same+=1
        old,plan=old[same:],plan[same:]
        c=QTextCursor(doc)
        c.joinPreviousEditBlock()
        try:
            for pos,_,_ in reversed(old):
                c.setPosition(pos)
                c.deleteChar()
            for pos,w,h in plan:self._insert(c,pos,w,h)
        finally:c.endEditBlock()

    @Slot(QObject,int,int,result=bool)
    def copyRange(self,quick,a,b):
        from PySide6.QtGui import QTextDocument,QTextCursor,QTextDocumentFragment
        from PySide6.QtCore import QMimeData
        if a>=b:return False
        c=QTextCursor(quick.textDocument())
        c.setPosition(a)
        c.setPosition(b,QTextCursor.KeepAnchor)
        doc=QTextDocument()
        QTextCursor(doc).insertFragment(QTextDocumentFragment(c))
        self._strip(doc)
        mime=QMimeData()
        mime.setText(doc.toPlainText())
        mime.setHtml(doc.toHtml())
        self.host.clipboard.setMimeData(mime)
        return True

    @Slot(QObject,result=str)
    def cleanHtml(self,quick):
        doc=self._strip(quick.textDocument().clone())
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
                    if fmt.name()!=self._gap and fmt.width()>0 and fmt.height()>0:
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
