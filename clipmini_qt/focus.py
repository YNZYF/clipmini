"""Local focus clock. Save transitions, never write every second."""
from datetime import date, timedelta, datetime
import math
import json
import sqlite3
import time
from PySide6.QtCore import QObject, Property, Signal, Slot


class Focus(QObject):
    changed=Signal()
    programChanged=Signal()
    defaults=dict(work=25,short=5,long=20,cycle=4,goal=8,autoRest=True,autoWork=False)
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
            self.db.execute("CREATE TABLE IF NOT EXISTS focus_plan(id INTEGER PRIMARY KEY, settings TEXT, seq INTEGER, task TEXT, stage TEXT)")
        row=self.db.execute("SELECT settings,seq,task,stage FROM focus_plan WHERE id=1").fetchone()
        self.settings={**self.defaults,**(json.loads(row[0]) if row else {})}
        self.seq,self.link,self.stage=row[1:] if row else (0,"","idle")
        self.current=self.db.execute("SELECT task,duration,remaining,deadline,rest FROM focus_clock WHERE id=1").fetchone()
        self.last=None
        host.taskCatalogChanged.connect(self.changed)
        host.taskCatalogChanged.connect(self.tasksChanged)

    @Property("QVariantList",notify=tasksChanged)
    def choices(self):
        return [dict(id=t["id"],text=t["text"]) for t in self.host.work.data["tasks"] if not t["completed"]]

    @Property("QVariantMap",notify=programChanged)
    def program(self):
        return dict(**self.settings,seq=self.seq,link=self.link,stage=self.stage)

    def persist_plan(self,settings,seq,link,stage):
        self.db.execute("INSERT OR REPLACE INTO focus_plan VALUES(1,?,?,?,?)",
                        (json.dumps(settings),seq,link,stage))

    @Slot("QVariantMap",result=bool)
    def configure(self,values):
        cfg=dict(self.settings)
        for k,limit in (("work",120),("short",30),("long",60),("cycle",12),("goal",32)):
            n=values.get(k,cfg[k])
            if type(n) not in (int,float) or not 1<=n<=limit:return False
            cfg[k]=int(n)
        for key in ("autoRest","autoWork"):
            cfg[key]=bool(values.get(key,cfg[key]))
        try:
            with self.db:self.persist_plan(cfg,self.seq,self.link,self.stage)
        except sqlite3.Error:return False
        self.settings=cfg
        self.programChanged.emit()
        return True

    @Slot(str,str,result=bool)
    def beginPhase(self,key,stage):
        if self.current or stage not in ("work","short","long"):return False
        if key and not any(t["id"]==key and not t["completed"] for t in self.host.work.data["tasks"]):return False
        seconds=self.settings[stage]*60
        row=(key,seconds,seconds,time.time()+seconds,int(stage!="work"))
        seq=self.seq if key==self.link else 0
        try:
            with self.db:
                self.persist_plan(self.settings,seq,key,stage)
                self.db.execute("INSERT OR REPLACE INTO focus_clock VALUES(1,?,?,?,?,?)",row)
        except sqlite3.Error:return False
        self.seq,self.link,self.stage,self.current=seq,key,stage,row
        self.programChanged.emit()
        self.changed.emit()
        return True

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
        return dict(active=True,paused=not end,rest=bool(rest),task=task,title=("长休息" if self.stage=="long" else "短休息") if rest else title,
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
        # One-shot callers retain the old stop-at-zero behavior.
        if self.stage!="idle":
            try:
                with self.db:self.persist_plan(self.settings,0,"","idle")
            except sqlite3.Error:return False
            self.seq,self.link,self.stage=0,"","idle"
            self.programChanged.emit()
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
        seq=self.seq
        phase="idle"
        next_row=None
        if self.stage in ("work","short","long"):
            valid=not task or any(t["id"]==task and not t["completed"] for t in self.host.work.data["tasks"])
            if done and not rest:seq+=1
            if rest and self.stage=="long":seq=0
            if done and valid:
                phase="work" if rest else ("long" if seq>=self.settings["cycle"] else "short")
                auto=self.settings["autoWork" if rest else "autoRest"]
                # Don't fabricate a chain of sessions after suspend or a closed app.
                if auto and end and 0<=time.time()-end<60:
                    length=self.settings[phase]*60
                    next_row=(task,length,length,time.time()+length,int(not rest))
                else:phase="ready_"+phase
            elif rest and valid:phase="ready_work"
        day=str(datetime.fromtimestamp(end if done and end else time.time()).date())
        try:
            with self.db:
                self.db.execute("DELETE FROM focus_clock WHERE id=1")
                self.persist_plan(self.settings,seq,task,phase)
                if next_row:self.db.execute("INSERT OR REPLACE INTO focus_clock VALUES(1,?,?,?,?,?)",next_row)
                if elapsed and not rest:
                    self.db.execute("""INSERT INTO focus_stats VALUES(?,?,?,?)
                        ON CONFLICT(day,task) DO UPDATE SET seconds=seconds+excluded.seconds,
                        rounds=rounds+excluded.rounds""",(day,task,elapsed,int(done)))
        except sqlite3.Error:return False
        self.seq,self.link,self.stage,self.current=seq,task,phase,next_row
        self.last=None
        self.programChanged.emit()
        self.changed.emit()
        if done:
            desc={"long":"长休息","short":"短休息","work":"下一轮专注"}.get(phase,"")
            self.host.notification.emit("休息结束" if rest else "专注完成",desc+"已开始" if next_row else ("可以开始下一轮了" if rest else "起来活动一下吧"))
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
        trend=[]
        for n in range(6,-1,-1):
            day=date.today()-timedelta(days=n)
            total=self.db.execute("SELECT coalesce(sum(seconds),0) FROM focus_stats WHERE day=?",(str(day),)).fetchone()[0]
            trend.append(dict(label="一二三四五六日"[day.weekday()],minutes=total//60))
        return dict(trend=trend,minutes=sum(r[1] for r in rows)//60,rounds=sum(r[2] for r in rows),
                    done=sum(first<=t["completed"]<=str(date.today()) for t in tasks),
                    rows=[dict(title=titles.get(k,"原待办已删除" if k else "自由专注"),minutes=s//60,rounds=n) for k,s,n in rows])
