"""Visual recording from the exact frozen executable using Win32 input.
Only run in the disposable GitHub hosted Windows desktop. OS animation
preference is restored, and no existing user content is ever loaded.
"""
import ctypes as C, os, json, sys, time, sqlite3, tempfile, subprocess as sp, math
from ctypes import wintypes as W
from pathlib import Path
from PIL import Image,ImageDraw,ImageGrab
from clipmini_qt.store import Store,Workspace
from scripts.ole_ring_smoke import U,win,until,rect,activate,key
from scripts.frozen_workbench_smoke import shown_control,find_control,click,scroll_to
from scripts.native_zoom_smoke import read_zoom,stop
from clipmini_qt.features import system_motion_enabled

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted" or os.name!="nt":
    raise SystemExit("Hosted disposable Windows runner only")
EXE=Path(sys.argv[1]).resolve();VERSION=sys.argv[2];OUT=Path(sys.argv[3]).resolve()
REPORT={}
def pos(h,name,kind=50000):
    n=until(lambda:shown_control(h,name,kind),8,"real UI control "+name)
    q=n.CurrentBoundingRectangle
    return (q.left+q.right)//2,(q.top+q.bottom)//2
def act(p):
    U.SetCursorPos(*p);U.mouse_event(2,0,0,0,0);time.sleep(.018);U.mouse_event(4,0,0,0,0)
def capture(h,s,i):
    folder=OUT/s;folder.mkdir(parents=True,exist_ok=True)
    ImageGrab.grab(bbox=rect(h)).save(folder/(f"{i:03d}.png"))
def sequence(h,s,n=17,offset=1,callback=None):
    for i in range(n):
        if callback:callback(i)
        capture(h,s,offset+i);time.sleep(.025)
