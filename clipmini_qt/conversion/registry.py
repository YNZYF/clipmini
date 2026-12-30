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
VIDEO_READ=set(VIDEO)|{"wmv","flv","mpeg","mpg","m4v","ts","mts","m2ts","3gp","3g2","vob"}
AUDIO_READ=set(AUDIO)|{"wma","aiff","aif","opus","ac3","amr","mka"}
ARCHIVES=("zip","7z","tar","targz")
DOCUMENTS={"doc","docx","odt","rtf","docm"}
SHEETS={"xls","xlsx","xlsm","ods","csv","tsv"}
PRESENTATIONS={"ppt","pptx","pptm","odp"}
VECTOR={"svg","svgz"}
EBOOKS={"epub","fb2","mobi","azw","azw3"}
HANGUL={"hwp","hwpx"}
CAD={"dwg","dxf","dgn","step","stp","iges","igs","skp"}
EMBROIDERY={"dst","pes","jef","vp3","exp","xxx","hus","pec"}
OFFICE_WRITER={"office_doc":"doc","office_docx":"docx","office_odt":"odt","office_rtf":"rtf"}
OFFICE_CALC={"office_xls":"xls","office_xlsx":"xlsx","office_ods":"ods","office_csv":"csv","office_tsv":"tsv"}
OFFICE_IMPRESS={"office_ppt":"ppt","office_pptx":"pptx","office_odp":"odp"}
OFFICE_ACTIONS={**OFFICE_WRITER,**OFFICE_CALC,**OFFICE_IMPRESS,"office_pdf":"pdf","pdf_pptx_images":"pptx","office_txt":"txt"}
OFFICE_OPTIONAL=set(OFFICE_ACTIONS)
HWP_ACTIONS={"hwp_pdf":"pdf","hwp_to_hwpx":"hwpx","hwpx_to_hwp":"hwp","pdf_hwpx":"hwpx","pdf_hwp":"hwp"}
MEDIA_EXPANDED={"wmv":"wmv","flv":"flv","mpg":"mpg","ts":"ts","3gp":"3gp","wma":"wma","aiff":"aiff","ac3":"ac3","opus":"opus","extract_srt":"srt"}
VIDEO_EXTRA={"wmv","flv","mpg","ts","3gp"}
AUDIO_EXTRA={"wma","aiff","ac3","opus"}
MEDIA_PRESETS={"video_mp4_720":("mp4",720),"video_mp4_1080":("mp4",1080),"video_mp4_small":("mp4",720),"audio_mp3_128":("mp3",0),"extract_wav":("wav",0)}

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
LABELS.update({
 "office_doc":("DOC","Word 97-2003 · 本机 LibreOffice"),"office_docx":("DOCX","Word 文档 · 本机 LibreOffice"),
 "office_odt":("ODT","OpenDocument 文档 · 本机 LibreOffice"),"office_rtf":("RTF","富文本 · 本机 LibreOffice"),
 "office_pdf":("PDF（版式）","文档/表格/幻灯片打印版式 · 本机 LibreOffice"),"office_txt":("TXT（正文）","本机 LibreOffice 正文导出"),
 "office_xls":("XLS","Excel 97-2003 · 本机 LibreOffice"),"office_xlsx":("XLSX（保留格式）","Excel 工作簿 · 本机 LibreOffice"),
 "office_ods":("ODS","OpenDocument 电子表格 · 本机 LibreOffice"),"office_csv":("CSV（首表）","逗号分隔 · 本机 LibreOffice"),
 "office_tsv":("TSV（首表）","制表符分隔 · 本机 LibreOffice"),
 "office_ppt":("PPT","PowerPoint 97-2003 · 本机 LibreOffice"),"office_pptx":("PPTX","PowerPoint 演示 · 本机 LibreOffice"),
 "office_odp":("ODP","OpenDocument 演示 · 本机 LibreOffice"),
 "pdf_text":("提取TXT","仅已有文字层，不是 OCR"),"pdf_odp_images":("ODP（逐页图）","PDF 每页为一张幻灯片，非可编辑文字"),"pdf_pptx_images":("PPTX（逐页图）","PDF 每页为一张幻灯片 · 本机 LibreOffice"),
 "docx_text":("DOCX（正文）","按段落生成可编辑 Word 文档，不还原版式"),
 "epub":("EPUB（正文）","电子书正文重排，不含原版式/DRM"),
 "hwp_pdf":("PDF（韩文版式）","本机 rhwp 排版导出"),"hwp_to_hwpx":("HWPX","本机 rhwp 韩文文档转换"),
 "hwpx_to_hwp":("HWP","本机 rhwp 韩文文档转换"),"pdf_hwpx":("HWPX（重排）","仅 PDF 文字层重排 · rhwp 非OCR"),"pdf_hwp":("HWP（重排）","仅 PDF 文字层重排 · rhwp 非OCR"),
 "video_mp4_720":("MP4 720p","最长 1280×720，不放大"),"video_mp4_1080":("MP4 1080p","最长 1920×1080，不放大"),
 "video_mp4_small":("MP4 小体积","720p，视频码率 1200k"),"audio_mp3_128":("MP3 128k","128 kbps"),
 "extract_wav":("提取WAV","视频音轨转无损 PCM"),"wmv":("WMV","Windows Media Video"),"flv":("FLV","Flash 视频"),"mpg":("MPG","MPEG-1 系统流"),"ts":("TS","MPEG-TS"),"3gp":("3GP","移动设备视频"),"wma":("WMA","Windows Media Audio"),"aiff":("AIFF","无损 PCM"),"ac3":("AC3","Dolby Digital 编码"),"opus":("OPUS","Ogg Opus"),"extract_srt":("提取SRT","已有内嵌文本字幕，非转录")})
