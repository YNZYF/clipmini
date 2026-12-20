"""Count completed requests, without storing content, endpoints or credentials."""
from datetime import date,timedelta
import sqlite3
from PySide6.QtCore import QObject, Signal, Slot


class Usage(QObject):
    changed=Signal()
    def __init__(self,host):
        super().__init__(host)
        self.db=host.work.store.db
        self.db.execute("""CREATE TABLE IF NOT EXISTS ai_usage(
            day TEXT, model TEXT, calls INTEGER, reported INTEGER, tokens INTEGER,
            PRIMARY KEY(day,model))""")

    def add(self,model,usage):
        def valid(x):return type(x) is int and 0<=x<=10**9
        usage=usage if isinstance(usage,dict) else {}
        count=usage.get("total_tokens")
        a,b=usage.get("prompt_tokens"),usage.get("completion_tokens")
        if not valid(count) and valid(a) and valid(b):count=a+b
        try:
            with self.db:
                self.db.execute("""INSERT INTO ai_usage VALUES(?,?,1,?,?)
                    ON CONFLICT(day,model) DO UPDATE SET calls=calls+1,
                    reported=reported+excluded.reported,tokens=tokens+excluded.tokens""",
                    (date.today().isoformat(),model,int(valid(count)),count if valid(count) else 0))
            self.changed.emit()
        except sqlite3.Error:pass

    @Slot(int,result="QVariantList")
    def summary(self,days):
        start=str(date.today()-timedelta(days=days-1)) if days in (1,7,30) else ""
        return [dict(model=m,calls=n,missing=n-r,tokens=str(t) if r else "—")
                for m,n,r,t in self.db.execute("""SELECT model,sum(calls),sum(reported),sum(tokens)
                FROM ai_usage WHERE day>=? GROUP BY model ORDER BY sum(calls) DESC""",(start,))]

    @Slot(result=bool)
    def clear(self):
        try:
            with self.db:self.db.execute("DELETE FROM ai_usage")
        except sqlite3.Error:return False
        self.changed.emit()
        return True
