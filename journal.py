"""Journal records, tasks, and reversible changes independent of Tk."""
from copy import deepcopy
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
import hashlib
import json
import uuid


def today():
    return date.today().isoformat()


def identifier():
    return uuid.uuid4().hex


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def migrate(rows):
    """Assign repeatable IDs to old records, including duplicate lines."""
    seen, counts = set(), {}
    for row in rows:
        if not row.get("id") or row["id"] in seen:
            key = digest(row)
            counts[key] = counts.get(key, 0) + 1
            row["id"] = uuid.uuid5(uuid.NAMESPACE_URL, f"clipmini/{key}/{counts[key]}").hex
        seen.add(row["id"])
    return rows


def new_task(text, due=""):
    if not text.strip():
        raise ValueError("请输入事项")
    return dict(id=identifier(), text=text.strip(), due=parse_due(due),
                created=today(), completed="")


def parse_due(value):
    return date.fromisoformat(value.strip()).isoformat() if value.strip() else ""


def task_list(rows, mode, day):
    def visible(t):
        if mode == "已完成":
            return bool(t["completed"])
        if t["completed"]:
            return False
        if mode == "今天":
            return bool(t["due"] and t["due"] <= day)
        if mode == "未来7天":
            return bool(t["due"] and day < t["due"] <= (date.fromisoformat(day)+timedelta(days=7)).isoformat())
        if mode == "未排期":
            return not t["due"]
        return True
    return sorted(filter(visible, rows), key=lambda t: (t["due"] or "9999-12-31", t["created"]))


def check_task(task):
    if not isinstance(task, dict) or not all(isinstance(task.get(k), str)
            for k in ("id", "text", "created", "completed", "due")):
        raise ValueError("待办格式不完整")
    for key in ("created", "completed", "due"):
        parse_due(task[key])
    return {**{k: task[k] for k in ("id", "text", "created", "completed", "due")},
            **page_fields(task)}


def page_fields(row):
    result = {}
    if isinstance(row.get("page"), str) and row["page"]:
        result["page"] = row["page"]
    if type(row.get("position")) is int:
        result["position"] = row["position"]
    return result


def check_pages(pages):
    if not isinstance(pages, list):
        raise ValueError("页面格式错误")
    result, seen = [], set()
    for page in pages:
        if (not isinstance(page, dict) or page.get("kind") not in ("notes", "tasks")
                or not isinstance(page.get("id"), str) or not page["id"]
                or page["id"] in seen or not isinstance(page.get("title"), str)):
            raise ValueError("页面格式错误")
        seen.add(page["id"])
        result.append({k: page[k] for k in ("id", "kind", "title")})
    return result


def page_rows(rows, page, day):
    chosen = [r for r in rows if r.get("page", "") == page["id"]
              and (page["kind"] == "tasks" or r["date"] == day)]
    if page["kind"] == "notes":
        chosen.sort(key=lambda r: r["time"])
    return sorted(chosen, key=lambda r: r.get("position", float("inf")))


def page_text(rows):
    return "\n".join(row["text"] for row in rows)


def page_lines(rows):
    line = 1
    for row in rows:
        yield line + len(row["text"]) - len(row["text"].lstrip("\n")), row
        line += row["text"].count("\n") + 1


def rewrite_page(old, text, page, day):
    """Match unchanged lines first so deleting one line never shifts all later metadata."""
    if text == page_text(old):
        return old
    # Attach spacing to real entries. Empty lines never create empty tasks.
    values, blanks = [], ""
    for line in text.split("\n"):
        if line:
            values.append(blanks + line)
            blanks = ""
        else:
            blanks += "\n"
    if values and blanks:
        values[-1] += blanks
    if not text.strip():
        return []
    # Group intact multiline entries from older main-window edits.
    grouped, i = [], 0
    multi = {}
    for row in old:
        parts = row["text"].strip("\n").split("\n")
        if len(parts) > 1:
            multi.setdefault(parts[0], []).append(parts)
    while i < len(values):
        size = 1
        for parts in multi.get(values[i].strip("\n"), []):
            if [v.strip("\n") for v in values[i:i+len(parts)]] == parts:
                size = len(parts)
                break
        grouped.append("\n".join(values[i:i+size]))
        i += size
    values = grouped
    diff = SequenceMatcher(None, [r["text"].strip("\n") for r in old],
                           [v.strip("\n") for v in values], autojunk=False)
    result = []
    for op, a, b, c, d in diff.get_opcodes():
        for i in range(c, d):
            if a+i-c < b:
                row = dict(old[a+i-c], text=values[i])
            else:
                if page["kind"] == "tasks":
                    row = dict(id=identifier(), created=day, completed="", due="", text=values[i])
                else:
                    row = dict(id=identifier(), date=day, time=datetime.now().strftime("%H:%M"),
                               text=values[i], tags=[])
                if page["id"]:
                    row["page"] = page["id"]
            result.append(row)
    # Leave existing rows alone for ordinary edits. Record explicit order for insertions.
    if [r["id"] for r in result] != [r["id"] for r in old]:
        for i, row in enumerate(result):
            row["position"] = i
    return result


