import json
from pathlib import Path
import tempfile
import unittest
from datetime import datetime
import journal
import productivity
from clipmini_qt.store import Store, Workspace

class QtStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.old=self.root/"clipmini.json"
        self.db=self.root/"clipmini-v3.sqlite"
        self.store=Store(self.db,self.old)
        self.addCleanup(self.store.close)
        self.work=Workspace(self.store)

    def test_edit_delete_undo_and_restart(self):
        self.work.write("昨日的记录")
        self.work.day="2025-01-01"
        self.work.write("待办\n记录")
        self.work.write("")
        self.assertEqual(self.work.note_text(),"")
        self.work.undo()
        self.assertEqual(self.work.note_text(),"待办\n记录")
        reopened=Store(self.db,self.old)
        try:
            w=Workspace(reopened)
            w.day="2025-01-01"
            self.assertEqual(w.note_text(),"待办\n记录")
            self.assertEqual(len(reopened.data["notes"]),3)
        finally: reopened.close()

    def test_pages_and_reminder(self):
        self.work.new_page("tasks","工作")
        self.work.save_task("","会议","2027-01-01","10:00",45)
        task=self.work.rows()[0]
        self.assertEqual(productivity.occurrence(task,self.work.data["task_options"][task["id"]]),"2027-01-01T09:15")
        with self.assertRaises(ValueError):
            self.work.save_task(task["id"],"","", "",0)
        self.work.toggle_task(task["id"])
        self.assertTrue(self.work.rows()[0]["completed"])
        self.work.delete_task(task["id"])
        self.assertFalse(self.work.rows())
        self.work.new_page("notes","日报")
        self.work.write("直接编辑")
        self.assertEqual(self.work.note_text(),"直接编辑")
        self.work.select("")
        self.assertEqual(self.work.note_text(),"")

    def test_legacy_import_and_private_allowlist(self):
        data={"notes":[{"date":"2024-01-01","time":"10:00","text":"old","tags":["work"]}],
              "history":["private"],"pinned":[],"snippets":[{"custom":1}]}
        self.old.write_text(json.dumps(data),encoding="utf-8")
        legacy=Store(self.root/"other.sqlite",self.old)
        try:
            self.assertEqual(legacy.data["history"],["private"])
            self.assertTrue(legacy.data["notes"][0]["id"])
            self.assertEqual(self.old.read_text(),json.dumps(data))
            self.assertNotIn("history",Workspace(legacy).snapshot())
            self.assertEqual(legacy.data["snippets"],data["snippets"])
        finally:legacy.close()

    def test_corrupt_json_is_not_replaced(self):
        self.old.write_text("broken")
        with self.assertRaises(ValueError): Store(self.root/"bad.sqlite",self.old)
        self.assertEqual(self.old.read_text(),"broken")

    def test_sync_keeps_local_clipboard(self):
        self.work.write("local")
        d=self.work.data.copy(); d["history"]=["private"]; self.store.commit(d)
        self.work.apply_cloud(journal.document([],[]),{"rev":1})
        self.assertEqual(self.work.data["history"],["private"])
        self.assertEqual(self.work.data["sync"],{"rev":1})

if __name__=="__main__":unittest.main()
