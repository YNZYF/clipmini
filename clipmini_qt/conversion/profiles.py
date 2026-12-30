"""Per-source menu profiles: independent front/back assignments, never decoder assumptions."""
from .registry import (IMAGE_READ,TEXT,DATA,AUDIO_READ,VIDEO_READ,ARCHIVE_READ,SUBTITLES,
                       ARCHIVES,LABELS,targets,extension,group_for,DOCUMENTS,SHEETS,PRESENTATIONS,EBOOKS,HANGUL,VECTOR,CAD,EMBROIDERY,ALIASES)
# Input profiles and target catalogue are separate. Every actual drop is resolved anew.
PROFILES=["图片","PDF","文档","电子表格","演示文稿","HWP/HWPX","文字","电子书","视频","音频","字幕","刺绣","矢量图形","压缩包","文件夹","CAD 图纸","数据","混合文件","其他文件"]
DISPLAY={"文字":"文本与 Markdown","压缩包":"压缩文件"}
INPUT_TYPES={"图片":set(IMAGE_READ),"PDF":{"pdf"},"文档":DOCUMENTS,"电子表格":SHEETS,
             "演示文稿":PRESENTATIONS,"HWP/HWPX":HANGUL,"文字":set(TEXT),"电子书":EBOOKS,
             "视频":set(VIDEO_READ),"音频":set(AUDIO_READ),"字幕":set(SUBTITLES),"刺绣":EMBROIDERY,"矢量图形":VECTOR,
             "压缩包":set(ARCHIVE_READ),"文件夹":{"@folder"},"CAD 图纸":CAD,
             "数据":set(DATA)-SHEETS}
SAMPLES={"图片":["png"],"PDF":["pdf"],"文档":["docx"],"电子表格":["xlsx"],"演示文稿":["pptx"],
         "HWP/HWPX":["hwpx"],"文字":["md"],"电子书":["epub"],"矢量图形":["svg"],"数据":["json"],"音频":["wav"],
         "视频":["mov"],"压缩包":["zip"],"字幕":["srt"],"文件夹":["@folder"],"刺绣":["pes"],"CAD 图纸":["dwg"],
         "混合文件":["png","pdf"],"其他文件":["bin"]}
LIMITS={"front":6,"back":8}
PACK="@pack"
QUICK_ORDER={
 "图片":("png","jpg","webp","gif","pdf","image_edit","ico","avif","bmp","tiff","apng","tga","ppm","qoi"),
 "PDF":("pdf_png","pdf_jpg","pdf_split","pdf_compress","pdf_text","docx_text","pdf_merge","epub","pdf_pptx_images","pdf_odp_images","pdf_hwpx","pdf_hwp"),
 "文档":("office_pdf","office_docx","office_doc","office_odt","office_rtf","txt","md","html","epub","docx_text","office_txt"),
 "电子表格":("office_pdf","office_xlsx","office_xls","office_ods","csv","xlsx","json","tsv","office_csv","office_tsv","yaml","xml","toml","jsonl"),
 "演示文稿":("office_pdf","office_pptx","office_ppt","office_odp","txt","md","html","docx_text","epub"),
 "HWP/HWPX":("hwp_pdf","hwp_to_hwpx","hwpx_to_hwp","txt","docx_text","md","html","epub"),
 "文字":("office_pdf","office_docx","office_odt","html","txt","md","docx_text","epub","office_rtf","office_doc"),
 "电子书":("txt","md","html","docx_text","epub"),
 "矢量图形":("png","pdf","jpg","webp","avif","ico","tiff","bmp"),
 "数据":("xlsx","csv","json","tsv","yaml","xml","toml","jsonl"),
 "音频":("mp3","audio_mp3_128","wav","m4a","flac","aac","ogg","opus","wma","aiff","ac3"),
 "视频":("mp4","video_mp4_720","mov","video_gif","extract_mp3","extract_srt","video_mp4_1080","mkv","webm","avi","video_mp4_small","extract_aac","extract_wav","ts","flv","wmv","mpg","3gp"),
 "压缩包":("extract","zip","7z","tar","targz"),"文件夹":("zip","7z","tar","targz"),
 "字幕":("srt","vtt","ass","ssa"),"混合文件":("office_pdf","pdf_merge","pdf","docx_text","txt","md","html","png","jpg","webp","epub","zip","7z","tar","targz")
}
DESCRIPTION={"CAD 图纸":"目前仅可安全打包；CAD 图形需要独立引擎，未接入。",
 "刺绣":"目前仅可安全打包；刺绣渲染和机器格式转换尚未接入。",
 "电子书":"EPUB/FB2 正文可导出；MOBI/AZW 仅打包，未接入对应解码器。",
 "HWP/HWPX":"HWPX 正文内置；真正 HWP/HWPX 互转与 PDF 需要本机 rhwp。",
 "文档":"版式互转使用本机 LibreOffice；DOCX/ODT 正文可直接导出。",
 "电子表格":"XLSX/CSV/TSV 数据内置；XLS/ODS 及版式互转使用本机 LibreOffice。",
 "演示文稿":"PPTX/ODP 正文内置；版式/PDF 需本机 LibreOffice。",
 "文件夹":"安全递归打包；不跟随符号链接或重解析点。","其他文件":"无法识别的本地普通文件仅提供安全打包。"}

def default_profile(kind):
    return next((group for group in PROFILES if kind in INPUT_TYPES.get(group,())),"其他文件")