class Changes:
    """Only touch the affected IDs. A remotely modified row cannot be undone blindly."""
    def __init__(self, limit=30):
        self.stack = []
        self.limit = limit

    def remember(self, before, after, title, day=""):
        old = {r["id"]: (i, r) for i, r in enumerate(before)}
        new = {r["id"]: r for r in after}
        keys = {k for k in old.keys() | new.keys() if old.get(k, (0, None))[1] != new.get(k)}
        if not keys:
            return
        self.stack.append((title, day, deepcopy([v for k, v in old.items() if k in keys]),
                           {k: digest(new.get(k)) for k in keys}))
        del self.stack[:-self.limit]

    def undo(self, rows):
        if not self.stack:
            return "", ""
        title, day, old, expected = self.stack.pop()
        current = {r["id"]: r for r in rows}
        if any(digest(current.get(k)) != h for k, h in expected.items()):
            raise ValueError("云端已修改相关内容，已跳过这次撤回")
        rows[:] = [r for r in rows if r["id"] not in expected]
        for index, item in old:
            rows.insert(index, item)
        return title, day


def document(notes, tasks, pages=None):
    # Positive allowlist on each side of the wire. No clipboard or settings here.
    result = {"notes": [], "tasks": []}
    for row in notes:
        if not all(isinstance(row.get(k), str) for k in ("id", "date", "time", "text")):
            raise ValueError("记录格式错误")
        if not isinstance(row["tags"], list) or not all(isinstance(t, str) for t in row["tags"]):
            raise ValueError("标签格式错误")
        result["notes"].append({**{k:row[k] for k in ("id","date","time","text")}, "tags":list(row["tags"])})
        result["notes"][-1].update(page_fields(row))
    if pages is not None:
        checked = check_pages(pages)
        if checked:
            result["pages"] = checked
    result["tasks"] = [check_task(t) for t in tasks]
    for rows in result.values():
        if len({r["id"] for r in rows}) != len(rows) or any(not r["id"] for r in rows):
            raise ValueError("记录标识异常")
    return result


def fingerprints(doc):
    return {kind: {row["id"]: digest(row) for row in rows} for kind, rows in doc.items()}


def merge(base, local, remote):
    """Three-way merge by ID. Keep both edits and prefer edits over concurrent deletion."""
    result = {}
    conflicts = 0
    for kind in ("notes", "tasks", "pages"):
        old = base.get(kind, {})
        left = {r["id"]: r for r in local.get(kind, [])}
        right = {r["id"]: r for r in remote.get(kind, [])}
        result[kind] = rows = []
        for key in dict.fromkeys([*right, *left]):
            a, b = left.get(key), right.get(key)
            if a == b or old.get(key) == (digest(a) if a else None):
                chosen = b
            elif old.get(key) == (digest(b) if b else None):
                chosen = a
            else:
                conflicts += 1
                chosen = a or b
                if a and b:
                    # Repeatable ID makes retries safe after a lost response.
                    copy_id = uuid.uuid5(uuid.NAMESPACE_URL, key + digest(a)).hex
                    if copy_id not in right and copy_id not in left:
                        rows.append(dict(a, id=copy_id))
                    chosen = b
            if chosen is not None:
                rows.append(chosen)
    if not result["pages"]:
        del result["pages"]
    return result, conflicts
