"""Local desktop cards and frozen-screen capture. No sync or network I/O."""
import json
import math
import os
import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Property, Slot, Signal, QUrl, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QCursor, QImage, QPainter, QPen, QColor, QFont, QPolygonF


from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtGui import QDesktopServices

class FrameProvider(QQuickImageProvider):
    def __init__(self, pins):
        super().__init__(QQuickImageProvider.Image)
        self.pins=pins

    def requestImage(self, name, size, requestedSize):
        image=QImage(self.pins._preview_frame if name.startswith("preview/") else self.pins._frame)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image

LIMIT = 20


class DesktopPins(QObject):
    changed = Signal()
    dragChanged = Signal()
    message = Signal(str)

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.folder = host.folder / "desktop-pins"
        self.path = self.folder / "cards.json"
        self._temp = tempfile.TemporaryDirectory(prefix="qingyan-capture-")
        self._frame = QImage()
        self._preview_frame=QImage()
        self._logical = (0, 0)
        self._revision = 0
        self._dragging = False
        self._quitting = False
        self._rows = []
        try:
            if self.path.is_file():
                rows = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(rows, list):
                    self._rows = [r for r in rows if isinstance(r, dict)
                                  and isinstance(r.get("id"), str)
                                  and len(r["id"]) == 32
                                  and all(c in "0123456789abcdef" for c in r["id"])
                                  and r.get("kind") in ("text", "image", "task", "zone")][:LIMIT]
        except (OSError, ValueError):
            self.host.log.warning("Desktop card index unavailable")
        host.taskCatalogChanged.connect(self.changed)

    def install(self,engine):
        engine.addImageProvider("freeze",FrameProvider(self))
        self._provider=True

    def _update(self,key,kind,**changes):
        rows=list(self._rows)
        for i,row in enumerate(rows):
            if row["id"]==key and row["kind"]==kind:
                rows[i]=dict(row,**changes)
                return self._save(rows)
        return False

    @Slot(str,str,result=bool)
    def editText(self,key,value):
        return bool(len(value)<=200000 and self._update(key,"text",text=value))

    @Slot(str,result=bool)
    def favoriteText(self,key):
        row=next((r for r in self._rows if r["id"]==key and r["kind"]=="text"),None)
        return bool(row and not row["text"].startswith("[图片] ") and self.host.memory.save(row["text"]))

    @Slot(str,result=bool)
    def zone(self,title):
        pos=QCursor.pos()
        return bool(title.strip() and self._add("zone",title.strip()[:36],pos.x(),pos.y()))

    @Slot(str,str,result=bool)
    def renameZone(self,key,title):
        return bool(title.strip() and self._update(key,"zone",text=title.strip()[:36]))

    @Slot(str,bool,result=bool)
    def visibility(self,key,shown):
        row=next((r for r in self._rows if r["id"]==key),None)
        if not row:return False
        if bool(row.get("hidden"))== (not shown):return True
        return self._save([dict(r,hidden=not shown) if r is row else r for r in self._rows],False)

    @Slot(str,int,int,result=bool)
    def reorder(self,key,src,dst):
        links=list(self._links(key))
        if not (0<=src<len(links) and 0<=dst<len(links)):return False
        links.insert(dst,links.pop(src))
        return self._update(key,"zone",links=links)

    @Slot(str,int,result=bool)
    def zoneStyle(self,key,level):
        return level in (0,1,2) and self._update(key,"zone",shade=level)

    @Slot(QObject,bool)
    def frost(self,window,dark):
        if os.name!="nt" or QGuiApplication.platformName()!="windows":return
        import ctypes,sys
        if sys.getwindowsversion().build<22621:return
        try:
            hwnd=ctypes.c_void_p(int(window.winId()))
            for attr,value in ((20,int(dark)),(33,2),(38,3)):
                v=ctypes.c_int(value)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,attr,ctypes.byref(v),ctypes.sizeof(v))
        except (OSError,AttributeError):pass

    @Slot(str,str,result=str)
    def fileIcon(self,key,path):
        from PySide6.QtWidgets import QFileIconProvider
        from PySide6.QtCore import QFileInfo,QBuffer,QIODevice
        if not any(r["path"]==path for r in self._links(key)):return ""
        if not hasattr(self,"_icons"):self._icons={}
        if path not in self._icons:
            icon=QFileIconProvider().icon(QFileInfo(path))
            buf=QBuffer()
            buf.open(QIODevice.WriteOnly)
            if not icon.pixmap(64,64).save(buf,"PNG"):return ""
            if len(self._icons)>=256:self._icons.pop(next(iter(self._icons)))
            self._icons[path]="data:image/png;base64,"+bytes(buf.data().toBase64()).decode("ascii")
        return self._icons[path]

    @Slot(str,int,result=bool)
    def openLink(self,key,index):
        links=self._links(key)
        if not 0<=index<len(links):return False
        path=links[index]["path"]
        return os.path.exists(path) and QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _links(self,key):
        return next((r.get("links",[]) for r in self._rows if r["id"]==key and r["kind"]=="zone"),[])

    @Slot(str,"QVariantList",result=bool)
    def addLinks(self,key,urls):
        links=list(self._links(key))
        before=len(links)
        for raw in urls:
            u=QUrl(raw)
            path=u.toLocalFile()
            if not u.isLocalFile() or u.host() or not path or not os.path.isabs(path) or len(links)>=100:continue
            if any(os.path.normcase(r["path"])==os.path.normcase(path) for r in links):continue
            links.append(dict(name=Path(path).name or path,path=path))
        return len(links)>before and self._update(key,"zone",links=links)

    @Slot(str,int,bool,result=bool)
    def linkAction(self,key,index,remove):
        links=list(self._links(key))
        if not 0<=index<len(links):return False
        path=Path(links.pop(index)["path"])
        if remove:return self._update(key,"zone",links=links)
        if not path.exists():return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path if path.is_dir() else path.parent)))

    @Property(bool, notify=dragChanged)
    def quitting(self):
        return self._quitting

    @Slot()
    def beginShutdown(self):
        self._quitting=True

    @Property(bool, notify=dragChanged)
    def dragging(self):
        return self._dragging

    @Slot(bool)
    def setDragging(self, value):
        if value != self._dragging:
            self._dragging = value
            self.dragChanged.emit()

    def _image_path(self, ident):
        return self.folder / (ident + ".png")

    @Property("QVariantList", notify=changed)
    def cards(self):
        tasks = {t["id"]: t for t in self.host.work.data["tasks"]}
        opts = self.host.work.data.get("task_options", {})
        rows = []
        for card in self._rows:
            r = dict(card)
            if r["kind"] == "image":
                r["image"] = QUrl.fromLocalFile(str(self._image_path(r["id"]))).toString()
            if r["kind"] == "task":
                task = tasks.get(r.get("task"))
                r["missing"] = task is None
                if task:
                    r.update(text=task["text"], completed=bool(task["completed"]),
                             due=task["due"], clock=opts.get(task["id"], {}).get("reminder", ""))
            rows.append(r)
        return rows

    def _save(self, rows, notify=True):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            with temp.open("w", encoding="utf-8") as fp:
                json.dump(rows, fp, ensure_ascii=False)
                fp.flush()
                os.fsync(fp.fileno())
            os.replace(temp, self.path)
            self._rows = rows
            if notify:
                self.changed.emit()
            return True
        except (OSError, ValueError):
            self.message.emit("桌面贴签保存失败，请检查本机磁盘空间")
            return False

    @Slot(int,int,int,int,result="QVariantMap")
    def fit(self, x, y, width, height):
        screen = QGuiApplication.screenAt(QPoint(x, y)) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        width = min(area.width(), max(180, width))
        height = min(area.height(), max(110, height))
        return dict(x=max(area.left(), min(x, area.right()+1-width)),
                    y=max(area.top(), min(y, area.bottom()+1-height)), w=width, h=height)

    def _room(self):
        if len(self._rows) >= LIMIT:
            self.message.emit("桌面贴签已满 20 个，请先删除不需要的贴签（关闭仍占名额）")
            return False
        return True

    def _add(self, kind, text, x, y, image=None, task=""):
        if not self._room():
            return False
        ident = uuid.uuid4().hex
        if image is not None:
            if image.isNull() or image.width()*image.height()>24_000_000:
                self.message.emit("图片无法读取或过大")
                return False
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                if not image.save(str(self._image_path(ident)), "PNG"):
                    raise OSError
            except OSError:
                self.message.emit("无法保存贴图")
                return False
            w = min(440, max(240, image.width()))
            h = min(460, max(145, round((w-16)*image.height()/image.width())+48))
        else:
            w, h = (340, 300) if kind=="zone" else (300, 180) if kind=="text" else (300, 154)
        pos = self.fit(x-w//2, y-22, w, h)
        row = dict(id=ident, kind=kind, text=text, task=task, top=kind!="zone", **pos)
        if not self._save(self._rows+[row]):
            if image is not None:
                self._image_path(ident).unlink(missing_ok=True)
            return False
        return True

    @Slot(str,str,int,int,result=bool)
    def pinClip(self, key, memory, x, y):
        if not self._room():
            return False
        if memory:
            try:
                path = self.host.memory.path(memory)
            except ValueError:
                return False
        else:
            path = self.host.image_path(key)
        if path:
            return self._add("image", "", x, y, QImage(str(path)))
        if memory or key.startswith("[图片] "):
            self.message.emit("原图已失效")
            return False
        if not key or len(key)>200000:
            self.message.emit("该文字为空或过长")
            return False
        return self._add("text", key, x, y)

    @Slot(str,int,int,result=bool)
    def pinTask(self, key, x, y):
        t = next((r for r in self.host.work.data["tasks"] if r["id"]==key), None)
        if not t:
            return False
        return self._add("task", t["text"], x, y, task=key)

    @Slot(str,result=bool)
    def remove(self, ident):
        if not any(r["id"]==ident for r in self._rows):
            return False
        if self._save([r for r in self._rows if r["id"]!=ident]):
            try:
                self._image_path(ident).unlink(missing_ok=True)
            except OSError:
                pass
            return True
        return False

    @Slot(str,int,int,int,int,bool)
    def geometry(self, ident, x, y, width, height, top):
        # Store geometry without rebuilding any windows or resetting their focus.
        row = next((r for r in self._rows if r["id"]==ident), None)
        if row:
            pos = dict(x=x, y=y, w=width, h=height, top=top)
            if any(row.get(k)!=v for k,v in pos.items()):
                self._save([dict(r, **pos) if r["id"]==ident else r for r in self._rows], False)

    @Slot(str,result=bool)
    def copy(self, ident):
        row = next((r for r in self.cards if r["id"]==ident), None)
        if not row:
            return False
        value = QImage(str(self._image_path(ident))) if row["kind"]=="image" else row["text"]
        if isinstance(value,QImage) and value.isNull():
            return False
        self.host.writeClipboard(value)
        return True

    @Slot(result="QVariantMap")
    def beginCapture(self):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.geometry()
        # Freeze the monitor before showing the selector. Coordinates stay logical.
        self._frame = screen.grabWindow(0).toImage()
        self._frame.setDevicePixelRatio(1)
        self._logical = (area.width(), area.height())
        source = Path(self._temp.name)/"screen.png"
        memory=getattr(self,"_provider",False)
        if self._frame.isNull() or (not memory and not self._frame.save(str(source), "PNG")):
            self.message.emit("无法截图，请检查屏幕权限")
            return {}
        return dict(x=area.x(), y=area.y(), w=area.width(), h=area.height(),
                    pw=self._frame.width(), ph=self._frame.height(),
                    source="image://freeze/frame" if memory else QUrl.fromLocalFile(str(source)).toString())

    @Slot()
    def endCapture(self):
        self._frame = QImage()
        self._preview_frame=QImage()
        for path in Path(self._temp.name).glob("*.png"):
            try:
                path.unlink()
            except OSError:
                pass

    def render(self, box, marks):
        lw, lh = self._logical
        if self._frame.isNull() or not lw or not lh or len(box)!=4:
            return QImage()
        sx, sy = self._frame.width()/lw, self._frame.height()/lh
        x, y, w, h = box
        rect = QRect(round(x*sx),round(y*sy),round((x+w)*sx)-round(x*sx),
                     round((y+h)*sy)-round(y*sy)).intersected(self._frame.rect())
        if rect.width()<2 or rect.height()<2:
            return QImage()
        image = self._frame.copy(rect).convertToFormat(QImage.Format.Format_RGB32)
        # Coordinates are in logical pixels relative to the selected rectangle.
        for m in marks[:100]:
            a = QPointF(m["x1"]*sx, m["y1"]*sy)
            b = QPointF(m["x2"]*sx, m["y2"]*sy)
            bounds = QRectF(a,b).normalized()
            mode = m["tool"]
            if mode=="mosaic":
                r = bounds.toAlignedRect().intersected(image.rect())
                if not r.isEmpty():
                    small = image.copy(r).scaled(max(1,r.width()//12),max(1,r.height()//12),
                                                 Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
                    p = QPainter(image)
                    p.drawImage(r,small.scaled(r.size(),Qt.IgnoreAspectRatio,Qt.FastTransformation))
                    p.end()
                continue
            p = QPainter(image)
            p.setRenderHint(QPainter.Antialiasing)
            thickness = max(2,3*sx)
            p.setPen(QPen(QColor(m.get("color","#ef4444")),thickness,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            if mode=="rect":
                p.drawRect(bounds)
            elif mode=="ellipse":
                p.drawEllipse(bounds)
            elif mode=="arrow":
                p.drawLine(a,b)
                dx,dy=b.x()-a.x(),b.y()-a.y()
                length=math.hypot(dx,dy)
                if length>1:
                    u=min(length*.4,12*sx)/length
                    for k in (-.6,.6):
                        p.drawLine(b,QPointF(b.x()-(dx-k*dy)*u,b.y()-(dy+k*dx)*u))
            elif mode=="pen":
                points=m.get("points",[])[:4096]
                p.drawPolyline(QPolygonF([QPointF(v[0]*sx,v[1]*sy) for v in points]))
            elif mode=="text":
                font=QFont()
                font.setPixelSize(round(max(12,min(48,m.get("size",18)))*sy))
                font.setBold(True)
                p.setFont(font)
                for i,line in enumerate(str(m.get("text",""))[:500].split("\n")):
                    p.drawText(QPointF(a.x(),a.y()+p.fontMetrics().ascent()+i*p.fontMetrics().height()),line)
            p.end()
        return image

    @Slot("QVariantList","QVariantList",result=str)
    def preview(self, box, marks):
        image=self.render(box,marks)
        if image.isNull():
            return ""
        self._revision+=1
        if getattr(self,"_provider",False):
            # Exactly the same rendered pixels, without encoding and reading
            # a multi-megabyte PNG after every marker. Keep only one frame.
            self._preview_frame=image
            return f"image://freeze/preview/{self._revision}"
        path=Path(self._temp.name)/("preview-%s.png" % (self._revision%2))
        return QUrl.fromLocalFile(str(path)).toString() if image.save(str(path),"PNG") else ""

    @Slot("QVariantList","QVariantList",str,QUrl,result=bool)
    def finish(self, box, marks, action, path):
        image=self.render(box,marks)
        if image.isNull():
            self.message.emit("请先框选有效截图区域")
            return False
        if action in ("ocr","ai"):
            if self.host.offline or self.host.assistant.busy or self.host.assistant.panelOpen:
                self.message.emit("请检查联网模式并关闭已有 AI 面板")
                return False
            self.host.assistant.vision.load(image)
            return True
        if action=="copy":
            # Same local clipboard history/privacy rules as any other captured image.
            self.host.clipboard.setImage(image)
            return self.host.clipboard.mimeData().hasImage()
        if action=="save":
            ok=path.isLocalFile() and image.save(path.toLocalFile(),"PNG")
            if not ok:
                self.message.emit("截图保存失败")
            return ok
        if action=="pin":
            pos=QCursor.pos()
            return self._add("image","",pos.x(),pos.y(),image)
        return False
