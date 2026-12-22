"""Local, independent clipboard keepsakes. No history pruning or sync hooks."""
from datetime import datetime
import os
import shutil
import sqlite3
from uuid import uuid4
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QImage, QImageReader
from .diagnostics import failure


class Memory(QObject):
    changed=Signal()

    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.db=host.work.store.db
        self.folder=host.folder/"clipmini-memory"
        self._revision=0
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS memory_entries(
                uid TEXT PRIMARY KEY, source TEXT NOT NULL, picture INTEGER NOT NULL,
                stamp TEXT NOT NULL, fingerprint TEXT NOT NULL UNIQUE)""")
            # Snapshot only pre-upgrade pins. Future pins never enter this queue.
            if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='album_import'").fetchone():
                self.db.execute("CREATE TABLE album_import(source TEXT PRIMARY KEY)")
                self.db.executemany("INSERT OR IGNORE INTO album_import VALUES(?)",
                    [(s,) for s in host.work.data["pinned"] if s.startswith("[图片] ")])
        self.legacy=[r[0] for r in self.db.execute("SELECT source FROM album_import ORDER BY rowid")]
        self.timer=QTimer(self,interval=45,singleShot=True)
        self.timer.timeout.connect(self.import_next)
        if self.legacy:self.timer.start()

    def import_next(self):
        source=self.legacy.pop()
        if not self.save(source,legacy=True):
            self.host.set_error("旧相册有图片未另存，请检查原图和磁盘空间")
        if self.legacy:self.timer.start()

    def path(self,key):
        if len(key)!=32 or any(c not in "0123456789abcdef" for c in key):raise ValueError
        return self.folder/(key+".bmp")

    def fingerprint(self,value):
        if value.startswith("[图片] "):
            p=self.host.image_path(value)
            if not p:return None
            stat=p.stat()
            return f"image:{p.name}:{stat.st_size}:{stat.st_mtime_ns}"
        import hashlib
        return "text:"+hashlib.sha256(value.encode()).hexdigest()

    @Property(int,notify=changed)
    def revision(self):return self._revision

    def refresh(self):
        self._revision+=1
        self.changed.emit()

    @Slot(str,result=bool)
    def contains(self,value):
        try:
            return bool(self.db.execute("SELECT 1 FROM memory_entries WHERE fingerprint=?",
                                        (self.fingerprint(value),)).fetchone())
        except (OSError,sqlite3.Error):return False

    @Property("QVariantList",notify=changed)
    def entries(self):
        return [dict(uid=key,picture=bool(pic),date=stamp,
                     text=body if not pic else body.removeprefix("[图片] "),
                     image=QUrl.fromLocalFile(str(self.path(key))).toString() if pic else "")
                for key,body,pic,stamp in self.db.execute(
                    "SELECT uid,source,picture,stamp FROM memory_entries ORDER BY rowid DESC")]

    @Slot(str,result=bool)
    def collect(self,value):
        if value not in self.host.work.data["history"] and value not in self.host.work.data["pinned"]:
            return False
        ok=self.save(value)
        self.host.tools.message.emit("已另存到记忆窗格" if ok else "收藏失败，请检查原图和磁盘空间")
        return ok

    def save(self,value,legacy=False):
        key=uuid4().hex
        target=None
        try:
            fingerprint=self.fingerprint(value)
            if not fingerprint:return False
            picture=value.startswith("[图片] ")
            exists=self.db.execute("SELECT uid FROM memory_entries WHERE fingerprint=?",(fingerprint,)).fetchone()
            if picture and not exists:
                source=self.host.image_path(value)
                if not source or not QImageReader(str(source),b"bmp").canRead():return False
                self.folder.mkdir(exist_ok=True)
                if self.folder.is_symlink():return False
                path=self.path(key)
                with path.open("xb") as dest:
                    target=path
                    with source.open("rb") as src:shutil.copyfileobj(src,dest,1024*1024)
                    dest.flush()
                    os.fsync(dest.fileno())
                if fingerprint!=self.fingerprint(value):raise OSError("Source changed")
            with self.db:
                if not exists:
                    self.db.execute("INSERT INTO memory_entries VALUES(?,?,?,?,?)",
                        (key,value,int(picture),datetime.now().strftime("%Y-%m-%d %H:%M"),fingerprint))
                self.db.execute("DELETE FROM album_import WHERE source=?",(value,))
        except (OSError,sqlite3.Error,ValueError) as exc:
            if target:
                try:target.unlink(missing_ok=True)
                except OSError:pass
            failure(self.host.log,"memory.import" if legacy else "memory.save",exc)
            return False
        if not legacy and value in self.legacy:self.legacy.remove(value)
        if not self.legacy:self.timer.stop()
        if not exists:self.refresh()
        return True

    @Slot(str,result=bool)
    def copy(self,key):
        row=self.db.execute("SELECT source,picture FROM memory_entries WHERE uid=?",(key,)).fetchone()
        if not row:return False
        if row[1]:
            path=self.path(key)
            image=QImage(str(path)) if not path.is_symlink() else QImage()
            if image.isNull():
                self.host.tools.message.emit("无法读取收藏图片")
                return False
            self.host.writeClipboard(image)
        else:self.host.writeClipboard(row[0])
        self.host.tools.message.emit("已复制图片" if row[1] else "已复制纯文本")
        return True

    @Slot(str,result=bool)
    def remove(self,key):
        try:
            row=self.db.execute("SELECT picture FROM memory_entries WHERE uid=?",(key,)).fetchone()
            if not row:return False
            with self.db:
                self.db.execute("DELETE FROM memory_entries WHERE uid=?",(key,))
                if row[0]:
                    if self.folder.is_symlink():raise OSError("Unexpected directory")
                    self.path(key).unlink(missing_ok=True)
        except (OSError,sqlite3.Error,ValueError) as exc:
            failure(self.host.log,"memory.delete",exc)
            self.host.tools.message.emit("删除失败，请检查文件权限")
            return False
        self.refresh()
        return True
