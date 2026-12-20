"""Render normalized annotations at the original screenshot resolution."""
from math import hypot,isfinite
from PySide6.QtCore import QPointF,QRectF,QSaveFile,QIODevice,Qt
from PySide6.QtGui import QImageReader,QPainter,QPen,QColor

def render(path,steps):
    reader=QImageReader(str(path))
    size=reader.size()
    if not size.isValid() or size.width()*size.height()>24000000 or len(steps)>80:raise ValueError
    image=reader.read()
    if image.isNull():raise ValueError
    painter=QPainter(image)
    crop=image.rect()
    w,h=image.width(),image.height()
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        for item in steps:
            coords=[float(item[k]) for k in ("x1","y1","x2","y2")]
            if not all(isfinite(v) and 0<=v<=1 for v in coords):raise ValueError
            x,y,b,c=coords
            a=QPointF(x*w,y*h)
            end=QPointF(b*w,c*h)
            rect=QRectF(a,end).normalized()
            if item["tool"]=="裁剪":
                crop=rect.toAlignedRect().intersected(image.rect())
                if crop.width()<2 or crop.height()<2:raise ValueError
                continue
            pen=max(1,float(item["pen"])*w)
            if not isfinite(pen) or pen>max(w,20):raise ValueError
            painter.setPen(QPen(QColor(item["color"]),pen,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            if item["tool"]=="方框":painter.drawRect(rect)
            elif item["tool"]=="箭头":
                painter.drawLine(a,end)
                dx,dy=end.x()-a.x(),end.y()-a.y()
                u=min(.4,pen*5/max(hypot(dx,dy),1))
                for side in (-.5,.5):
                    painter.drawLine(end,end-QPointF(dx-side*dy,dy+side*dx)*u)
            else:raise ValueError
    finally:painter.end()
    return image if crop==image.rect() else image.copy(crop)

def export(image,path):
    file=QSaveFile(path)
    if not file.open(QIODevice.WriteOnly) or not image.save(file,"PNG") or not file.commit():
        raise OSError("image export failed")
