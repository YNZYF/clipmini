"""Real Windows focus-sensitive clipboard acceptance, synthetic directories only."""
import ctypes as C
from ctypes import wintypes as W
import os, pathlib, sys, tempfile, time, subprocess as sp
from clipmini_qt.clip_target import focus_target
from clipmini_qt.selection import automation
from scripts.real_sheet_smoke import U, until, window, click, rect, own, chord, terminate, title
from scripts.ole_ring_smoke import item, selected
from clipmini_qt.store import Store

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
    raise SystemExit("Synthetic disposable runner only")
ROOT=pathlib.Path(__file__).resolve().parents[1]
VALUE="QY-剪贴板-名称"
PANEL="轻延 · 剪贴板"
CLIENT,API=automation()

def focus_info():
    native=focus_target()
    e=CLIENT.GetFocusedElement()
    typ=e.CurrentControlType if e else 0
    hwnd=e.CurrentNativeWindowHandle if e else 0
    return native,typ,hwnd

def value(h):
    if U.GetForegroundWindow()!=h:return None
    el=CLIENT.GetFocusedElement()
    if not el or el.CurrentControlType not in (50004,50003):return None
    pat=el.GetCurrentPattern(10002)
    if not pat:return None
    try:
        v=pat.QueryInterface(API.IUIAutomationValuePattern)
        return None if v.CurrentIsReadOnly else str(v.CurrentValue)
    except (OSError,AttributeError):return None

def shot(label,h):
    try:
        print(label, "focus", focus_info(), "edit",repr(value(h)),
              "foreground",hex(U.GetForegroundWindow() or 0), "panel",hex(window(PANEL) or 0),flush=True)
    except OSError as exc:print(label,"UIA changed",type(exc).__name__,flush=True)
    return value(h)

def start_app(data,shortcut,exe=None,docked=False,animated=False,pinned=False):
    data.mkdir();s=Store(data/"clipmini-v3.sqlite",data/"unused.json")
    s.capture(VALUE,[])
    d=dict(s.data);d["privacy_mode"]="offline";d["auto_update"]=False
    d["floating"]={**d.get("floating",{}),"clip_hotkey":shortcut,"clip_pinned":pinned,"clip_width":392,
        "reduce_motion":not animated,"start_docked":False,"translation_key":False,"text_bar":False,"image_bar":False}
    s.commit(d);s.db.close()
    p=sp.Popen(([str(exe)] if exe else [sys.executable,str(ROOT/"run_qt.py")])+["--data-dir",str(data)])
    h=until(lambda:window("轻延 · "+("3.0.52" if exe and "352" in str(exe) else (ROOT/"VERSION").read_text().strip())),50,"app startup")
    if docked:
        U.PostMessageW(W.HWND(h),0x10,0,0)
        until(lambda:not U.IsWindowVisible(W.HWND(h)),5,"real close-to-dock")
        time.sleep(.3)
    return p

def make_explorer(folder,name,is_file=False,new=False):
    folder.mkdir()
    f=folder/name
    if is_file:f.write_text("synthetic",encoding="ascii")
    else:f.mkdir()
    another=folder/"QY-neighbor"
    another.mkdir()
    sp.Popen(["explorer.exe","/n,/select,"+str(f)])
    h=until(lambda:window(folder.name),20,"synthetic file explorer")
    own(h)
    point=until(lambda:item(h,name),15,"visible synthetic Explorer item")
    r=rect(h);click(h,point[0]-r.left,point[1]-r.top)
    until(lambda:selected(h,name),6,"synthetic item selected")
    if new:
        existing=set(folder.iterdir())
        chord((17,29),(16,42),(78,49))
        f=until(lambda:next(iter(set(folder.iterdir())-existing),None),5,"actual new folder created")
    else:chord((113,60))
    expected=f.stem if f.is_file() else f.name
    before=until(lambda:v if (v:=value(h)) and expected in v else None,7,"actual Explorer inline naming field for "+expected)
    return h,f,another,before