def normalized_mapping(raw):
    out={}
    if not isinstance(raw,dict):return out
    for key,g in raw.items():
        if not isinstance(key,str) or not isinstance(g,str) or g not in INPUT_TYPES:continue
        k=extension("test."+key.lstrip(".").lower())
        orig=default_profile(k)
        if orig=="其他文件" or k=="@folder" or orig==g:continue
        # Route only to a profile sharing a real non-archive conversion, never claim a decoder.
        if (targets("sample."+k,True,True,True)-set(ARCHIVES)) & (possible(g)-set(ARCHIVES)-{PACK}):out[k]=g
    return out

def profile_for(paths,mapping=None):
    groups={(mapping or {}).get(extension(p),default_profile(extension(p))) for p in paths}
    return next(iter(groups)) if len(groups)==1 else "混合文件" if groups else "其他文件"

def input_types(group,mapping=None):
    mapping=mapping or {}
    return {k for k in INPUT_TYPES.get(group,set()) if mapping.get(k,group)==group}|{k for k,g in mapping.items() if g==group}

def sample_paths(group,mapping=None):
    defaults=SAMPLES.get(group,["bin"])
    if group in INPUT_TYPES:
        actual=input_types(group,mapping)
        defaults=[ext for ext in defaults if ext in actual] or sorted(actual)[:1]
    return ["布局预览-"+str(i)+"."+ext for i,ext in enumerate(defaults)]

def sample_actions(group,office=False,rhwp=False,media=False,mapping=None):
    paths=sample_paths(group,mapping)
    actions=set.intersection(*(targets(p,office,rhwp,media) for p in paths)) if paths else set()
    if len(paths)<2:actions.discard("pdf_merge")
    return actions

def possible(group,mapping=None):
    if group=="混合文件":return set(LABELS)|{PACK}
    if group=="其他文件":return set(ARCHIVES)|{PACK}
    kinds=input_types(group,mapping)
    actions=set().union(*(targets("sample."+kind,True,True,True) for kind in kinds)) if kinds else set()
    if actions.intersection(ARCHIVES):actions.add(PACK)
    return actions

def migrate_layouts(raw,groups,version):
    # Copy compatible prior user-defined image/data faces to split profiles only once.
    # Old keys/groups remain intact; normalize the copies against the actual new pool.
    if not isinstance(raw,dict):raw={}
    if not isinstance(groups,dict):groups={}
    raw=dict(raw);groups=dict(groups)
    if version<2:
        for child,parent in (("电子表格","数据"),("矢量图形","图片")):
            if child not in raw and parent in raw:raw[child]=raw[parent]
            if child not in groups and parent in groups:groups[child]=groups[parent]
    return raw,groups

def normalized_groups(raw,mapping=None):
    out={}
    if not isinstance(raw,dict):return out
    for profile,groups in raw.items():
        if profile not in PROFILES or not isinstance(groups,list):continue
        rows=[];seen=set()
        for g in groups:
            if not isinstance(g,dict):continue
            ident=g.get("id");name=g.get("name");actions=g.get("actions",[])
            if not isinstance(ident,str) or not ident.startswith("@g:") or ident in seen or not isinstance(name,str) or not name.strip():continue
            if not isinstance(actions,list):continue
            valid=list(dict.fromkeys(a for a in actions if isinstance(a,str) and a in LABELS and a in possible(profile,mapping)))[:7]
            if len(valid)<2:continue
            rows.append({"id":ident,"name":name.strip()[:24],"actions":valid});seen.add(ident)
            if len(rows)>=20:break
        if rows:out[profile]=rows
    return out

def preset_key(ident,action):return "@p:"+ident+":"+action
def extras(profile,groups=None,presets=None,mapping=None):
    out={}
    for g in (groups or {}).get(profile,[]):
        out[g["id"]]={"id":g["id"],"label":g["name"],"hint":str(len(g["actions"]))+" 项 · 外圈分组","kind":"group","actions":g["actions"],"category":profile}
    pool=possible(profile,mapping)
    for p in presets or []:
        if not isinstance(p,dict) or not isinstance(p.get("id"),str) or not p.get("name"):continue
        for a in LABELS:
            if a not in pool or group_for(a)!=p.get("group"):continue
            ident=preset_key(p["id"],a)
            out[ident]={"id":ident,"label":LABELS[a][0]+" · "+str(p["name"])[:24],"hint":"已保存参数预设","kind":"preset",
                        "action":a,"quality":"preset:"+p["id"],"category":group_for(a)}
    return out

def normalized(raw,groups=None,presets=None,mapping=None):
    out={}
    if not isinstance(raw,dict):return out
    for group,row in raw.items():
        if group not in PROFILES or not isinstance(row,dict):continue
        seen=set();allowed=possible(group,mapping)|set(extras(group,groups,presets,mapping));faces={}
        for face,n in LIMITS.items():
            values=row.get(face,[])
            clean=[]
            for v in values if isinstance(values,list) else []:
                if isinstance(v,str) and v in allowed and v not in seen and len(clean)<n:
                    clean.append(v);seen.add(v)
            faces[face]=clean
        out[group]=faces
    return out

def describe(action):
    if action==PACK:return {"id":PACK,"label":"打包（外圈）","hint":"ZIP / 7Z / TAR / TAR.GZ","kind":"group","category":"压缩包"}
    label,hint=LABELS[action]
    tool=action=="image_edit" or action.startswith("pdf_") or action.startswith("extract") or action=="video_gif"
    return {"id":action,"label":label,"hint":hint,"kind":"tool" if tool else "format","category":group_for(action)}

