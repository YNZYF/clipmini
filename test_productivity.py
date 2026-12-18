import unittest
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
import journal
import productivity as p
import search_center


class ProductivityTest(unittest.TestCase):
    def fixtures(self):
        task = journal.new_task("发送报表", "2026-12-18")
        note = dict(id="n", text="发送报表", date="2026-12-18", time="10:00", tags=[])
        clip = dict(id="s", title="常用邮件", group="工作", text="您好")
        return task, note, clip

    def test_reminder(self):
        task, _, _ = self.fixtures()
        prefs = {task["id"]: p.option("高","09:30")}
        self.assertFalse(list(p.reminders([task],prefs,datetime(2026,12,18,9,29))))
        pending = list(p.reminders([task],prefs,datetime(2026,12,18,9,30)))
        self.assertEqual(pending, [(task,"2026-12-18T09:30")])
        prefs[task["id"]]["delivered"] = pending[0][1]
        self.assertFalse(list(p.reminders([task],prefs,datetime(2026,12,19))))
        with self.assertRaises(ValueError):
            p.option("高","25:10")

    def test_report(self):
        task,note,_ = self.fixtures()
        task["completed"]="2026-12-18"
        self.assertEqual(p.completed_for_report([task], [], "2026-12-18","2026-12-18"), [task])
        self.assertFalse(p.completed_for_report([task], [note], "2026-12-18","2026-12-18"))
        self.assertFalse(p.completed_for_report([task], [], "2026-12-19","2026-12-19"))

    def test_backup(self):
        task,note,clip = self.fixtures()
        data = p.payload(journal.document([note],[task]),[clip],{task["id"]:p.option("高")})
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"unrelated.json").write_text("private")
            today=datetime(2026,12,18)
            manual=p.write_backup(folder,data,today,manual=True)
            for i in range(32):
                path=p.write_backup(folder,data,today+timedelta(days=i))
            self.assertEqual(len(list(folder.glob("lenny-????-??-??.json"))),30)
            self.assertTrue(manual.exists())
            self.assertTrue((folder/"unrelated.json").exists())
            self.assertEqual(p.read_backup(path),data)
            self.assertNotIn("sync",data)
            current=p.payload(journal.document([dict(note,text="新版本")],[]),[],{})
            merged=p.merge_missing(current,data)
            self.assertEqual(merged["journal"]["notes"][0]["text"],"新版本")
            self.assertEqual(merged["journal"]["tasks"],[task])
            self.assertEqual(merged["snippets"],[clip])
            path.write_text("{}")
            with self.assertRaises(ValueError):
                p.read_backup(path)

    def test_capture_gate(self):
        gate=p.CaptureGate(False, 42)
        self.assertFalse(gate.allows(42))
        self.assertFalse(gate.allows(0))
        self.assertTrue(gate.allows(43))
        gate.set_paused(True,43)
        self.assertFalse(gate.allows(44))
        gate.set_paused(False,44)
        self.assertFalse(gate.allows(44))
        self.assertTrue(gate.allows(45))

    def test_task_schedule_views(self):
        a=journal.new_task("逾期","2026-12-17")
        b=journal.new_task("今天","2026-12-18")
        c=journal.new_task("下周","2026-12-25")
        d=journal.new_task("之后","2026-12-26")
        e=journal.new_task("未排期")
        tasks=[a,b,c,d,e]
        self.assertEqual(journal.task_list(tasks,"今天","2026-12-18"),[a,b])
        self.assertEqual(journal.task_list(tasks,"未来7天","2026-12-18"),[c])
        self.assertEqual(journal.task_list(tasks,"未排期","2026-12-18"),[e])

    def test_library_search(self):
        _,_,clip=self.fixtures()
        self.assertEqual(p.snippets([clip,clip,{}]),[clip])
        results=search_center.search("工作 您好",[],[],[],lambda _:[],snippets=[clip])
        self.assertEqual([(r.kind,r.value) for r in results],[("常用","s")])

if __name__ == "__main__":
    unittest.main()
