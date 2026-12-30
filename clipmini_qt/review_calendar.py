"""Read-only monthly journal projection and offline Chinese calendar data.

The calendar never reads user records from the network. A month indexes each
journal/task list once; only the selected day's actual text is materialized.
"""
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import json
import calendar

DATA = Path(__file__).resolve().parent / "qml" / "calendar-data.zip"
LUNAR_FIRST, LUNAR_LAST = 1901, 2100
# Official mainland holiday *periods*, not a determination of overtime pay.
# The dates are from the State Council General Office's annual notices.
HOLIDAY_YEARS = frozenset(range(2023, 2028))
_HOLIDAY_PERIODS = (
    ("2022-12-31","2023-01-02","元旦"), ("2023-01-21","2023-01-27","春节"),
    ("2023-04-05","2023-04-05","清明节"), ("2023-04-29","2023-05-03","劳动节"),
    ("2023-06-22","2023-06-24","端午节"), ("2023-09-29","2023-10-06","中秋、国庆"),
    ("2023-12-30","2024-01-01","元旦"), ("2024-02-10","2024-02-17","春节"),
    ("2024-04-04","2024-04-06","清明节"), ("2024-05-01","2024-05-05","劳动节"),
    ("2024-06-08","2024-06-10","端午节"), ("2024-09-15","2024-09-17","中秋节"),
    ("2024-10-01","2024-10-07","国庆节"),
    ("2025-01-01","2025-01-01","元旦"), ("2025-01-28","2025-02-04","春节"),
    ("2025-04-04","2025-04-06","清明节"), ("2025-05-01","2025-05-05","劳动节"),
    ("2025-05-31","2025-06-02","端午节"), ("2025-10-01","2025-10-08","国庆、中秋"),
    ("2026-01-01","2026-01-03","元旦"), ("2026-02-15","2026-02-23","春节"),
    ("2026-04-04","2026-04-06","清明节"), ("2026-05-01","2026-05-05","劳动节"),
    ("2026-06-19","2026-06-21","端午节"), ("2026-09-25","2026-09-27","中秋节"),
    ("2026-10-01","2026-10-07","国庆节"),
    ("2027-01-01","2027-01-03","元旦"), ("2027-02-05","2027-02-13","春节"),
    ("2027-04-03","2027-04-05","清明节"), ("2027-05-01","2027-05-05","劳动节"),
    ("2027-06-09","2027-06-09","端午节"), ("2027-09-15","2027-09-15","中秋节"),
    ("2027-10-01","2027-10-07","国庆节"),
)
_WORK_DAYS = {
    "2023-01-28":"春节","2023-01-29":"春节","2023-04-23":"劳动节","2023-05-06":"劳动节",
    "2023-06-25":"端午节","2023-10-07":"中秋、国庆","2023-10-08":"中秋、国庆",
    "2024-02-04":"春节","2024-02-18":"春节","2024-04-07":"清明节","2024-04-28":"劳动节",
    "2024-05-11":"劳动节","2024-09-14":"中秋节","2024-09-29":"国庆节","2024-10-12":"国庆节",
    "2025-01-26":"春节","2025-02-08":"春节","2025-04-27":"劳动节","2025-09-28":"国庆、中秋",
    "2025-10-11":"国庆、中秋",
    "2026-01-04":"元旦","2026-02-14":"春节","2026-02-28":"春节","2026-05-09":"劳动节",
    "2026-09-20":"国庆节","2026-10-10":"国庆节",
    "2027-01-31":"春节","2027-02-14":"春节","2027-05-08":"劳动节",
    "2027-09-26":"国庆节","2027-10-09":"国庆节",
}
_FIXED = {(1,1):"元旦",(3,8):"妇女节",(3,12):"植树节",(5,1):"劳动节",(5,4):"青年节",
          (6,1):"儿童节",(7,1):"建党节",(8,1):"建军节",(9,10):"教师节",(10,1):"国庆节",(12,25):"圣诞节"}
_WEEK = "一二三四五六日"

@lru_cache(maxsize=1)
def holiday_index():
    rows={}
    for a,b,name in _HOLIDAY_PERIODS:
        d,end=date.fromisoformat(a),date.fromisoformat(b)
        while d<=end:
            rows[d.isoformat()]=("休",name)
            d+=timedelta(days=1)
    for d,name in _WORK_DAYS.items():
        rows[d]=("班",name)
    return rows

def holiday(day):
    d=date.fromisoformat(day) if isinstance(day,str) else day
    mark,name=holiday_index().get(d.isoformat(),("",""))
    return mark,name,d.year in HOLIDAY_YEARS or bool(mark)

@lru_cache(maxsize=3)
def _year_rows(year):
    if not LUNAR_FIRST<=year<=LUNAR_LAST:
        return ()
    try:
        with ZipFile(DATA) as z:
            meta=z.getinfo(f"{year}.json")
            if meta.file_size>512_000: return ()
            rows=json.loads(z.read(meta))
        if not isinstance(rows,list) or len(rows)!=(366 if calendar.isleap(year) else 365):
            return ()
        return rows
    except (OSError,ValueError,KeyError,TypeError,BadZipFile):
        return ()

