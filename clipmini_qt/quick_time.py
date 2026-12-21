"""Conservative offline time recognition for the quick-entry field."""
from datetime import datetime,timedelta
import re

NUM=r"(?:[0-9]{1,4}|[一二两三四五六七八九十零〇]{1,3})"
DAY=r"今天|明天|后天|下周[一二三四五六日天]|周[一二三四五六日天]|\d{4}-\d{2}-\d{2}"
CLOCK=re.compile(fr"(?:(?P<day>{DAY})\s*)?(?P<period>凌晨|上午|早上|中午|下午|晚上)?\s*(?P<h>{NUM})(?:[:：](?P<m>\d{{2}})|点(?P<part>半|一刻|三刻|{NUM}分?)?)(?!\d)")
REL=re.compile(fr"(半|{NUM})(分钟|小时)后")
LEAD=re.compile(fr"提前({NUM})(分钟|小时)(?:提醒我|提醒)?")
DIGITS=dict(zip("零〇一二两三四五六七八九",[0,0,1,2,2,3,4,5,6,7,8,9]))

def number(s):
    if s.isdecimal():return int(s)
    if "十" in s:
        a,b=s.split("十")
        return (DIGITS[a] if a else 1)*10+(DIGITS[b] if b else 0)
    return int("".join(str(DIGITS[x]) for x in s))

def parse(text,now=None):
    if len(text)>500:return {}
    now=now or datetime.now()
    value=text.strip().removeprefix("提醒我").strip()
    try:
        rel=REL.match(value)
        if rel:
            if rel[1]=="半" and rel[2]!="小时":return {}
            minutes=30 if rel[1]=="半" else number(rel[1])*(60 if rel[2]=="小时" else 1)
            if not 0<minutes<=43200:return {}
            when=now+timedelta(minutes=minutes,microseconds=999999)
            rest=value[rel.end():]
        else:
            m=CLOCK.match(value)
            if not m:return {}
            day,period=m["day"],m["period"]
            if not (day or period or m["m"] or "提醒" in text):return {}
            hour=number(m["h"])
            part=m["m"] or m["part"] or "0"
            minute={"半":30,"一刻":15,"三刻":45}.get(part)
            if minute is None:minute=number(part.rstrip("分"))
            if period and not 1<=hour<=12:return {}
            if period in ("下午","晚上") and hour<12:hour+=12
            if period=="中午" and hour<=3:hour+=12
            if period in ("早上","凌晨","上午") and hour==12:hour=0
            when=now.replace(hour=hour,minute=minute,second=0,microsecond=0)
            if day and "周" in day:
                delta="一二三四五六日天".index(day[-1].replace("天","日"))-now.weekday()
                when+=timedelta(days=delta+7 if day.startswith("下") else delta%7)
            elif day and "-" in day:
                when=datetime.combine(datetime.fromisoformat(day).date(),when.time())
            else:
                when+=timedelta(days={"明天":1,"后天":2}.get(day,0))
                if not day and when<now:when+=timedelta(days=1)
            rest=value[m.end():]
        rest=rest.strip(" ，,：:")
        lead=0
        hint=LEAD.search(rest)
        if hint and (hint.start()==0 or hint.end()==len(rest)):
            lead=number(hint[1])*(60 if hint[2]=="小时" else 1)
            rest=(rest[:hint.start()]+rest[hint.end():]).strip(" ，,")
        title=re.sub(r"^提醒我?\s*","",rest).strip()
        if not title or lead>43200 or when<now or title.startswith("提前"):return {}
        return dict(text=title,due=str(when.date()),clock=when.strftime("%H:%M:%S" if when.second else "%H:%M"),lead=lead)
    except (KeyError,ValueError,OverflowError):return {}
