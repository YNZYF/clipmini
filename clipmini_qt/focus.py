"""Local focus clock. Save transitions, never write every second."""
from datetime import date, timedelta, datetime
import math
import sqlite3
import time
from PySide6.QtCore import QObject, Property, Signal, Slot


class Focus(QObject):
    changed=Signal()
    tasksChanged=Signal()
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.db=host.work.store.db
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS focus_clock(
                id INTEGER PRIMARY KEY, task TEXT, duration INTEGER, remaining REAL, deadline REAL, rest INTEGER)""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS focus_stats(
                day TEXT,task TEXT, seconds INTEGER, rounds INTEGER, PRIMARY KEY(day,task))""")
        self.current=self.db.execute("SELECT task,duration,remaining,deadline,rest FROM focus_clock WHERE id=1").fetchone()
        self.last=None
        host.changed.connect(self.changed)
        host.changed.connect(self.tasksChanged)

    @Property("QVariantList",notify=tasksChanged)
    def choices(self):
        return [dict(id=t["id"],text=t["text"]) for t in self.host.work.data["tasks"] if not t["completed"]]

    def remaining(self):
        if not self.current:return 0
        _,total,left,end,_=self.current
        return max(0,min(total,end-time.time() if end else left))

    @Property("QVariantMap",notify=changed)
    def state(self):
        if not self.current:return dict(active=False,display="专注")
        task,total,_,end,rest=self.current
        seconds=math.ceil(self.remaining())
        title=next((t["text"] for t in self.host.work.data["tasks"] if t["id"]==task),"自由专注" if not task else "原待办已删除")
        return dict(active=True,paused=not end,rest=bool(rest),task=task,title="休息" if rest else title,
                    display=f"{seconds//60:02d}:{seconds%60:02d}",fraction=1-seconds/total)

    def save(self,row):
        try:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO focus_clock VALUES(1,?,?,?,?,?)",row)
        except sqlite3.Error:return False
        self.current=row
        self.changed.emit()
        return True

    @Slot(str,int,bool,result=bool)
    def start(self,task,minutes,rest):
        if self.current or not 1<=minutes<=120:return False
        if task and not any(t["id"]==task and not t["completed"] for t in self.host.work.data["tasks"]):return False
        return self.save((task,minutes*60,minutes*60,time.time()+minutes*60,int(rest)))

    @Slot(result=bool)
    def toggle(self):
        if not self.current:return False
        task,total,_,end,rest=self.current
        left=self.remaining()
        if not left:return self.finish(True)
        return self.save((task,total,left,0 if end else time.time()+left,rest))

    @Slot(result=bool)
    def stop(self):
        return self.finish(self.remaining()==0)

    def finish(self,done):
        if not self.current:return False
        task,total,_,end,rest=self.current
        elapsed=total if done else max(0,total-math.ceil(self.remaining()))
        day=str(datetime.fromtimestamp(end if done and end else time.time()).date())
        try:
            with self.db:
                self.db.execute("DELETE FROM focus_clock WHERE id=1")
                if elapsed and not rest:
                    self.db.execute("""INSERT INTO focus_stats VALUES(?,?,?,?)
                        ON CONFLICT(day,task) DO UPDATE SET seconds=seconds+excluded.seconds,
                        rounds=rounds+excluded.rounds""",(day,task,elapsed,int(done)))
        except sqlite3.Error:return False
        self.current=None
        self.changed.emit()
        if done:self.host.notification.emit("休息结束" if rest else "专注完成","可以开始下一轮了" if rest else "起来活动一下吧")
        return True

    def tick(self):
        if not self.current or not self.current[3]:return
        seconds=math.ceil(self.remaining())
        if seconds==0:self.finish(True)
        elif self.last!=seconds:
            self.last=seconds
            self.changed.emit()

    @Slot(int,result="QVariantMap")
    def stats(self,days):
        first=str(date.today()-timedelta(days=6 if days==7 else 0))
        rows=self.db.execute("SELECT task,sum(seconds),sum(rounds) FROM focus_stats WHERE day BETWEEN ? AND ? GROUP BY task ORDER BY sum(seconds) DESC",
                             (first,str(date.today()))).fetchall()
        tasks=self.host.work.data["tasks"]
        titles={t["id"]:t["text"] for t in tasks}
        return dict(minutes=sum(r[1] for r in rows)//60,rounds=sum(r[2] for r in rows),
                    done=sum(first<=t["completed"]<=str(date.today()) for t in tasks),
                    rows=[dict(title=titles.get(k,"原待办已删除" if k else "自由专注"),minutes=s//60,rounds=n) for k,s,n in rows])
