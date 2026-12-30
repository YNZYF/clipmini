"""Run the source or frozen app against synthetic external targets on a disposable Windows runner."""
import ctypes as C
from ctypes import wintypes as W
import os, subprocess as sp, time, tempfile, pathlib, zipfile, sys, xml.etree.ElementTree as ET
from clipmini_qt.store import Store

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Synthetic Windows runner only")
U=C.windll.user32
U.GetForegroundWindow.restype=W.HWND
U.SetProcessDpiAwarenessContext(C.c_void_p(-4))
SOURCE_MODE="--source" in sys.argv
STRESS_MODE=SOURCE_MODE or "--native-stress" in sys.argv
VERSION=pathlib.Path(__file__).resolve().parents[1].joinpath("VERSION").read_text(encoding="utf-8").strip()
ONE="轻延-青花瓷-2701"+("🙂" if STRESS_MODE else "")
MULTI="甲\t乙\n丙\t丁"
LONG="合成长文本🙂\t单元格\n"+("完整中文记录 "*2400)+"唯一尾部标记"
def until(f,secs,what):
    end=time.monotonic()+secs
    while time.monotonic()<end:
        q=f()
        if q:return q
        time.sleep(.10)
    raise RuntimeError("Timed out: "+what)
def title(hwnd):
    buf=C.create_unicode_buffer(512)
    U.GetWindowTextW(W.HWND(hwnd),buf,len(buf))
    return buf.value
def window(fragment):
    found=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def cb(h,_):
        if U.IsWindowVisible(h) and fragment in title(h):found.append(h)
        return True
    U.EnumWindows(cb,0)
    return found[0] if found else 0
def rect(h):
    r=W.RECT()
    if not U.GetWindowRect(W.HWND(h),C.byref(r)):raise RuntimeError("Window rectangle lost")
    return r
def click(h,x,y):
    r=rect(h); U.SetCursorPos(r.left+x,r.top+y); time.sleep(.06)
    U.WindowFromPoint.restype=W.HWND
    hit=U.WindowFromPoint(W.POINT(r.left+x,r.top+y))
    U.GetAncestor.restype=W.HWND
    if hit!=h and U.GetAncestor(W.HWND(hit),2)!=h:raise RuntimeError("Synthetic target click would hit another window")
    U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
def chord(*keys):
    for vk,scan in keys:U.keybd_event(vk,scan,0,0)
    for vk,scan in reversed(keys):U.keybd_event(vk,scan,2,0)
