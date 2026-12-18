"""Qt-independent transactional store. The 2.x JSON is never modified."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import sqlite3

import journal
import productivity


def validate(raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid legacy document")
    data = deepcopy(raw)
    notes = data.get("notes", [])
    if not isinstance(notes, list):
        raise ValueError("Invalid notes")
    for row in notes:
        if not isinstance(row, dict) or not isinstance(row.get("text"), str):
            raise ValueError("Invalid note")
        row.setdefault("date", "")
        row.setdefault("time", "")
        row.setdefault("tags", [])
    doc = journal.document(journal.migrate(notes), data.get("tasks", []), data.get("pages", []))
    data.update(notes=doc["notes"], tasks=doc["tasks"], pages=doc.get("pages", []))
    for key in ("history", "pinned"):
        data.setdefault(key, [])
        if not isinstance(data[key], list) or not all(isinstance(x, str) for x in data[key]):
            raise ValueError("Invalid clipboard")
    data.setdefault("sync", {})
    data["task_options"] = productivity.options(data.get("task_options"))
    return data


class Store:
    def __init__(self, path, legacy):
        self.path = Path(path)
        legacy = Path(legacy)
        self.db = sqlite3.connect(self.path)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)")
            row = self.db.execute("SELECT body FROM state WHERE id=1").fetchone()
            if row:
                self.data = validate(json.loads(row[0]))
            else:
                candidates = [p for p in (legacy, legacy.with_name(legacy.name+".bak")) if p.exists()]
                for p in candidates:
                    try:
                        self.data = validate(json.loads(p.read_text(encoding="utf-8")))
                        break
                    except (OSError, ValueError, TypeError, KeyError):
                        continue
                else:
                    if candidates:
                        raise ValueError("Legacy data unreadable; no data overwritten")
                    self.data = validate({})
                self.commit(self.data)
        except BaseException:
            self.db.close()
            raise

    def commit(self, data):
        checked = validate(data)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO state VALUES (1, ?)", (json.dumps(checked, ensure_ascii=False),))
        self.data = checked

    def close(self):
        self.db.close()


class Workspace:
    def __init__(self, store):
        self.store = store
        self.histories = {}
        self.day = journal.today()
        self.page = ""
        self.kind = "notes"

    @property
    def data(self):
        return self.store.data

    def snapshot(self):
        return journal.document(self.data["notes"], self.data["tasks"], self.data["pages"])

    def pages(self):
        return [{"id":"", "kind":"notes", "title":"今日记录"},
                {"id":"@tasks", "kind":"tasks", "title":"待办事项"}] + deepcopy(self.data["pages"])

    def select(self, ident):
        if ident == "@tasks":
            self.page, self.kind = "", "tasks"
        elif not ident:
            self.page, self.kind = "", "notes"
        else:
            p = next(p for p in self.data["pages"] if p["id"] == ident)
            self.page, self.kind = ident, p["kind"]

    def new_page(self, kind, title):
        if kind not in ("notes", "tasks") or not title.strip():
            raise ValueError("请填写页面名称")
        data = deepcopy(self.data)
        p = dict(id=journal.identifier(), kind=kind, title=title.strip())
        data["pages"].append(p)
        self.store.commit(data)
        self.select(p["id"])

    def rows(self):
        return journal.page_rows(self.data[self.kind], {"id":self.page,"kind":self.kind}, self.day)

    def note_text(self):
        return journal.page_text(self.rows()) if self.kind=="notes" else ""

    def write(self, text):
        if self.kind != "notes":
            raise ValueError("Not a note page")
        old = self.rows()
        changed = journal.rewrite_page(old, text, {"id":self.page,"kind":"notes"}, self.day)
        if old == changed:
            return
        data = deepcopy(self.data)
        ids = {r["id"] for r in old}
        before = data["notes"]
        after = [r for r in before if r["id"] not in ids] + changed
        data["notes"] = after
        self.store.commit(data)
        self.histories.setdefault((self.page,self.day),journal.Changes()).remember(before, after, "编辑记录", self.day)

    def undo(self):
        data = deepcopy(self.data)
        changes = self.histories.get((self.page,self.day))
        if not changes: return
        title, _ = changes.undo(data["notes"])
        if title:
            self.store.commit(data)

    def save_task(self, ident, text, due, clock, lead):
        if self.kind != "tasks":
            raise ValueError("Not a task page")
        data = deepcopy(self.data)
        old = next((t for t in data["tasks"] if t["id"] == ident), None)
        if ident and old is None:
            raise ValueError("事项已不存在")
        task = journal.new_task(text, due)
        if old:
            task = dict(old, text=task["text"], due=task["due"])
        elif self.page:
            task["page"] = self.page
        opt = data["task_options"].get(task["id"], {})
        data["task_options"][task["id"]] = productivity.schedule_option(old or {}, opt, task["due"],
            opt.get("priority","普通"), clock, int(lead))
        if old:
            data["tasks"][data["tasks"].index(old)] = task
        else:
            data["tasks"].append(task)
        self.store.commit(data)

    def toggle_task(self, ident):
        data = deepcopy(self.data)
        task = next(t for t in data["tasks"] if t["id"] == ident)
        before = deepcopy(data["tasks"])
        task["completed"] = "" if task["completed"] else date.today().isoformat()
        productivity.advance_repeating(before, data["tasks"], data["task_options"])
        self.store.commit(data)

    def delete_task(self, ident):
        data = deepcopy(self.data)
        data["tasks"] = [t for t in data["tasks"] if t["id"] != ident]
        data["task_options"].pop(ident, None)
        self.store.commit(data)

    def apply_cloud(self, doc, sync_state):
        data = deepcopy(self.data)
        old = {t["id"]:t for t in data["tasks"]}
        for t in doc["tasks"]:
            opt = data["task_options"].get(t["id"])
            if opt and t["id"] in old and old[t["id"]]["due"] != t["due"]:
                data["task_options"][t["id"]] = productivity.reset_schedule(opt, t["due"])
        data.update(notes=doc["notes"], tasks=doc["tasks"], pages=doc.get("pages",[]), sync=sync_state)
        self.store.commit(data)
        if self.page and not any(p["id"] == self.page for p in self.data["pages"]):
            self.select("")