def close_explorer(h):
    if h and U.IsWindow(W.HWND(h)):
        U.PostMessageW(W.HWND(h),0x10,0,0);time.sleep(.5)

def dispatch_shortcut(h,shortcut,has_panel=True,verify=False):
    keys=((18,56),(86,47)) if shortcut=="Alt+V" else ((17,29),(16,42),(119,66))
    for vk,scan in keys[:-1]:U.keybd_event(vk,scan,0,0)
    time.sleep(.15);shot("modifier down",h)
    vk,scan=keys[-1];U.keybd_event(vk,scan,0,0)
    time.sleep(.25);shot("key down",h)
    if has_panel:
        until(lambda:window(PANEL),7,"actual shortcut opens panel")
        shot("panel shown with chord held",h)
    for vk,scan in reversed(keys):U.keybd_event(vk,scan,2,0)
    time.sleep(.35);after=shot("released",h)
    return after

def diagnostic(root,shortcut,app):
    folder=root/("QY_DIAG_"+("APP_" if app else "DUMMY_")+shortcut.replace("+","_"))
    p=h=None
    try:
        if app:p=start_app(root/(folder.name+"_app"),shortcut)
        else:
            mods,key=(1,86) if shortcut=="Alt+V" else (6,119)
            assert U.RegisterHotKey(None,1234,mods|0x4000,key)
        h,f,another,before=make_explorer(folder,"QY-original")
        print("DIAGNOSTIC",shortcut,"app",app,"before",repr(before),flush=True)
        after=dispatch_shortcut(h,shortcut,app)
        print("RESULT",shortcut,"app",app,"preserved",before==after,flush=True)
        if app and window(PANEL):
            chord((27,1));time.sleep(.2)
        if value(h):chord((27,1))
    finally:
        close_explorer(h)
        if p:terminate(p)
        if not app:U.UnregisterHotKey(None,1234)

def panel_pick(closes=True):
    panel=until(lambda:window(PANEL),7,"visible clipboard panel")
    U.GetWindowLongPtrW.restype=C.c_ssize_t
    assert U.GetWindowLongPtrW(W.HWND(panel),-20)&0x08000000,"native quick panel must not accept activation"
    bounds=rect(panel)
    scale=(bounds.right-bounds.left)/392.0
    click(panel,int(100*scale),int(83*scale))
    if closes:until(lambda:not window(PANEL),6,"one native paste and panel closes")
    else:time.sleep(.6)

def open_panel(shortcut="Alt+V"):
    keys=((18,56),(86,47)) if shortcut=="Alt+V" else ((17,29),(16,42),(119,66))
    chord(*keys);return until(lambda:window(PANEL),7,"actual registered shortcut opens panel")

def clear_panel(shortcut="Alt+V"):
    if not window(PANEL):return
    keys=((18,56),(86,47)) if shortcut=="Alt+V" else ((17,29),(16,42),(119,66))
    chord(*keys);until(lambda:not window(PANEL),3,"repeat shortcut closes panel")