def own(h):
    U.SetForegroundWindow(W.HWND(h))
    if U.GetForegroundWindow()!=h:
        r=rect(h);click(h, min(180,(r.right-r.left)//2),min(120,(r.bottom-r.top)//2))
    until(lambda:U.GetForegroundWindow()==h,4,"fixture foreground")
def pick(h,which=0,lock_root=None):
    if U.GetForegroundWindow()!=h:raise RuntimeError("Expected original focused target")
    chord((18,56),(86,47))
    panel=until(lambda:window("轻延 · 剪贴板"),7,"open Alt+V in exact portable")
    time.sleep(.30)
    # Qt QML quick rows are 52 px single-line and 62 px wrap-height; first row spans y=58..110.
    # Existing source tests exercise this same visible UI using real mouse coordinates.
    r=rect(panel)
    scale=U.GetDpiForWindow(W.HWND(panel))/96.0
    locker=None
    try:
        if lock_root is not None:
            # A separate process genuinely holds the Win32 clipboard lock
            # during the real row click. It does not read or replace content.
            ready=lock_root/("lock-"+str(time.time_ns())+".ready")
            code=("import ctypes,time,pathlib,sys; u=ctypes.windll.user32; "
                  "end=time.monotonic()+2; "
                  "exec('while not u.OpenClipboard(None):\\n assert time.monotonic()<end\\n time.sleep(.03)'); "
                  "pathlib.Path(sys.argv[1]).touch(); time.sleep(.85); u.CloseClipboard()")
            locker=sp.Popen([sys.executable,"-c",code,str(ready)],creationflags=sp.CREATE_NO_WINDOW)
            until(ready.exists,3,"independent Win32 clipboard lock held")
        click(panel,int(100*scale),int((83+which*58)*scale))
        until(lambda:not window("轻延 · 剪贴板"),5,"successful single dispatch and panel close")
    finally:
        if locker:
            try:locker.wait(timeout=4)
            except sp.TimeoutExpired:terminate(locker)
def terminate(p):
    if p and p.poll() is None:
        sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=12)
def make_ods(file):
    office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    tab="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    txt="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    content=f'''<?xml version="1.0" encoding="UTF-8"?>
    <office:document-content xmlns:office="{office}" xmlns:table="{tab}" xmlns:text="{txt}" office:version="1.3">
    <office:body><office:spreadsheet><table:table table:name="Sheet1">
    <table:table-row><table:table-cell/><table:table-cell office:value-type="string"><text:p>DO-NOT-TOUCH</text:p></table:table-cell></table:table-row>
    <table:table-row><table:table-cell office:value-type="string"><text:p>SECOND-ROW</text:p></table:table-cell></table:table-row>
    </table:table></office:spreadsheet></office:body></office:document-content>'''
    manifest='''<?xml version="1.0" encoding="UTF-8"?>
    <manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">
    <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
    <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'''
    with zipfile.ZipFile(file,"w") as z:
        z.writestr("mimetype","application/vnd.oasis.opendocument.spreadsheet",compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml",content);z.writestr("META-INF/manifest.xml",manifest)
def read_ods(file):
    n={"t":"urn:oasis:names:tc:opendocument:xmlns:table:1.0","x":"urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
    try:
        with zipfile.ZipFile(file) as z: doc=ET.fromstring(z.read("content.xml"))
        rows=doc.findall(".//t:table/t:table-row",n)
        vals=[]
        for row in rows[:2]:
            names=[]
            for cell in row.findall("t:table-cell",n)[:2]:
                names.append("".join(v.text or "" for v in cell.findall("x:p",n)))
            vals.append(names)
        return vals
    except (OSError,zipfile.BadZipFile,ET.ParseError):return []
def browser_test(root,browser,label):
    page=root/("grid-"+label+".html"); profile=root/("browser-"+label)
    # Real normal-browser window, canvas-rendered cells and a visibly separate
    # native keyboard target. No Feishu account, network, SDK or private data.
    page.write_text(r"""<!doctype html><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
    <title>QY_GRID_READY</title><style>body{font:18px sans-serif}canvas{border:1px solid #048}
    #receiver{position:absolute;left:1px;top:1px;width:1px;height:1px;opacity:.01;resize:none}
    #ordinary{display:block;width:500px;height:38px;margin:12px;resize:none}</style>
    <textarea id=ordinary aria-label="Synthetic ordinary input"></textarea><canvas id=canvas width=640 height=320 aria-label="Synthetic test grid"></canvas><textarea id=receiver aria-label="Grid keyboard target"></textarea>
    <script>let count=0, key=false, selected=false, cells=[['KEEP','B1','C1'],['A2','B2','C2'],['A3','B3','C3']];
    const view=document.getElementById('canvas'), input=document.getElementById('receiver'), ordinary=document.getElementById('ordinary'), ctx=view.getContext('2d');
    const one=__ONE__, longText=__LONG__;
    let ordinaryEvents=0, ordinaryKey=false;
    ordinary.onfocus=()=>document.title='QY_ORDINARY_FOCUS';
    ordinary.oninput=()=>document.title=(ordinary.value===(ordinaryEvents===2?longText:one)&&ordinaryEvents>=1&&ordinaryKey?'QY_ORDINARY_OK_':'QY_ORDINARY_BAD_')+ordinaryEvents;
    function draw(){ctx.clearRect(0,0,640,320);ctx.font='18px sans-serif';
    for(let r=0;r<3;r++)for(let c=0;c<3;c++){
      ctx.fillStyle=selected&&r===1&&c===1?'#d4efff':'#fff';ctx.fillRect(c*190,r*95,190,95);
      ctx.strokeStyle='#789';ctx.strokeRect(c*190,r*95,190,95);ctx.fillStyle='#123';ctx.fillText(cells[r][c],c*190+10,r*95+35);
    }}
    view.onclick=()=>{selected=true;draw();input.focus({preventScroll:true});document.title='QY_GRID_READY_FOCUSED';};
    document.addEventListener('keydown',e=>{if(e.code==='KeyV')key=(e.ctrlKey&&!e.shiftKey&&!e.altKey);},true);
    document.addEventListener('paste',e=>{
      if(document.activeElement===ordinary){ordinaryEvents++;ordinaryKey=key;key=false;return;}
      e.preventDefault();let t=e.clipboardData.getData('text/plain').replace(/\r\n/g,'\n'), rows=t.split('\n').map(s=>s.split('\t'));
      let good=key&&document.hasFocus()&&document.activeElement===input&&selected&&(count===0?t===one:JSON.stringify(rows)===JSON.stringify([['甲','乙'],['丙','丁']]));
      rows.forEach((row,r)=>row.forEach((v,c)=>{if(c<2&&r<2)cells[1+r][1+c]=v;}));
      good=good&&cells[0][0]==='KEEP'&&cells[1][0]==='A2'&&cells[2][0]==='A3'&&(count===0?cells[1][1]===one&&cells[1][2]==='C2':cells[1][1]==='甲'&&cells[1][2]==='乙'&&cells[2][1]==='丙'&&cells[2][2]==='丁');
      draw();document.title=(good?'QY_GRID_OK_':'QY_GRID_BAD_')+(++count);key=false;
    },true);draw();document.title='QY_GRID_READY_SCRIPT';</script>""".replace("__ONE__",__import__("json").dumps(ONE,ensure_ascii=False)).replace("__LONG__",__import__("json").dumps(LONG if STRESS_MODE else "",ensure_ascii=False)),encoding="utf-8")
    p=sp.Popen([str(browser),"--user-data-dir="+str(profile),"--no-first-run","--disable-sync","--disable-background-networking","--no-default-browser-check","--force-renderer-accessibility","--new-window","--start-maximized",page.as_uri()])
    try:
        h=until(lambda:window("QY_GRID_READY_SCRIPT"),30,label+" web fixture script running")
        own(h);time.sleep(.4)
        # Actual rendered HTML canvas bounds via Windows accessibility, never a
        # synthetic DOM event or a guessed screen position.
        from clipmini_qt.selection import automation
        client,api=automation();element=client.ElementFromHandle(h)
        if STRESS_MODE:
            ordinary_condition=client.CreatePropertyCondition(30005,"Synthetic ordinary input")
            def ordinary():
                found=element.FindFirst(4,ordinary_condition)
                if not found:return None
                q=found.CurrentBoundingRectangle
                return q if q.right-q.left>100 else None
            q=until(ordinary,10,label+" ordinary editable text field")
            r=rect(h);click(h,int((q.left+q.right)/2-r.left),int((q.top+q.bottom)/2-r.top))
            until(lambda:"QY_ORDINARY_FOCUS" in title(h),5,"ordinary native browser input focused")
            pick(h,0,root)
            until(lambda:"QY_ORDINARY_OK_1" in title(h),6,"ordinary input pastes once after real lock releases")
            time.sleep(.35);assert "QY_ORDINARY_OK_1" in title(h)
            print("SOURCE:" if SOURCE_MODE else "EXACT INSTALLED:",label,"native Win32 lock released, ordinary input received exact Unicode once",flush=True)
            # Actual Ctrl+A, actual Alt+V and pointer clicks; no DOM injection.
            for n in range(2,10):
                chord((17,29),(65,30))
                pick(h,2 if n==2 else 0,root if n in (2,6) else None)
                until(lambda:f"QY_ORDINARY_OK_{n}" in title(h),7,f"exact ordinary input choice {n}")
                time.sleep(.10)
                assert f"QY_ORDINARY_OK_{n}" in title(h)
            print("SOURCE:" if SOURCE_MODE else "EXACT INSTALLED:",label,"9 consecutive real Unicode choices, long text with unique tail, three independent actual locks, each exactly once",flush=True)
        condition=client.CreatePropertyCondition(30005,"Synthetic test grid")
        def canvas():
            found=element.FindFirst(4,condition)
            if not found:return None
            q=found.CurrentBoundingRectangle
            return q if q.right-q.left>150 and q.bottom-q.top>100 else None
        q=until(canvas,10,label+" actual visible Canvas")
        print(label,"canvas physical bounds",q.left,q.top,q.right,q.bottom,"window",rect(h).left,rect(h).top,rect(h).right,rect(h).bottom,flush=True)
        # Pointer clicks into the real B2 rectangle. The selected cell and
        # receiver focus acknowledgement must be visible before opening panel.
        r=rect(h)
        click(h,int(q.left+(q.right-q.left)*.44-r.left),int(q.top+(q.bottom-q.top)*.44-r.top))
        until(lambda:"QY_GRID_READY_FOCUSED" in title(h),5,label+" real selected canvas cell and focused keyboard receiver")
        pick(h,0)
        until(lambda:"QY_GRID_OK_1" in title(h),5,"actual single-cell output")
        print("SOURCE:" if "--source" in sys.argv else "PACKAGED:",label,"actual ordinary tab selected canvas cell received one and only one native Unicode paste",flush=True)
        pick(h,1)
        until(lambda:"QY_GRID_OK_2" in title(h),6,"actual 2x2 TSV cells")
        time.sleep(.4)
        assert "QY_GRID_OK_2" in title(h)
        print("SOURCE:" if "--source" in sys.argv else "PACKAGED:",label,"canvas-backed 2x2 selected grid received original tabs/newlines in exactly one paste; neighboring cells unchanged",flush=True)
    except Exception:
        # No screenshot capture or upload from the source-only public CI path.
        if not STRESS_MODE:
            from PIL import ImageGrab
            where=pathlib.Path(os.environ.get("QY_UI_PREVIEW","sheet-preview"))
            where.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab().save(where/(label+"-failure.png"))
        print("Synthetic browser state:",title(h) if "h" in locals() else "not found",flush=True)
        raise
    finally:terminate(p)
def calc_test(root):
    file=root/"QY_Only_Synthetic_Sheet.ods";make_ods(file)
    exe=pathlib.Path(os.environ["ProgramFiles"])/"LibreOffice/program/soffice.exe"
    if not exe.is_file():raise RuntimeError("Official LibreOffice fixture not installed")
    p=sp.Popen([str(exe),"-env:UserInstallation="+(root/"office-profile").as_uri(),"--norestore","--nodefault","--nologo",str(file)])
    try:
        h=until(lambda:window("QY_Only_Synthetic_Sheet"),45,"actual Calc sheet")
        own(h);chord((17,29),(36,71));time.sleep(.30)
        pick(h,0)
        chord((17,29),(83,31))
        v=until(lambda:(v if v and v[0] and v[0][0]==ONE else None) if (v:=read_ods(file)) else None,18,"actual Calc saved first cell from quick panel")
        assert v[0][1]=="DO-NOT-TOUCH" and v[1][0]=="SECOND-ROW",v
        print(("SOURCE:" if "--source" in sys.argv else "PACKAGED:")+" real LibreOffice Calc saved the selected A1 cell; adjacent cells unchanged",flush=True)
        U.PostMessageW(W.HWND(h),0x10,0,0);time.sleep(.45)
    finally:terminate(p)
def main():
    source_mode="--source" in sys.argv
    exe=None if source_mode else pathlib.Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True,prefix="QY-Synthetic-") as temp:
        root=pathlib.Path(temp);data=root/"app";data.mkdir()
        s=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        if STRESS_MODE:s.capture(LONG,[])
        s.capture(MULTI,[]);s.capture(ONE,[])
        d=dict(s.data);d["privacy_mode"]="offline";d["auto_update"]=False;d["floating"]={**d.get("floating",{}),"clip_grid":True,"clip_pinned":False,"reduce_motion":True,"translation_key":False,"text_bar":False,"image_bar":False}
        s.commit(d);s.db.close()
        command=[sys.executable,str(pathlib.Path(__file__).resolve().parents[1]/"run_qt.py")] if source_mode else [str(exe)]
        p=sp.Popen(command+["--data-dir",str(data)])
        try:
            until(lambda:window("轻延 · "+VERSION),35,"packaged app main window")
            if "--calc-only" not in sys.argv:
                chrome=pathlib.Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
                edge=pathlib.Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
                for browser,label in [(chrome,"Chrome"),(edge,"Edge")]:
                    if "--chrome-only" in sys.argv and label!="Chrome" or "--edge-only" in sys.argv and label!="Edge":continue
                    if not browser.exists():raise RuntimeError(label+" fixture browser not available")
                    browser_test(root,browser,label)
            if "--browser-only" not in sys.argv:calc_test(root)
        finally:terminate(p)
if __name__=="__main__":main()