DIR_ACTIONS={"pdf_png","pdf_jpg","pdf_split","extract"}
GROUP_ACTIONS={"pdf_merge",*ARCHIVES}
QUALITY_ACTIONS={"jpg","webp","avif"}
QUALITY = {"原画":95,"高清":90,"均衡":80,"小体积":60}

# Grouped descriptors are shared by the UI and preset settings; every real action is listed once.
CATALOG=(
 ("image","图片","图片","PNG · JPG · WebP · GIF · BMP · TIFF · ICO · AVIF · APNG · TGA · PPM · QOI",
  "HEIC/HEIF、SVG、PSD、PCX、JP2/J2K 可读；HEIC/HEIF 与 SVG 不作输出。SVG → PNG / PDF。",(*IMAGE,"pdf","image_edit")),
 ("pdf","PDF","PDF","PDF · 图片 / SVG",
  "PDF 逐页输出；图片和 PDF 可按选择顺序合并，需至少两个文件。",("pdf_png","pdf_jpg","pdf_merge","pdf_split","pdf_compress","pdf_text","pdf_odp_images","pdf_pptx_images")),
 ("document","文档","办公文档","DOC · DOCX · ODT · RTF · DOCM",
  "版式互转需要本机 LibreOffice；宏禁用，部分复杂版式可能变化。",(*OFFICE_WRITER,"office_pdf","office_txt","docx_text")),
 ("spreadsheet","电子表格","办公电子表格","XLS · XLSX · XLSM · ODS · CSV · TSV",
  "版式工作簿需要本机 LibreOffice；CSV/TSV 仅首表。",tuple(OFFICE_CALC)),
 ("presentation","演示文稿","演示文稿","PPT · PPTX · ODP · PPTM",
  "版式互转需要本机 LibreOffice；字体、动画或复杂版式可能变化。",tuple(OFFICE_IMPRESS)),
 ("hangul","HWP/HWPX","韩文办公文档","HWP · HWPX",
  "HWPX 正文可离线导出；HWP/HWPX 版式及互转需要本机 rhwp。",tuple(HWP_ACTIONS)),
 ("text","文字","文本与 Markdown","Markdown · TXT · HTML · EPUB / FB2 正文",
  "文字转换保留内容；复杂版式、脚本和外链不保留。",(*TEXT,"epub")),
 ("data","数据","表格与数据","CSV · TSV · XLSX · JSON · JSONL · YAML · TOML · XML",
  "支持结构化数据互转；多工作表转单表格式时指定名称。",DATA),
 ("audio","音频","音频","MP3 · WAV · FLAC · AAC · OGG · M4A；WMA/AIFF/Opus/AC3 等可读",
  "离线转换，可配置音频码率。",(*AUDIO,"audio_mp3_128",*sorted(AUDIO_EXTRA))),
 ("video","视频","视频","MP4 · MKV · MOV · WebM · AVI；WMV/FLV/MPEG/TS/MTS/3GP 等可读",
  "可提取音频、转 GIF、设置清晰度；优先可用硬件编码。",(*VIDEO,"video_mp4_720","video_mp4_1080","video_mp4_small","extract_mp3","extract_aac","extract_wav","video_gif",*sorted(VIDEO_EXTRA),"extract_srt")),
 ("archive","压缩包","压缩与解压","ZIP · 7Z · TAR · TAR.GZ · TAR.BZ2 · TAR.XZ · RAR",
  "本地普通文件和安全文件夹可打包；RAR、TAR.BZ2、TAR.XZ 只解压。",(*ARCHIVES,"extract")),
 ("subtitle","字幕","字幕","SRT · VTT · ASS · SSA",
  "保留时间轴和文本；不同字幕格式的样式可能简化。",SUBTITLES),
)
GROUPS=[v[1] for v in CATALOG]
ACTION_GROUP={a:group for _,group,_,_,_,actions in CATALOG for a in actions}
MENU_ORDER=list(ACTION_GROUP)
LABELS={a:LABELS[a] for a in MENU_ORDER}
def group_for(action):return ACTION_GROUP.get(action,"压缩包")

