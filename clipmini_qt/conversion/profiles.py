"""Per-source menu profiles: independent front/back assignments, never decoder assumptions."""
from .registry import (GROUPS,IMAGE_READ,TEXT,DATA,AUDIO,VIDEO,ARCHIVE_READ,SUBTITLES,
                       ARCHIVES,LABELS,targets,extension,group_for)

PROFILES=GROUPS+["混合文件","其他文件"]
INPUT_TYPES={"图片":set(IMAGE_READ)|{"svg"},"PDF":{"pdf"},"文字":set(TEXT),"数据":set(DATA),
             "音频":set(AUDIO),"视频":set(VIDEO),"压缩包":set(ARCHIVE_READ),"字幕":set(SUBTITLES)}
SAMPLES={"图片":["png"],"PDF":["pdf"],"文字":["md"],"数据":["csv"],"音频":["wav"],
         "视频":["mp4"],"压缩包":["zip"],"字幕":["srt"],"混合文件":["png","pdf"],"其他文件":["bin"]}
LIMITS={"front":6,"back":8}
PACK="@pack"
# Common conversions first; the less frequently used formats and tools remain
# reachable on the second face. Explicit user ordering and saved profiles win.
QUICK_ORDER={
    "图片":("png","jpg","webp","gif","pdf","image_edit","ico","avif","bmp","tiff","apng","tga","ppm","qoi"),
    "PDF":("pdf_png","pdf_jpg","pdf_merge","pdf_compress","pdf_split"),
    "文字":("txt","md","html"),
    "数据":("xlsx","csv","json","tsv","yaml","xml","toml","jsonl"),
    "音频":("mp3","wav","m4a","flac","aac","ogg"),
    "视频":("mp4","mov","webm","mkv","extract_mp3","video_gif","avi","extract_aac"),
    "压缩包":("extract","zip","7z","tar","targz"),
    "字幕":("srt","vtt","ass","ssa")
}


def profile_for(paths):
    groups={next((g for g,types in INPUT_TYPES.items() if extension(p) in types),"其他文件") for p in paths}
    return next(iter(groups)) if len(groups)==1 else "混合文件" if groups else "其他文件"

def sample_paths(group):
    return ["布局预览-"+str(i)+"."+ext for i,ext in enumerate(SAMPLES.get(group,["bin"]))]

def sample_actions(group):
    paths=sample_paths(group)
    actions=set.intersection(*(targets(p) for p in paths))
    if len(paths)<2:actions.discard("pdf_merge")
    return actions

def possible(group):
    if group=="混合文件":return set(ARCHIVES)|{"pdf_merge",PACK}
    if group=="其他文件":return set(ARCHIVES)|{PACK}
    kinds=INPUT_TYPES.get(group,set())
    actions=set().union(*(targets("sample."+kind) for kind in kinds)) if kinds else set()
    if actions.intersection(ARCHIVES):actions.add(PACK)
    return actions

def normalized_groups(raw):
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
            valid=list(dict.fromkeys(a for a in actions if isinstance(a,str) and a in LABELS and a in possible(profile)))[:7]
            if len(valid)<2:continue
            rows.append({"id":ident,"name":name.strip()[:24],"actions":valid});seen.add(ident)
            if len(rows)>=20:break
        if rows:out[profile]=rows
    return out

def preset_key(ident,action):return "@p:"+ident+":"+action
def extras(profile,groups=None,presets=None):
    out={}
    for g in (groups or {}).get(profile,[]):
        out[g["id"]]={"id":g["id"],"label":g["name"],"hint":str(len(g["actions"]))+" 项 · 外圈分组","kind":"group","actions":g["actions"],"category":profile}
    pool=possible(profile)
    for p in presets or []:
        if not isinstance(p,dict) or not isinstance(p.get("id"),str) or not p.get("name"):continue
        for a in LABELS:
            if a not in pool or group_for(a)!=p.get("group"):continue
            ident=preset_key(p["id"],a)
            out[ident]={"id":ident,"label":LABELS[a][0]+" · "+str(p["name"])[:24],"hint":"已保存参数预设","kind":"preset",
                        "action":a,"quality":"preset:"+p["id"],"category":group_for(a)}
    return out

def normalized(raw,groups=None,presets=None):
    out={}
    if not isinstance(raw,dict):return out
    for group,row in raw.items():
        if group not in PROFILES or not isinstance(row,dict):continue
        seen=set();allowed=possible(group)|set(extras(group,groups,presets));faces={}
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

