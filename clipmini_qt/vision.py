"""Prepare user-selected pixels in memory. Only Assistant.inspectImage can submit."""
from pathlib import Path
from PySide6.QtCore import QBuffer, QIODevice, QObject, Property, QThreadPool, QUrl, Signal, Slot, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter


def encode(image, fmt):
    buf=QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf,fmt,92 if fmt=="JPEG" else -1):
        raise ValueError
    data=buf.data()
    if data.size()>5*1024*1024: raise ValueError
    return "data:image/"+fmt.lower()+";base64,"+bytes(data.toBase64()).decode("ascii")


def prepare(source):
    if isinstance(source,QImage):
        image=source
    else:
        path=Path(source)
        if not path.is_file() or path.stat().st_size>72*1024*1024: raise ValueError
        reader=QImageReader(str(path))
        if bytes(reader.format()).lower() not in (b"bmp",b"png",b"jpg",b"jpeg",b"webp"): raise ValueError
        reader.setAutoTransform(True)
        size=reader.size()
        if size.isEmpty() or size.width()*size.height()>24000000: raise ValueError
        image=reader.read()
    if image.isNull() or image.width()*image.height()>24000000: raise ValueError
    if max(image.width(),image.height())>2560:
        image=image.scaled(2560,2560,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    # Paint only pixels onto a new, opaque surface, without metadata or a file name.
    rgb=QImage(image.size(),QImage.Format_RGB32)
    rgb.fill(Qt.white)
    image.setDevicePixelRatio(1)
    with QPainter(rgb) as painter:
        painter.drawImage(0,0,image)
    try: data=encode(rgb,"PNG")
    except ValueError: data=encode(rgb,"JPEG")
    preview=encode(rgb.scaled(480,320,Qt.KeepAspectRatio,Qt.SmoothTransformation),"JPEG")
    return data,preview,f"{rgb.width()} × {rgb.height()}"


class Vision(QObject):
    changed=Signal()
    ready=Signal(int,object)

    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.serial=0
        self.data=self._preview=self._status=""
        self._busy=False
        self.ready.connect(self.accept,Qt.QueuedConnection)

    @Property(str,notify=changed)
    def preview(self): return self._preview

    @Property(str,notify=changed)
    def status(self): return self._status

    @Property(bool,notify=changed)
    def busy(self): return self._busy

    @Slot()
    def clear(self):
        self.serial+=1
        self.data=self._preview=self._status=""
        self._busy=False
        self.changed.emit()

    @Slot(QUrl)
    def file(self,url):
        self.load(url.toLocalFile() if url.isLocalFile() else None)

    @Slot(str)
    def history(self,text):
        self.load(self.host.image_path(text))

    @Slot()
    def clipboard(self):
        image=self.host.clipboard.image()
        self.load(QImage(image) if not image.isNull() else None)

    def load(self,source):
        self.clear()
        if not source:
            self._status="未找到图片，请重新选择"
            self.changed.emit()
            return
        token=self.serial
        self._busy=True
        self._status="正在准备图片…"
        self.changed.emit()
        def worker():
            try: result=prepare(source)
            except Exception: result=("","","无法读取图片，请检查格式或缩小至 2400 万像素以内")
            try: self.ready.emit(token,result)
            except RuntimeError: pass
        QThreadPool.globalInstance().start(worker)

    @Slot(int,object)
    def accept(self,token,result):
        if token!=self.serial:return
        self.data,self._preview,self._status=result
        self._busy=False
        self.changed.emit()
