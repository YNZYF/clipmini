"""Bounded SSE decoding and local conversation records, separate from sync."""
from datetime import datetime
import json
import sqlite3
import uuid

from PySide6.QtCore import QObject, Property, Signal, Slot


class Stream:
    def __init__(self):
        self.buf=bytearray()
        self.total=0
        self.answer=""
        self.done=False
        self.stopped=False
        self.sse=False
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
        self.db=host.work.store.db
        self.db.execute("""CREATE TABLE IF NOT EXISTS ai_history(
            id TEXT PRIMARY KEY, updated TEXT NOT NULL, kind TEXT NOT NULL,
            model TEXT NOT NULL, turns TEXT NOT NULL)""")
        self.reset()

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
                        (self.ident,datetime.now().isoformat(timespec="microseconds"),self.kind,model,
                         json.dumps(self.turns,ensure_ascii=False)))
                    self.db.execute("DELETE FROM ai_history WHERE id NOT IN (SELECT id FROM ai_history ORDER BY updated DESC LIMIT 100)")
            except (sqlite3.Error,UnicodeError):
                self._warning="历史未保存，仍可复制结果"
        self.changed.emit()

    @Slot(str,result="QVariantList")
    def search(self,query):
        result=[]
        needle=query.casefold()
        for key,stamp,kind,model,raw in self.db.execute(
                "SELECT * FROM ai_history ORDER BY updated DESC LIMIT 100"):
            if needle and needle not in (kind+" "+model+" "+raw).casefold():continue
            try:
                rows=json.loads(raw)
                title=rows[0]["content"][:80]
                result.append(dict(key=key,stamp=stamp[:16].replace("T"," "),kind=kind,model=model,title=title))
            except (ValueError,KeyError,IndexError,TypeError):continue
        return result

    @Slot(str,result=bool)
    def restore(self,key):
        row=self.db.execute("SELECT kind,model,turns FROM ai_history WHERE id=?",(key,)).fetchone()
        if not row:return False
        try:
            turns=json.loads(row[2])
            if not isinstance(turns,list) or not turns or len(turns)%2:return False
            for i,t in enumerate(turns):
                if not isinstance(t,dict) or set(t)!={"role","content"} or t["role"]!=("assistant" if i%2 else "user") or not isinstance(t["content"],str):return False
        except (ValueError,KeyError,TypeError):return False
        self.ident,self.kind,self.model,self.turns=key,*row[:2],turns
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
