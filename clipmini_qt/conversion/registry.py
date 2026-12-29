"""Pure capability matrix: one local file type, explicit supported output."""
from pathlib import Path
import os
import stat

IMAGE = ("png","jpg","webp","gif","bmp","tiff","ico","avif")
IMAGE_READ = set(IMAGE)|{"heic","heif"}
TEXT=("md","txt","html")
DATA=("csv","xlsx","json","yaml","toml","xml")
AUDIO=("mp3","wav","flac","aac","ogg","m4a")
VIDEO=("mp4","mkv","mov","webm","avi")
ARCHIVES=("zip","7z","tar")
ALIASES = {"jpeg":"jpg","tif":"tiff","markdown":"md","htm":"html","yml":"yaml"}
LABELS = {"png":("PNG","无损与透明"),"jpg":("JPG","适合分享"),"webp":("WebP","高效图片"),
          "gif":("GIF","动图"),"bmp":("BMP","未压缩位图"),"tiff":("TIFF","归档与印刷"),"ico":("ICO","图标"),
          "avif":("AVIF","高效压缩"),"pdf":("PDF","保持页面"),"pdf_merge":("合并PDF","多张图片成一份"),}
LABELS.update({
 "pdf_png":("PDF→PNG","逐页图片"),"pdf_jpg":("PDF→JPG","逐页图片"),
 "pdf_split":("拆分PDF","每页独立"),"pdf_compress":("压缩PDF","无损优化"),
 "md":("MD","Markdown"),"txt":("TXT","纯文字"),"html":("HTML","网页文本"),
 "csv":("CSV","表格数据"),"xlsx":("XLSX","Excel 表格"),"json":("JSON","结构化"),
 "yaml":("YAML","配置数据"),"toml":("TOML","配置数据"),"xml":("XML","结构化"),
 "mp3":("MP3","音频分享"),"wav":("WAV","无损 PCM"),"flac":("FLAC","无损音频"),
 "aac":("AAC","音频压缩"),"ogg":("OGG","Opus 音频"),"m4a":("M4A","AAC 音频"),
 "mp4":("MP4","常用视频"),"mkv":("MKV","多媒体封装"),"mov":("MOV","视频编辑"),
 "webm":("WebM","网页视频"),"avi":("AVI","旧工具兼容"),"extract_mp3":("提取MP3","视频转音频"),
 "extract_aac":("提取AAC","视频转音频"),"video_gif":("视频→GIF","视频转动图"),
 "zip":("ZIP","通用打包"),"7z":("7Z","高压缩"),"tar":("TAR","归档"),
 "extract":("解压","展开压缩包"),
})
DIR_ACTIONS={"pdf_png","pdf_jpg","pdf_split","extract"}
GROUP_ACTIONS={"pdf_merge",*ARCHIVES}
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
    out=set(ARCHIVES)-{kind}
    if kind in IMAGE_READ:out|=(set(IMAGE)|{"pdf","pdf_merge"})-{kind}
    elif kind=="svg":out|={"png","pdf","pdf_merge"}
    elif kind=="pdf":out|={"pdf_png","pdf_jpg","pdf_merge","pdf_split","pdf_compress"}
    elif kind in TEXT:out|=set(TEXT)-{kind}
    elif kind in DATA:out|=set(DATA)-{kind}
    elif kind in AUDIO:out|=set(AUDIO)-{kind}
    elif kind in VIDEO:out|=(set(VIDEO)-{kind})|{"extract_mp3","extract_aac","video_gif"}
    elif kind in ("zip","7z","tar","rar"):out.add("extract")
    return out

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
    return {"pdf_merge":".pdf","pdf_compress":".pdf","pdf_png":"-PNG","pdf_jpg":"-JPG","pdf_split":"-拆分",
            "extract":"-解压","extract_mp3":".mp3","extract_aac":".aac","video_gif":".gif"}.get(action,"."+action)
