"""Native clicks against the exact frozen workbench, using UI Automation and real pointer events."""
import math,os,sys,subprocess as sp,tempfile,time,json,sqlite3,ctypes as C
from ctypes import wintypes as W
from pathlib import Path
from PIL import Image,ImageGrab
from clipmini_qt.store import Store
from clipmini_qt.selection import automation
from scripts.ole_ring_smoke import U,win,until,activate,rect,hash,target,key,slide

def find_control(hwnd,name,kind=50000,right=False):
    client,api=automation();root=client.ElementFromHandle(hwnd)
    name_cond=client.CreatePropertyCondition(30005,name)
    cond=client.CreateAndCondition(name_cond,client.CreatePropertyCondition(30003,kind)) if kind else name_cond
    hits=root.FindAll(4,cond)
    l,t,r,b=rect(hwnd)
    for i in range(hits.Length):
        e=hits.GetElement(i);q=e.CurrentBoundingRectangle
        if not right or (q.left+q.right)/2>l+(r-l)*.45:return e
    return None

def find_button(hwnd,name):
    return find_control(hwnd,name)

def shown_control(hwnd,name,kind=50000,right=False):
    node=find_control(hwnd,name,kind,right)
    if not node:return None
    q=node.CurrentBoundingRectangle;l,t,r,b=rect(hwnd)
    if q.right<=q.left+2 or q.bottom<=q.top+2 or not(l<=((q.left+q.right)//2)<=r and t<=((q.top+q.bottom)//2)<=b):return None
    return node
def click(hwnd,name,kind=50000,right=False):
    node=until(lambda:shown_control(hwnd,name,kind,right),8,"Native UI control missing: "+name)
    assert node.CurrentIsEnabled,("Disabled native control",name)
    U.WindowFromPoint.restype=W.HWND;U.GetAncestor.restype=W.HWND
    def point():
        target=shown_control(hwnd,name,kind,right)
        if not target:return None
        r=target.CurrentBoundingRectangle
        x,y=(r.left+r.right)//2,(r.top+r.bottom)//2
        hit=U.WindowFromPoint(W.POINT(x,y))
        return (x,y) if hit and (hit==hwnd or U.GetAncestor(W.HWND(hit),2)==hwnd) else None
    x,y=until(point,6,"Visible native click must hit intended application: "+name)
    print("Real settings click",name,x,y,flush=True)
    U.SetCursorPos(x,y);time.sleep(.12)
    U.mouse_event(2,0,0,0,0);time.sleep(.035);U.mouse_event(4,0,0,0,0);time.sleep(.32)

def scroll_to(hwnd,name,kind=50000,right=False):
    l,t,r,b=rect(hwnd)
    for _ in range(24):
        node=find_control(hwnd,name,kind,right)
        if node:
            q=node.CurrentBoundingRectangle;cy=(q.top+q.bottom)//2
            # UIA can expose a child rectangle even when the outer Flickable
            # clips it below its viewport. Aim at a stable central y-band,
            # not at a just barely visible or covered edge.
            if q.right>q.left+4 and q.bottom>q.top+4 and t+140<=cy<=b-105 and not node.CurrentIsOffscreen:
                time.sleep(.18);return
            delta=120 if cy<t+140 else -120 if cy<b+150 else -240
        else:delta=-240
        U.SetCursorPos(l+int((r-l)*.52),t+(b-t)//2)
        U.mouse_event(0x800,0,0,delta,0);time.sleep(.28)
    snap(hwnd,"99-scroll-failure.png");raise RuntimeError("Native scroll did not reveal "+name)

def stored_settings(path):
    conn=sqlite3.connect(Path(path).as_uri()+"?mode=ro",uri=True,timeout=4)
    try:
        row=conn.execute("SELECT body FROM fields WHERE name='conversion_settings'").fetchone()
        return json.loads(row[0]) if row else {}
    finally:conn.close()
def snap(hwnd,name):
    dest=Path(os.environ.get("QY_UI_PREVIEW","ui-preview"));dest.mkdir(parents=True,exist_ok=True)
    ImageGrab.grab(bbox=rect(hwnd)).save(dest/name)

def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="QY-workbench-native-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);data=root/"data";data.mkdir();other=root/"workbench-output";other.mkdir()
        db=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        d=dict(db.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["conversion_settings"]={"directory":str(other),"collision":"ask"}
        d["floating"]={**d.get("floating",{}),"reduce_motion":True,"start_docked":False}
        db.commit(d);db.close()
        a=root/"Filee-inspired-generated.png";Image.new("RGBA",(160,92),(90,140,218,145)).save(a);before=hash(a)
        p=sp.Popen([str(exe),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        try:
            h=until(lambda:win("轻延 · 3.0.45"),45,"native v3.0.45 main window")
            activate(h)
            w,hgt=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
            U.MoveWindow(h,10,10,min(w-20,1040),min(hgt-36,760),True)
            click(h,"格式转换");time.sleep(.4)
            for name in ("图片","PDF","文字","数据","音频","视频","压缩包","字幕"):
                click(h,name)
            click(h,"全部");snap(h,"10-windows-workbench-catalog.png")
            click(h,"图片");assert find_button(h,"转换为 WebP").CurrentIsEnabled
            assert find_button(h,"转换为 PNG").CurrentIsEnabled
            # Actual local second-instance Explorer route presents selected file in the real main panel.
            child=sp.run([str(exe),"--data-dir",str(data),"--convert-shell","panel",str(a)],timeout=40)
            assert child.returncode==0,child.returncode
            time.sleep(.4);activate(h);click(h,"图片")
            assert not find_button(h,"转换为 PNG").CurrentIsEnabled
            click(h,"转换为 WebP");snap(h,"11-windows-selected-target.png")
            click(h,"转换参数");time.sleep(.3);snap(h,"12-windows-conversion-parameters.png")
            click(h,"完成");click(h,"开始转换")
            out=other/"Filee-inspired-generated.webp"
            until(lambda:out.is_file() and out.stat().st_size>0,45,"native real workbench click generated output")
            with Image.open(out) as im:assert im.size==(160,92)
            assert hash(a)==before
            snap(h,"13-windows-conversion-history.png")
            click(h,"环形选择")
            donut=until(lambda:win("轻延 · 格式转换"),8,"native clickable donut from selected files")
            snap(donut,"14-windows-click-donut.png")
            U.SetCursorPos(*target(donut));time.sleep(.12);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
            jpg=root/"Filee-inspired-generated.jpg"
            until(lambda:jpg.is_file() and jpg.stat().st_size>0,40,"actual click-mode JPG")
            with Image.open(jpg) as im:assert im.size==(160,92)
            activate(h);click(h,"设置");click(h,"格式转换",right=True)
            click(h,"触发修饰键",kind=50003,right=True)
            # Real ComboBox click opens its options; Alt is the second visible entry.
            click(h,"Alt",kind=0,right=True)
            until(lambda:find_control(h,"当前触发修饰键：Alt",kind=0),7,"real Alt dynamic settings hint")
            snap(h,"15-windows-dynamic-alt-settings.png")
            scroll_to(h,"编辑背面",right=True);snap(h,"15a-settings-before-back.png")
            click(h,"编辑背面",right=True);snap(h,"15b-settings-selected-back.png")
            scroll_to(h,"选择 PNG",kind=0,right=True);snap(h,"15c-settings-before-png.png")
            click(h,"选择 PNG",kind=0,right=True);snap(h,"15d-settings-after-png.png")
            print("Synthetic stored profiles:",stored_settings(data/"clipmini-v3.sqlite").get("ring_profiles",{}),flush=True)
            # Actual native three-pane function selection must persist to the source profile.
            until(lambda:stored_settings(data/"clipmini-v3.sqlite").get("ring_profiles",{}).get("图片",{}).get("back",[None])[0]=="png",7,"native profile back replacement persisted")
            # Drag an occupied wedge on the actual Windows three-column editor.
            scroll_to(h,"环形槽位预览",kind=0)
            def wedge_point(i):
                node=until(lambda:shown_control(h,"环形槽位预览",kind=0),6,"visible ring layout")
                q=node.CurrentBoundingRectangle;angle=-math.pi/2+i*math.pi/4
                radius=(min(q.right-q.left,q.bottom-q.top)/2-13)*.68
                return round((q.left+q.right)/2+math.cos(angle)*radius),round((q.top+q.bottom)/2+math.sin(angle)*radius)
            snap(h,"16a-before-physical-wedge-drag.png")
            profile=stored_settings(data/"clipmini-v3.sqlite")["ring_profiles"]["图片"]["back"]
            assert len(profile)>=2
            def drag_wedge(a,b):
                def exposed(point):
                    U.WindowFromPoint.restype=W.HWND;U.GetAncestor.restype=W.HWND
                    hit=U.WindowFromPoint(W.POINT(*point))
                    return hit and (hit==h or U.GetAncestor(W.HWND(hit),2)==h)
                p0,p1=wedge_point(a),wedge_point(b)
                print("Physical ring wedge",a,b,p0,p1,"window",rect(h),flush=True)
                until(lambda:exposed(p0) and exposed(p1),7,"ring slots are visible and unobscured")
                U.SetCursorPos(*p0);time.sleep(.1);U.mouse_event(2,0,0,0,0)
                try:slide(p0,p1,16)
                finally:U.mouse_event(4,0,0,0,0)
                time.sleep(.25)
                print('Profile after physical drag:',stored_settings(data/'clipmini-v3.sqlite').get('ring_profiles'),flush=True)
                snap(h,f'16-drag-{a}-to-{b}.png')
            drag_wedge(0,1)
            until(lambda:stored_settings(data/"clipmini-v3.sqlite")["ring_profiles"]["图片"]["back"]==[profile[1],profile[0]]+profile[2:],7,"physical wedge reorder persisted")
            drag_wedge(1,0)
            until(lambda:stored_settings(data/"clipmini-v3.sqlite")["ring_profiles"]["图片"]["back"]==profile,7,"physical wedge reorder restored")
            print("PASS exact packaged physical drag rearranged and restored real profile slots",flush=True)
            snap(h,"16-windows-three-pane-profile-editor.png")
            # Using the newly selected back-face target on two files in different folders must
            # produce a result in each source folder, even when workbench saves elsewhere.
            north=root/"north";north.mkdir();south=root/"south";south.mkdir()
            a1=north/"one.jpg";a2=south/"two.jpg"
            for pth in (a1,a2):Image.new("RGB",(160,92),(70,120,200)).save(pth)
            h1,h2=hash(a1),hash(a2)
            q=sp.run([str(exe),"--data-dir",str(data),"--convert-shell","ring",str(a1),str(a2)],timeout=40)
            assert q.returncode==0,q.returncode
            donut=until(lambda:win("轻延 · 格式转换"),10,"native custom-click donut")
            key(9);time.sleep(.13);key(9,False);time.sleep(.24)
            snap(donut,"17-windows-custom-back-ring.png")
            U.SetCursorPos(*target(donut,count=8));time.sleep(.1);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
            until(lambda:(north/"one.png").exists() and (south/"two.png").exists(),45,"two actual source-adjacent outputs selected via saved back slot")
            assert hash(a1)==h1 and hash(a2)==h2
            assert {p.name for p in other.iterdir()}=={"Filee-inspired-generated.webp"}
            assert hash(a)==before
            print("PASS native configurable face, real Alt hint, persisted replacement, native click multimode separate source-near outputs",flush=True)
            print("PASS exact frozen Windows native workbench: catalog tabs, no-file capability, shell selection, incompatible targets, real button click converted WebP",flush=True)
        finally:
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)

if __name__=="__main__":main()
