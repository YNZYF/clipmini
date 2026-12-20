"""Bounded SSE decoding and local conversation records, separate from sync."""
from datetime import datetime
import json
import sqlite3
import uuid
import sys
from cloud_sync import protect

from PySide6.QtCore import QObject, Property, Signal, Slot


class Stream:
    def __init__(self):
        self.buf=bytearray()
        self.total=0
        self.answer=""
        self.done=False
        self.stopped=False
        self.sse=False
        self.usage=None
        self.lines=[]

    def feed(self,data,final=False):
        self.total+=len(data)
        if self.total>2*1024*1024: raise ValueError
        self.buf.extend(data)
        if not self.sse:
            prefix=self.buf.lstrip()
            if not prefix or prefix.startswith((b"{",b"[")): return
            if not final and len(prefix)<6:return
            self.sse=True
        if final:self.buf.extend(b"\n\n")
        lines=self.buf.split(b"\n")
        self.buf=lines.pop()
        for raw in lines:
            line=raw.rstrip(b"\r")
            if line.startswith(b"data:"):
                self.lines.append(line[5:].lstrip())
            elif not line and self.lines:
                event=b"\n".join(self.lines)
                self.lines=[]
                if event.strip()==b"[DONE]":
                    self.done=True
                    continue
                obj=json.loads(event)
                if "error" in obj:raise ValueError
                if isinstance(obj.get("usage"),dict):self.usage=obj["usage"]
                choices=obj.get("choices")
                if not choices:continue
                choice=choices[0]
                reason=choice.get("finish_reason")
                if reason and reason!="stop": raise ValueError
                if reason=="stop": self.stopped=True
                piece=(choice.get("delta") or {}).get("content") or ""
                if not isinstance(piece,str) or len(piece)+len(self.answer)>16000:raise ValueError
                self.answer+=piece
        if final and (not (self.done or self.stopped) or not self.answer.strip()):raise ValueError


class Dialogue(QObject):
    changed=Signal()
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.persistent=sys.platform=="win32"
        self.db=host.work.store.db if self.persistent else sqlite3.connect(":memory:")
        self.problem=""
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("""CREATE TABLE IF NOT EXISTS ai_history(
            id TEXT PRIMARY KEY, updated TEXT NOT NULL, kind TEXT NOT NULL,
            model TEXT NOT NULL, turns TEXT NOT NULL)""")
        if self.persistent:
            try:
                with self.db:
                    old=self.db.execute("SELECT id,kind,model,turns FROM ai_history WHERE typeof(turns)='text'").fetchall()
                    for ident,kind,model,raw in old:
                        blob=self.encode(kind,model,json.loads(raw))
                        self.db.execute("UPDATE ai_history SET kind='',model='',turns=? WHERE id=?",(blob,ident))
                if old:self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except (OSError,sqlite3.Error,ValueError,RecursionError):
                self.problem="部分旧对话未能加密，请检查账户与磁盘权限"
        self.reset()

    def encode(self,kind,model,turns):
        payload=json.dumps([kind,model,turns],ensure_ascii=False).encode()
        return protect(payload) if self.persistent else payload

    def unpack(self,blob):
        if not isinstance(blob,bytes):raise ValueError
        kind,model,rows=json.loads(protect(blob,True) if self.persistent else blob)
        if not isinstance(kind,str) or not isinstance(model,str) or not isinstance(rows,list):raise ValueError
        return kind,model,rows

    @Property(str,notify=changed)
    def storage(self):
        return self.problem or ("Windows 本机加密 · 不保存原图" if self.persistent else "非 Windows 环境仅保留本次会话")

    @Slot()
    def reset(self):
        self.ident=""
        self.kind=""
        self.turns=[]
        self.model=""
        self._warning=""
        self.changed.emit()

    @Property(str,notify=changed)
    def warning(self):return self._warning

    @Property("QVariantList",notify=changed)
    def messages(self):return self.turns

    @Property(str,notify=changed)
    def label(self):return self.kind

    def context(self,edited):
        # Keep complete question/answer pairs and never re-send an image.
        if not self.turns or not edited.strip() or len(edited)>16000:raise ValueError
        turns=self.turns[:-1]+[dict(role="assistant",content=edited)]
        start=len(turns)
        budget=32000
        while start>=2 and len(turns)-start<12:
            size=sum(len(t["content"]) for t in turns[start-2:start])
            if size>budget:break
            budget-=size
            start-=2
        return turns[start:]

    @Slot(str,result="QVariantList")
    def preview(self,edited):
        try:return self.context(edited)
        except ValueError:return []

    def record(self,kind,model,previous,question,answer):
        if not previous:
            self.ident=uuid.uuid4().hex
            self.kind=kind
        self.model=model
        kept=self.turns[:-1]+previous[-1:] if previous else []
        self.turns=kept[-58:]+[dict(role="user",content=question),dict(role="assistant",content=answer)]
        self._warning=""
        if self.host.tools.prefs["ai_history"]:
            try:
                with self.db:
                    self.db.execute("INSERT OR REPLACE INTO ai_history VALUES(?,?,?,?,?)",
                        (self.ident,datetime.now().isoformat(timespec="microseconds"),"","",
                         self.encode(self.kind,model,self.turns)))
                    self.db.execute("DELETE FROM ai_history WHERE id NOT IN (SELECT id FROM ai_history ORDER BY updated DESC LIMIT 100)")
            except (sqlite3.Error,UnicodeError,OSError):
                self._warning="历史未保存，仍可复制结果"
        self.changed.emit()

    @Slot(str,result="QVariantList")
    def search(self,query):
        result=[]
        needle=query.casefold()
        for key,stamp,blob in self.db.execute(
                "SELECT id,updated,turns FROM ai_history ORDER BY updated DESC LIMIT 100"):
            try:
                kind,model,rows=self.unpack(blob)
                if needle and not any(needle in s.casefold() for s in
                                      [kind,model]+[m["content"] for m in rows]):continue
                title=rows[0]["content"].split("\n",1)[-1][:80]
            except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,RecursionError):
                kind,model,title="无法读取","","请使用原 Windows 用户账户"
            result.append(dict(key=key,stamp=stamp[:16].replace("T"," "),kind=kind,model=model,title=title))
        return result

    @Slot(str,result=bool)
    def restore(self,key):
        row=self.db.execute("SELECT kind,model,turns FROM ai_history WHERE id=?",(key,)).fetchone()
        if not row:return False
        try:
            kind,model,turns=self.unpack(row[2])
            if not isinstance(turns,list) or not turns or len(turns)%2:return False
            for i,t in enumerate(turns):
                if not isinstance(t,dict) or set(t)!={"role","content"} or t["role"]!=("assistant" if i%2 else "user") or not isinstance(t["content"],str):return False
        except (OSError,ValueError,KeyError,TypeError,RecursionError):return False
        self.ident,self.kind,self.model,self.turns=key,kind,model,turns
        self._warning=""
        self.changed.emit()
        return True

    @Slot(str,result=bool)
    def remove(self,key):
        try:
            with self.db:
                if key:self.db.execute("DELETE FROM ai_history WHERE id=?",(key,))
                else:self.db.execute("DELETE FROM ai_history")
        except sqlite3.Error:return False
        if not key or key==self.ident:self.reset()
        else:self.changed.emit()
        return True
