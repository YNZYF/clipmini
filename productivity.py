"""Local productivity data, reporting, and portable journal backups."""
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import os
import re
import tempfile
import journal
import calendar
import uuid
from copy import deepcopy

PRIORITIES = ("高", "普通", "低")
REPEATS = ("不重复", "每天", "工作日", "每周", "每月")


def snippets(rows):
    if not isinstance(rows, list):
        return []
    result, seen = [], set()
    for row in rows:
        if (isinstance(row, dict) and all(isinstance(row.get(k), str)
                for k in ("id", "title", "group", "text")) and row["id"]
                and row["title"].strip() and row["text"].strip() and row["id"] not in seen):
            result.append({k: row[k] for k in ("id", "title", "group", "text")})
            seen.add(row["id"])
    return result


def option(priority="普通", reminder="", delivered="", lead_minutes=0, snooze_until="",
           repeat="不重复", anchor=0, checklist=None):
    if priority not in PRIORITIES:
        raise ValueError("优先级不正确")
    if not isinstance(delivered, str):
        raise ValueError("提醒状态不正确")
    if reminder and not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?", reminder):
        raise ValueError("截止时间请填写 HH:MM 或 HH:MM:SS")
    if type(lead_minutes) is not int or not 0 <= lead_minutes <= 43200:
        raise ValueError("提前时间须为 0–43200 分钟（最多 30 天）")
    if snooze_until:
        try:
            when = datetime.fromisoformat(snooze_until)
            if when.tzinfo is not None or snooze_until not in (when.isoformat(timespec="minutes"),when.isoformat(timespec="seconds")):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("稍后提醒时间无效")
    result = dict(priority=priority, reminder=reminder, delivered=delivered)
    # Preserve compatibility with existing backups / older local preferences.
    if lead_minutes:
        result["lead_minutes"] = lead_minutes
    if snooze_until:
        result["snooze_until"] = snooze_until
    if repeat not in REPEATS:
        raise ValueError("循环规则无效")
    if type(anchor) is not int or not 0<=anchor<=31:
        raise ValueError("循环日期无效")
    if repeat!="不重复":
        result["repeat"]=repeat
    if repeat=="每月" and anchor:
        result["anchor"]=anchor
    if checklist:
        if not isinstance(checklist,list) or len(checklist)>100:
            raise ValueError("子任务最多 100 项")
        seen=set()
        result["checklist"]=[]
        for child in checklist:
            if (not isinstance(child,dict) or not isinstance(child.get("id"),str)
                    or not child["id"] or child["id"] in seen or not isinstance(child.get("text"),str)
                    or not child["text"].strip() or type(child.get("done")) is not bool):
                raise ValueError("子任务格式无效")
            seen.add(child["id"])
            result["checklist"].append({k:child[k] for k in ("id","text","done")})
    return result


def with_extras(base, old):
    for key in ("repeat","anchor","checklist"):
        if key in old:
            base[key]=deepcopy(old[key])
    return base


def options(raw):
    result = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            try:
                if isinstance(key, str) and isinstance(value, dict):
                    result[key] = option(value.get("priority", "普通"), value.get("reminder", ""),
                                         value.get("delivered", ""), value.get("lead_minutes", 0),
                                         value.get("snooze_until", ""), value.get("repeat","不重复"),
                                         value.get("anchor",0),value.get("checklist",[]))
            except (TypeError, ValueError):
                pass
    return result


def occurrence(task, opt):
    if not task.get("due") or not opt.get("reminder"):
        return ""
    try:
        when = datetime.fromisoformat(task["due"] + "T" + opt["reminder"])
        when -= timedelta(minutes=opt.get("lead_minutes", 0))
        return opt.get("snooze_until") or when.isoformat(timespec="seconds" if len(opt["reminder"])==8 else "minutes")
    except (TypeError, ValueError, OverflowError):
        return ""


