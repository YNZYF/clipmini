"""Local desktop cards and frozen-screen capture. No sync or network I/O."""
import json
import math
import os
import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Property, Slot, Signal, QUrl, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QCursor, QImage, QPainter, QPen, QColor, QFont, QPolygonF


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
                                  and r.get("kind") in ("text", "image", "task")][:LIMIT]
        except (OSError, ValueError):
            self.host.log.warning("Desktop card index unavailable")
        host.changed.connect(self.changed)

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
            self.message.emit("桌面贴签已满 20 个，请先关闭一个")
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
            w, h = (300, 180) if kind=="text" else (300, 154)
        pos = self.fit(x-w//2, y-22, w, h)
        row = dict(id=ident, kind=kind, text=text, task=task, top=True, **pos)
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
        if self._frame.isNull() or not self._frame.save(str(source), "PNG"):
            self.message.emit("无法截图，请检查屏幕权限")
            return {}
        return dict(x=area.x(), y=area.y(), w=area.width(), h=area.height(),
                    pw=self._frame.width(), ph=self._frame.height(),
                    source=QUrl.fromLocalFile(str(source)).toString())

    @Slot()
    def endCapture(self):
        self._frame = QImage()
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
                font.setPixelSize(round(18*sx))
                font.setBold(True)
                p.setFont(font)
                p.drawText(QPointF(a.x(),a.y()+20*sy),str(m.get("text",""))[:500])
            p.end()
        return image

    @Slot("QVariantList","QVariantList",result=str)
    def preview(self, box, marks):
        image=self.render(box,marks)
        if image.isNull():
            return ""
        self._revision+=1
        path=Path(self._temp.name)/("preview-%s.png" % (self._revision%2))
        return QUrl.fromLocalFile(str(path)).toString() if image.save(str(path),"PNG") else ""

    @Slot("QVariantList","QVariantList",str,QUrl,result=bool)
    def finish(self, box, marks, action, path):
        image=self.render(box,marks)
        if image.isNull():
            self.message.emit("请先框选有效截图区域")
            return False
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
