"""Qt-facing conversion controller; no decoder, PDF or media import in the desktop process."""
import json
import sys
import tempfile
import uuid
import shutil
from pathlib import Path
from PySide6.QtCore import QObject,Signal,Slot,Property,QUrl,QTimer,QProcess,QRect,QPoint
from PySide6.QtGui import QGuiApplication,QCursor,QDesktopServices,QRegion
from .registry import options,targets,suffix,QUALITY,local_file,local_source,OFFICE_ACTIONS,HWP_ACTIONS,MEDIA_PRESETS,MEDIA_EXPANDED,DIR_ACTIONS,GROUP_ACTIONS,LABELS,IMAGE,AUDIO,VIDEO,TEXT,DATA,ARCHIVES,GROUPS,group_for,capability_catalog,extension
from .outputs import staging,publish
from .gesture import DragGesture,MODS,trace,held
from . import profiles

DEFAULTS=dict(enabled=True,modifier="Ctrl",directory="",collision="rename",parallel=2,quality=80,max_size=0,gray=False,strip=True,
              pinned=[],hidden=[],presets=[],context_menu=False,dpi=144,pages="",sheet="",audio_bitrate=192,video_bitrate=4000,
              gif_fps=12,gif_width=640,hardware=True,ffmpeg_path="",order=[],hidden_groups=[],template="{name}",
              clipboard_output="path",hotkey="Ctrl+Alt+Y",prefer_system=True,late_modifier=True,ring_size=460,
              clipboard_ring=True,flip_wheel=True,flip_tab=True,ring_profiles={},ring_groups={},ring_mixed_enabled=True,ring_directory="",
              ring_collision="rename",ring_template="{name}",ring_schema=2,ring_extension_map={},office_path="",rhwp_path="")