def check_explorer(root,shortcut,app_dir,exe=None,docked=False,animated=False):
    p=h=None
    results=[]
    try:
        p=start_app(app_dir,shortcut,exe=exe,docked=docked,animated=animated)
        for kind in ("new","folder","file","new","file"):
            folder=root/("QY_"+kind+"_"+str(len(results))+"_"+app_dir.name)
            h,f,another,before=make_explorer(folder,"QY-original"+(".txt" if kind=="file" else ""),is_file=kind=="file",new=kind=="new")
            original=focus_target()
            print("CHECK",kind,shortcut,"docked",docked,"animated",animated,"exe",bool(exe),"original",original,flush=True)
            keys=((18,56),(86,47)) if shortcut=="Alt+V" else ((17,29),(16,42),(119,66))
            chord(*keys)
            until(lambda:window(PANEL),7,"quick real shortcut opens panel")
            time.sleep(.28);after=shot("quick released",h)
            preserved=after==before and focus_target()==original
            success=False
            if preserved:
                try:
                    panel_pick()
                    expected=VALUE+(".txt" if kind=="file" else "")
                    after_paste=until(lambda:(v if v and (v==expected or (kind=="file" and v==VALUE)) else None) if (v:=value(h)) else None,4,"native rename remained editing and exact selected clipboard text")
                    assert f.exists() and another.exists(),"paste automatically committed or changed neighboring item"
                    assert focus_target()==original,"native focus child changed during paste"
                    print("PASS",kind,"retained editing and neighboring item; text",repr(after_paste),flush=True)
                    if len(results)%2:
                        chord((27,1));until(f.exists,2,"cancel preserved original")
                        assert not (folder/expected).exists()
                    else:
                        chord((13,28));until(lambda:(folder/expected).exists(),4,"actual user-confirmed filename")
                        assert another.exists() and not f.exists()
                    success=True
                except Exception as exc:print("PASTE FAILED",type(exc).__name__,str(exc),flush=True)
            else:print("FOCUS LOST",kind,"before",repr(before),"after",repr(after),flush=True)
            results.append((kind,preserved,success))
            if window(PANEL):clear_panel(shortcut)
            if value(h):chord((27,1))
            close_explorer(h);h=None
        # Repeated hotkey and explicit cancellation must not finish the
        # underlying edit merely because the quick panel is shown/hidden.
        h,f,another,before=make_explorer(root/("QY_CANCEL_"+app_dir.name),"QY-original")
        original=focus_target()
        open_panel(shortcut);clear_panel(shortcut)
        assert value(h)==before and focus_target()==original,"toggle changed original edit"
        open_panel(shortcut)
        U.keybd_event(27,1,0,0);time.sleep(.12);U.keybd_event(27,1,2,0)
        until(lambda:not window(PANEL),4,"Esc dismisses quick panel")
        assert f.exists() and another.exists() and value(h) is None,"Esc did not cancel only the synthetic rename"
        close_explorer(h);h=None
        print("PASS repeated shortcut preserved original caret and explicit Esc cancelled the edit",flush=True)
        assert all(passed and pasted for _,passed,pasted in results),results
        print("EXPLORER RESULTS",shortcut,docked,animated,results,flush=True)
        return results
    finally:
        close_explorer(h)
        if p:terminate(p)

