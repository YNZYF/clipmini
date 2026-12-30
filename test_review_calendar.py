"""Independent calendar/date/legacy/performance acceptance using synthetic data."""
from datetime import date,timedelta
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time
import unittest
from zipfile import ZipFile
import journal
from clipmini_qt.store import Store
from clipmini_qt import review_calendar as rc

def note(key,day,text="synthetic note",clock="09:00"):
    return {"id":key,"text":text,"date":day,"time":clock,"tags":[]}
def task(key,due="",done="",created="2027-02-06",text="synthetic task"):
    return {"id":key,"text":text,"due":due,"completed":done,"created":created}
def fixture():
    return {"notes":[note("n1","2027-02-06","春节记录甲"),note("n2","2027-02-06","春节记录乙"),
                     note("n3","2027-02-05","除夕记录"),note("n4","2027-01-31","跨月记录")],
            "tasks":[task("t1","2027-02-06",text="春节当天到期"),task("t2","2027-02-06","2027-02-06",text="同日已完成"),
                     task("t3","2027-02-05","2027-02-06",text="除夕到期今天完成"),
                     task("t4",created="2027-02-06",text="未排期当天创建"),
                     task("t5","2027-02-06","2027-02-08",text="后来完成"),
                     task("t6","2027-01-31",text="跨月到期")],
            "pages":[],"task_options":{},"history":[],"pinned":[]}