def schedule_option(task, old, due, priority, clock, lead):
    value = option(priority, clock, lead_minutes=lead)
    if clock and not due:
        raise ValueError("请先填写截止日期")
    if due == task.get("due") and clock == old.get("reminder","") and lead == old.get("lead_minutes",0):
        value = option(priority, clock, old.get("delivered",""), lead, old.get("snooze_until",""))
    value=with_extras(value,old)
    if due!=task.get("due") and value.get("repeat")=="每月":
        value.pop("anchor",None)
        if due:
            value["anchor"]=date.fromisoformat(due).day
    return value


def reset_schedule(opt, due=""):
    value=with_extras(option(opt.get("priority","普通"),opt.get("reminder",""),
                             lead_minutes=opt.get("lead_minutes",0)),opt)
    if value.get("repeat")=="每月":
        value.pop("anchor",None)
        if due:
            value["anchor"]=date.fromisoformat(due).day
    return value


def configure_repeat(opt, repeat, due):
    if repeat not in REPEATS:
        raise ValueError("循环规则无效")
    if repeat!="不重复" and not due:
        raise ValueError("循环待办需要截止日期")
    result=deepcopy(opt)
    result.pop("repeat",None)
    result.pop("anchor",None)
    if repeat!="不重复":
        result["repeat"]=repeat
        if repeat=="每月":
            result["anchor"]=opt.get("anchor") or date.fromisoformat(due).day
    return result