def check_address_search(root,exe=None):
    p=h=None
    try:
        p=start_app(root/"address-search-app","Alt+V",exe=exe,docked=True,animated=True)
        f=root/"QY_EXPLORER_ADDRESS";f.mkdir();(f/"QY-existing.txt").write_text("synthetic")
        sp.Popen(["explorer.exe","/n,"+str(f)])
        h=until(lambda:window(f.name),20,"actual Explorer address search fixture")
        own(h);U.ShowWindow(W.HWND(h),3)
        until(lambda:item(h,"QY-existing.txt"),12,"Explorer fully loaded the synthetic directory")
        time.sleep(.65)
        top=CLIENT.ElementFromHandle(h)
        all_items=top.FindAll(4,CLIENT.CreateTrueCondition())
        for i in range(min(all_items.Length,350)):
            el=all_items.GetElement(i)
            if el.CurrentControlType in (50003,50004,50021):
                q=el.CurrentBoundingRectangle
                print("EXPLORER CONTROL",el.CurrentControlType,el.CurrentName,el.CurrentClassName,(q.left,q.top,q.right,q.bottom),flush=True)
        for label,options in (("address",(((18,56),(68,32)),((17,29),(76,38)))),
                              ("search",(((17,29),(69,18)),((114,61),)))):
            for keys in options:
                own(h);chord(*keys);time.sleep(.45)
                try:
                    until(lambda:value(h) is not None,1.5,label+" writable focus")
                    break
                except RuntimeError:pass
            else:
                # Actual rendered control, not accessibility value injection.
                el=None
                for i in range(min(all_items.Length,350)):
                    e=all_items.GetElement(i);name=e.CurrentName.lower()
                    if label in name and e.CurrentControlType in (50003,50004,50021):
                        q=e.CurrentBoundingRectangle
                        if q.right-q.left>50 and q.bottom-q.top>10:
                            el=e;break
                if el:
                    q=el.CurrentBoundingRectangle;r=rect(h)
                    x=int(q.right-35 if label=="address" else (q.left+q.right)/2)
                    click(h,x-r.left,int((q.top+q.bottom)/2-r.top))
                    time.sleep(.4)
            shot("EXPLORER "+label+" selected",h)
            until(lambda:value(h) is not None,3,"actual Explorer "+label+" writable input")
            chord((17,29),(65,30));time.sleep(.2)
            before=focus_target();assert before and value(h) is not None
            open_panel();assert focus_target()==before and value(h) is not None
            panel_pick()
            shot("EXPLORER "+label+" after paste",h)
            until(lambda:value(h)==VALUE,5,"native Explorer "+label+" exact pasted text")
            assert focus_target()==before,"Explorer "+label+" caret lost"
            U.keybd_event(27,1,0,0);time.sleep(.1);U.keybd_event(27,1,2,0)
            print("PASS actual Explorer",label,"edit, no navigation or file modification",flush=True)
        assert (f/"QY-existing.txt").read_text()=="synthetic"
    finally:
        close_explorer(h)
        if p:terminate(p)

def check_notepad(root,exe=None):
    p=h=note=None
    try:
        p=start_app(root/"notepad-app","Alt+V",exe=exe,docked=True)
        f=root/"QY-notepad-fixture.txt";f.write_text("QY-original",encoding="utf8")
        note=sp.Popen(["notepad.exe",str(f)])
        h=until(lambda:window(f.stem),25,"actual Windows Notepad")
        own(h);chord((17,29),(65,30))
        before=focus_target()
        open_panel();assert focus_target()==before and before
        panel_pick()
        assert focus_target()==before
        chord((17,29),(83,31))
        until(lambda:f.read_text(encoding="utf-8-sig")==VALUE,7,"real saved Notepad Unicode")
        print("PASS real Windows Notepad saved the selected exact Unicode",flush=True)
    finally:
        close_explorer(h)
        if note:terminate(note)
        if p:terminate(p)

def native_dialog(root):
    path=root/"dialog.ps1";state=root/"dialog-values.txt"
    script=r"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$form=[Windows.Forms.Form]::new()
