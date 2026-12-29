"""Pure capability matrix: one local file type, explicit supported output."""
from pathlib import Path
import os
import stat

IMAGE = ("png","jpg","webp","gif","bmp","tiff","ico","avif")
IMAGE_READ = set(IMAGE)|{"heic","heif"}
ALIASES = {"jpeg":"jpg","tif":"tiff"}
LABELS = {"png":("PNG","无损与透明"),"jpg":("JPG","适合分享"),"webp":("WebP","高效图片"),
          "gif":("GIF","动图"),"bmp":("BMP","未压缩位图"),"tiff":("TIFF","归档与印刷"),"ico":("ICO","图标"),
          "avif":("AVIF","高效压缩"),"pdf":("PDF","保持页面"),"pdf_merge":("合并PDF","多张图片成一份"),}
QUALITY = {"原画":95,"高清":90,"均衡":80,"小体积":60}

def extension(path):
    suffix=Path(path).suffix.lower().lstrip(".")
    return ALIASES.get(suffix,suffix)

def local_file(value):
    p=Path(value)
    if not p.is_absolute() or str(p).startswith(("\\","//")):
        return False
    try:
        st=p.lstat()
        return stat.S_ISREG(st.st_mode) and not p.is_symlink() and not (getattr(st,"st_file_attributes",0)&0x400)
    except OSError:
        return False

def targets(path):
    kind=extension(path)
    if kind in IMAGE_READ:return (set(IMAGE)|{"pdf","pdf_merge"})-{kind}
    if kind=="svg":return {"png","pdf","pdf_merge"}
    return set()

def options(paths):
    valid=[]; skipped=[]
    for value in dict.fromkeys(str(p) for p in paths):
        if not local_file(value) or not targets(value):skipped.append(value)
        else:valid.append(value)
    common=set.intersection(*(targets(p) for p in valid)) if valid else set()
    if len(valid)<2:common.discard("pdf_merge")
    result=[{"action":key,"label":LABELS[key][0],"hint":LABELS[key][1],"quality":key in ("jpg","webp","avif")}
            for key in LABELS if key in common]
    return valid,skipped,result

def suffix(action):
    return ".pdf" if action=="pdf_merge" else "."+action