def capability_catalog(paths,office=False,rhwp=False,media=False):
    valid,skipped,rows=options(paths,office,rhwp,media)
    available={r["action"] for r in rows}
    result=[]
    target_sets=[targets(p,office,rhwp,media) for p in valid]
    for key,group,title,source,hint,actions in CATALOG:
        children=[]
        for action in actions:
            ready=bool(valid) and action in available
            compatible=sum(action in x for x in target_sets)
            need="LibreOffice" if action in OFFICE_OPTIONAL else "rhwp" if action in HWP_ACTIONS else "扩展FFmpeg" if action in MEDIA_EXPANDED else ""
            engine_ready=office if need=="LibreOffice" else rhwp if need=="rhwp" else media if need=="扩展FFmpeg" else True
            reason="" if ready else ("未检测到本机 "+need+" 引擎" if not engine_ready else
                "先选择文件即可使用" if not valid else
                "合并需要至少两个兼容文件" if action=="pdf_merge" and len(valid)<2 else
                "部分文件支持，请按类型分批" if compatible else "当前文件不支持此目标或已是该格式")
            children.append({"action":action,"label":LABELS[action][0],"hint":LABELS[action][1],
                             "quality":action in QUALITY_ACTIONS,"ready":ready,"reason":reason,"compatible":compatible,"engine":need,"engineReady":engine_ready})
        result.append({"id":key,"group":group,"title":title,"source":source,"hint":hint,
                       "actions":children,"available":sum(x["ready"] for x in children)})
    return result

def extension(path):
    if Path(path).is_absolute() and Path(path).is_dir():return "@folder"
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

def local_source(value):
    p=Path(value)
    if not p.is_absolute() or str(p).startswith(("\\","//")) or not p.name:return False
    try:
        st=p.lstat()
        return (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)) and not p.is_symlink() and not (getattr(st,"st_file_attributes",0)&0x400)
    except OSError:return False

