"""Native clicks against the exact frozen workbench, using UI Automation and real pointer events."""
import os,sys,subprocess as sp,tempfile,time
from pathlib import Path
from PIL import Image,ImageGrab
from clipmini_qt.store import Store
from clipmini_qt.selection import automation
from scripts.ole_ring_smoke import U,win,until,activate,rect,hash

def find_button(hwnd,name):
    client,api=automation();root=client.ElementFromHandle(hwnd)
    cond=client.CreateAndCondition(client.CreatePropertyCondition(30005,name),client.CreatePropertyCondition(30003,50000))
    return root.FindFirst(4,cond)

def click(hwnd,name):
    node=until(lambda:find_button(hwnd,name),8,"Native UI button missing: "+name)
    assert node.CurrentIsEnabled,("Disabled native control",name)
    r=node.CurrentBoundingRectangle
    assert r.right>r.left+2 and r.bottom>r.top+2,("No real click rectangle",name)
    U.SetCursorPos((r.left+r.right)//2,(r.top+r.bottom)//2)
    U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0);time.sleep(.25)

def snap(hwnd,name):
    dest=Path(os.environ.get("QY_UI_PREVIEW","ui-preview"));dest.mkdir(parents=True,exist_ok=True)
    ImageGrab.grab(bbox=rect(hwnd)).save(dest/name)

def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="QY-workbench-native-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);data=root/"data";data.mkdir()
        db=Store(data/"clipmini-v3.sqlite",data/"unused.json")
        d=dict(db.data);d.update(privacy_mode="offline",auto_update=False,qt_sync_enabled=False)
        d["floating"]={**d.get("floating",{}),"reduce_motion":True,"start_docked":False}
        db.commit(d);db.close()
        a=root/"Filee-inspired-generated.png";Image.new("RGBA",(160,92),(90,140,218,145)).save(a);before=hash(a)
        p=sp.Popen([str(exe),"--data-dir",str(data)],env={**os.environ,"QT_ACCESSIBILITY":"1"})
        try:
            h=until(lambda:win("轻延 · 3.0.41"),45,"native v3.0.41 main window")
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
            out=root/"Filee-inspired-generated.webp"
            until(lambda:out.is_file() and out.stat().st_size>0,45,"native real workbench click generated output")
            with Image.open(out) as im:assert im.size==(160,92)
            assert hash(a)==before
            snap(h,"13-windows-conversion-history.png")
            print("PASS exact frozen Windows native workbench: catalog tabs, no-file capability, shell selection, incompatible targets, real button click converted WebP",flush=True)
        finally:
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)

if __name__=="__main__":main()
