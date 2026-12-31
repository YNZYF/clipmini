"""Qt-independent transactional store. The 2.x JSON is never modified."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import sqlite3
import time

import journal
import productivity


def validate(raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid legacy document")
    # Journal normalization already constructs independent rows. Avoid
    # copying every historical document twice before validating it.
    data = deepcopy({k:v for k,v in raw.items() if k not in ("notes","tasks","pages")})
    notes = raw.get("notes", [])
    if not isinstance(notes, list):
        raise ValueError("Invalid notes")
    isolated=[]
    for item in notes:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            raise ValueError("Invalid note")
        row=dict(item)
        row.setdefault("date", "")
        row.setdefault("time", "")
        row.setdefault("tags", [])
        isolated.append(row)
    doc = journal.document(journal.migrate(isolated), raw.get("tasks", []), raw.get("pages", []))
    data.update(notes=doc["notes"], tasks=doc["tasks"], pages=doc.get("pages", []))
    for key in ("history", "pinned"):
        data.setdefault(key, [])
        if not isinstance(data[key], list) or not all(isinstance(x, str) for x in data[key]):
            raise ValueError("Invalid clipboard")
    data.setdefault("sync", {})
    if "note_links" in data:
        ids={n["id"] for n in data["notes"]}
        links=data["note_links"]
        data["note_links"]=[pair for pair in links if isinstance(pair,list) and len(pair)==2
                            and all(isinstance(k,str) and k in ids for k in pair)] if isinstance(links,list) else []
    data["task_options"] = productivity.options(data.get("task_options"))
    floating=data.get("floating")
    # Former mode 2 was only a standard floating window that suppresses
    # auto-collapse. Preserve its effective fixed-window behavior and every
    # other setting; timer plans/statistics live in their original tables.
    if isinstance(floating,dict) and floating.get("display_mode")==2:
        floating["display_mode"]=0
        floating["pinned"]=True
    return data


class Store:
    def __init__(self, path, legacy):
        self.journal_revision = 0
        self.review_revision = 0
        self.path = Path(path)
        legacy = Path(legacy)
        self.db = sqlite3.connect(self.path)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS local_draft (page TEXT PRIMARY KEY, body TEXT NOT NULL)")
            self.db.execute("""CREATE TABLE IF NOT EXISTS recovery(
                id INTEGER PRIMARY KEY AUTOINCREMENT, stamp INTEGER, page TEXT,
                day TEXT, kind TEXT, body TEXT)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS recovery_age ON recovery(stamp)")
            self.db.execute("CREATE INDEX IF NOT EXISTS recovery_lookup ON recovery(page,day,stamp)")
            with self.db:self.prune()
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError("Unsupported database version")
            if version == 1:
                fields = {k:json.loads(v) for k,v in self.db.execute("SELECT name,body FROM fields")}
                if not {"notes","tasks","pages","history","pinned"}.issubset(fields):
                    raise ValueError("Incomplete database")
                self.data = validate(fields)
                old_floating=fields.get("floating")
                if isinstance(old_floating,dict) and old_floating.get("display_mode")==2:
                    fixed=self.data["floating"]
                    with self.db:
                        self.db.execute("UPDATE fields SET body=? WHERE name='floating'",(json.dumps(fixed,ensure_ascii=False),))
                    fields["floating"]=fixed
                self._persisted = deepcopy(fields)
                return
            old = self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='state'").fetchone()
            row = self.db.execute("SELECT body FROM state WHERE id=1").fetchone() if old else None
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
            # All schema changes, including retirement of the monolithic row, commit together.
            # A read-only view prevents an older preview from opening an empty profile.
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("CREATE TABLE fields(name TEXT PRIMARY KEY, body TEXT NOT NULL)")
                self.db.executemany("INSERT INTO fields VALUES (?,?)",
                    [(k,json.dumps(v,ensure_ascii=False)) for k,v in self.data.items()])
                self.db.execute("DROP TABLE IF EXISTS state")
                self.db.execute("CREATE VIEW state AS SELECT 1 AS id, json_group_object(name,json(body)) AS body FROM fields")
                self.db.execute("PRAGMA user_version=1")
            self._persisted = deepcopy(self.data)
        except BaseException:
            self.db.close()
            raise

    def prune(self):
        self.db.execute("DELETE FROM recovery WHERE stamp<? OR id IN (SELECT id FROM recovery ORDER BY id DESC LIMIT -1 OFFSET 300)",
                        (int(time.time())-30*86400,))

    def archive(self, data):
        before=self._persisted
        now=int(time.time())
        def save(page,day,kind,content):
            self.db.execute("INSERT INTO recovery(stamp,page,day,kind,body) VALUES(?,?,?,?,?)",
                            (now,page,day,kind,json.dumps(content,ensure_ascii=False)))
        if before.get("notes")!=data["notes"]:
            def groups(rows):
                result={}
                for row in rows:
                    result.setdefault((row.get("page",""),row["date"]),[]).append(row)
                return result
            new=groups(data["notes"])
            for (page,day),rows in groups(before.get("notes",[])).items():
                after=new.get((page,day),[])
                if rows==after:continue
                shortened=sum(len(n["text"]) for n in after)<sum(len(n["text"]) for n in rows)
                if not shortened and len(after)>=len(rows) and self.db.execute(
                    "SELECT 1 FROM recovery WHERE page=? AND day=? AND stamp>? LIMIT 1",
                    (page,day,now-60)).fetchone():continue
                save(page,day,"记录版本" if after else "已清空记录",rows)
        if before.get("tasks")!=data["tasks"]:
            ids={t["id"] for t in data["tasks"]}
            for task in before.get("tasks",[]):
                if task["id"] not in ids:
                    save(task.get("page",""),task["due"],"已删除待办",
                         [task,before.get("task_options",{}).get(task["id"],{})])
        self.prune()

    def commit(self, data):
        checked = validate(data)
        with self.db:
            if checked["notes"]!=self._persisted.get("notes") or checked["tasks"]!=self._persisted.get("tasks"):
                self.archive(checked)
            dirty = [(k,json.dumps(v,ensure_ascii=False)) for k,v in checked.items()
                     if k not in self._persisted or v != self._persisted[k]]
            self.db.executemany("INSERT OR REPLACE INTO fields VALUES (?,?)", dirty)
            self.db.executemany("DELETE FROM fields WHERE name=?",
                                [(k,) for k in self._persisted.keys()-checked.keys()])
        # Keep isolated copies only for fields that actually changed.
        for k in self._persisted.keys()-checked.keys():del self._persisted[k]
        for k,_ in dirty:
            # These row shapes are canonical after validate(): immutable
            # scalars and, for notes only, an independently copied tag list.
            if k=="notes":self._persisted[k]=[dict(r,tags=list(r["tags"])) for r in checked[k]]
            elif k in ("tasks","pages"):self._persisted[k]=[dict(r) for r in checked[k]]
            else:self._persisted[k]=deepcopy(checked[k])
        if any(k in ("notes","tasks","pages") for k,_ in dirty):self.journal_revision+=1
        if any(k in ("notes","tasks","pages","task_options") for k,_ in dirty):self.review_revision+=1
        self.data = checked

    def capture(self,text,auto_tags=()):
        """The clipboard changes independently of the journal and sync baseline."""
        if not isinstance(text,str) or not text.strip() or len(text)>2_000_000:raise ValueError
        pinned,history=self.data["pinned"],self.data["history"]
        update={}
        if text not in pinned and history[:1]!=[text]:
            update["history"]=[text]+[v for v in history if v!=text][:199]
        tags=self.data.get("clip_tags")
        if tags or auto_tags:
            tags=tags or {}
            kept=set(pinned+update.get("history",history))
            filtered={k:v for k,v in tags.items() if k in kept}
            if auto_tags:filtered[text]=list(dict.fromkeys(tags.get(text,[])+list(auto_tags)))
            if filtered!=tags:update["clip_tags"]=filtered
        if not update:return False
        encoded=[(k,json.dumps(v,ensure_ascii=False)) for k,v in update.items()]
        with self.db:self.db.executemany("INSERT OR REPLACE INTO fields VALUES (?,?)",encoded)
        self.data={**self.data,**update}
        self._persisted.update(deepcopy(update))
        return True

    def save_conversion_history(self, rows):
        """A completed local conversion changes only its bounded history field.

        Preserve the current journal, clipboard and sync baseline without
        serializing and validating the unrelated large document again on the
        GUI thread. Keep the same SQLite durability and atomic failure behavior.
        """
        if not isinstance(rows,list) or len(rows)>100 or not all(
                isinstance(r,dict) and isinstance(r.get("name"),str) for r in rows):
            raise ValueError("Invalid conversion history")
        checked=deepcopy(rows)
        if checked==self.data.get("conversion_history"):return
        body=json.dumps(checked,ensure_ascii=False)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO fields VALUES (?,?)",("conversion_history",body))
        self.data={**self.data,"conversion_history":checked}
        self._persisted["conversion_history"]=deepcopy(checked)

    def read_draft(self, page):
        row = self.db.execute("SELECT body FROM local_draft WHERE page=?", (page,)).fetchone()
        return json.loads(row[0]) if row else {}

    def save_drafts(self, drafts):
        with self.db:
            for page, value in drafts.items():
                if value:
                    self.db.execute("INSERT OR REPLACE INTO local_draft VALUES (?,?)",
                                    (page, json.dumps(value, ensure_ascii=False)))
                else:
                    self.db.execute("DELETE FROM local_draft WHERE page=?", (page,))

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
        space=data.get("page_spaces",{}).get(self.page)
        if space:data["page_spaces"][p["id"]]=space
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
        # rewrite_page produces new rows; commit isolates the final data.
        # Unchanged journal/settings/clipboard fields need no pre-copy.
        data = dict(self.data)
        ids = {r["id"] for r in old}
        before = data["notes"]
        after = [r for r in before if r["id"] not in ids] + changed
        data["notes"] = after
        self.store.commit(data)
        # Keep per-day undo stacks bounded across long-running sessions.
        key=(self.page,self.day)
        changes=self.histories.pop(key,None) or journal.Changes()
        changes.remember(before,after,"编辑记录",self.day)
        self.histories[key]=changes
        if len(self.histories)>32:del self.histories[next(iter(self.histories))]

    def undo(self):
        data = deepcopy(self.data)
        changes = self.histories.get((self.page,self.day))
        if not changes: return
        pending=changes.stack[-1] if changes.stack else None
        title, _ = changes.undo(data["notes"])
        if title:
            try:self.store.commit(data)
            except Exception:
                changes.stack.append(pending)
                raise

    def save_task(self, ident, text, due, clock, lead):
        if self.kind != "tasks":
            raise ValueError("Not a task page")
        data = dict(self.data,tasks=list(self.data["tasks"]),task_options=dict(self.data["task_options"]))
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
        before=self.data["tasks"]
        data=dict(self.data,tasks=list(before),task_options=dict(self.data["task_options"]))
        pos=next(i for i,t in enumerate(data["tasks"]) if t["id"]==ident)
        task= dict(data["tasks"][pos])
        data["tasks"][pos]=task
        task["completed"] = "" if task["completed"] else date.today().isoformat()
        productivity.advance_repeating(before, data["tasks"], data["task_options"])
        self.store.commit(data)

    def delete_task(self, ident):
        data = dict(self.data,task_options=dict(self.data["task_options"]))
        data["tasks"] = [t for t in data["tasks"] if t["id"] != ident]
        data["task_options"].pop(ident, None)
        self.store.commit(data)

    def apply_cloud(self, doc, sync_state, conflicts=0):
        # Incoming notes/tasks replace those fields below. Copy only the
        # metadata we actually mutate before the validated commit.
        data = dict(self.data,task_options=deepcopy(self.data["task_options"]),
                    sync_pairs=deepcopy(self.data.get("sync_pairs",{})))
        import uuid
        stamp=time.strftime("%Y-%m-%d %H:%M:%S")
        data["sync_success"]=stamp
        if conflicts:
            data["sync_conflicts"]=dict(stamp=stamp,count=conflicts)
        pairs=data.setdefault("sync_pairs",{})
        for kind in ("notes","tasks"):
            rows={r["id"]:r for r in doc[kind]}
            for key,p in list(pairs.items()):
                if p["kind"]==kind and (key not in rows or p["original"] not in rows):
                    del pairs[key]
            if not conflicts:continue
            previous={r["id"]:r for r in data[kind]}
            for ident,row in previous.items():
                # Match only copies made by journal.merge in this transaction.
                key=uuid.uuid5(uuid.NAMESPACE_URL,ident+journal.digest(row)).hex
                if key in previous or ident not in rows or rows.get(key)!=dict(row,id=key):continue
                pairs[key]=dict(kind=kind,original=ident,local=journal.digest(rows[key]),
                                remote=journal.digest(rows[ident]))
                if kind=="tasks" and ident in data["task_options"]:
                    data["task_options"][key]=deepcopy(data["task_options"][ident])
        old = {t["id"]:t for t in data["tasks"]}
        for t in doc["tasks"]:
            opt = data["task_options"].get(t["id"])
            if opt and t["id"] in old and old[t["id"]]["due"] != t["due"]:
                data["task_options"][t["id"]] = productivity.reset_schedule(opt, t["due"])
        data.update(notes=doc["notes"], tasks=doc["tasks"], pages=doc.get("pages",[]), sync=sync_state)
        self.store.commit(data)
        if self.page and not any(p["id"] == self.page for p in self.data["pages"]):
            self.select("")
