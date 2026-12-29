"""Pure capability matrix: one local file type, explicit supported output."""
from pathlib import Path
import os
import stat

IMAGE = ("png","jpg","webp","gif","bmp","tiff","ico","avif","apng","tga","ppm","qoi")
IMAGE_READ = set(IMAGE)|{"heic","heif","psd","pcx","j2k","jp2"}
TEXT=("md","txt","html")
DATA=("csv","xlsx","json","yaml","toml","xml","tsv","jsonl")
SUBTITLES=("srt","vtt","ass","ssa")
AUDIO=("mp3","wav","flac","aac","ogg","m4a")
VIDEO=("mp4","mkv","mov","webm","avi")
ARCHIVES=("zip","7z","tar","targz")
ARCHIVE_READ=set(ARCHIVES)|{"rar","tarbz2","tarxz"}
ALIASES = {"jpeg":"jpg","tif":"tiff","markdown":"md","htm":"html","yml":"yaml","jfif":"jpg","ndjson":"jsonl","tgz":"targz","tbz2":"tarbz2","txz":"tarxz","pnm":"ppm","pbm":"ppm","pgm":"ppm"}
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
 "image_edit":("同格式优化","尺寸、质量、灰度、元数据"),"apng":("APNG","透明动图"),"tga":("TGA","纹理与位图"),"ppm":("PPM","通用像素图"),"qoi":("QOI","快速无损"),
 "tsv":("TSV","制表符表格"),"jsonl":("JSONL","逐行 JSON"),
 "targz":("TAR.GZ","压缩归档"),
 "srt":("SRT","通用字幕"),"vtt":("VTT","网页字幕"),"ass":("ASS","高级字幕"),"ssa":("SSA","传统字幕"),
})
DIR_ACTIONS={"pdf_png","pdf_jpg","pdf_split","extract"}
GROUP_ACTIONS={"pdf_merge",*ARCHIVES}
QUALITY_ACTIONS={"jpg","webp","avif"}
QUALITY = {"原画":95,"高清":90,"均衡":80,"小体积":60}

# Grouped descriptors are shared by the UI and preset settings; every real action is listed once.
CATALOG=(
 ("image","图片","图片","PNG · JPG · WebP · GIF · BMP · TIFF · ICO · AVIF · APNG · TGA · PPM · QOI",
  "HEIC/HEIF、SVG、PSD、PCX、JP2/J2K 可读；HEIC/HEIF 与 SVG 不作输出。SVG → PNG / PDF。",(*IMAGE,"pdf","image_edit")),
 ("pdf","PDF","PDF","PDF · 图片 / SVG",
  "PDF 逐页输出；图片和 PDF 可按选择顺序合并，需至少两个文件。",("pdf_png","pdf_jpg","pdf_merge","pdf_split","pdf_compress")),
 ("text","文字","文档与文字","Markdown · TXT · HTML",
  "文字转换保留内容；复杂版式、脚本和外链不保留。",TEXT),
 ("data","数据","表格与数据","CSV · TSV · XLSX · JSON · JSONL · YAML · TOML · XML",
  "支持结构化数据互转；多工作表转单表格式时指定名称。",DATA),
 ("audio","音频","音频","MP3 · WAV · FLAC · AAC · OGG · M4A",
  "离线转换，可配置音频码率。",AUDIO),
 ("video","视频","视频","MP4 · MKV · MOV · WebM · AVI",
  "可提取音频、转 GIF、设置清晰度；优先可用硬件编码。",(*VIDEO,"extract_mp3","extract_aac","video_gif")),
 ("archive","压缩包","压缩与解压","ZIP · 7Z · TAR · TAR.GZ · TAR.BZ2 · TAR.XZ · RAR",
  "任何本地普通文件可打包；RAR、TAR.BZ2、TAR.XZ 只解压。",(*ARCHIVES,"extract")),
 ("subtitle","字幕","字幕","SRT · VTT · ASS · SSA",
  "保留时间轴和文本；不同字幕格式的样式可能简化。",SUBTITLES),
)
GROUPS=[v[1] for v in CATALOG]
ACTION_GROUP={a:group for _,group,_,_,_,actions in CATALOG for a in actions}
MENU_ORDER=list(ACTION_GROUP)
LABELS={a:LABELS[a] for a in MENU_ORDER}
def group_for(action):return ACTION_GROUP.get(action,"压缩包")

def capability_catalog(paths):
    valid,skipped,rows=options(paths)
    available={r["action"] for r in rows}
    result=[]
    for key,group,title,source,hint,actions in CATALOG:
        children=[]
        for action in actions:
            ready=bool(valid) and action in available
            compatible=sum(action in targets(p) for p in valid)
            reason="" if ready else (
                "先选择文件即可使用" if not valid else
                "合并需要至少两个兼容文件" if action=="pdf_merge" and len(valid)<2 else
                "部分文件支持，请按类型分批" if compatible else "当前文件不支持此目标或已是该格式")
            children.append({"action":action,"label":LABELS[action][0],"hint":LABELS[action][1],
                             "quality":action in QUALITY_ACTIONS,"ready":ready,"reason":reason,"compatible":compatible})
        result.append({"id":key,"group":group,"title":title,"source":source,"hint":hint,
                       "actions":children,"available":sum(x["ready"] for x in children)})
    return result

def extension(path):
    lower=str(path).lower()
    for ending,kind in ((".tar.gz","targz"),(".tar.bz2","tarbz2"),(".tar.xz","tarxz")):
        if lower.endswith(ending):return kind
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
    if kind in IMAGE_READ:
        out|=(set(IMAGE)|{"pdf","pdf_merge"})-{kind}
        if kind in IMAGE:out.add("image_edit")
    elif kind=="svg":out|={"png","pdf","pdf_merge"}
    elif kind=="pdf":out|={"pdf_png","pdf_jpg","pdf_merge","pdf_split","pdf_compress"}
    elif kind in TEXT:out|=set(TEXT)-{kind}
    elif kind in DATA:out|=set(DATA)-{kind}
    elif kind in AUDIO:out|=set(AUDIO)-{kind}
    elif kind in VIDEO:out|=(set(VIDEO)-{kind})|{"extract_mp3","extract_aac","video_gif"}
    elif kind in SUBTITLES:out|=set(SUBTITLES)-{kind}
    elif kind in ARCHIVE_READ:out.add("extract")
    return out

def options(paths):
    valid=[]; skipped=[]
    for value in dict.fromkeys(str(p) for p in paths):
        if not local_file(value) or not targets(value):skipped.append(value)
        else:valid.append(value)
    common=set.intersection(*(targets(p) for p in valid)) if valid else set()
    if len(valid)<2:common.discard("pdf_merge")
    result=[{"action":key,"label":LABELS[key][0],"hint":LABELS[key][1],"quality":key in QUALITY_ACTIONS}
            for key in LABELS if key in common]
    return valid,skipped,result

def suffix(action):
    return {"pdf_merge":".pdf","pdf_compress":".pdf","pdf_png":"-PNG","pdf_jpg":"-JPG","pdf_split":"-拆分",
            "extract":"-解压","extract_mp3":".mp3","extract_aac":".aac","video_gif":".gif","targz":".tar.gz"}.get(action,"."+action)
