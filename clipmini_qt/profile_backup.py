"""Background I/O for the archive screen. All UI and SQLite mutations stay on the GUI thread."""
from datetime import date
from pathlib import Path
from threading import Thread
import sys
from PySide6.QtCore import Qt, QObject, Property, Signal, Slot, QUrl, QCoreApplication
from PySide6.QtGui import QDesktopServices
from . import archive


class Backup(QObject):
    changed=Signal()
    finished=Signal(object)

    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.info=dict(busy=False,status="",ready=False,output=False)
        self.preview=None
        self.output=None
        self.thread=None
        self.finished.connect(self.done,Qt.QueuedConnection)
        QCoreApplication.instance().aboutToQuit.connect(self.join)

    def join(self):
        if self.thread and self.thread.is_alive():self.thread.join()

    @Property("QVariantMap",notify=changed)
    def state(self):return self.info

    @Property(bool,notify=changed)
    def daily(self):return bool(self.host.work.data.get("auto_archive"))

    @Slot(bool)
    def schedule(self,value):
        if self.host.tools.change("backup.schedule",lambda d:d.update(auto_archive=value)):
            self.changed.emit()
            if value:self.automatic()

    def automatic(self):
        if self.daily and not self.info["busy"]:
            folder=self.host.folder/"lenny-backups"/"profiles"
            if not next(folder.glob("Qingyan-auto-"+date.today().strftime("%Y%m%d")+"-*.qybackup"),None):
                self.run("daily",folder,True)

    @Slot()
    def reveal(self):
        if self.output:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output)))

    @Slot()
    def showDaily(self):
        path=self.host.folder/"lenny-backups"/"profiles"
        if path.exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    @Slot(str,QUrl,bool)
    def start(self,mode,url,clips):
        if not url.isLocalFile() or mode not in ("export","check","restore"):return
        self.run(mode,Path(url.toLocalFile()),clips)

    def run(self,mode,path,clips):
        if self.info["busy"]:return
        if mode=="restore" and not self.preview:return
        if not self.host.flush():return
        preview=self.preview
        if mode!="daily":self.preview=self.output=None
        self.info=dict(busy=True,status="正在校验备份…" if mode=="check" else "正在准备本机数据…",ready=False,output=False)
        self.changed.emit()
        dbpath=self.host.work.store.path
        trusted=archive.schema(self.host.work.store.db)
        exe=Path(sys.executable) if getattr(sys,"frozen",False) else None
        def worker():
            try:
                if mode=="check":
                    meta,token=archive.inspect(path)
                    result=("校验通过 · "+meta["created"].replace("T"," "),meta,(path,token),None)
                elif mode=="restore":
                    out,meta=archive.restore(preview[0],path,preview[1],trusted,exe)
                    result=("已恢复到独立目录。退出当前轻延后，打开新目录中的轻延.exe。",meta,None,out)
                else:
                    out,meta=archive.export(dbpath,path,clips,mode=="daily")
                    result=("已备份并校验 · "+out.name,meta,None,out.parent)
                title,meta,selection,output=result
                summary="   ".join(f"{k} {v}" for k,v in meta["counts"].items())
                self.finished.emit((title+"\n"+summary,selection,output,mode))
            except Exception:
                self.host.log.warning("Profile archive failed: %s",mode)
                self.finished.emit(("未完成，请检查备份完整性、磁盘空间和权限，停止编辑后重试。原目录保持不变。",None,None,mode))
        self.thread=Thread(target=worker,name="QingyanBackup")
        self.thread.start()

    @Slot(object)
    def done(self,result):
        message,selection,output,mode=result
        if mode=="daily" and self.preview:
            self.info.update(busy=False,ready=True,status="已校验，请确认后恢复")
            self.changed.emit()
            return
        self.preview,self.output=selection,output
        self.info=dict(busy=False,status=message,ready=bool(self.preview),output=bool(self.output))
        self.changed.emit()
