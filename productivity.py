"""Local productivity data, reporting, and portable journal backups."""
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import os
import re
import tempfile
import journal

PRIORITIES = ("高", "普通", "低")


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


def option(priority="普通", reminder="", delivered="", lead_minutes=0, snooze_until=""):
    if priority not in PRIORITIES:
        raise ValueError("优先级不正确")
    if not isinstance(delivered, str):
        raise ValueError("提醒状态不正确")
    if reminder and not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", reminder):
        raise ValueError("截止时间请填写 HH:MM（24 小时制）")
    if type(lead_minutes) is not int or not 0 <= lead_minutes <= 43200:
        raise ValueError("提前时间须为 0–43200 分钟（最多 30 天）")
    if snooze_until:
        try:
            when = datetime.fromisoformat(snooze_until)
            if when.tzinfo is not None or when.strftime("%Y-%m-%dT%H:%M") != snooze_until:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("稍后提醒时间无效")
    result = dict(priority=priority, reminder=reminder, delivered=delivered)
    # Preserve compatibility with existing backups / older local preferences.
    if lead_minutes:
        result["lead_minutes"] = lead_minutes
    if snooze_until:
        result["snooze_until"] = snooze_until
    return result


def options(raw):
    result = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            try:
                if isinstance(key, str) and isinstance(value, dict):
                    result[key] = option(value.get("priority", "普通"), value.get("reminder", ""),
                                         value.get("delivered", ""), value.get("lead_minutes", 0),
                                         value.get("snooze_until", ""))
            except (TypeError, ValueError):
                pass
    return result


def occurrence(task, opt):
    if not task.get("due") or not opt.get("reminder"):
        return ""
    try:
        when = datetime.fromisoformat(task["due"] + "T" + opt["reminder"])
        when -= timedelta(minutes=opt.get("lead_minutes", 0))
        return opt.get("snooze_until") or when.strftime("%Y-%m-%dT%H:%M")
    except (TypeError, ValueError, OverflowError):
        return ""


def schedule_option(task, old, due, priority, clock, lead):
    value = option(priority, clock, lead_minutes=lead)
    if clock and not due:
        raise ValueError("请先填写截止日期")
    if due == task.get("due") and clock == old.get("reminder","") and lead == old.get("lead_minutes",0):
        value = option(priority, clock, old.get("delivered",""), lead, old.get("snooze_until",""))
    return value


def snooze(opt, now, minutes):
    # Round UP to the minute so a snooze is never shorter than requested.
    start=now.replace(second=0,microsecond=0)
    if now != start:
        start += timedelta(minutes=1)
    stamp=(start+timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M")
    return option(opt.get("priority","普通"),opt.get("reminder",""),"",
                  opt.get("lead_minutes",0),stamp)


def reminders(tasks, prefs, now):
    for task in tasks:
        opt = prefs.get(task["id"], {})
        if task["completed"]:
            continue
        stamp = occurrence(task,opt)
        if stamp and stamp <= now.strftime("%Y-%m-%dT%H:%M") and opt.get("delivered") != stamp:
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