class ConversionManager(QObject):
    changed=Signal();settingsChanged=Signal();selectionChanged=Signal();profileMatched=Signal(str);ringChanged=Signal();flip=Signal();notice=Signal(str);panelRequested=Signal()
    def __init__(self,host):
        super().__init__(host);self.host=host;self._selected=[];self._ring_paths=[];self._ring_options=[]
        self._stage=0;self._geometry={"x":0,"y":0,"w":460,"h":460};self._entered=None;self._status="";self._pointer_diagnostics=0
        self._drag_active=False;self._click_mode=False;self._preview=False;self._ring_meta={};self._ring_jobs=set()
        self._ring_timer=QTimer(self,interval=4500,singleShot=True);self._ring_timer.timeout.connect(self.close_ring)
        self._progress_guard=False;self._progress_wait_release=False;self._progress_modifier="Ctrl"
        self._progress_watcher=QTimer(self,interval=16);self._progress_watcher.timeout.connect(self.watch_progress_modifier)
        self.gesture=DragGesture(self);self.key_registered=False;self.key_id=0;self._waiting=[];self._running={}
        history=host.work.data.get("conversion_history",[])
        self._results=[r for r in history[:100] if isinstance(r,dict) and isinstance(r.get("name"),str)] if isinstance(history,list) else []
        self._conflicts=[];self._clipboard_source={};self._clipboard_temp=None;self._server=None;self._shutting_down=False
        self.timer=QTimer(self,interval=200);self.timer.timeout.connect(self._progress)
    def start(self):
        self.gesture.install()
        if sys.platform=="win32" and QGuiApplication.platformName()=="windows":
            import ctypes
            self.install_hotkey(self.settings["hotkey"])
            from .shell import server_for,menu
            self._server=server_for(self,self.host.folder)
            if self.settings["context_menu"]:menu(True,self.host.folder)
    def install_hotkey(self,value):
        if sys.platform!="win32" or QGuiApplication.platformName()!="windows":return True
        import ctypes
        from ..platform_services import Keys
        p=Keys.parse(value)
        if not p:return False
        ident=0x4C32 if self.key_id==0x4C31 else 0x4C31
        u=ctypes.windll.user32
        if not u.RegisterHotKey(None,ident,p[1]|0x4000,p[2]):return False
        if self.key_id:u.UnregisterHotKey(None,self.key_id)
        self.key_id=ident;self.key_registered=True;return True
    @Slot()
    def requestPanel(self):
        if self._from_clipboard(False) and self.settings["clipboard_ring"] and self.showSelectionRing():return
        self.panelRequested.emit()
    @Slot()
    def fromClipboard(self):self._from_clipboard(True)
    def _from_clipboard(self,report):
        mime=self.host.clipboard.mimeData()
        if not mime:
            if report:self.message("剪贴板没有本地文件或图片")
            return
        sequence=None
        if sys.platform=="win32":
            from ..clip_target import clipboard_sequence
            sequence=clipboard_sequence()
        if mime.hasUrls():
            paths=[u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
            valid,_,_=self.get_options(paths,menu=False)
            if valid:
                self._selected=list(valid);self._clipboard_source={str(p):sequence for p in valid};self._selected_changed();self.message(f"已从剪贴板选择 {len(valid)} 个文件");return True
        elif mime.hasImage():
            image=self.host.clipboard.image()
            if image.isNull() or image.width()*image.height()>80_000_000:self.message("剪贴板图片过大");return
            if self._clipboard_temp is None:self._clipboard_temp=tempfile.TemporaryDirectory(prefix="QY-clipboard-image-")
            p=Path(self._clipboard_temp.name)/("剪贴板图片-"+uuid.uuid4().hex[:8]+".png")
            if image.save(str(p),"PNG"):
                self._selected=[str(p)];self._clipboard_source={str(p):sequence};self._selected_changed();self.message("已读取剪贴板图片");return True
        if report:self.message("剪贴板没有本地文件或图片")
        return False

    @Property("QVariantMap",notify=settingsChanged)
    def settings(self):
        raw=self.host.work.data.get("conversion_settings",{})
        if not isinstance(raw,dict):raw={}
        v={**DEFAULTS,**raw}
        if v["modifier"] not in MODS:v["modifier"]="Ctrl"
        if "Alt" in v["modifier"]:v["flip_wheel"]=True
        for k in ("order","pinned","hidden","hidden_groups","presets"):
            if not isinstance(v[k],list):v[k]=[]
        if not isinstance(v["hotkey"],str):v["hotkey"]="Ctrl+Alt+Y"
        try:old_schema=int(raw.get("ring_schema",1))
        except (TypeError,ValueError):old_schema=1
        v["ring_extension_map"]=profiles.normalized_mapping(v.get("ring_extension_map"))
        layouts,groups=profiles.migrate_layouts(v.get("ring_profiles"),v.get("ring_groups"),old_schema)
        v["ring_schema"]=2;v["ring_groups"]=profiles.normalized_groups(groups,v["ring_extension_map"])
        v["ring_profiles"]=profiles.normalized(layouts,v["ring_groups"],v["presets"],v["ring_extension_map"])
        try:
            v["parallel"]=max(1,min(4,int(v["parallel"])))
            v["ring_size"]=max(380,min(560,int(v["ring_size"])))
        except (TypeError,ValueError):v["parallel"]=2;v["ring_size"]=460
        return v
    def _engines(self,cfg=None):
        from .office_adapter import available
        from .tools import expanded_media_available
        cfg=cfg if cfg is not None else self.settings
        return (*available(cfg),expanded_media_available(cfg))
    @Property("QVariantMap",notify=settingsChanged)
    def engineStatus(self):
        from .office_adapter import engine_path
        cfg=self.settings
        office=engine_path(cfg,"office");rhwp=engine_path(cfg,"rhwp")
        return {"office":bool(office),"rhwp":bool(rhwp),"officePath":office or "","rhwpPath":rhwp or ""}
    @Slot()
    def refreshEngines(self):
        self.settingsChanged.emit();self.selectionChanged.emit()
    @Slot(str,str,result=bool)
    def setEngineUrl(self,name,url):
        from .office_adapter import engine_path
        if name not in ("office","rhwp"):return False
        key=name+"_path";q=QUrl(url)
        if not q.isLocalFile() or not engine_path({key:q.toLocalFile()},name):
            self.message("请选择可信的本机引擎程序（soffice 或 rhwp）");return False
        if name=="rhwp":
            from .office_adapter import check_rhwp
            try:check_rhwp(q.toLocalFile())
            except (OSError,ValueError):self.message("请选择官方 rhwp v0.9.3 x64 可执行文件（校验失败）");return False
        return self.configure({key:q.toLocalFile()})
    def _profile(self,paths):
        return profiles.profile_for(paths,self.settings["ring_extension_map"])
    @Property(str,notify=selectionChanged)
    def selectedProfile(self):return self._profile(self._selected) if self._selected else ""
    def _selected_changed(self):
        self.selectionChanged.emit()
        if self._selected:self.profileMatched.emit(self.selectedProfile)
    @Slot(str,str,result=bool)
    def setProfileExtensions(self,group,raw):
        if group not in profiles.INPUT_TYPES or group=="文件夹":return False
        import re
        chosen=[x.strip().lower().lstrip(".") for x in re.split(r"[,，;；\s]+",raw) if x.strip()]
        old=self.settings["ring_extension_map"]
        vals={k:g for k,g in old.items() if g!=group}
        for x in chosen:
            kind=extension("f."+x);default=profiles.default_profile(kind)
            if default==group:continue
            if profiles.normalized_mapping({kind:group}).get(kind)!=group:
                self.message("扩展名 "+x+" 与该类别没有实际转换能力");return False
            vals[kind]=group
        return self.configure({"ring_extension_map":vals})
    @Slot(str,result=bool)
    def setDirectoryUrl(self,url):
        q=QUrl(url)
        return q.isLocalFile() and self.configure({"directory":q.toLocalFile()})
    @Slot(str,result=bool)
    def setRingDirectoryUrl(self,url):
        q=QUrl(url)
        return q.isLocalFile() and self.configure({"ring_directory":q.toLocalFile()})
    @Slot(str,result=bool)
    def setFFmpegUrl(self,url):
        q=QUrl(url)
        return q.isLocalFile() and local_file(q.toLocalFile()) and self.configure({"ffmpeg_path":q.toLocalFile()})
    @Slot("QVariantMap",result=bool)
    def configure(self,values):
        v=self.settings;v.update({k:x for k,x in values.items() if k in DEFAULTS})
        if "Alt" in str(v["modifier"]) and not v["flip_wheel"]:
            v["flip_wheel"]=True;self.notice.emit("Alt+Tab 是 Windows 系统切换窗口，带 Alt 拖拽需保留滚轮翻页")
        if not(v["flip_tab"] or v["flip_wheel"]):self.notice.emit("至少保留一种环形菜单翻页方式");return False
        if v["modifier"] not in MODS or v["collision"] not in ("rename","ask") or v["ring_collision"] not in ("rename","ask") or v["clipboard_output"] not in ("path","image","none"):return False
        for key in ("template","ring_template"):
            if not isinstance(v.get(key),str) or len(v[key])>80:return False
            trial=v[key].replace("{name}","文件").replace("{format}","PNG").replace("{date}","2026-12-29")
            if not trial.strip() or any(c in trial for c in '<>:"/\\|?*{}') or trial.endswith((" ",".")):return False
        v["ring_extension_map"]=profiles.normalized_mapping(v.get("ring_extension_map"))
        v["ring_groups"]=profiles.normalized_groups(v.get("ring_groups"),v["ring_extension_map"])
        v["ring_profiles"]=profiles.normalized(v.get("ring_profiles"),v["ring_groups"],v["presets"],v["ring_extension_map"])
        try:
            v["ring_size"]=max(380,min(560,int(v["ring_size"])))
            v["parallel"]=max(1,min(4,int(v["parallel"])));v["quality"]=max(1,min(100,int(v["quality"])));v["max_size"]=max(0,min(16000,int(v["max_size"])))
            for key,lo,hi in [("dpi",72,600),("audio_bitrate",32,512),("video_bitrate",200,50000),("gif_fps",6,30),("gif_width",160,1920)]:
                v[key]=max(lo,min(hi,int(v[key])))
            for key in ("directory","ring_directory"):
                if v[key]:
                    p=Path(v[key])
                    if not p.is_absolute() or str(p).startswith(("\\","//")) or not p.is_dir():raise ValueError()
        except (OSError,TypeError,ValueError):self.notice.emit("请选择本机输出文件夹与有效参数");return False
        if v["hotkey"]!=self.settings["hotkey"]:
            from ..platform_services import Keys
            parsed=Keys.parse(v["hotkey"])
            if not parsed or not self.install_hotkey(parsed[0]):
                self.notice.emit("此转换快捷键已被占用或不支持");return False
            v["hotkey"]=parsed[0]
        if v["context_menu"]!=self.settings["context_menu"]:
            from .shell import menu
            if not menu(v["context_menu"],self.host.folder):
                self.notice.emit("无法更新右键菜单，可能属于另一安装目录");return False
        d=dict(self.host.work.data);d["conversion_settings"]=v
        try:self.host.work.store.commit(d)
        except Exception:self.notice.emit("格式转换设置未保存");return False
        self.settingsChanged.emit();self.selectionChanged.emit();self.changed.emit();return True
    @Property("QVariantList",notify=selectionChanged)
    def files(self):return [{"name":Path(x).name,"path":x,"type":"文件夹" if extension(x)=="@folder" else extension(x).upper() or "文件","clipboard":x in self._clipboard_source} for x in self._selected]
    @Property("QVariantList",constant=True)
    def groups(self):return GROUPS
    @Property("QVariantList",notify=settingsChanged)
    def formats(self):
        cfg=self.settings
        order=cfg.get("order",[])
        order=[k for k in order if k in LABELS]+[k for k in LABELS if k not in order]
        return [{"action":k,"label":LABELS[k][0],"group":group_for(k),"pinned":k in cfg["pinned"],"hidden":k in cfg["hidden"]} for k in order]
    @Slot(str,str)
    def toggleFormat(self,action,field):
        if field not in ("pinned","hidden") or action not in LABELS:return
        rows=list(self.settings[field])
        if action in rows:rows.remove(action)
        else:rows.append(action)
        self.configure({field:rows})
    @Slot(str)
    def toggleGroup(self,group):
        v=list(self.settings["hidden_groups"])
        if group in v:v.remove(group)
        elif group in GROUPS:v.append(group)
        self.configure({"hidden_groups":v})
    @Slot(str,int)
    def moveFormat(self,action,position):
        rows=[x["action"] for x in self.formats]
        if action not in rows or not 0<=position<len(rows):return
        rows.remove(action);rows.insert(position,action);self.configure({"order":rows})
    @Slot(str,str,result=bool)
    def savePreset(self,name,group):
        if not name.strip() or group not in GROUPS:return False
        settings=self.settings
        keys=("directory","collision","quality","max_size","gray","strip","dpi","pages","sheet","audio_bitrate","video_bitrate","gif_fps","gif_width","hardware","template")
        row={"id":uuid.uuid4().hex,"name":name.strip()[:40],"group":group,"values":{k:settings[k] for k in keys}}
        rows=[v for v in settings["presets"] if not(v.get("name")==row["name"] and v.get("group")==group)][:49]
        return self.configure({"presets":rows+[row]})
    @Slot(str)
    def applyPreset(self,key):
        for p in self.settings["presets"]:
            if p.get("id")==key:self.configure(p["values"]);break
    @Slot(str)
    def deletePreset(self,key):
        self.configure({"presets":[x for x in self.settings["presets"] if x.get("id")!=key]})
    def _filter_menu(self,result):
        pinned=self.settings.get("pinned",[]);order=self.settings.get("order",[])
        hidden=set(self.settings.get("hidden",[]));groups=set(self.settings.get("hidden_groups",[]))
        result=[r for r in result if r["action"] not in hidden and group_for(r["action"]) not in groups]
        result.sort(key=lambda r:(0 if r["action"] in pinned else 1,order.index(r["action"]) if r["action"] in order else len(order)))
        return result
    def get_options(self,paths,menu=True):
        valid,skipped,result=options(paths,*self._engines())
        return valid,skipped,self._filter_menu(result) if menu else result
    def _sample_rows(self,group,all_possible=False):
        ids=profiles.possible(group,self.settings["ring_extension_map"]) if all_possible else profiles.sample_actions(group,*self._engines(),mapping=self.settings["ring_extension_map"])
        if all_possible:
            office,rhwp,media=self._engines()
            ids={a for a in ids if (a not in OFFICE_ACTIONS or office) and (a not in HWP_ACTIONS or rhwp) and (a not in MEDIA_EXPANDED or media)}
        return self._filter_menu([{"action":a,"label":v[0],"hint":v[1],"quality":a in ("jpg","webp","avif")}
                                  for a,v in LABELS.items() if a in ids])
    def _profile_ids(self,group):
        saved=self.settings["ring_profiles"].get(group)
        if saved is not None:return {k:list(v) for k,v in saved.items()}
        rows,front=self._ring_rows(self._sample_rows(group),group)
        return {"front":[r["id"] for r in rows[:front]],"back":[r["id"] for r in rows[front:]]}
    def _extras(self,group):
        settings=self.settings;return profiles.extras(group,settings["ring_groups"],settings["presets"],settings["ring_extension_map"])
    def _allowed_profile(self,group):return profiles.possible(group,self.settings["ring_extension_map"])|set(self._extras(group))
    @Property("QVariantList",notify=selectionChanged)
    def profileLayouts(self):
        cfg=self.settings;hidden=cfg["hidden"];hidden_groups=cfg["hidden_groups"];mapping=cfg["ring_extension_map"];office,rhwp,media=self._engines(cfg)
        out=[]
        for group in profiles.PROFILES:
            layout=self._profile_ids(group);extra=self._extras(group)
            allowed=profiles.possible(group,mapping)|set(extra)
            valid_ids=[a for a in LABELS if a in allowed]+([profiles.PACK] if profiles.PACK in allowed else [])+list(extra)
            active=set(layout["front"]+layout["back"])
            def detail(a):
                d=dict(extra[a]) if a in extra else profiles.describe(a)
                actual=d.get("action",a);d["hidden"]=actual in hidden or d["category"] in hidden_groups
                d["assigned"]=a in active;d["engineReady"]=office if actual in OFFICE_ACTIONS else rhwp if actual in HWP_ACTIONS else media if actual in MEDIA_EXPANDED else True
                d["engine"]=("LibreOffice" if actual in OFFICE_ACTIONS else "rhwp" if actual in HWP_ACTIONS else "扩展FFmpeg" if actual in MEDIA_EXPANDED else "");return d
            kinds=profiles.input_types(group,mapping)
            source=" · ".join(sorted("文件夹" if k=="@folder" else k.upper() for k in kinds)) if kinds else "真实共同支持的混合文件" if group=="混合文件" else "普通本地文件"
            out.append({"group":group,"display":profiles.DISPLAY.get(group,group),"source":source,"description":profiles.DESCRIPTION.get(group,""),"overrideExtensions":", ".join(k for k,g in mapping.items() if g==group),"editableExtensions":group in profiles.INPUT_TYPES and group!="文件夹","customized":group in self.settings["ring_profiles"],
                        "front":[detail(a) for a in layout["front"] if a in allowed],
                        "back":[detail(a) for a in layout["back"] if a in allowed],
                        "catalog":[detail(a) for a in valid_ids],
                        "available":[detail(a) for a in valid_ids if a not in active]})
        return out
    @Slot(str,str,"QVariantList",result=bool)
    def createRingGroup(self,group,name,actions):
        if group not in profiles.PROFILES or not name.strip():return False
        allowed=profiles.possible(group,self.settings["ring_extension_map"])
        actions=list(dict.fromkeys(a for a in actions if isinstance(a,str) and a in allowed and a in LABELS))
        if not 2<=len(actions)<=7:self.message("分组请选择 2–7 个实际功能");return False
        groups=dict(self.settings["ring_groups"]);rows=list(groups.get(group,[]))
        if len(rows)>=20:self.message("此类别最多保存 20 个自定义分组");return False
        rows.append({"id":"@g:"+uuid.uuid4().hex,"name":name.strip()[:24],"actions":actions})
        groups[group]=rows;return self.configure({"ring_groups":groups})
    @Slot(str,str,result=bool)
    def deleteRingGroup(self,group,ident):
        groups=dict(self.settings["ring_groups"]);groups[group]=[g for g in groups.get(group,[]) if g["id"]!=ident]
        return self.configure({"ring_groups":groups})
    def _save_profile(self,group,layout,unhide=None):
        saved=dict(self.settings["ring_profiles"]);saved[group]=layout
        values={"ring_profiles":saved}
        if unhide:
            actual=self._extras(group).get(unhide,{}).get("action",unhide)
            values["hidden"]=[a for a in self.settings["hidden"] if a!=actual]
            values["hidden_groups"]=[g for g in self.settings["hidden_groups"] if g!=group_for(actual)]
        return self.configure(values)
    @Slot(str,str,int,str,result=bool)
    def setProfileSlot(self,group,face,index,action):
        if group not in profiles.PROFILES or face not in profiles.LIMITS or action not in self._allowed_profile(group):return False
        layout=self._profile_ids(group);rows=layout[face]
        if not 0<=index<=len(rows) or index>=profiles.LIMITS[face]:return False
        if index<len(rows) and rows[index]==action:return True
        if action in layout["front"]+layout["back"]:self.message("此功能已在正面或背面，先移除原扇区");return False
        if index==len(rows):rows.append(action)
        else:rows[index]=action
        return self._save_profile(group,layout,action)
    @Slot(str,str,int,result=bool)
    def removeProfileSlot(self,group,face,index):
        if group not in profiles.PROFILES or face not in profiles.LIMITS:return False
        layout=self._profile_ids(group);rows=layout[face]
        if not 0<=index<len(rows):return False
        rows.pop(index);return self._save_profile(group,layout)
    @Slot(str,str,int,int,result=bool)
    def moveProfileSlot(self,group,face,origin,dest):
        if group not in profiles.PROFILES or face not in profiles.LIMITS:return False
        layout=self._profile_ids(group);rows=layout[face]
        if not(0<=origin<len(rows) and 0<=dest<len(rows)):return False
        rows.insert(dest,rows.pop(origin));return self._save_profile(group,layout)
    @Slot(str,result=bool)
    def resetProfile(self,group):
        saved=dict(self.settings["ring_profiles"])
        saved.pop(group,None);return self.configure({"ring_profiles":saved})
    @Property("QVariantList",notify=selectionChanged)
    def choices(self):return self.get_options(self._selected,menu=False)[2]
    @Property("QVariantList",notify=selectionChanged)
    def catalog(self):return capability_catalog(self._selected,*self._engines())
    @Property(str,notify=changed)
    def status(self):return self._status
    def message(self,s):self._status=s;self.changed.emit();self.notice.emit(s)
    @Property("QVariantList",notify=changed)
    def results(self):return list(self._results)
    @Property("QVariantList",notify=changed)
    def active(self):
        return [{"id":j["id"],"name":Path(j["paths"][0]).name,"action":j["action"],"percent":j["percent"]} for j in self._waiting+list(self._running.values())]
    @staticmethod
    def from_urls(urls):
        result=[]
        for u in urls:
            q=QUrl(str(u))
            if q.isLocalFile():result.append(q.toLocalFile())
        return result
    @Slot("QVariantList")
    def addUrls(self,urls):
        valid,skipped,_=self.get_options(self.from_urls(urls),menu=False)
        self._selected=list(dict.fromkeys(self._selected+valid))
        self._selected_changed()
        self.message(f"已选择 {len(self._selected)} 个本地文件"+(f"，跳过 {len(skipped)} 个不支持文件" if skipped else ""))
    @Slot()
    def clear(self):self._selected=[];self._clipboard_source={};self.selectionChanged.emit();self.message("已清空待转换文件")
    @Slot(int)
    def remove(self,index):
        if 0<=index<len(self._selected):
            self._clipboard_source.pop(self._selected.pop(index),None);self._selected_changed();self.changed.emit()
    @Property(int,notify=ringChanged)
    def ringStage(self):return self._stage
    @Property(bool,notify=ringChanged)
    def dragActive(self):return self._drag_active
    @Property(bool,notify=ringChanged)
    def progressGuard(self):return self._progress_guard
    @Property(bool,notify=ringChanged)
    def ringClickMode(self):return self._click_mode
    @Property(bool,notify=ringChanged)
    def ringPreview(self):return self._preview
    @Property("QVariantMap",notify=ringChanged)
    def ringGeometry(self):return self._geometry
    @Property("QVariantList",notify=ringChanged)
    def ringOptions(self):return self._ring_options
    @Property("QVariantMap",notify=ringChanged)
    def ringMeta(self):return self._ring_meta
    @Property("QVariantMap",notify=changed)
    def ringProgress(self):
        ids=self._ring_jobs
        active=[j for j in self.active if j["id"] in ids]
        finished=[j for j in self._results if j.get("id") in ids]
        conflicts=[j for j in self._conflicts if j["id"] in ids]
        count=len(ids);done=len(finished)
        percent=(sum(j["percent"] for j in active)+100*done)//max(1,count)
        return {"percent":percent,"count":count,"done":done==count and count>0,
                "ok":done==count and count>0 and all(j.get("ok") for j in finished),
                "conflicts":len(conflicts),"active":len(active)}
    @staticmethod
    def fit_geometry(point,area,w,h,gate=False):
        # A ring is square even on a very small working area. Qt logical
        # screen rectangles can have negative origins and mixed-DPI gaps.
        if w==h:w=h=min(w,h,area.width(),area.height())
        else:w,h=min(w,area.width()),min(h,area.height())
        x,y=(point.x()+24,point.y()+20) if gate else (point.x()-w//2,point.y()-h//2)
        if gate and x+w>area.right():x=point.x()-w-24
        if gate and y+h>area.bottom():y=point.y()-h-20
        return dict(x=max(area.left(),min(x,area.right()-w+1)),
                    y=max(area.top(),min(y,area.bottom()-h+1)),w=w,h=h)
    def geometry(self,point,w,h,gate=False):
        screen=QGuiApplication.screenAt(point)
        if not screen:
            # Avoid choosing the primary screen just because the pointer lies
            # on a mixed-DPI virtual-desktop seam.
            screens=QGuiApplication.screens()
            def distance(s):
                a=s.geometry()
                dx=max(a.left()-point.x(),0,point.x()-a.right())
                dy=max(a.top()-point.y(),0,point.y()-a.bottom())
                return dx*dx+dy*dy
            screen=min(screens,key=distance) if screens else None
        if not screen:return {"x":point.x()-w//2,"y":point.y()-h//2,"w":w,"h":h}
        # Choose the Qt screen BEFORE revealing the native window. Moving an
        # already-active OLE target to another screen can recreate its HWND.
        g=self.fit_geometry(point,screen.availableGeometry(),w,h,gate)
        window=None if gate else self.current_ring_window()
        if window and not window.isVisible():
            if window.screen()!=screen:window.setScreen(screen)
            window.setMask(QRegion())
            window.setGeometry(QRect(g["x"],g["y"],g["w"],g["h"]))
        return g
    def current_ring_window(self):
        # QML owns this native window. Never retain a Python wrapper after
        # QML engine destruction (or across replacement of the main window).
        # This is only called for an actual open/close, not on an idle timer.
        from shiboken6 import isValid
        for window in QGuiApplication.allWindows():
            if isValid(window) and window.objectName()=="conversionRing" and window.property("converter")==self:
                return window
        return None
    @Slot(QObject)
    def placeRing(self,window):
        if not self._stage or not window or not window.isVisible():return
        if self._stage==1:
            g=self._geometry;rect=QRect(g["x"],g["y"],g["w"],g["h"])
            if window.geometry()!=rect:window.setGeometry(rect)
            # Previous completed progress windows had a tiny elliptical mask.
            # Clear BEFORE OLE sees a new probe, including an immediate next drag.
            window.setMask(QRegion())
        if sys.platform=="win32" and QGuiApplication.platformName()=="windows":
            import ctypes as C
            from ctypes import wintypes as W
            u=C.windll.user32
            u.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
            u.SetWindowPos.restype=W.BOOL
            ok=u.SetWindowPos(W.HWND(int(window.winId())),W.HWND(-1),0,0,0,0,0x0013)
            # HWND_TOPMOST, no activation, no position/size mutation.
            if self._stage==1:
                r=W.RECT();u.GetWindowRect(W.HWND(int(window.winId())),C.byref(r))
                trace(f"probe topmost={bool(ok)} logical={window.geometry()} physical={(r.left,r.top,r.right,r.bottom)} DPR={window.devicePixelRatio()} pointer={QCursor.pos()}")
        elif self._stage==1:window.raise_()
    @Slot(QObject,float,float,result="QVariantMap")
    def ringPointer(self,window,event_x,event_y):
        # Native OLE and Qt's QML Canvas must use the same logical local
        # coordinates. QWindow handles per-monitor scaling; do not rescale a
        # native point by the current/primary monitor ratio.
        p=window.mapFromGlobal(QCursor.pos())
        if self._pointer_diagnostics<6 and max(abs(p.x()-event_x),abs(p.y()-event_y))>3:
            self._pointer_diagnostics+=1
            trace(f"OLE event-local ({event_x:.1f},{event_y:.1f}) != Qt mapped native ({p.x()},{p.y()})")
        return {"x":p.x(),"y":p.y()}
    @Slot("QVariantList",result=bool)
    def quickUrls(self,urls):
        valid,skipped,_=self.get_options(self.from_urls(urls),menu=False)
        if not valid:
            self._selected=[];self._clipboard_source={};self.selectionChanged.emit();self.message("请选择实际存在的安全本地文件或文件夹");return False
        self._selected=list(valid);self._clipboard_source={};self._selected_changed()
        self.message(f"已选择 {len(valid)} 个本地文件"+(f"，跳过 {len(skipped)} 个不支持文件" if skipped else ""))
        return self.showSelectionRing()
    @Slot(result=bool)
    def quickClipboard(self):
        return bool(self._from_clipboard(True) and self.showSelectionRing())
    def _ring_rows(self,rows,profile=None,force_default=False):
        """Profile faces are explicit; incompatible actual targets never appear."""
        result=[]
        cfg=self.settings
        if profile in profiles.QUICK_ORDER and (force_default or not cfg["order"] and profile not in cfg["ring_profiles"]):
            priority=profiles.QUICK_ORDER[profile]
            rows=sorted(rows,key=lambda r:(r["action"] not in cfg["pinned"],priority.index(r["action"]) if r["action"] in priority else len(priority)))
        for row in rows:
            a=dict(row);children=[]
            if a["quality"]:
                children += [{"action":a["action"],"quality":k,"label":k,"hint":str(v)+"%"} for k,v in QUALITY.items()]
            for p in cfg["presets"]:
                if not isinstance(p,dict) or p.get("group")!=group_for(a["action"]) or not isinstance(p.get("id"),str):continue
                if len(children)>=7:break
                children.append({"action":a["action"],"quality":"preset:"+p["id"],"label":str(p.get("name","预设"))[:10],"hint":"已保存预设"})
            a["children"]=children;a["group_only"]=False;a["id"]=a["action"];result.append(a)
        def group(ident,label,hint,items):
            return {"id":ident,"action":"","label":label,"hint":hint,"group_only":True,"quality":False,
                    "children":[child for r in items for child in (r["children"] if r["group_only"] else [{"action":r["action"],"label":r["label"],"hint":r["hint"],"quality":"默认"}])]}
        arc=[r for r in result if r["action"] in ARCHIVES]
        layout=cfg["ring_profiles"].get(profile) if not force_default else None
        if layout is not None:
            by_id={r["id"]:r for r in result}
            if arc:by_id[profiles.PACK]=group(profiles.PACK,"打包","展开归档格式",arc)
            for ident,d in self._extras(profile).items():
                if d["kind"]=="preset" and d["action"] in by_id:
                    by_id[ident]={**by_id[d["action"]],"id":ident,"label":d["label"],"hint":d["hint"],"children":[],"selected_quality":d["quality"]}
                elif d["kind"]=="group":
                    members=[by_id[a] for a in d["actions"] if a in by_id]
                    if members:by_id[ident]=group(ident,d["label"],"展开分组",members)
            front=[by_id[a] for a in layout["front"] if a in by_id]
            back=[by_id[a] for a in layout["back"] if a in by_id]
            if front or back:
                actual=front+back
                was_conversion=any(a not in ARCHIVES and a!=profiles.PACK for a in layout["front"]+layout["back"])
                now_conversion=any((r.get("action") and r["action"] not in ARCHIVES) or any(q.get("action") not in ARCHIVES for q in r.get("children",[])) for r in actual)
                if not force_default and was_conversion and not now_conversion and any(r["action"] not in ARCHIVES for r in rows):
                    return self._ring_rows(rows,profile,True)
                return actual,len(front)
            if result:return self._ring_rows(rows,profile,True)
            return [],0
        if len(result)>6 and len(arc)>1 and len(arc)<len(result):
            first=result.index(arc[0]);result=[r for r in result if r not in arc]
            result.insert(min(first,len(result)),group(profiles.PACK,"打包","展开归档格式",arc))
        if len(result)>14:
            result=result[:13]+[group("@more","更多","展开其余兼容目标",result[13:])]
        return result,min(6,len(result))
    def _menu_meta(self,valid,skipped,front,preview=False,profile=None):
        profile=profile or self._profile(valid)
        engine_flags=self._engines()
        types=sorted({"文件夹" if extension(p)=="@folder" else extension(p).upper() or "无扩展名" for p in valid})
        return {"title":profiles.DISPLAY.get(profile,profile),"types":" · ".join(types),"files":len(valid),"skipped":len(skipped),"preview":preview,"frontCount":front,"profile":profile,
                "description":profiles.DESCRIPTION.get(profile,""),"packOnly":all(set(targets(p,*engine_flags)).issubset(set(ARCHIVES)) for p in valid) if valid and not preview else False}
    def prepare_drag_press(self):
        # The old progress/result overlay cannot be allowed to take the next real Explorer press.
        # This is a single modifier-qualified press, not work done on every low-level mouse move.
        self._drag_active=True
        if self._stage:self.close_ring()
        self.ringChanged.emit()
    def open_probe(self,p):
        if self._stage:self.close_ring()
        self._drag_active=True;self._click_mode=False;self._preview=False;self._pointer_diagnostics=0
        window=self.current_ring_window()
        if window:window.setMask(QRegion())
        size=self.settings["ring_size"];self._geometry=self.geometry(p,size,size);self._stage=1;self.ringChanged.emit()
    @Slot(QObject)
    def mask(self,window):
        if not window:return
        area=QRect(0,0,window.width(),window.height());disk=QRegion(area,QRegion.Ellipse)
        local=window.mapFromGlobal(QCursor.pos())
        if self._stage==3 or self._stage==2 and (self._click_mode or disk.contains(local)):window.setMask(disk)
        else:window.setMask(QRegion())
    @Slot("QVariantList",result=bool)
    def enterRing(self,urls):
        if self._stage not in (1,2) or self._click_mode or not self.gesture.valid_drop():return False
        paths=self.from_urls(urls);valid,skipped,rows=self.get_options(paths)
        if self._stage==2:return valid==self._ring_paths
        if not rows:
            self.close_ring();return False
        profile=self._profile(valid)
        if profile=="混合文件" and not self.settings["ring_mixed_enabled"]:self.message("已关闭混合类型环形布局，可使用工作台");self.close_ring();return False
        menu,front=self._ring_rows(rows,profile)
        if not menu:self.message("当前自定义圆环没有共同支持的格式，请使用工作台或编辑布局");self.close_ring();return False
        self._ring_paths=valid;self._ring_options=menu;self._ring_meta=self._menu_meta(valid,skipped,front,profile=profile)
        self._entered=QCursor.pos();self._stage=2;self.ringChanged.emit();self.profileMatched.emit(profile)
        trace(f"real OLE entered profile={profile}, {len(valid)} generated/local files at {self._entered}")
        return True
    def _show_click(self,valid,rows,skipped=(),preview=False,profile=None,initial_face="front"):
        profile=profile or self._profile(valid)
        if not preview and profile=="混合文件" and not self.settings["ring_mixed_enabled"]:return False
        menu,front=self._ring_rows(rows,profile)
        if not menu:self.message("当前自定义圆环没有共同支持的格式");return False
        self.close_ring();self._preview=preview;self._click_mode=True;self._ring_paths=list(valid)
        size=self.settings["ring_size"];self._geometry=self.geometry(QCursor.pos(),size,size)
        self._ring_options=menu;self._ring_meta=self._menu_meta(valid,skipped,front,preview,profile)
        self._ring_meta["initialFace"]=1 if len(menu)>front and (front==0 or initial_face=="back") else 0
        self._stage=2;self.ringChanged.emit()
        if not preview:self.profileMatched.emit(profile)
        return True
    @Slot(result=bool)
    def showSelectionRing(self):
        valid,skipped,rows=self.get_options(self._selected)
        if not rows:self.message("没有共同支持的环形菜单目标");return False
        return self._show_click(valid,rows,skipped)
    @Slot(str,result=bool)
    @Slot(str,str,result=bool)
    def previewRing(self,group,face="front"):
        if group not in profiles.PROFILES:return False
        rows=self._sample_rows(group,group in self.settings["ring_profiles"])
        return self._show_click(profiles.sample_paths(group,self.settings["ring_extension_map"]),rows,preview=True,profile=group,initial_face=face)
    @Slot()
    def close_ring(self):
        if self._stage:
            self._ring_timer.stop();self._stage=0;self._ring_paths=[];self._ring_options=[];self._entered=None
            self._click_mode=False;self._preview=False;self._ring_meta={};self._ring_jobs=set();self.ringChanged.emit()
            window=self.current_ring_window()
            if window:window.setMask(QRegion())
    def end_drag(self):
        self._drag_active=False
        if self._stage in (1,2) and not self._click_mode:self.close_ring()
        self.ringChanged.emit()
    @staticmethod
    def safe_progress_point(release,origin,area,side=144):
        # The first drop often lands next to (or right over) the original
        # Explorer row on 125/150% displays. A progress window must not eat
        # the next real button-down, even before the modifier hook runs.
        g=ConversionManager.fit_geometry(release,area,side,side)
        margin=24
        def clear(v):
            return origin is None or not QRect(v["x"],v["y"],v["w"],v["h"]).adjusted(-margin,-margin,margin,margin).contains(origin)
        if clear(g):return release
        gap=side//2+margin+2
        candidates=(QPoint(origin.x()+gap,release.y()),QPoint(origin.x()-gap,release.y()),
                    QPoint(release.x(),origin.y()+gap),QPoint(release.x(),origin.y()-gap))
        fits=[p for p in candidates if clear(ConversionManager.fit_geometry(p,area,side,side))]
        if not fits:return release
        return min(fits,key=lambda p:(p.x()-release.x())**2+(p.y()-release.y())**2)
    def watch_progress_modifier(self):
        if self._stage!=3 and not self._progress_guard:
            self._progress_watcher.stop();return
        down=held(self._progress_modifier)
        if self._progress_wait_release:
            if not down:self._progress_wait_release=False
            return
        if self._stage==3 and down:
            # Hide the already-running job's overlay before the next press,
            # without cancelling work, and don't let the fallback panel
            # immediately replace it while the modifier remains held.
            self._progress_guard=True;self.close_ring()
            trace("progress yielded before next modifier drag")
        elif self._progress_guard and not down:
            self._progress_guard=False;self._progress_watcher.stop();self.ringChanged.emit()
    def _start_ring_job(self,paths,action,quality):
        before={j["id"] for j in self.active}|{j["id"] for j in self._conflicts}
        # Prefer animation at the actual release point. If the progress
        # window would cover the source row, use the closest clear point.
        release=QCursor.pos()
        origin=None if self._click_mode else self.gesture.logical_origin
        self.close_ring()
        if not self.enqueue(paths,action,quality,ring=True):return False
        self._ring_jobs=({j["id"] for j in self.active}|{j["id"] for j in self._conflicts})-before
        if self._ring_jobs and not any(j["id"] in self._ring_jobs for j in self._conflicts):
            screen=QGuiApplication.screenAt(release) or QGuiApplication.primaryScreen()
            anchor=self.safe_progress_point(release,origin,screen.availableGeometry()) if screen else release
            trace(f"progress release={release} origin={origin} anchor={anchor}")
            self._geometry=self.geometry(anchor,144,144);self._stage=3;self.ringChanged.emit();self.changed.emit()
            self._ring_timer.start()
            if sys.platform=="win32" and QGuiApplication.platformName()=="windows":
                self._progress_modifier=self.settings["modifier"];self._progress_wait_release=held(self._progress_modifier);self._progress_watcher.start()
        return True
    @Slot()
    def cancelRingProgress(self):
        for key in list(self._ring_jobs):self.cancel(key)
        self.close_ring()
    @Slot(str,str,result=bool)
    def clickRing(self,action,quality):
        if self._stage!=2 or not self._click_mode:return False
        if self._preview:
            self.message("环形菜单布局预览，不会生成文件");self.close_ring();return True
        valid,_,rows=self.get_options(self._ring_paths)
        if not valid or valid!=self._ring_paths or action not in [r["action"] for r in rows]:self.close_ring();return False
        return self._start_ring_job(valid,action,quality)
    @Slot(str,str,"QVariantList",result=bool)
    def dropRing(self,action,quality,urls):
        valid,_,rows=self.get_options(self.from_urls(urls))
        delta=QCursor.pos()-self._entered if self._entered is not None else None
        if (self._stage!=2 or self._click_mode or not self.gesture.valid_drop() or valid!=self._ring_paths or
                action not in [r["action"] for r in rows] or delta is None or
                delta.x()*delta.x()+delta.y()*delta.y()<144):
            self.close_ring();return False
        return self._start_ring_job(valid,action,quality)
    @Slot(str,str,result=bool)
    def convert(self,action,quality="默认"):
        return self.enqueue(self._selected,action,quality)
    def shell_request(self,paths,action):
        valid,skipped,rows=self.get_options(paths,menu=False)
        if not valid:return False
        if action=="ring":return self._show_click(valid,self.get_options(valid)[2],skipped)
        if action!="panel" and action in [r["action"] for r in rows]:return self.enqueue(valid,action,"默认")
        self._selected=list(valid);self._clipboard_source={};self._selected_changed()
        self.message("已选择文件，请选择共同支持的目标格式")
        self.panelRequested.emit();return True
    def enqueue(self,paths,action,quality="默认",ring=False):
        valid,skipped,rows=self.get_options(paths,menu=False)
        if action not in [r["action"] for r in rows]:self.message("没有可转换为该格式的文件");return False
        settings=dict(self.settings)
        if quality in QUALITY:settings["quality"]=QUALITY[quality]
        elif quality.startswith("preset:"):
            preset=next((p for p in settings["presets"] if isinstance(p,dict) and p.get("id")==quality[7:] and p.get("group")==group_for(action)),None)
            if not preset:self.message("此预设已更新或不存在");return False
            attrs=("directory","collision","quality","max_size","gray","strip","dpi","pages","sheet","audio_bitrate","video_bitrate","gif_fps","gif_width","hardware","template")
            settings.update({k:v for k,v in preset.get("values",{}).items() if k in attrs})
        if ring:
            settings.update(directory=settings["ring_directory"],collision=settings["ring_collision"],template=settings["ring_template"])
        directory=settings["directory"]
        trial=str(settings["template"]).replace("{name}","文件").replace("{format}","PNG").replace("{date}","2026-12-29")
        if not trial.strip() or any(ch in trial for ch in '<>:"/\\|?*{}') or trial.endswith((" ",".")) or settings["collision"] not in ("ask","rename"):
            self.message("命名或冲突策略已失效");return False
        if directory and (not Path(directory).is_absolute() or str(directory).startswith(("\\","//")) or not Path(directory).is_dir()):
            self.message("输出文件夹已失效");return False
        batches=[valid] if action in GROUP_ACTIONS else [[p] for p in valid]
        from datetime import date
        for paths in batches:
            first=Path(paths[0]);from_clip=all(str(p) in self._clipboard_source for p in paths)
            if settings["directory"]:directory=Path(settings["directory"])
            elif from_clip and self._clipboard_temp and first.parent==Path(self._clipboard_temp.name):
                directory=Path(self.host.folder)/"转换结果";directory.mkdir(exist_ok=True)
            else:directory=first.parent
            stem=settings["template"].replace("{name}",first.name if first.is_dir() else first.stem).replace("{format}",action).replace("{date}",date.today().isoformat())
            stem=stem+(" - 720p" if action=="video_mp4_720" else " - 1080p" if action=="video_mp4_1080" else " - 小体积" if action=="video_mp4_small" else " - 128k" if action=="audio_mp3_128" else " - 正文" if action=="docx_text" else " - 优化" if action=="image_edit" else " - 合并" if action=="pdf_merge" else " - 压缩" if action=="pdf_compress" else "")
            wanted=directory/(stem+suffix(extension(first) if action=="image_edit" else action))
            if any(Path(p).is_dir() and wanted.resolve().is_relative_to(Path(p).resolve()) for p in paths):
                self.message("输出不能位于被打包文件夹内部");return False
            j=dict(id=uuid.uuid4().hex,paths=paths,action=action,wanted=wanted,settings=settings,percent=0,
                   from_clip=from_clip,clip_sequence=self._clipboard_source.get(str(first)))
            if settings["collision"]=="ask" and wanted.exists():self._conflicts.append(j)
            else:self._waiting.append(j)
        self.message(f"已提交 {len(batches)} 个转换任务"+(f"，跳过 {len(skipped)} 个不支持文件" if skipped else ""))
        self._pump();return True
    @Property("QVariantList",notify=changed)
    def conflicts(self):return [{"id":j["id"],"name":j["wanted"].name} for j in self._conflicts]
    @Slot(str,bool)
    def resolveConflict(self,key,rename):
        j=next((x for x in self._conflicts if x["id"]==key),None)
        if not j:return
        self._conflicts.remove(j)
        if not rename:self._record(j,False,"已跳过同名文件")
        elif j.get("ready"):
            try:
                path=publish(j["temp"],j["wanted"],True)
                self._record(j,True,"转换完成 · 已编号另存",str(path))
            except Exception:self._record(j,False,"另存失败，原文件保留")
        else:
            j["settings"]={**j["settings"],"collision":"rename"};self._waiting.append(j)
        self.changed.emit();self._pump()
    @Slot(result="QVariantMap")
    def progressPlacement(self):return self.geometry(QCursor.pos(),340,190,True)
    def _pump(self):
        if self._shutting_down:return
        while self._waiting and len(self._running)<self.settings["parallel"]:
            j=self._waiting.pop(0)
            try:
                wanted=j["wanted"]
                j["temp"]=staging(wanted.parent,wanted.suffix,j["action"] in DIR_ACTIONS)
                j["base"]=Path(tempfile.mkdtemp(prefix="qingyan-convert-"))
                config=dict(paths=j["paths"],action=j["action"],out=str(j["temp"]),settings=j["settings"])
                job=j["base"]/"job.json";job.write_text(json.dumps(config,ensure_ascii=False),encoding="utf-8")
                proc=QProcess(self);j["process"]=proc
                proc.setProgram(sys.executable)
                args=["--conversion-worker",str(job)]
                if not getattr(sys,"frozen",False):args.insert(0,str(Path(__file__).resolve().parents[2]/"run_qt.py"))
                proc.setArguments(args)
                proc.finished.connect(lambda code,status,key=j["id"]:self._finished(key,code))
                proc.errorOccurred.connect(lambda _e,key=j["id"]:self._start_error(key))
                self._running[j["id"]]=j;proc.start()
            except Exception as exc:
                self._record(j,False,"无法创建转换任务（"+type(exc).__name__+"）")
        if self._running:self.timer.start()
        else:self.timer.stop()
        self.changed.emit()
    def _start_error(self,key):
        j=self._running.get(key)
        if j and j["process"].state()==QProcess.NotRunning:self._finished(key,1)
    def _progress(self):
        changed=False
        for j in self._running.values():
            try:
                value=int(json.loads((j["base"]/"progress.json").read_text(encoding="utf-8"))["percent"])
                if value!=j["percent"]:
                    j["percent"]=value;changed=True
            except (OSError,ValueError,KeyError):pass
        if changed:self.changed.emit()
    def _record(self,j,ok,message,path=""):
        name=Path(j["paths"][0]).name
        self._results.insert(0,dict(id=j["id"],name=name,path=path,ok=ok,message=message))
        self._results=self._results[:100]
        try:
            self.host.work.store.save_conversion_history(self._results)
        except Exception:pass
        for item in ("temp","base"):
            v=j.get(item)
            if v:
                try:
                    if item=="temp" and not v.is_dir():v.unlink(missing_ok=True)
                    else:shutil.rmtree(v)
                except OSError:pass
    def _finished(self,key,code):
        j=self._running.pop(key,None)
        if not j:return
        try:
            if j.get("cancelled"):self._record(j,False,"已取消")
            else:
                result=json.loads((j["base"]/"result.json").read_text(encoding="utf-8"))
                if code!=0 or not result.get("ok"):self._record(j,False,result.get("message","转换未完成"))
                else:
                    try:path=publish(j["temp"],j["wanted"],j["settings"]["collision"]=="rename")
                    except FileExistsError:
                        j["ready"]=True;self._conflicts.append(j);path=None
                    if path:
                        msg="、".join(result.get("warnings",[])) or "转换完成"
                        if j["from_clip"] and j["settings"]["clipboard_output"]!="none":
                            valid=True
                            if sys.platform=="win32":
                                from ..clip_target import clipboard_sequence
                                valid=clipboard_sequence()==j["clip_sequence"]
                            if valid:
                                if j["settings"]["clipboard_output"]=="image" and path.suffix.lower() in (".png",".jpg",".webp",".bmp",".gif",".tiff",".ico",".avif",".apng",".tga",".ppm",".qoi"):
                                    from PySide6.QtGui import QImage
                                    im=QImage(str(path));self.host.writeClipboard(im if not im.isNull() else str(path))
                                else:self.host.writeClipboard(str(path))
                                msg+=" · 已写回剪贴板"
                            else:msg+=" · 剪贴板已改变，未覆盖"
                        self._record(j,True,msg,str(path))
        except Exception as exc:
            self._record(j,False,"转换未完成（"+type(exc).__name__+"），源文件保留")
        j["process"].deleteLater();self.changed.emit();self._pump()
    @Slot(str)
    def cancel(self,key):
        for j in self._waiting[:]:
            if j["id"]==key:self._waiting.remove(j);self._record(j,False,"已取消");self.changed.emit();return
        j=self._running.get(key)
        if j:
            j["cancelled"]=True
            try:(j["base"]/"cancel").touch()
            except OSError:pass
            QTimer.singleShot(6000,lambda k=key:self._kill(k))
    def _kill(self,key):
        j=self._running.get(key)
        if j and j.get("cancelled"):j["process"].kill()
    @Slot(str)
    def openFile(self,path):
        if local_file(path) or Path(path).is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    @Slot(str)
    def openFolder(self,path):
        p=Path(path).parent
        if p.is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    @Slot(str,result=bool)
    def copyPath(self,path):
        if not (local_file(path) or Path(path).is_dir()):return False
        self.host.writeClipboard(path)
        return self.host.clipboard.text()==path
    def stop(self):
        if self.key_registered:
            import ctypes
            ctypes.windll.user32.UnregisterHotKey(None,self.key_id)
            self.key_registered=False;self.key_id=0
        self._shutting_down=True;self._ring_timer.stop();self._progress_watcher.stop()
        if self._server:self._server.close()
        self.gesture.stop();self.timer.stop();self._waiting.clear()
        for j in self._conflicts:self._record(j,False,"已取消")
        self._conflicts.clear()
        for key in list(self._running):
            j=self._running.get(key)
            if j:
                j["cancelled"]=True;j["process"].kill();j["process"].waitForFinished(2000)
                if key in self._running:self._finished(key,1)
        if self._clipboard_temp:self._clipboard_temp.cleanup()