def next_due(due, completed, repeat, anchor=0):
    start=date.fromisoformat(due)
    floor=max(start,date.fromisoformat(completed))
    if repeat=="每天":
        return (floor+timedelta(days=1)).isoformat()
    if repeat=="工作日":
        nxt=floor+timedelta(days=1)
        while nxt.weekday()>=5:
            nxt+=timedelta(days=1)
        return nxt.isoformat()
    if repeat=="每周":
        return (start+timedelta(days=7*((floor-start).days//7+1))).isoformat()
    if repeat=="每月":
        # Reuse the original anchor (e.g. Jan 31 → Feb 28 → Mar 31).
        month=max(start.year*12+start.month-1,floor.year*12+floor.month-1)
        while True:
            year,m=divmod(month,12)
            m+=1
            nxt=date(year,m,min(anchor or start.day,calendar.monthrange(year,m)[1]))
            if nxt>floor:
                return nxt.isoformat()
            month+=1
    return ""


def advance_repeating(before, tasks, prefs):
    """Generate at most one successor per newly completed occurrence.
    Original task remains a completed record. IDs are restart/undo safe.
    """
    old={t["id"]:t for t in before}
    ids={t["id"] for t in tasks}
    generated=[]
    for task in list(tasks):
        prior=old.get(task["id"])
        opt=prefs.get(task["id"],{})
        repeat=opt.get("repeat","不重复")
        if not prior or prior["completed"] or not task["completed"] or not task["due"] or repeat=="不重复":
            continue
        ident=uuid.uuid5(uuid.NAMESPACE_URL,"lenny-repeat:"+task["id"]).hex
        if ident in ids:
            continue
        try:
            due=next_due(task["due"],task["completed"],repeat,opt.get("anchor",0))
        except (ValueError,OverflowError):
            continue
        if not due:
            continue
        next_task=dict(task,id=ident,due=due,created=task["completed"],completed="")
        next_task.pop("position",None)
        next_opt=with_extras(option(opt.get("priority","普通"),opt.get("reminder",""),
                                     lead_minutes=opt.get("lead_minutes",0)),opt)
        if repeat=="每月":
            next_opt["anchor"]=opt.get("anchor") or date.fromisoformat(task["due"]).day
        for child in next_opt.get("checklist",[]):
            child["done"]=False
        # A previously undone occurrence may still have local metadata. Replace
        # only when regenerating its absent task, not when the task exists.
        prefs[ident]=next_opt
        generated.append(next_task)
        ids.add(ident)
    tasks.extend(generated)
    return generated


def checklist_status(opt):
    rows=opt.get("checklist",[])
    return sum(bool(r["done"]) for r in rows),len(rows)


def calendar_days(year, month, notes, tasks):
    """Calendar grid and date-indexed data (with adjacent-month days)."""
    grid=calendar.Calendar(firstweekday=0).monthdatescalendar(year,month)
    data={d.isoformat():{"notes":[],"tasks":[]} for week in grid for d in week}
    for n in notes:
        if n["date"] in data:
            data[n["date"]]["notes"].append(n)
    for t in tasks:
        if t["due"] in data:
            data[t["due"]]["tasks"].append(t)
    return grid,data


def snooze(opt, now, minutes, *, precise=False):
    # Round UP to the minute so a snooze is never shorter than requested.
    start=now.replace(second=0,microsecond=0)
    if now != start:
        start += timedelta(minutes=1)
    stamp=(start+timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M")
    if precise:
        stamp=(now+timedelta(minutes=minutes,microseconds=999999)).isoformat(timespec="seconds")
    return with_extras(option(opt.get("priority","普通"),opt.get("reminder",""),"",
                  opt.get("lead_minutes",0),stamp),opt)


def reminders(tasks, prefs, now):
    for task in tasks:
        opt = prefs.get(task["id"], {})
        if task["completed"]:
            continue
        stamp = occurrence(task,opt)
        if stamp and stamp <= now.isoformat(timespec="seconds") and opt.get("delivered") != stamp:
            yield task, stamp


def completed_for_report(tasks, records, start, end):
    def norm(text):
        return " ".join(text.split()).casefold()
    seen = {norm(n["text"]) for n in records if start <= n["date"] <= end}
    result = []
    for task in tasks:
        if task["completed"] and start <= task["completed"] <= end:
            key = norm(task["text"])
            if key not in seen:
                result.append(task)
                seen.add(key)
    return result


def payload(doc, library, prefs):
    return {"format": "lenny-backup-1", "journal": journal.document(
        doc["notes"], doc["tasks"], doc.get("pages", [])),
        "snippets": snippets(library), "task_options": options(prefs)}


def read_backup(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("format") != "lenny-backup-1":
        raise ValueError("不是 Lenny 备份")
    doc = raw["journal"]
    result = payload(doc, raw["snippets"], raw["task_options"])
    if result["snippets"] != raw["snippets"] or result["task_options"] != raw["task_options"]:
        raise ValueError("备份内容不完整")
    for row in result["journal"]["notes"]:
        date.fromisoformat(row["date"])
    return result


def merge_missing(current, backup):
    merged = {}
    for key in ("pages", "notes", "tasks"):
        rows = current["journal"].get(key, [])
        ids = {r["id"] for r in rows}
        merged[key] = rows + [r for r in backup["journal"].get(key, []) if r["id"] not in ids]
    rows = current["snippets"]
    ids = {r["id"] for r in rows}
    library = rows + [r for r in backup["snippets"] if r["id"] not in ids]
    prefs = {**backup["task_options"], **current["task_options"]}
    return payload(merged, library, prefs)


def write_backup(folder, data, now=None, manual=False):
    now = now or datetime.now()
    folder = Path(folder)
    if folder.is_symlink():
        raise OSError("备份目录不能是链接")
    folder.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y-%m-%d-%H%M%S-%f") if manual else now.strftime("%Y-%m-%d")
    path = folder / f"lenny-{stamp}.json"
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".backup-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    # Keep 30 daily snapshots. Explicit / pre-restore backups are never expired.
    daily = sorted((p for p in folder.iterdir() if not p.is_symlink() and p.is_file()
                    and re.fullmatch(r"lenny-\d{4}-\d{2}-\d{2}\.json", p.name)), reverse=True)
    for old in daily[30:]:
        try:
            old.unlink()
        except OSError:
            pass
    return path


class CaptureGate:
    """Ignore the clipboard left behind before startup/resume, using Windows sequence."""
    def __init__(self, paused, seq):
        self.paused = bool(paused)
        self.baseline = seq or None

    def set_paused(self, paused, seq):
        self.paused = bool(paused)
        self.baseline = seq or None

    def allows(self, seq):
        if self.paused:
            return False
        if self.baseline is not None:
            if seq == self.baseline or not seq:
                return False
            self.baseline = None
        return True