def lunar_info(d, *, detail=False):
    rows=_year_rows(d.year)
    empty=dict(hasLunar=False,lunar="",lunarShort="",festival=_FIXED.get((d.month,d.day),""),
               term="",yi="",ji="",lunarYear="",lunarMonth="",lunarDay="",leap=False)
    if not rows:
        return empty
    try:
        lunar_year,zodiac,month,dom,term,festivals,yi,ji,leap = rows[(d-date(d.year,1,1)).days]
        if not all(isinstance(x,str) for x in (lunar_year,zodiac,month,dom,term)) or not all(isinstance(x,list) for x in (festivals,yi,ji)):
            return empty
        fs=list(dict.fromkeys([*([_FIXED[(d.month,d.day)]] if (d.month,d.day) in _FIXED else []),*festivals]))
        result=dict(hasLunar=True,lunar=f"{lunar_year}{zodiac}年 · {month}{dom}",
                    lunarShort=month if dom=="初一" else dom,festival=" · ".join(fs),term=term,
                    lunarYear=lunar_year,lunarMonth=month,lunarDay=dom,leap=bool(leap))
        if detail:
            result.update(yi="、".join(yi),ji="、".join(ji))
        return result
    except (ValueError,IndexError,TypeError):
        return empty

def date_info(d, *, detail=False):
    if isinstance(d,str):d=date.fromisoformat(d)
    info=lunar_info(d,detail=detail)
    mark,name,known=holiday(d)
    info.update(day=d.isoformat(),number=d.day,weekday="星期"+_WEEK[d.weekday()],
                weekend=d.weekday()>=5,mark=mark,holidayName=name,holidayKnown=known)
    info["caption"]=info["festival"].split(" · ",1)[0] or info["term"] or info["lunarShort"] or (name if mark else "")
    return info

def month_start(day):
    d=date.fromisoformat(day)
    return d.replace(day=1).isoformat()

def offset_month(day, delta):
    d=date.fromisoformat(day)
    total=max(12,min(9997*12+11,(d.year-1)*12+d.month-1+int(delta)))
    y,m=divmod(total,12)
    return date(y+1,m+1,1).isoformat()

def grid_dates(day):
    d=date.fromisoformat(day).replace(day=1)
    if d.year<2 or d.year>9998:raise ValueError("超出月历浏览范围")
    start=d-timedelta(days=d.weekday())
    return [start+timedelta(days=i) for i in range(42)]

class MonthReview:
    """Bounded to one visible month and its adjacent cells, no database writes."""
    def __init__(self):
        self.key=None
        self.days={}
        self.names={}
        self.options={}
        self.builds=0

    def clear(self):
        self.key=None
        self.days={}
        self.names={}
        self.options={}

    def ensure(self, month, data, revision):
        month=month_start(month)
        key=(revision,month)
        if key==self.key:return
        dates=grid_dates(month)
        days={d.isoformat():{"notes":[],"tasks":[]} for d in dates}
        for n in data["notes"]:
            if n["date"] in days:days[n["date"]]["notes"].append(n)
        for t in data["tasks"]:
            # A scheduled task belongs to its due day and to the day it was
            # actually completed. An unscheduled task belongs to creation day.
            # Deduplicate a task due/completed on the very same day.
            primary=t["due"] or t["created"]
            for day in dict.fromkeys((primary,t["completed"])):
                if day in days:days[day]["tasks"].append(t)
        self.days=days
        self.names={"":"今日记录","@tasks":"待办事项",**{p["id"]:p["title"] for p in data["pages"]}}
        self.options=data.get("task_options",{})
        self.key=key
        self.builds+=1

    def month(self, day, data, revision, today=None):
        self.ensure(day,data,revision)
        today=today or date.today().isoformat()
        result=[]
        for k,items in self.days.items():
            fields=date_info(k)
            tasks=items["tasks"]
            done=sum(bool(t["completed"]) for t in tasks)
            fields.update(inMonth=k[:7]==self.key[1][:7],today=k==today,notes=len(items["notes"]),
                          tasks=len(tasks),done=done)
            result.append(fields)
        return result

    def day(self, day, data, revision):
        if self.key is None or self.key[0]!=revision or day not in self.days:
            self.ensure(day,data,revision)
        items=self.days[day]
        rows=[dict(key=n["id"],kind="记录",clock=n.get("time",""),title=n["text"],status="",
                   page=self.names.get(n.get("page",""),"今日记录")) for n in items["notes"]]
        for t in items["tasks"]:
            completed=t["completed"]
            if completed:
                status="当日完成" if completed==day else "完成于 "+completed
            elif t["due"]:
                status="当日到期"
            else:
                status="当日创建 · 未排期"
            rows.append(dict(key=t["id"],kind="已完成" if completed else "待办",
                             clock=self.options.get(t["id"],{}).get("reminder","") if t["due"]==day else "",
                             title=t["text"],status=status,page=self.names.get(t.get("page") or "@tasks","待办事项")))
        rows.sort(key=lambda r:r["clock"] or "99:99")
        return {**date_info(day,detail=True),"entries":rows}