$form.Text='QY_NATIVE_EDIT_DIALOG'; $form.Size=[Drawing.Size]::new(560,340)
$a=[Windows.Forms.TextBox]::new(); $a.Name='QY-first'; $a.AccessibleName='QY-first'; $a.Text='QY-original'
$a.Location=[Drawing.Point]::new(30,40); $a.Width=380; $a.TabIndex=0
$b=[Windows.Forms.TextBox]::new(); $b.Name='QY-chat'; $b.AccessibleName='QY-chat'; $b.Multiline=$true; $b.Text='QY-neighbor'
$b.Location=[Drawing.Point]::new(30,90); $b.Size=[Drawing.Size]::new(380,100); $b.TabIndex=1
$c=[Windows.Forms.Button]::new(); $c.Text='QY-no-input'; $c.Location=[Drawing.Point]::new(30,210); $c.TabIndex=2
$form.Controls.AddRange(@($a,$b,$c))
function Save-Values { [IO.File]::WriteAllText('__STATE__', $a.Text+'|'+$b.Text,[Text.UTF8Encoding]::new($false)) }
$a.add_TextChanged({Save-Values});$b.add_TextChanged({Save-Values})
$form.add_Shown({$a.Focus();Save-Values})
[void]$form.ShowDialog()
"""
    path.write_text(script.replace("__STATE__",str(state).replace("'","''")),encoding="utf-8-sig")
    proc=sp.Popen(["powershell.exe","-NoProfile","-STA","-File",str(path)],creationflags=sp.CREATE_NO_WINDOW)
    h=until(lambda:window("QY_NATIVE_EDIT_DIALOG"),15,"actual Win32 modal edit dialog")
    until(state.exists,5,"dialog values")
    return proc,h,state

def check_dialog(root,exe=None):
    p=dialog=h=None
    try:
        p=start_app(root/"dialog-app","Alt+V",exe=exe,docked=True,pinned=True)
        dialog,h,state=native_dialog(root)
        own(h)
        top=CLIENT.ElementFromHandle(h)
        def field(name):
            return top.FindFirst(4,CLIENT.CreatePropertyCondition(30005,name))
        def contents():
            def read(name):
                e=field(name)
                return str(e.GetCurrentPattern(10002).QueryInterface(API.IUIAutomationValuePattern).CurrentValue)
            return read("QY-first")+"|"+read("QY-chat")
        def choose(name,select=True):
            def bounds():
                found=field(name)
                if not found:return None
                q=found.CurrentBoundingRectangle
                return q if q.right-q.left>10 and q.bottom-q.top>5 else None
            q=until(bounds,7,"actual native dialog "+name)
            r=rect(h);click(h,int((q.left+q.right)/2-r.left),int((q.top+q.bottom)/2-r.top))
            until(lambda:CLIENT.CompareElements(CLIENT.GetFocusedElement(),field(name)),4,"actual focused native dialog "+name)
            if select:
                # Native WinForms single-line Edit does not implement all
                # standard select-all gestures. Test actual insertion at
                # the explicit end caret, independently of F2 selection
                # replacement and the browser select-all tests.
                chord((35,79))
            time.sleep(.18)
        choose("QY-first")
        before=focus_target();assert before and focus_info()[1]==50004
        open_panel();assert focus_target()==before
        panel_pick(False)
        print("NATIVE_DIALOG_FIRST",contents(),"state",state.read_text(encoding="utf8"),flush=True)
        shot("NATIVE_DIALOG_FIRST focus",h)
        until(lambda:contents()=="QY-original"+VALUE+"|QY-neighbor",5,"native single-line text at original caret")
        assert focus_target()==before
        clear_panel()
        choose("QY-chat")
        before=focus_target();assert before and focus_info()[1]==50004
        open_panel();assert focus_target()==before
        panel_pick(False)
        print("NATIVE_DIALOG_SECOND",contents(),"state",state.read_text(encoding="utf8"),flush=True)
        expected="QY-original"+VALUE+"|QY-neighbor"+VALUE
        until(lambda:contents()==expected,5,"native multiline chat edit at original caret")
        assert focus_target()==before
        clear_panel()
        # Switch focus to a different edit in the same modal dialog while
        # the pinned panel is open, then return to the original. No paste.
        choose("QY-first")
        open_panel()
        chord((9,15));until(lambda:CLIENT.CompareElements(CLIENT.GetFocusedElement(),field("QY-chat")),4,"genuine same-window changed edit")
        chord((16,42),(9,15));until(lambda:CLIENT.CompareElements(CLIENT.GetFocusedElement(),field("QY-first")),4,"genuine native original edit returned")
        time.sleep(.25)
        from clipmini_qt.clip_target import clipboard_sequence
        seq=clipboard_sequence()
        panel_pick(False)
        assert contents()==expected and clipboard_sequence()==seq
        clear_panel()
        # Native button/no input has no permission to issue Ctrl+V or change the clipboard.
        choose("QY-chat",False);chord((9,15))
        until(lambda:focus_info()[1]==50000,4,"the actual native button has keyboard focus")
        actual=CLIENT.GetFocusedElement()
        native_target=focus_target()
        cls=C.create_unicode_buffer(100)
        if native_target:U.GetClassNameW(W.HWND(native_target.focus),cls,len(cls))
        print("NATIVE_DIALOG_BUTTON",focus_info(),"UIA class",actual.CurrentClassName,"Win32 class",cls.value,flush=True)
        open_panel();seq=clipboard_sequence()
        panel_pick(False)
        print("NATIVE_DIALOG_BUTTON_OUTCOME","clipboard unchanged",clipboard_sequence()==seq,"values",contents(),flush=True)
        assert clipboard_sequence()==seq and contents()==expected,"native no-input button must not issue a clipboard write"
        clear_panel()
        # Explicitly leave the original foreground and return. Native focus
        # can look identical afterward: the short-lived event lease is what
        # prevents replay into an unrelated input.
        choose("QY-first");original=focus_target();open_panel()
        decoy_file=root/"QY-decoy-window.txt";decoy_file.write_text("untouched",encoding="utf8")
        decoy=sp.Popen(["notepad.exe",str(decoy_file)]);dh=None
        try:
            dh=until(lambda:window(decoy_file.stem),15,"different native foreground window")
            own(dh);time.sleep(.2);own(h);choose("QY-first")
            assert focus_target()==original
            seq=clipboard_sequence();panel_pick(False)
            assert clipboard_sequence()==seq and contents()==expected
            assert decoy_file.read_text(encoding="utf8")=="untouched"
        finally:
            close_explorer(dh);terminate(decoy)
        clear_panel()
        print("PASS actual native modal dialog single/multiline, stale same-window and switched-returned foreground, no-input refusal",flush=True)
    finally:
        log=root/"dialog-app"/"clipmini-v3.log"
        if log.exists():
            print("NATIVE_DIALOG_LOG",*[line for line in log.read_text(encoding="utf8").splitlines() if "clipboard" in line][-8:],sep="\n",flush=True)
        close_explorer(h)
        if dialog:terminate(dialog)
        if p:terminate(p)

def check_browser(root,browser,label,exe=None):
    import json
    p=web=h=None
    try:
        p=start_app(root/(label+"-focus-app"),"Alt+V",exe=exe,docked=True,pinned=True)
        page=root/(label+"-focus.html")
        page.write_text(r"""<!doctype html><meta charset=utf-8>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>QY_FOCUS_READY</title>
