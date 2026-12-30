"""Pillow plus Qt SVG from the existing framework; imported by worker only."""
from pathlib import Path
import re

MAX_PIXELS=80_000_000
MAX_TOTAL=400_000_000
FORMATS={"png":"PNG","jpg":"JPEG","webp":"WEBP","gif":"GIF","bmp":"BMP","tiff":"TIFF","ico":"ICO","avif":"AVIF","pdf":"PDF","apng":"PNG","tga":"TGA","ppm":"PPM","qoi":"QOI"}

def read_safe_svg(path):
    if Path(path).suffix.lower()==".svgz":
        import gzip
        with gzip.open(path,"rb") as f:data=f.read(16*1024*1024+1)
    else:
        with Path(path).open("rb") as f:data=f.read(16*1024*1024+1)
    if len(data)>16*1024*1024:raise ValueError("SVG 文件过大")
    text=data.decode("utf-8-sig")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I):raise ValueError("拒绝包含外部实体的 SVG")
    # External images, stylesheet URLs and script are never fetched or executed.
    if re.search(r"<\s*(script|foreignObject)\b|@import",text,re.I):raise ValueError("拒绝包含活动脚本或外部资源的 SVG")
    refs=re.findall(r"\b(?:[\w]+:)?href\s*=\s*['\"]([^'\"]+)['\"]|url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)",text,re.I)
    if any(not v.strip().startswith(("#","data:image/")) for pair in refs for v in pair if v):raise ValueError("SVG 引用了外部资源，请先嵌入图片")
    return data

def svg_image(path,max_size=0,pdf=None):
    import io
    from PIL import Image
    from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QSizeF
    from PySide6.QtGui import QGuiApplication,QImage,QPainter,QPdfWriter,QPageSize
    from PySide6.QtSvg import QSvgRenderer
    app=QGuiApplication.instance() or QGuiApplication(["qingyan-conversion"])
    renderer=QSvgRenderer(QByteArray(read_safe_svg(path)))
    if not renderer.isValid():raise ValueError("SVG 无法解析")
    size=renderer.defaultSize();w,h=size.width(),size.height()
    if w<1 or h<1 or w*h>MAX_PIXELS:raise ValueError("SVG 尺寸超出安全范围")
    if max_size and max(w,h)>max_size:
        scale=max_size/max(w,h);w=max(1,round(w*scale));h=max(1,round(h*scale))
    if pdf:
        writer=QPdfWriter(str(pdf));writer.setResolution(96)
        writer.setPageSize(QPageSize(QSizeF(w*72/96,h*72/96),QPageSize.Unit.Point))
        from PySide6.QtCore import QMarginsF
        writer.setPageMargins(QMarginsF(0,0,0,0))
        painter=QPainter(writer);renderer.render(painter);painter.end();del writer
        return None
    q=QImage(w,h,QImage.Format_ARGB32);q.fill(0)
    painter=QPainter(q);renderer.render(painter);painter.end()
    b=QBuffer();b.open(QIODevice.WriteOnly)
    if not q.save(b,"PNG"):raise ValueError("SVG 渲染失败")
    return Image.open(io.BytesIO(bytes(b.data()))).copy()

