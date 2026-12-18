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

    def test_advance_and_snooze(self):
        task,_,_=self.fixtures()
        key=task["id"]
        opt=p.option("普通","00:15",lead_minutes=60)
        self.assertEqual(p.occurrence(task,opt),"2026-12-17T23:15")
        self.assertFalse(list(p.reminders([task],{key:opt},datetime(2026,12,17,23,14))))
        self.assertEqual(list(p.reminders([task],{key:opt},datetime(2026,12,17,23,15)))[0][1],"2026-12-17T23:15")
        later=p.snooze(opt,datetime(2026,12,17,23,15,30),10)
        self.assertEqual(p.occurrence(task,later),"2026-12-17T23:26")
        self.assertFalse(list(p.reminders([task],{key:later},datetime(2026,12,17,23,25))))
        self.assertEqual(len(list(p.reminders([task],{key:later},datetime(2026,12,17,23,26)))),1)
        later["delivered"]="2026-12-17T23:26"
        self.assertFalse(list(p.reminders([task],{key:later},datetime(2026,12,18,10))))
        self.assertEqual(p.options({key:later})[key],later)
        self.assertEqual(p.schedule_option(task,later,task["due"],"高","00:15",60)["delivered"],"2026-12-17T23:26")
        changed=p.schedule_option(task,later,"2026-12-19","高","00:15",60)
        self.assertNotIn("snooze_until",changed)
        self.assertEqual(changed["delivered"],"")
        with self.assertRaises(ValueError):
            p.option("普通","08:30",lead_minutes=-1)
        with self.assertRaises(ValueError):
            p.option("普通","08:30",lead_minutes=43201)

    def test_recurrence_and_checklist(self):
        from copy import deepcopy
        t=journal.new_task("月报","2026-01-31")
        options={t["id"]:p.configure_repeat(p.option("高","08:00",lead_minutes=60,checklist=[
            {"id":"a","text":"核对数据","done":True}]),"每月",t["due"])}
        before=deepcopy([t]); t["completed"]="2026-01-31"
        tasks=[t]
        nxt=p.advance_repeating(before,tasks,options)[0]
        self.assertEqual(nxt["due"],"2026-02-28")
        self.assertEqual(options[nxt["id"]]["anchor"],31)
        self.assertEqual(p.checklist_status(options[nxt["id"]]),(0,1))
        self.assertEqual(p.occurrence(nxt,options[nxt["id"]]),"2026-02-28T07:00")
        self.assertEqual(p.advance_repeating(before,tasks,options),[])
        old=deepcopy(tasks); nxt["completed"]="2026-02-28"
        march=p.advance_repeating(old,tasks,options)[0]
        self.assertEqual(march["due"],"2026-03-31")
        self.assertEqual(p.next_due("2026-12-18","2026-12-18","工作日"),"2026-12-21")
        self.assertEqual(p.next_due("2026-12-18","2026-12-27","每周"),"2027-01-01")
        self.assertEqual(p.options(options),options)
        snoozed=p.snooze(options[march["id"]],datetime(2026,3,31,7,0),10)
        self.assertEqual(snoozed["repeat"],"每月")
        self.assertEqual(snoozed["checklist"],options[march["id"]]["checklist"])
        # The next occurrence participates in the same undo record.
        changes=journal.Changes()
        changes.remember(old,tasks,"完成")
        changes.undo(tasks)
        self.assertEqual(tasks,old)
        self.assertEqual(p.reset_schedule(snoozed,"2026-04-15")["anchor"],15)

    def test_calendar(self):
        t,n,_=self.fixtures()
        grid,days=p.calendar_days(2026,12,[n],[t])
        self.assertEqual(len(grid[0]),7)
        self.assertEqual(grid[0][0].weekday(),0)
        self.assertEqual(days["2026-12-18"]["notes"],[n])
        self.assertEqual(days["2026-12-18"]["tasks"],[t])

    def test_glass_preferences(self):
        import glass_ui
        opts=glass_ui.floating_preferences({"appearance":[],"width":-5,"height":"huge","opacity":0,"current":"notes:p"})
        self.assertEqual(opts["appearance"],"浅色")
        self.assertEqual(opts["width"],282)
        self.assertEqual(opts["height"],380)
        self.assertEqual(opts["opacity"],100)
        self.assertEqual(opts["current"],"notes:p")
        for palette in glass_ui.PALETTES.values():
            img=glass_ui.material_image(48,36,palette,12,"#010101")
            self.assertEqual(img.getpixel((0,0)),(1,1,1))
            self.assertNotEqual(img.getpixel((24,18)),(1,1,1))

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
