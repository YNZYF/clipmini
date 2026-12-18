"""Journal records, tasks, and reversible changes independent of Tk."""
from copy import deepcopy
from datetime import date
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
        return not t["completed"] and (mode != "今天" or bool(t["due"] and t["due"] <= day))
    return sorted(filter(visible, rows), key=lambda t: (t["due"] or "9999-12-31", t["created"]))


def check_task(task):
    if not isinstance(task, dict) or not all(isinstance(task.get(k), str)
            for k in ("id", "text", "created", "completed", "due")):
        raise ValueError("待办格式不完整")
    for key in ("created", "completed", "due"):
        parse_due(task[key])
    return {k: task[k] for k in ("id", "text", "created", "completed", "due")}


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


def document(notes, tasks):
    # Positive allowlist on each side of the wire. No clipboard or settings here.
    result = {"notes": [], "tasks": []}
    for row in notes:
        if not all(isinstance(row.get(k), str) for k in ("id", "date", "time", "text")):
            raise ValueError("记录格式错误")
        if not isinstance(row["tags"], list) or not all(isinstance(t, str) for t in row["tags"]):
            raise ValueError("标签格式错误")
        result["notes"].append({k: deepcopy(row[k]) for k in ("id", "date", "time", "text", "tags")})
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
    for kind in ("notes", "tasks"):
        old = base.get(kind, {})
        left = {r["id"]: r for r in local[kind]}
        right = {r["id"]: r for r in remote[kind]}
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
    return result, conflicts
