"""Qt-facing conversion controller; no decoder, PDF or media import in the desktop process."""
import json
import sys
import tempfile
import uuid
import shutil
from pathlib import Path
from PySide6.QtCore import QObject,Signal,Slot,Property,QUrl,QTimer,QProcess,QRect
from PySide6.QtGui import QGuiApplication,QCursor,QDesktopServices,QRegion
from .registry import options,targets,suffix,QUALITY,local_file
from .outputs import staging,publish
from .gesture import DragGesture,MODS

DEFAULTS=dict(enabled=True,modifier="Ctrl",directory="",collision="rename",parallel=2,quality=80,max_size=0,gray=False,strip=True,
              pinned=[],hidden=[],presets=[],context_menu=False)

class ConversionManager(QObject):
    changed=Signal();ringChanged=Signal();flip=Signal();notice=Signal(str);panelRequested=Signal()
    def __init__(self,host):
        super().__init__(host);self.host=host;self._selected=[];self._ring_paths=[];self._ring_options=[]
        self._stage=0;self._geometry={"x":0,"y":0,"w":180,"h":55};self._entered=None;self._status=""
        self.gesture=DragGesture(self);self.key_registered=False;self._waiting=[];self._running={};self._results=[]
        self.timer=QTimer(self,interval=200);self.timer.timeout.connect(self._progress)
    def start(self):
        self.gesture.install()
        if sys.platform=="win32" and QGuiApplication.platformName()=="windows":
            import ctypes
            self.key_registered=bool(ctypes.windll.user32.RegisterHotKey(None,0x4C31,0x4003,ord("Y")))
    @Slot()
    def requestPanel(self):self.panelRequested.emit()
    @Property("QVariantMap",notify=changed)
    def settings(self):
        raw=self.host.work.data.get("conversion_settings",{})
        if not isinstance(raw,dict):raw={}
        v={**DEFAULTS,**raw}
        if v["modifier"] not in MODS:v["modifier"]="Ctrl"
        try:v["parallel"]=max(1,min(4,int(v["parallel"])))
        except (TypeError,ValueError):v["parallel"]=2
        return v
    @Slot("QVariantMap",result=bool)
    def configure(self,values):
        v=self.settings;v.update({k:x for k,x in values.items() if k in DEFAULTS})
        if v["modifier"] not in MODS or v["collision"] not in ("rename","ask"):return False
        try:
            v["parallel"]=max(1,min(4,int(v["parallel"])));v["quality"]=max(1,min(100,int(v["quality"])));v["max_size"]=max(0,min(16000,int(v["max_size"])))
            if v["directory"]:
                p=Path(v["directory"])
                if not p.is_absolute() or str(p).startswith(("\\","//")) or not p.is_dir():raise ValueError()
        except (OSError,TypeError,ValueError):self.notice.emit("请选择本机输出文件夹与有效参数");return False
        d=dict(self.host.work.data);d["conversion_settings"]=v
        try:self.host.work.store.commit(d)
        except Exception:self.notice.emit("格式转换设置未保存");return False
        self.changed.emit();return True
    @Property("QVariantList",notify=changed)
    def files(self):return [{"name":Path(x).name,"path":x} for x in self._selected]
    def get_options(self,paths):
        valid,skipped,result=options(paths)
        pinned=self.settings.get("pinned",[])
        hidden=set(self.settings.get("hidden",[]))
        result=[r for r in result if r["action"] not in hidden]
        if isinstance(pinned,list):result.sort(key=lambda r: pinned.index(r["action"]) if r["action"] in pinned else len(pinned))
        return valid,skipped,result
    @Property("QVariantList",notify=changed)
    def choices(self):return self.get_options(self._selected)[2]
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
        valid,skipped,_=self.get_options(self.from_urls(urls))
        self._selected=list(dict.fromkeys(self._selected+valid))
        self.message(f"已选择 {len(self._selected)} 个本地文件"+(f"，跳过 {len(skipped)} 个不支持文件" if skipped else ""))
    @Slot()
    def clear(self):self._selected=[];self.changed.emit()
    @Slot(int)
    def remove(self,index):
        if 0<=index<len(self._selected):self._selected.pop(index);self.changed.emit()
    @Property(int,notify=ringChanged)
    def ringStage(self):return self._stage
    @Property("QVariantMap",notify=ringChanged)
    def ringGeometry(self):return self._geometry
    @Property("QVariantList",notify=ringChanged)
    def ringOptions(self):return self._ring_options
    def geometry(self,point,w,h,gate=False):
        screen=QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
        if not screen:return {"x":point.x(),"y":point.y(),"w":w,"h":h}
        area=screen.availableGeometry();w=min(w,area.width());h=min(h,area.height())
        x=point.x()+24 if gate else point.x()-w//2;y=point.y()+20 if gate else point.y()-h//2
        if gate and x+w>area.right():x=point.x()-w-24
        if gate and y+h>area.bottom():y=point.y()-h-20
        return dict(x=max(area.left(),min(x,area.right()-w+1)),y=max(area.top(),min(y,area.bottom()-h+1)),w=w,h=h)
    def open_gate(self,p):
        if self._stage:return
        self._stage=1;self._geometry=self.geometry(p,176,52,True);self.ringChanged.emit()
    @Slot(QObject)
    def mask(self,window):
        if not window:return
        if self._stage==2:window.setMask(QRegion(QRect(0,0,window.width(),window.height()),QRegion.Ellipse))
        else:window.setMask(QRegion())
    @Slot("QVariantList",result=bool)
    def enterRing(self,urls):
        if self._stage not in (1,2) or not self.gesture.valid_drop():return False
        paths=self.from_urls(urls);valid,skipped,rows=self.get_options(paths)
        if self._stage==2:return valid==self._ring_paths
        if not rows:
            self.message("当前拖入文件没有共同支持的格式");self.close_ring();return False
        self._ring_paths=valid;self._ring_options=rows;self._entered=QCursor.pos()
        self._stage=2;self._geometry=self.geometry(self._entered,416,416);self.ringChanged.emit()
        return True
    @Slot()
    def close_ring(self):
        if self._stage:
            self._stage=0;self._ring_paths=[];self._ring_options=[];self._entered=None;self.ringChanged.emit()
    @Slot(str,str,"QVariantList",result=bool)
    def dropRing(self,action,quality,urls):
        valid,_,rows=self.get_options(self.from_urls(urls))
        if (self._stage!=2 or not self.gesture.valid_drop() or valid!=self._ring_paths or
                action not in [r["action"] for r in rows] or not self._entered or
                (QCursor.pos()-self._entered).manhattanLength()<15):
            self.close_ring();return False
        paths=list(self._ring_paths);self.close_ring()
        return self.enqueue(paths,action,quality)
    @Slot(str,str,result=bool)
    def convert(self,action,quality="均衡"):
        return self.enqueue(self._selected,action,quality)
    def enqueue(self,paths,action,quality="均衡"):
        valid,skipped,rows=self.get_options(paths)
        if action not in [r["action"] for r in rows]:self.message("没有可转换为该格式的文件");return False
        settings=dict(self.settings)
        if quality in QUALITY:settings["quality"]=QUALITY[quality]
        batches=[valid] if action=="pdf_merge" else [[p] for p in valid]
        for paths in batches:
            first=Path(paths[0]);directory=Path(settings["directory"]) if settings["directory"] else first.parent
            name=first.stem+(" - 合并" if action=="pdf_merge" else "")+suffix(action)
            wanted=directory/name
            if settings["collision"]=="ask" and wanted.exists():
                # A conflicting file is never touched. Keep an explicit retry action in the job list.
                self._results.insert(0,dict(name=first.name,path="",ok=False,message="同名文件已存在，请改为自动编号后重试"))
                continue
            self._waiting.append(dict(id=uuid.uuid4().hex,paths=paths,action=action,wanted=wanted,settings=settings,percent=0))
        self.message(f"已提交 {len(batches)} 个转换任务"+(f"，跳过 {len(skipped)} 个不支持文件" if skipped else ""))
        self._pump();return True
    def _pump(self):
        while self._waiting and len(self._running)<self.settings["parallel"]:
            j=self._waiting.pop(0)
            try:
                wanted=j["wanted"]
                j["temp"]=staging(wanted.parent,wanted.suffix)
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
        for j in self._running.values():
            try:j["percent"]=int(json.loads((j["base"]/"progress.json").read_text(encoding="utf-8"))["percent"])
            except (OSError,ValueError,KeyError):pass
        self.changed.emit()
    def _record(self,j,ok,message,path=""):
        name=Path(j["paths"][0]).name
        self._results.insert(0,dict(name=name,path=path,ok=ok,message=message))
        self._results=self._results[:100]
        for item in ("temp","base"):
            v=j.get(item)
            if v:
                try:
                    if item=="temp":v.unlink(missing_ok=True)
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
                    path=publish(j["temp"],j["wanted"],j["settings"]["collision"]=="rename")
                    self._record(j,True,"、".join(result.get("warnings",[])) or "转换完成",str(path))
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
            QTimer.singleShot(1800,lambda k=key:self._kill(k))
    def _kill(self,key):
        j=self._running.get(key)
        if j and j.get("cancelled"):j["process"].kill()
    @Slot(str)
    def openFile(self,path):
        if local_file(path):QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    @Slot(str)
    def openFolder(self,path):
        p=Path(path).parent
        if p.is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    @Slot(str)
    def copyPath(self,path):
        if local_file(path):self.host.writeClipboard(path)
    def stop(self):
        if self.key_registered:
            import ctypes
            ctypes.windll.user32.UnregisterHotKey(None,0x4C31)
            self.key_registered=False
        self.gesture.stop();self.timer.stop();self._waiting.clear()
        for key in list(self._running):
            j=self._running.get(key)
            if j:
                j["cancelled"]=True;j["process"].kill();j["process"].waitForFinished(2000)
                if key in self._running:self._finished(key,1)
