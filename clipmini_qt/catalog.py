"""Local cross-module lookup. Never add private keys, paths or links to the sync document."""
from datetime import date, datetime, timedelta
from hashlib import sha256
from itertools import zip_longest
import re
import search_center

PAPERS = ("灵机一动", "备忘录")
JOURNAL = {"记录": "notes", "待办": "tasks"}


def ident(kind, key):
    # A link to an expired clip must not keep its text alive.
    if kind == "剪贴板":
        key = sha256(key.encode()).hexdigest()
    return [kind, key]


def paper_text(row):
    return "\n".join(dict.fromkeys(s for s in [row["title"], row["body"],
                    *(a.get("url", "") for a in row["links"])] if s))


def stamp(text):
    m = re.search(r"(\d{4})[-/]?(\d{2})[-/]?(\d{2})", text)
    return "-".join(m.groups()) if m else ""


def excerpt(value, terms):
    text = " ".join(value.split())
    positions = [text.casefold().find(t) for t in terms]
    start = max(0, min((p for p in positions if p >= 0), default=0) - 18)
    return ("…" if start else "") + text[start:start+96] + ("…" if len(text)>start+96 else "")


def lookup(tools, query, scope="全部", linked=None):
    data, host = tools.data, tools.host
    terms = query.casefold().split()
    days = set()
    now = date.today()
    for token, offsets in [("今天",[0]), ("昨天",[1]), ("本周",range(now.weekday()+1))]:
        if token in terms:
            terms.remove(token)
            days.update((now-timedelta(days=i)).isoformat() for i in offsets)
    targets = set()
    if linked:
        for a,b in data.get("content_links", []):
            if linked in (a,b):
                targets.add(tuple(a if b==linked else b))
        if linked[0]=="记录":
            for a,b in data.get("note_links",[]):
                if linked[1] in (a,b):
                    targets.add(("记录",a if b==linked[1] else b))
        if not targets:
            return []
    buckets = {}
    def wanted(kind):
        return (scope=="全部" or scope==kind) and (not linked or any(t[0]==kind for t in targets))
    def add(kind, key, title, detail, day="", more="", image=False):
        if days and day not in days:return
        if linked and tuple(ident(kind,key)) not in targets:return
        value = " ".join((title,detail,more,kind)).casefold()
        if not all(t in value for t in terms):return
        if more and terms and any(t in more.casefold() for t in terms):
            detail=excerpt(more,terms)+"   ·   "+detail
        buckets.setdefault(kind,[]).append(dict(kind=kind,value=key,title=title,detail=detail,
            image=bool(image),sortKey=tools.layoutId(kind+"|"+key)))
    pages = {p["id"]:p["title"] for p in data["pages"]}
    for kind, field in JOURNAL.items():
        if not wanted(kind):continue
        rows = data[field]
        if field=="notes":
            rows = sorted(rows,key=lambda n:(n["date"],n["time"]),reverse=True)
        for r in rows:
            page = pages.get(r.get("page",""),"今日记录" if field=="notes" else "待办事项")
            if field=="notes":
                day=r["date"]
                detail=day+"  "+page+"  "+" ".join("#"+tag for tag in r["tags"])
            else:
                day=stamp(r["completed"] or r["due"] or r["created"])
                detail=("已完成  "+r["completed"] if r["completed"] else "待处理  "+r["due"])+"  "+page
            add(kind,r["id"],r["text"],detail,day)
    if any(wanted(k) for k in PAPERS):
        for r in host.notebook.rows:
            kind=PAPERS[int(bool(r["book"]))]
            if r["trash"] or not wanted(kind):continue
            day=datetime.fromtimestamp(r["stamp"]/1000).date().isoformat()
            label=" · ".join(filter(None,[day,r["group"],r["tags"],r["kind"]]))
            extra=" ".join([r["body"]]+[a.get("name","")+" "+a.get("url","") for a in r["links"]])
            add(kind,r["uid"],r["title"] or excerpt(r["body"],terms) or "未命名",label,day,extra)
    if wanted("记忆窗格"):
        for r in host.memory.entries:
            add("记忆窗格",r["uid"],r["text"],r["date"]+(" · 图片" if r["picture"] else " · 文字"),
                stamp(r["date"]),image=r["picture"])
    if wanted("常用"):
        for r in tools.snippets:
            add("常用",r["id"],r["title"],r["group"] or "常用语",more=r["text"])
    if wanted("桌面贴签"):
        for r in host.desktopPins.cards:
            if r["kind"] not in ("text","zone"):continue
            add("桌面贴签",r["id"],r.get("text") or "桌面分区",
                "桌面分区" if r["kind"]=="zone" else "文字贴签",more=" ".join(map(str,r.get("links",[]))))
    if wanted("剪贴板"):
        for field in ("pinned","history"):
            for text in data[field]:
                t=search_center.clip_kind(text)
                label=("置顶 · " if field=="pinned" else "")+t+"  "
                tags=data.get("clip_tags",{}).get(text,[])
                add("剪贴板",text,text,label+" ".join("#"+v for v in tags),
                    stamp(text) if t=="图片" else "",image=t=="图片")
    # Interleave kinds so hundreds of journal matches cannot hide a memo.
    return [row for batch in zip_longest(*buckets.values()) for row in batch if row]


def connect(data, a, b):
    pairs=data.setdefault("content_links",[])
    if a!=b and [a,b] not in pairs and [b,a] not in pairs:
        pairs.append([a,b])


def destination(tools, kind, key, field):
    space=tools.space
    if kind in JOURNAL:
        row=next((r for r in tools.data[JOURNAL[kind]] if r["id"]==key),None)
        if not row:raise ValueError("来源已移除")
        space=tools.data.get("page_spaces",{}).get(row.get("page",""),"")
    if not space:return ""
    return next(p["id"] for p in tools.data["pages"] if p["kind"]==field and
                tools.data["page_spaces"].get(p["id"])==space)