class ReviewCalendar(unittest.TestCase):
    def test_42_day_calendar_year_boundary_and_leap(self):
        rows=rc.grid_dates("2024-02-15")
        self.assertEqual(len(rows),42)
        self.assertEqual(rows[0],date(2024,1,29));self.assertEqual(rows[-1],date(2024,3,10))
        self.assertIn(date(2024,2,29),rows)
        self.assertEqual(rc.offset_month("2026-12-31",1),"2027-01-01")
        self.assertEqual(rc.offset_month("2027-01-01",-1),"2026-12-01")
        self.assertEqual(rc.grid_dates("2027-02-01")[0],date(2027,2,1))
    def test_verified_official_schedule(self):
        # Annual State Council notices, not a prediction or locale inference.
        samples={"2023-01-28":"班","2024-02-09":"","2024-02-10":"休","2024-06-09":"休",
                 "2025-09-28":"班","2025-10-08":"休","2026-02-14":"班","2026-02-15":"休",
                 "2026-02-23":"休","2026-05-09":"班","2026-09-20":"班","2026-10-10":"班",
                 "2027-01-31":"班","2027-02-05":"休","2027-02-13":"休","2027-02-14":"班",
                 "2027-06-08":"","2027-06-09":"休","2027-06-10":"","2027-09-15":"休","2027-10-09":"班"}
        for key,expected in samples.items():self.assertEqual(rc.holiday(key)[0],expected,key)
        self.assertFalse(rc.holiday("2028-01-01")[2]);self.assertEqual(rc.holiday("2028-01-01")[0],"")
    def test_lunar_archive_and_independent_hko_dates(self):
        with ZipFile(rc.DATA) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()),201)
            meta=json.loads(z.read("manifest.json"))
            self.assertEqual((meta["version"],meta["first"],meta["last"],meta["sect"]),("1.5.0",1901,2100,1))
            count=0
            for y in range(1901,2101):
                rows=json.loads(z.read(f"{y}.json"))
                self.assertEqual(len(rows),(date(y+1,1,1)-date(y,1,1)).days)
                count+=len(rows)
            self.assertEqual(count,73049)
        for day,month,dom,festival in (("2025-07-25","闰六月","初一",""),("2026-02-16","腊月","廿九","除夕"),
                                     ("2026-02-17","正月","初一","春节"),("2027-02-06","正月","初一","春节")):
            r=rc.date_info(day,detail=True)
            self.assertTrue(r["hasLunar"],day)
            self.assertEqual(r["lunarMonth"].replace("十二月","腊月"),month)
            self.assertEqual(r["lunarDay"],dom)
            if festival:self.assertIn(festival,r["festival"])
            self.assertTrue(r["yi"]);self.assertTrue(r["ji"])
        self.assertTrue(rc.date_info("2025-07-25")["leap"])
        self.assertEqual(rc.date_info("2026-02-04")["term"],"立春")
        self.assertEqual(rc.date_info("2027-02-07")["caption"],"初二")
        self.assertEqual(rc.date_info("2027-02-07")["mark"],"休")
        self.assertNotEqual(rc.date_info("2027-02-06",detail=True)["yi"],rc.date_info("2027-02-07",detail=True)["yi"])
        self.assertTrue(rc.date_info("1901-01-01")["hasLunar"]);self.assertTrue(rc.date_info("2100-12-31")["hasLunar"])
        self.assertFalse(rc.date_info("2101-01-01")["hasLunar"])
    def test_task_date_identity_and_legacy_store_not_written(self):
        d=fixture();m=rc.MonthReview()
        cells=m.month("2027-02-01",d,0,today="2027-02-06")
        feb6=next(c for c in cells if c["day"]=="2027-02-06")
        self.assertEqual((feb6["notes"],feb6["tasks"],feb6["done"],feb6["today"]),(2,5,3,True))
        rows=m.day("2027-02-06",d,0)["entries"]
        self.assertEqual(len(rows),7);self.assertEqual(len({r["key"] for r in rows}),7)
        self.assertEqual(next(r["status"] for r in rows if r["key"]=="t5"),"完成于 2027-02-08")
        self.assertEqual(next(r["status"] for r in rows if r["key"]=="t4"),"当日创建 · 未排期")
        self.assertEqual(m.builds,1)
        self.assertIn("t3", {r["key"] for r in m.day("2027-02-05",d,0)["entries"]})
        # Reading a genuine migrated 2.x/3.x SQLite store does not rewrite it.
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);legacy=root/"legacy.json"
            old=deepcopy(d);old["notes"][0].pop("id")
            legacy.write_text(json.dumps(old,ensure_ascii=False),encoding="utf8")
            store=Store(root/"store.sqlite",legacy)
            try:
                before=journal.digest(store.data);writes=store.db.total_changes;rev=store.review_revision
                m.clear();m.month("2027-02-01",store.data,rev);m.day("2027-02-06",store.data,rev)
                self.assertEqual(journal.digest(store.data),before);self.assertEqual(store.db.total_changes,writes)
                store.capture("synthetic clipboard",[]);self.assertEqual(store.review_revision,rev)
                updated=deepcopy(store.data);updated["notes"].append(note("new","2027-02-06"));store.commit(updated)
                self.assertGreater(store.review_revision,rev)
                changed=m.month("2027-02-01",store.data,store.review_revision)
                self.assertEqual(next(c["notes"] for c in changed if c["day"]=="2027-02-06"),3)
            finally:store.close()
    def test_bounded_month_projection_scaling(self):
        d={"notes":[],"tasks":[],"pages":[],"task_options":{}}
        a=date(2021,1,1)
        d["notes"]=[note(str(i),(a+timedelta(days=i%2400)).isoformat()) for i in range(50000)]
        d["tasks"]=[task("t"+str(i),(a+timedelta(days=i%2400)).isoformat()) for i in range(30000)]
        days=[x.isoformat() for x in rc.grid_dates("2026-12-01")]
        # Compare to rescanning both lists separately for all 42 days.
        t=time.perf_counter()
        old=[(sum(n["date"]==k for n in d["notes"]),sum(t["due"]==k for t in d["tasks"])) for k in days]
        naive=time.perf_counter()-t
        model=rc.MonthReview();t=time.perf_counter();rows=model.month("2026-12-01",d,1);elapsed=time.perf_counter()-t
        self.assertEqual([(x["notes"],x["tasks"]) for x in rows],old)
        t=time.perf_counter()
        for _ in range(42):model.day("2026-12-30",d,1)
        cached=time.perf_counter()-t
        self.assertEqual(model.builds,1)
        self.assertLess(elapsed,max(naive,0.5))
        self.assertLess(cached,0.5)
        print("REVIEW PERFORMANCE 80k records, old 42 rescans ms",round(naive*1000,2),
              "one indexed month ms",round(elapsed*1000,2),"42 cached day reads ms",round(cached*1000,2),flush=True)
if __name__=="__main__":unittest.main()
