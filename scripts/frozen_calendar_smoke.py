"""Real native pointer clicks on the exact installed frozen calendar, synthetic data only."""
import ctypes as C
from datetime import date
import hashlib,json,os,sqlite3,subprocess as sp,sys,tempfile,time
from pathlib import Path
from clipmini_qt.store import Store
from clipmini_qt.review_calendar import date_info
from test_review_calendar import fixture
from scripts.ole_ring_smoke import U,W,win,until,activate,rect,snap,key
from scripts.frozen_workbench_smoke import click,find_control

if os.getenv("RUNNER_ENVIRONMENT")!="github-hosted" or sys.platform!="win32":
    raise SystemExit("Disposable Windows runner only")
ROOT=Path(__file__).resolve().parents[1]
VERSION=(ROOT/"VERSION").read_text(encoding="utf8").strip()
THEME="深色" if os.getenv("QT_SCALE_FACTOR")=="1.25" else "浅色"
def fields(db):
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as conn:
        return {k:json.loads(v) for k,v in conn.execute("SELECT name,body FROM fields WHERE name IN ('notes','tasks','pages','task_options')")}
def exists(h,name):
    return until(lambda:find_control(h,name,kind=0),8,"Frozen native control missing: "+name)
def day_name(key,notes,tasks):
    row=date_info(key)
    return f'{key} {row["caption"]} {row["mark"]}，记录 {notes} 条，待办 {tasks} 项'

def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="QY-frozen-calendar-",ignore_cleanup_errors=True) as temp:
        root=Path(temp);data=root/"data";data.mkdir();dbpath=data/"clipmini-v3.sqlite"
        db=Store(dbpath,data/"unused.json")
        d=dict(db.data);d.update(fixture());d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["floating"]={**d.get("floating",{}),"reduce_motion":True,"start_docked":False,"appearance":THEME}
        db.commit(d);db.close();before=fields(dbpath)
        nb=data/"qingyan-notebook";nb.mkdir()
        original=dict(uid="synthetic-frozen-memo",title="冻结完整笔记",body="完整合成正文"*600+" QYSEARCHTOKEN",rich="<p>"+"完整合成正文"*600+" QYSEARCHTOKEN</p>",book=True,star=False,trash=False,stamp=1798675200000,group="冻结验收",tags="",kind="笔记",links=[],floats=[],hue=-1)
        memo=nb/(original["uid"]+".json")
        memo.write_text(json.dumps(original,ensure_ascii=False),encoding="utf8");memo_before=memo.read_bytes()
        p=sp.Popen([str(exe),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        hwnd=0
        try:
            hwnd=until(lambda:win("轻延 · "+VERSION),60,"Exact installed native window")
            U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)]
            U.SendMessageTimeoutW.restype=C.c_ssize_t
            result=C.c_size_t()
            until(lambda:U.SendMessageTimeoutW(W.HWND(hwnd),0,0,0,3,500,C.byref(result)),20,"Installed responsive message loop")
            activate(hwnd)
            sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            scale=float(os.getenv("QT_SCALE_FACTOR","1"))
            U.MoveWindow(W.HWND(hwnd),8,8,min(sw-16,round(1030*scale)),min(sh-40,round(710*scale)),True)
            time.sleep(.35)
            print("NATIVE CALENDAR window",rect(hwnd),"physical DPI",U.GetDpiForWindow(W.HWND(hwnd)),"Qt scale",scale,"theme",THEME,flush=True)
            click(hwnd,"今时今日")
            # Move to a independently checked Spring Festival. Month buttons are
            # real native clicks, and a dynamic delta avoids assuming runner timezone.
            now=date.today();delta=(2027-now.year)*12+2-now.month
            assert abs(delta)<=12,("Calendar release fixture more than one year away",now)
            for _ in range(abs(delta)):click(hwnd,"下个月" if delta>0 else "上个月",kind=0)
            known=day_name("2027-02-06",2,5);empty=day_name("2027-02-07",0,0)
            exists(hwnd,known);exists(hwnd,empty)
            snap(hwnd,"01-installed-month.png")
            click(hwnd,known,kind=0)
            details=date_info("2027-02-06",detail=True)
            exists(hwnd,"2月6日")
            exists(hwnd,"水瓶座")
            click(hwnd,"农历 · 黄历",kind=0)
            exists(hwnd,details["lunar"])
            exists(hwnd,"春节  ·  休假")
            exists(hwnd,details["yi"]);exists(hwnd,details["ji"])
            exists(hwnd,"春节记录甲");exists(hwnd,"春节记录乙")
            snap(hwnd,"02-installed-day-detail.png")
            click(hwnd,"‹ 月历",kind=0)
            click(hwnd,empty,kind=0)
            exists(hwnd,"2月7日");exists(hwnd,"当天没有记录或待办")
            snap(hwnd,"03-installed-empty-day.png")
            click(hwnd,"‹ 月历",kind=0)
            click(hwnd,"回到今天所在月份",kind=0)
            exists(hwnd,day_name(now.isoformat(),sum(n["date"]==now.isoformat() for n in fixture()["notes"]),len([t for t in fixture()["tasks"] if now.isoformat() in {t["due"] or t["created"],t["completed"]}])))
            click(hwnd,"今日记录")
            click(hwnd,"报表",kind=0)
            exists(hwnd,"工作报表");exists(hwnd,"选择报表日期")
            snap(hwnd,"04-installed-report-in-notes.png")
            click(hwnd,"关闭工作报表",kind=0)
            click(hwnd,"全局搜索")
            click(hwnd,"全局搜索输入",kind=0)
            for c in "QYSEARCHTOKEN":key(ord(c),True);key(ord(c),False)
            exists(hwnd,"冻结完整笔记")
            snap(hwnd,"05-installed-search.png")
            click(hwnd,"资料问答",kind=0)
            exists(hwnd,"默认空间 · 资料问答（本地知识库）")
            click(hwnd,"关闭资料问答",kind=0)
            click(hwnd,"打开",kind=0)
            exists(hwnd,"保存并关闭")
            snap(hwnd,"06-installed-notebook.png")
            assert memo.read_bytes()==memo_before,"Opening result altered original document"
            assert fields(dbpath)==before,"Calendar browse changed existing record/task fields"
            print("FROZEN CALENDAR PASS actual native navigation, dual indicators, official Spring Festival leave, exact lunar/yi/ji, historical records, empty date, today, unchanged data",flush=True)
        except Exception:
            if hwnd:snap(hwnd,"99-installed-failure.png")
            raise
        finally:
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)

if __name__=="__main__":main()
