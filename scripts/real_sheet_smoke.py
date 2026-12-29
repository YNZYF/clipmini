"""Use the actual frozen app and real external cell targets in a disposable Windows session."""
import ctypes as C
from ctypes import wintypes as W
import os, subprocess as sp, time, tempfile, pathlib, zipfile, sys, xml.etree.ElementTree as ET
from clipmini_qt.store import Store

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Synthetic Windows runner only")
U=C.windll.user32
U.GetForegroundWindow.restype=W.HWND
U.SetProcessDpiAwarenessContext(C.c_void_p(-4))
ONE="轻延-青花瓷-2701"
MULTI="甲\t乙\n丙\t丁"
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
def pick(h,which=0):
    if U.GetForegroundWindow()!=h:raise RuntimeError("Expected original focused target")
    chord((18,56),(86,47))
    panel=until(lambda:window("轻延 · 剪贴板"),7,"open Alt+V in exact portable")
    time.sleep(.30)
    # Qt QML quick rows are 52 px single-line and 62 px wrap-height; first row spans y=58..110.
    # Existing source tests exercise this same visible UI using real mouse coordinates.
    r=rect(panel)
    scale=U.GetDpiForWindow(W.HWND(panel))/96.0
    click(panel,int(100*scale),int((83+which*58)*scale))
    until(lambda:not window("轻延 · 剪贴板"),5,"successful single dispatch and panel close")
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
def browser_test(root):
    page=root/"grid.html"; profile=root/"browser-profile"
    page.write_text("""<!doctype html><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
    <title>QY_GRID_READY</title><style>body{font:18px sans-serif}#cell{width:95vw;min-height:250px;border:1px solid #048}td{width:90px}</style>
    <div id=cell role=grid tabindex=0><table><tr><td>A1</td><td>B1</td></tr><tr><td>A2</td><td>B2</td></tr></table></div>
    <script>let count=0, key=false;
    cell.onkeydown=e=>key=(e.ctrlKey&&e.code==='KeyV'&&!e.altKey);
    cell.onpaste=e=>{e.preventDefault();let t=e.clipboardData.getData('text/plain').replace(/\\r\\n/g,'\\n'), rows=t.split('\\n').map(s=>s.split('\\t'));
     let good=key&&document.activeElement===cell&&(count===0?t==='轻延-青花瓷-2701':JSON.stringify(rows)===JSON.stringify([['甲','乙'],['丙','丁']]));
     let td=cell.querySelectorAll('td'); if(count===0){td[0].textContent=t;}else{rows.flat().forEach((v,i)=>td[i].textContent=v);}
     document.title=(good?'QY_GRID_OK_':'QY_GRID_BAD_')+(++count);key=false;};cell.focus();cell.onclick=()=>cell.focus();</script>""",encoding="utf-8")
    browser=pathlib.Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
    if not browser.exists():browser=pathlib.Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
    p=sp.Popen([str(browser),"--user-data-dir="+str(profile),"--no-first-run","--disable-sync","--disable-background-networking","--no-default-browser-check","--app="+page.as_uri()])
    try:
        h=until(lambda:window("QY_GRID_READY"),30,"isolated real Chromium grid")
        own(h);time.sleep(.2)
        pick(h,0)
        until(lambda:"QY_GRID_OK_1" in title(h),5,"actual single-cell output")
        print("PACKAGED: actual Chromium focused cell received one and only one Unicode paste",flush=True)
        pick(h,1)
        until(lambda:"QY_GRID_OK_2" in title(h),6,"actual 2x2 TSV cells")
        time.sleep(.4)
        assert "QY_GRID_OK_2" in title(h)
        print("PACKAGED: actual Chromium 2x2 grid received original tabs/newlines in exactly one paste",flush=True)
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
        print("PACKAGED: real LibreOffice Calc saved the selected A1 cell; adjacent cells unchanged",flush=True)
        U.PostMessageW(W.HWND(h),0x10,0,0);time.sleep(.45)
    finally:terminate(p)
def main():
    exe=pathlib.Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True,prefix="QY-Synthetic-") as temp:
        root=pathlib.Path(temp);data=root/"app";data.mkdir()
        s=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        s.capture(MULTI,[]);s.capture(ONE,[])
        d=dict(s.data);d["privacy_mode"]="offline";d["auto_update"]=False;d["floating"]={**d.get("floating",{}),"clip_grid":False,"clip_pinned":False,"reduce_motion":True,"translation_key":False,"text_bar":False,"image_bar":False}
        s.commit(d);s.db.close()
        p=sp.Popen([str(exe),"--data-dir",str(data)])
        try:
            until(lambda:window("轻延 · 3.0.40"),35,"packaged app main window")
            browser_test(root)
            calc_test(root)
        finally:terminate(p)
if __name__=="__main__":main()