def office_targets(kind):
    if kind in DOCUMENTS|set(TEXT):return {a for a,v in OFFICE_WRITER.items() if v!=kind}|{"office_pdf","office_txt"}-({"office_txt"} if kind=="txt" else set())
    if kind in SHEETS:return {a for a,v in OFFICE_CALC.items() if v!=kind}|{"office_pdf"}
    if kind in PRESENTATIONS:return {a for a,v in OFFICE_IMPRESS.items() if v!=kind}|{"office_pdf"}
    if kind=="pdf":return {"pdf_pptx_images"}
    return set()

def targets(path,office=False,rhwp=False,media=False):
    kind=extension(path)
    out=set(ARCHIVES)-{kind}
    if kind in IMAGE_READ:
        out|=(set(IMAGE)|{"pdf","pdf_merge"})-{kind}
        if kind in IMAGE:out.add("image_edit")
    elif kind in VECTOR:out|={"png","jpg","webp","bmp","tiff","ico","avif","pdf","pdf_merge"}
    elif kind=="pdf":out|={"pdf_png","pdf_jpg","pdf_merge","pdf_split","pdf_compress","pdf_text","docx_text","epub","pdf_odp_images"}
    elif kind in TEXT:out|=(set(TEXT)-{kind})|{"epub","docx_text"}
    elif kind in {"docx","docm","odt","pptx","pptm","odp","hwpx","epub","fb2"}:out|=set(TEXT)|{"docx_text"}|({"epub"} if kind!="epub" else set())
    elif kind in DATA or kind=="xlsm":out|=set(DATA)-{kind}
    elif kind in AUDIO_READ:out|=(set(AUDIO)-{kind})|{"audio_mp3_128"}
    elif kind in VIDEO_READ:out|=(set(VIDEO)-{kind})|{"extract_mp3","extract_aac","video_gif","extract_wav","video_mp4_720","video_mp4_1080","video_mp4_small"}
    elif kind in SUBTITLES:out|=set(SUBTITLES)-{kind}
    elif kind in ARCHIVE_READ:out.add("extract")
    if media and kind in VIDEO_READ:out|=(VIDEO_EXTRA-{kind})|{"extract_srt"}
    if media and kind in AUDIO_READ:out|=AUDIO_EXTRA-{kind}
    if office:out|=office_targets(kind)
    if rhwp and kind in HANGUL:
        out|={"hwp_pdf","hwp_to_hwpx" if kind=="hwp" else "hwpx_to_hwp"}
        if kind=="hwp":out|=set(TEXT)|{"docx_text","epub"}
    if rhwp and kind=="pdf":out|={"pdf_hwpx","pdf_hwp"}
    return out

def options(paths,office=False,rhwp=False,media=False):
    valid=[]; skipped=[]
    for value in dict.fromkeys(str(p) for p in paths):
        if not local_source(value) or not targets(value,office,rhwp,media):skipped.append(value)
        else:valid.append(value)
    common=set.intersection(*(targets(p,office,rhwp,media) for p in valid)) if valid else set()
    if len(valid)<2:common.discard("pdf_merge")
    result=[{"action":key,"label":LABELS[key][0],"hint":LABELS[key][1],"quality":key in QUALITY_ACTIONS}
            for key in LABELS if key in common]
    return valid,skipped,result

def suffix(action):
    if action in OFFICE_ACTIONS:return "."+OFFICE_ACTIONS[action]
    if action in HWP_ACTIONS:return "."+HWP_ACTIONS[action]
    if action in MEDIA_PRESETS:return "."+MEDIA_PRESETS[action][0]
    if action in MEDIA_EXPANDED:return "."+MEDIA_EXPANDED[action]
    if action=="pdf_text":return ".txt"
    if action=="pdf_odp_images":return ".odp"
    if action=="docx_text":return ".docx"
    return {"pdf_merge":".pdf","pdf_compress":".pdf","pdf_png":"-PNG","pdf_jpg":"-JPG","pdf_split":"-拆分",
            "extract":"-解压","extract_mp3":".mp3","extract_aac":".aac","video_gif":".gif","targz":".tar.gz"}.get(action,"."+action)
