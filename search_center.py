"""Local search across records, tasks and clipboard."""
from dataclasses import dataclass
from datetime import date, timedelta

CATEGORIES = ("全部", "文字", "图片", "链接", "收藏")


def clip_kind(text):
    if text.startswith("[图片] "):
        return "图片"
    if text.lstrip()[:8].lower().startswith(("https://","http://")):
        return "链接"
    return "文字"


def matches_clip(text, pinned, category, query, tags=()):
    return (category=="全部" or category=="收藏" and pinned or clip_kind(text)==category) and all(
        part.casefold() in (text+" "+" ".join(tags)).casefold() for part in query.split())


@dataclass(frozen=True)
class Result:
    kind: str
    title: str
    detail: str
    value: object
    preview: str = ""


def excerpt(value,query="",limit=144):
    """Short plain text around an actual match; full content remains local."""
    text=value or ""
    terms=[t for t in query.casefold().split() if t not in ("今天","昨天","本周")]
    folded=text.casefold() if terms else ""
    positions=[p for term in terms if (p:=folded.find(term))>=0]
    start=max(0,min(positions)-max(12,limit//3)) if positions else 0
    start=min(start,max(0,len(text)-limit))
    end=min(len(text),start+limit)
    result=" ".join(text[start:end].split())
    return ("…" if start else "")+result+("…" if end<len(text) else "")


def search(query, notes, tasks, clips, tags_for, limit=200, pages=(), snippets=(), kind=""):
    day=date.today()
    terms=query.casefold().split()
    dates=set()
    for token,when in (("今天",day),("昨天",day-timedelta(days=1))):
        if token in terms:
            dates.add(when.isoformat())
            terms.remove(token)
    if "本周" in terms:
        terms.remove("本周")
        dates.update((day-timedelta(days=i)).isoformat() for i in range(day.weekday()+1))
    page_names={p["id"]:p["title"] for p in pages}
    def match(value, when=""):
        if dates and when not in dates:return False
        if not terms:return True
        folded=value.casefold()
        return all(t in folded for t in terms)
    result=[]
    for n in sorted(notes,key=lambda n:(n["date"],n["time"]),reverse=True) if kind in ("","记录") else ():
        tags=" ".join("#"+t for t in n["tags"])
        page=page_names.get(n.get("page",""),"今日记录")
        detail=f'{n["date"]}  {page}  {tags}'
        if match(n["text"]+" "+detail,n["date"]):
            result.append(Result("记录",n["text"],detail,n["id"]))
            if limit>=0 and len(result)>=limit:return result[:limit]
    for t in tasks if kind in ("","待办") else ():
        detail=(("已完成  " + t["completed"]) if t["completed"] else ("待处理  "+ t["due"]))
        if match(t["text"]+" "+detail+" "+page_names.get(t.get("page",""),""), t["completed"] or t["created"]):
            result.append(Result("待办",t["text"],detail,t["id"]))
            if limit>=0 and len(result)>=limit:return result[:limit]
    for item in snippets if kind in ("","常用") else ():
        detail = item["group"] or "未分类"
        if match(item["title"]+" "+item["text"]+" "+detail):
            result.append(Result("常用",item["title"],detail,item["id"],excerpt(item["text"],query,112)))
            if limit>=0 and len(result)>=limit:return result[:limit]
    for text,pinned in clips if kind in ("","剪贴板") else ():
        detail=("收藏  " if pinned else "")+clip_kind(text)+" "+" ".join("#"+t for t in tags_for(text))
        if match(text+" "+detail):
            result.append(Result("剪贴板",text,detail,text))
            if limit>=0 and len(result)>=limit:return result[:limit]
    return result[:limit]
