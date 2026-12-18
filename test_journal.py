import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import clipmini as app
import cloud_sync as cloud
from journal import Changes, document, fingerprints, merge, new_task, task_list

PAIR = {"url":"https://sample.workers.dev/v1/notes", "token":"a"*64, "encryption":"b"*64}


class Journal(unittest.TestCase):
    def setUp(self):
        self.notes = app.NoteStore()
        self.row = self.notes.add("daily", "2026-12-17", "21:44")
        self.todo = new_task("unfinished", "2026-12-17")
        self.doc = document(self.notes.notes, [self.todo])
        self.server = {"rev":0, "payload":None}

    def api(self, pair, data=None):
        if data is not None:
            if data["rev"] != self.server["rev"]:
                raise HTTPError("https://sample.workers.dev", 409, "", {}, None)
            self.server = dict(rev=data["rev"]+1, payload=data["payload"])
        return self.server

    def test_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"clipmini.json"
            app.save_data_file(p, app.ClipStore(), self.notes, {"tasks":[self.todo]})
            ns = app.NoteStore()
            data, _ = app.load_data_file(p, app.ClipStore(), ns)
            self.assertEqual(ns.today("2026-12-17"), [self.row])
            self.assertFalse(ns.today("2026-12-18"))
            self.assertEqual(task_list(data["tasks"], "今天", "2026-12-18"), [self.todo])
            self.assertIn("daily", app.build_report("2026-12-17", ns.notes))
            with patch("clipmini.os.replace", side_effect=PermissionError):
                with self.assertRaises(OSError):
                    app.save_data_file(p, app.ClipStore(), app.NoteStore())
            self.assertEqual(json.loads(p.read_text())["notes"], [self.row])

    def test_legacy_and_duplicates(self):
        row = dict(self.row)
        del row["id"]
        self.notes.load_data({"notes":[row,row]})
        copy1 = self.notes.dump()
        self.notes.load_data({"notes":[row,row]})
        self.assertEqual(self.notes.dump(), copy1)
        self.assertNotEqual(copy1[0]["id"],copy1[1]["id"])

    def test_only_undo_changed_rows(self):
        stack = Changes()
        rows = [self.row, dict(self.row, id="two")]
        stack.remember(rows, [], "delete", "2026-12-17")
        changed = [dict(self.row,id="remote")]
        self.assertEqual(stack.undo(changed), ("delete","2026-12-17"))
        self.assertEqual(changed[:2], rows)
        self.assertEqual(changed[-1]["id"],"remote")
        before = copy.deepcopy(rows)
        rows[0]["tags"].append("demo")
        stack.remember(before,rows,"tag")
        stack.undo(rows)
        self.assertEqual(rows,before)
        stack.remember([],rows,"add")
        rows[0]["text"] = "remote edit"
        with self.assertRaises(ValueError):
            stack.undo(rows)

    def test_clipboard_isolation(self):
        store = app.ClipStore()
        store.add("first")
        store.add_tag("first","tag")
        deleted = app.deleted_clips(store, ["first"])
        store.remove("first")
        store.add("later")
        app.undo_clips(store,deleted)
        self.assertCountEqual(store.history,["later","first"])
        self.assertEqual(store.tags_for("first"),["tag"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "DATA_FILE", Path(tmp)/"test.json"):
            app.save_data_file(app.DATA_FILE, store, self.notes, {"tasks":[self.todo]})
            store.save()
            data = json.loads(app.DATA_FILE.read_text())
            self.assertEqual(data["notes"],[self.row])
            self.assertEqual(data["tasks"],[self.todo])

    def test_private(self):
        self.row["history"] = ["private"]
        snap = document([self.row],[self.todo])
        self.assertNotIn("history",snap["notes"][0])
        encoded = cloud.seal(snap,PAIR)
        self.assertNotIn("daily",encoded)
        self.assertEqual(cloud.unseal(encoded,PAIR),snap)
        with self.assertRaises(cloud.InvalidTag):
            cloud.unseal(encoded,dict(PAIR,encryption="f"*64))
        with self.assertRaises(ValueError):
            cloud.read_pair(json.dumps(dict(PAIR,url="http://example.com")))

    def test_cloud_restart_and_no_duplicate(self):
        for _ in range(2):
            doc,state,_ = cloud.sync(PAIR,self.doc,{},self.api)
            self.assertEqual(doc,self.doc)
            self.assertEqual(state["rev"],1)
        restored,_,_ = cloud.sync(PAIR,document([],[]),{},self.api)
        self.assertEqual(restored,self.doc)
        self.assertEqual(self.server["rev"],1)
        doc,state,_ = cloud.sync(PAIR,document([],[]),state,self.api)
        self.assertEqual(doc,document([],[]))
        self.assertEqual(state["rev"],2)

    def test_concurrent_edits_and_delete(self):
        base = fingerprints(self.doc)
        local = document([dict(self.row,text="local")],[])
        remote = document([dict(self.row,text="remote")],[self.todo])
        result, conflicts = merge(base,local,remote)
        self.assertEqual(conflicts,1)
        self.assertEqual({r["text"] for r in result["notes"]},{"remote","local"})
        self.assertEqual(result["tasks"],[])
        self.assertEqual(merge(base,local,result)[0],result)
        self.assertEqual(merge(base,local,document([],[]))[0],local)

    def test_rebase_inflight(self):
        current = document([dict(self.row,text="typing")],[self.todo])
        other = document([self.row,dict(self.row,id="new")],[self.todo])
        merged,_ = merge(fingerprints(self.doc),current,other)
        self.assertEqual(len(merged["notes"]),2)
        self.assertEqual(merged["notes"][0]["text"],"typing")

    def test_windows_request_and_errors(self):
        with patch.object(cloud.sys,"platform","win32"), patch.object(cloud.system_http,"exchange") as call:
            call.return_value = b'{"rev":0,"payload":null}'
            self.assertEqual(cloud.exchange(PAIR)["rev"],0)
            call.assert_called_once_with(PAIR["url"], PAIR["token"], None)
            call.return_value = b'{"rev":1}'
            data = {"payload":cloud.seal(self.doc, PAIR),"rev":0}
            cloud.exchange(PAIR, data)
            self.assertEqual(json.loads(call.call_args.args[-1]),data)
            for code in [400,401,403,407,413,429,500,503]:
                call.side_effect=HTTPError(PAIR["url"],code,"sensitive",{},None)
                with self.assertRaises(HTTPError) as exc:
                    cloud.exchange(PAIR,data)
                msg=cloud.network_message(exc.exception)
                self.assertIn(f"上传 HTTP {code}", msg)
                self.assertNotIn("sensitive",msg)
                self.assertNotIn(PAIR["token"],msg)

    def test_work_area(self):
        import floating
        for side in ["top","bottom","left","right"]:
            for offset in [-500,30,1600]:
                panel, folded, attached = floating.layout((20,30,1280,720),side,offset,302,317)
                for (x,y),w,h in [(panel,302,317),(folded,56,26),(attached,56,26)]:
                    self.assertTrue(20<=x<=1280-w and 30<=y<=720-h)
        self.assertEqual(floating.nearest((0,0,1280,720),3,200,302,317),("left",224))

    def test_direct_delete_sync_and_restore(self):
        import journal
        day = "2026-12-17"
        page = {"id":"", "kind":"notes"}
        self.row["text"] = "待办"
        self.row["tags"] = ["personal"]
        rows = [self.row]
        old = document(rows, [self.todo])
        _, state, _ = cloud.sync(PAIR, old, {}, self.api)
        rows = journal.rewrite_page(rows, "待", page, day)
        self.assertEqual(rows[0]["tags"], ["personal"])
        self.assertEqual(rows[0]["id"], self.row["id"])
        rows = journal.rewrite_page(rows, "", page, day)
        self.assertEqual(rows, [])
        doc = document(rows, [self.todo])
        cloud.sync(PAIR, doc, state, self.api)
        self.assertEqual(cloud.sync(PAIR, document([], []), {}, self.api)[0], doc)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"clipmini.json"
            app.save_data_file(p, app.ClipStore(), self.notes)
            self.notes.notes[:] = rows
            app.save_data_file(p, app.ClipStore(), self.notes)
            ns = app.NoteStore()
            _, recovered = app.load_data_file(p, app.ClipStore(), ns)
            self.assertFalse(recovered)
            self.assertFalse(ns.today(day))

    def test_page_roundtrip(self):
        import journal
        day = "2026-12-17"
        n = {"id":"a", "kind":"notes", "title":"报价"}
        t = {"id":"b", "kind":"tasks", "title":"待办"}
        pages = [n,t,dict(t,id="c",title="空白待办")]
        rows = journal.rewrite_page([], "发货\n\n核对\n", n, day)
        rows[1]["tags"].append("保留")
        last = rows[1]["id"]
        rows = journal.rewrite_page(rows, "发货\n新增\n\n核对\n", n, day)
        self.assertEqual(rows[2]["id"], last)
        self.assertEqual(rows[2]["tags"], ["保留"])
        tasks = journal.rewrite_page([], "先做\n后做", t, day)
        tasks[1].update(completed=day, due=day)
        tasks = journal.rewrite_page(tasks, "后做", t, day)
        self.assertTrue(tasks[0]["completed"])
        self.assertEqual(tasks[0]["due"], day)
        self.notes.notes.extend(rows)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"clipmini.json"
            app.save_data_file(p, app.ClipStore(), self.notes, {"pages":pages, "tasks":tasks})
            ns = app.NoteStore()
            data, _ = app.load_data_file(p, app.ClipStore(), ns)
            self.assertEqual(ns.notes, self.notes.notes)
            doc = document(ns.notes, data["tasks"], data["pages"])
            self.assertEqual(doc["pages"], pages)
        _, state, _ = cloud.sync(PAIR, doc, {}, self.api)
        # Insert in the middle while the other rows already exist in the cloud.
        rows = journal.rewrite_page(rows, "首行\n发货\n新增\n\n核对\n", n, day)
        cloud.sync(PAIR, document([self.row]+rows, tasks, pages), state, self.api)
        other = cloud.sync(PAIR, document([], []), {}, self.api)[0]
        self.assertEqual(other["pages"], pages)
        self.assertEqual(journal.page_text(journal.page_rows(other["notes"], n, day)),
                         "首行\n发货\n新增\n\n核对\n")
        self.assertEqual(journal.page_rows(other["notes"], n, "2026-12-18"), [])
        self.assertEqual(journal.page_rows(other["tasks"], t, "2026-12-18"), tasks)
        self.assertEqual(journal.page_rows(other["tasks"], pages[2], day), [])
        self.assertEqual(journal.page_rows(other["notes"], dict(n,id=""), day), [self.row])

    def test_retry(self):
        messages = []
        with patch.object(cloud, "load_pair", return_value=PAIR):
            loop = cloud.SyncLoop({}, lambda: self.doc, lambda *a: None,messages.append)
        with patch.object(cloud, "sync", side_effect=OSError):
            loop.busy = True
            loop.run(PAIR,self.doc,{})
        loop.tick()
        self.assertIn("重试",messages[-1])
        self.assertFalse(loop.busy)
        self.assertEqual(loop.state,{})
        with self.assertRaises(ValueError):
            cloud.sync(PAIR, self.doc, {"rev":9}, self.api)


if __name__ == "__main__":
    unittest.main()