def frames(path,settings,all_frames,cancel):
    from PIL import Image, ImageOps, ImageSequence
    ext=Path(path).suffix.lower()
    max_size=int(settings.get("max_size",0))
    if max_size<0 or max_size>16000:raise ValueError("最大边长必须为 0–16000")
    if ext in (".heic",".heif"):
        from .heif_reader import decode
        images,duration,n=decode(path,all_frames,MAX_PIXELS,MAX_TOTAL,cancel)
        for i,out in enumerate(images):
            cancel()
            if max_size and max(out.size)>max_size:out.thumbnail((max_size,max_size),Image.Resampling.LANCZOS)
            if settings.get("gray"):
                gray=ImageOps.grayscale(out)
                out=Image.merge("RGBA",(gray,gray,gray,out.getchannel("A")))
            images[i]=out
        return images,duration,n
    if ext in (".svg",".svgz"):source=svg_image(path,max_size)
    else:
        Image.MAX_IMAGE_PIXELS=MAX_PIXELS
        source=Image.open(path)
    with source:
        n=1 if ext==".psd" else max(1,int(getattr(source,"n_frames",1)))
        if source.width*source.height>MAX_PIXELS or source.width*source.height*(n if all_frames else 1)>MAX_TOTAL or n>3000 and all_frames:
            raise ValueError("图片像素或总帧数过大，请先分批处理")
        result=[];duration=[]
        for i,row in enumerate([source] if ext==".psd" else ImageSequence.Iterator(source)):
            cancel()
            if i and not all_frames:break
            out=ImageOps.exif_transpose(row).copy()
            if out.mode=="P" and "transparency" in out.info:out=out.convert("RGBA")
            if max_size and max(out.size)>max_size:out.thumbnail((max_size,max_size),Image.Resampling.LANCZOS)
            if settings.get("gray"):
                if "A" in out.getbands() or out.mode=="P" and "transparency" in out.info:
                    rgba=out.convert("RGBA");gray=ImageOps.grayscale(rgba)
                    out=Image.merge("RGBA",(gray,gray,gray,rgba.getchannel("A")))
                else:out=ImageOps.grayscale(out)
            # Preserve animation timing but strip optional metadata by default.
            duration.append(max(10,int(row.info.get("duration") or source.info.get("duration") or 100)))
            if settings.get("strip",True):out.info.clear()
            result.append(out)
        if not result:raise ValueError("图片没有可读帧")
        return result,duration,n

def rgb(image):
    from PIL import Image
    if image.mode in ("RGBA","LA") or image.mode=="P" and "transparency" in image.info:
        rgba=image.convert("RGBA");ground=Image.new("RGB",rgba.size,"white");ground.paste(rgba,mask=rgba.getchannel("A"));return ground
    return image.convert("RGB")

def convert(paths,action,out,settings,cancel,progress):
    from PIL import Image
    if action=="pdf" and len(paths)==1 and Path(paths[0]).suffix.lower() in (".svg",".svgz") and not settings.get("gray"):
        cancel();svg_image(paths[0],int(settings.get("max_size",0)),out);progress(100);return []
    if action=="pdf_merge":
        images=[]
        for n,p in enumerate(paths):
            frame,_,_=frames(p,settings,False,cancel);images.append(rgb(frame[0]));progress((n+1)*70//len(paths))
        cancel();images[0].save(out,"PDF",save_all=True,append_images=images[1:]);progress(100);return []
    if len(paths)!=1 or action not in FORMATS:raise ValueError("当前图片格式需要逐个转换")
    keep=action in ("png","webp","gif","tiff","avif","pdf","apng")
    images,durations,n=frames(paths[0],settings,keep,cancel)
    if action in ("jpg","bmp","pdf","ppm"):images=[rgb(x) for x in images]
    elif action in ("webp","avif","png","ico","gif","apng","tga","qoi"):images=[x.convert("RGBA") if x.mode!="RGBA" else x for x in images]
    kwargs={}
    quality=max(1,min(100,int(settings.get("quality",80))))
    if action in ("jpg","webp","avif"):kwargs["quality"]=quality
    if action=="jpg":kwargs.update(optimize=True)
    if action=="ico":
        sizes=[(n,n) for n in (16,32,48,64,128,256) if n<=max(images[0].size)];kwargs["sizes"]=sizes or [(min(images[0].size),)*2]
    if action in ("gif","webp","avif","png","apng") and len(images)>1:kwargs.update(duration=durations,loop=0)
    if len(images)>1:kwargs.update(save_all=True,append_images=images[1:])
    if not settings.get("strip",True) and action in ("jpg","png","webp","avif","tiff"):
        for key in ("exif","icc_profile"):
            if key in images[0].info:kwargs[key]=images[0].info[key]
    progress(65);cancel();images[0].save(out,FORMATS[action],**kwargs);cancel();progress(100)
    return ["目标格式只保留首帧"] if n>len(images) else []