def prefs(db):
    c=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=3)
    try:
        r=c.execute("SELECT body FROM fields WHERE name='floating'").fetchone()
        return json.loads(r[0]) if r else {}
    finally:c.close()
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    previous=system_motion_enabled()
    # SPIF=0: no persistent profile writes or broadcast to other apps.
    if not previous:
        assert U.SystemParametersInfoW(0x1043,0,C.c_void_p(1),0),"Could not set temporary runner animation flag"
    try:
        assert system_motion_enabled(),"Native runner animation setting did not enable"
        with tempfile.TemporaryDirectory(prefix="QY-private-reference-",ignore_cleanup_errors=True) as tmp:
            root=Path(tmp);data=root/"data";data.mkdir()
            pic=Image.new("RGB",(1040,760),"#2b5b99");d=ImageDraw.Draw(pic)
            for x in range(-760,1400,65):
                d.polygon([(x,0),(x+31,0),(x+791,760),(x+760,760)],fill="#91d7df" if x%3 else "#f4ce8e")
            for y in range(110,760,130):d.line((0,y,1040,y),fill="#243c64",width=12)
            pic.save(data/"background-a.jpg")
            body="实际成品动效 · 合成资料\nCtrl+滚轮、共享导航、高光及拖拽记录。\n测试记录不含任何个人资料。"
            db=data/"clipmini-v3.sqlite";s=Store(db,data/"unused.json");Workspace(s).write(body)
            d=dict(s.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
            d["floating"]={**d.get("floating",{}),"reduce_motion":False,"start_docked":False,"display_mode":1,"pinned":True,"background":"图片","wallpaper":"background-a.jpg","veil":20,"strength":26,"glass":True,"desktop":False,"journal_numbers":True}
            s.commit(d);s.close()
            original=root/"synthetic.png";Image.new("RGB",(210,140),(34,117,188)).save(original);original_bytes=original.read_bytes()
            p=sp.Popen([str(EXE),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
            try:
                h=until(lambda:win("轻延 · "+VERSION),45,"real frozen reference main")
                activate(h);sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
                U.MoveWindow(h,10,10,min(sw-20,1040),min(sh-36,760),True)
                until(lambda:shown_control(h,"今日记录"),10,"real native controls ready")
                l,t,r,b=rect(h);time.sleep(.6)
                capture(h,"01_glass",0)
                sequence(h,"01_glass",n=18,callback=lambda i:U.SetCursorPos(l+25+(i*9)%145,t+60+i*22))
                # Actual physical nav click and immediate user-space transition.
                q=pos(h,"全局搜索");capture(h,"02_motion",0);act(q);sequence(h,"02_motion",n=22)
                until(lambda:find_control(h,"搜索记录·待办·标签·常用语和剪贴板",kind=0) or shown_control(h,"全局搜索"),5,"search after native selection")
                click(h,"今日记录")
                def ctrl_wheel(delta):
                    U.SetCursorPos(l+int((r-l)*.65),t+int((b-t)*.58));key(17)
                    try:
                        time.sleep(.035);U.mouse_event(0x800,0,0,delta,0);time.sleep(.065)
                    finally:key(17,False)
                ctrl_wheel(-120);until(lambda:read_zoom(db).get("notes")==90,5,"exact package zoom 90");time.sleep(.25)
                capture(h,"03_number",0);ctrl_wheel(120);sequence(h,"03_number",n=18)
                until(lambda:"notes" not in read_zoom(db),5,"exact package zoom 100")
                a=pos(h,"剪贴板");z=pos(h,"今日记录");capture(h,"04_drag",0)
                U.SetCursorPos(*a);U.mouse_event(2,0,0,0,0)
                try:
                    for i in range(1,13):
                        k=min(1,i/8);U.SetCursorPos(round(a[0]+(z[0]-a[0])*k),round(a[1]+(z[1]-a[1])*k))
                        capture(h,"04_drag",i);time.sleep(.04)
                finally:U.mouse_event(4,0,0,0,0)
                sequence(h,"04_drag",n=12,offset=13)
                until(lambda:prefs(db).get("sidebar_order",[])[:1]==["剪贴板"],6,"exact physical reorder persisted")
                # Real workbench click actions: same complete binary and engines.
                click(h,"格式转换")
                child=sp.run([str(EXE),"--data-dir",str(data),"--convert-shell","panel",str(original)],timeout=35)
                assert child.returncode==0
                activate(h);click(h,"图片");click(h,"转换为 WebP")
                q=pos(h,"开始转换");U.SetCursorPos(l+8,t+8);time.sleep(.2)
                capture(h,"07_shine",0);U.SetCursorPos(*q);sequence(h,"07_shine",n=24)
                U.SetCursorPos(l+8,t+8);time.sleep(1.05)
                capture(h,"06_spark",0);act(q);sequence(h,"06_spark",n=19)
                until(lambda:(root/"synthetic.webp").is_file(),40,"actual physical conversion output")
                assert original.read_bytes()==original_bytes
                # Click-mode ring and actual pointer turn through fixed hit sectors.
                click(h,"环形选择")
                ring=until(lambda:win("轻延 · 格式转换"),6,"actual native click ring")
                a,b0,c,d0=rect(ring);cx=(a+c)//2;cy=(b0+d0)//2
                capture(ring,"08_easing",0)
                for i in range(1,21):
                    ang=-math.pi/2+max(0,i-3)*2*math.pi/12;radius=(c-a)*.325*.72
                    U.SetCursorPos(round(cx+math.cos(ang)*radius),round(cy+math.sin(ang)*radius))
                    capture(ring,"08_easing",i);time.sleep(.04)
                key(27);key(27,False);time.sleep(.15);activate(h)
                # Settings toggled through physical coordinates relative to the
                # real exposed labels. This is a test-only profile.
                click(h,"设置");scroll_to(h,"记录排版");click(h,"记录排版")
                n=until(lambda:find_control(h,"序号",kind=0),6,"visible sequence label")
                a=n.CurrentBoundingRectangle;q=(a.right+27,(a.top+a.bottom)//2)
                capture(h,"05_switch",0);act(q);sequence(h,"05_switch",n=18)
                until(lambda:prefs(db).get("journal_numbers") is False,6,"real switch persisted")
                scroll_to(h,"主题与背景");click(h,"主题与背景")
                n=until(lambda:find_control(h,"背景效果",kind=0),6,"native dropdown label")
                a=n.CurrentBoundingRectangle;q=(r-120,(a.top+a.bottom)//2)
                capture(h,"05_menu",0);act(q);time.sleep(.14)
                key(40);key(40,False);sequence(h,"05_menu",n=16)
                key(27);key(27,False)
                check=Store(db,data/"unused.json")
                try:assert Workspace(check).note_text()==body
                finally:check.close()
                REPORT.update(passed=True,version=VERSION,real_windows_motion=system_motion_enabled(),exact_package=True,source_preserved=True)
            finally:
                key(17,False);key(18,False);stop(p)
    finally:
        if not previous:
            assert U.SystemParametersInfoW(0x1043,0,C.c_void_p(0),0),"Restore runner setting failed"
        (OUT/"reference-report.json").write_text(json.dumps(REPORT,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(REPORT),flush=True)
if __name__=="__main__":run()