<style>body{font:18px sans-serif;padding:24px}input,textarea,#chat{display:block;box-sizing:border-box;width:470px;min-height:48px;border:1px solid #678;margin:12px;padding:8px}textarea,#chat{height:90px}</style>
<input aria-label="Synthetic single input" id=a value="QY-original">
<textarea aria-label="Synthetic multiline input" id=b>QY-neighbor</textarea>
<div contenteditable role="textbox" aria-label="Synthetic chat editor" id=c>QY-chat-original</div>
<script>
const value=__VALUE__,fields=[a,b,c];
let key=false, count={a:0,b:0,c:0}, beforeBlur=0, blur=0;
window.addEventListener('blur',()=>{blur++;document.title='QY_UNEXPECTED_BLUR'});
document.addEventListener('keydown',e=>{if(e.code==='KeyV')key=e.ctrlKey&&!e.shiftKey&&!e.altKey},true);
for(const f of fields){
 f.onfocus=()=>{beforeBlur=blur;document.title='QY_FOCUS_'+f.id};
 f.onpaste=e=>{f.dataset.valid=(key&&document.hasFocus()&&document.activeElement===f&&blur===beforeBlur&&e.clipboardData.getData('text/plain')===value)?'yes':'no';key=false;count[f.id]++};
 f.oninput=()=>{let v=f===c?f.innerText:f.value;
 document.title=(f.dataset.valid==='yes'&&v===value?'QY_WRITTEN_':'QY_BAD_')+f.id+'_'+count[f.id]};
}
</script>""".replace("__VALUE__",json.dumps(VALUE,ensure_ascii=False)),encoding="utf8")
        web=sp.Popen([str(browser),"--user-data-dir="+str(root/(label+"-profile")),
            "--no-first-run","--disable-sync","--disable-background-networking","--no-default-browser-check",
            "--force-renderer-accessibility","--new-window","--start-maximized",page.as_uri()])
        h=until(lambda:window("QY_FOCUS_READY"),35,label+" synthetic input page")
        own(h);time.sleep(.4)
        top=CLIENT.ElementFromHandle(h)
        def select(name,field):
            def element():
                found=top.FindFirst(4,CLIENT.CreatePropertyCondition(30005,name))
                if not found:return None
                q=found.CurrentBoundingRectangle
                return q if q.right-q.left>80 and q.bottom-q.top>10 else None
            q=until(element,7,"native accessible "+name)
            r=rect(h);click(h,int((q.left+q.right)/2-r.left),int((q.top+q.bottom)/2-r.top))
            until(lambda:"QY_FOCUS_"+field in title(h),5,"actual focused "+field)
            chord((17,29),(65,30))
        for field,name in (("a","Synthetic single input"),("b","Synthetic multiline input"),("c","Synthetic chat editor")):
            select(name,field);before=focus_target()
            open_panel();assert focus_target()==before and "QY_FOCUS_"+field in title(h)
            panel_pick(False)
            until(lambda:"QY_WRITTEN_"+field+"_1" in title(h),5,"actual exact "+field+" input")
            assert focus_target()==before
            clear_panel()
            print("PASS",label,"actual",field,"focused editable with one Unicode paste and no window blur",flush=True)
        # Same browser HWND does not imply the same DOM editor. Tab from a
        # to b after opening, without touching the panel with another mouse.
        select("Synthetic single input","a")
        open_panel()
        chord((9,15));until(lambda:"QY_FOCUS_b" in title(h),4,"tab selected different browser input")
        from clipmini_qt.clip_target import clipboard_sequence
        before=clipboard_sequence()
        panel_pick(False)
        assert "QY_FOCUS_b" in title(h) and clipboard_sequence()==before,"stale same-window browser input was not refused"
        clear_panel()
        print("PASS",label,"same-window accessible focus change refused without clipboard write",flush=True)
    finally:
        if web:terminate(web)
        if p:terminate(p)

def main():
    with tempfile.TemporaryDirectory(prefix="QY-focus-",ignore_cleanup_errors=True) as d:
        root=pathlib.Path(d)
        if "--baseline" in sys.argv:
            exe=pathlib.Path(sys.argv[sys.argv.index("--baseline")+1])
            check_explorer(root,"Alt+V",root/"old-352",exe,True,True)
            return
        exe=None
        if "--installed" in sys.argv:exe=pathlib.Path(sys.argv[sys.argv.index("--installed")+1])
        if "--browser" in sys.argv:
            label=sys.argv[sys.argv.index("--browser")+1]
            browser=(pathlib.Path(os.environ["ProgramFiles"])/"Google/Chrome/Application/chrome.exe"
                if label=="Chrome" else pathlib.Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe")
            assert browser.exists()
            check_browser(root,browser,label,exe)
            return
        if "--dialog-only" in sys.argv:
            check_dialog(root,exe);return
        if "--extra-only" not in sys.argv:
            check_explorer(root,"Alt+V",root/"visible",exe,animated=True)
            check_explorer(root,"Alt+V",root/"docked",exe,docked=True,animated=True)
            check_explorer(root,"Ctrl+Shift+F8",root/"custom",exe,docked=True,animated=True)
        if "--rename-only" not in sys.argv:
            failures=[]
            for check in (check_address_search,check_notepad,check_dialog):
                try:check(root,exe)
                except Exception as exc:
                    import traceback;traceback.print_exc()
                    failures.append((check.__name__,str(exc)))
            assert not failures,failures
if __name__=="__main__":main()
