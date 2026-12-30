"""Real Windows OLE across different source types on the SAME app instance."""
import os,sys,time,tempfile,json,subprocess as sp,zipfile,wave,struct,math
from pathlib import Path
from PIL import Image
from pypdf import PdfReader
from clipmini_qt.store import Store
from clipmini_qt.conversion.text_packages import write_docx,plain_text
from clipmini_qt.conversion.office_adapter import office_convert,rhwp_env
from clipmini_qt.conversion.tools import find_tool
from test_conversion_profile_expansion import fixture_odp
from scripts.ole_ring_smoke import U,W,win,until,item,selected,activate,begin_direct,slide,cursor,target,finish,escape,snap,hash,next_output,move,key
def nop(*_):pass
def main():
    if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":raise RuntimeError("disposable GitHub hosted runner only")
    with tempfile.TemporaryDirectory(prefix="QY-native-profiles-",ignore_cleanup_errors=True) as tmp:
        root=Path(tmp);data=root/"data";data.mkdir()
        exe=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
        rhwp=os.environ["QY_RHWP_TEST"];settings={"rhwp_path":rhwp,"prefer_system":False,"hardware":False}
        db=Store(data/"clipmini-v3.sqlite",data/"unused.json");doc=dict(db.data)
        doc.update(privacy_mode="offline",auto_update=False,conversion_settings={**settings,"modifier":"Ctrl","ring_profiles":{"图片":{"front":["webp"],"back":["qoi"]}}})
        doc["floating"]={**doc.get("floating",{}),"reduce_motion":True}
        db.commit(doc);db.close()
        def src(name,ext):
            p=root/("QY-"+name);p.mkdir();return p/("source."+ext)
        image=src("01-image","PNG");Image.new("RGB",(24,18),(37,110,190)).save(image)
        writer=src("02-writer","DOCX");write_docx("QY Synthetic Writer office",writer)
        spreadsheet=src("03-sheet","CSV");spreadsheet.write_text("name,value\nQY,17\n",encoding="utf8")
        slides=src("04-presentation","PPTX");odp=root/"slides.odp";fixture_odp(odp);office_convert(odp,"office_pptx",slides,settings,nop,nop)
        hwpx=src("05-hwpx","HWPX");spec=root/"spec.json";spec.write_text(json.dumps({"version":"1","title":"Synthetic","blocks":[{"type":"paragraph","text":"QY synthetic Hangul 한글"}]},ensure_ascii=False),encoding="utf8")
        tmp_hwpx=root/"generated.hwpx";sp.run([rhwp,"scaffold",str(spec),"-o",str(tmp_hwpx)],env=rhwp_env(root),check=True)
        hwpx.write_bytes(tmp_hwpx.read_bytes())
        hwp=src("06-hwp","HWP")
        tmp_hwp=root/"generated.hwp";sp.run([rhwp,"convert",str(tmp_hwpx),str(tmp_hwp),"--verify","--verify-pages"],env=rhwp_env(root),check=True)
        hwp.write_bytes(tmp_hwp.read_bytes())
        txt=src("07-text","TXT");txt.write_text("QY plain text",encoding="utf8")
        pdf=src("08-pdf","PDF");office_convert(writer,"office_pdf",pdf,settings,nop,nop)
        video=src("09-video","MP4");ff=str(exe.parent/"conversion_tools/ffmpeg/ffmpeg.exe") if exe else find_tool("ffmpeg",settings)
        probe=str(Path(ff).with_name("ffprobe.exe"))
        raw=root/"raw.rgb";raw.write_bytes(b"".join(bytes([i*24,100,220])*160*90 for i in range(8)))
        wav=root/"tone.wav"
        with wave.open(str(wav),"wb") as f:
            f.setparams((1,2,16000,0,"NONE","not compressed"));f.writeframes(b"".join(struct.pack("<h",int(5000*math.sin(i*.2))) for i in range(8000)))
        sp.run([ff,"-y","-v","error","-f","rawvideo","-pixel_format","rgb24","-video_size","160x90","-framerate","16","-i",str(raw),"-i",str(wav),"-t","0.5","-c:v","mpeg4","-c:a","aac",str(video)],check=True)
        folder=src("10-folder","directory.with.dot");folder.mkdir();(folder/"hello.txt").write_text("QY folder",encoding="utf8")
        cases=[(image,"webp","图片"),(writer,"pdf","文档"),(spreadsheet,"pdf","电子表格"),(slides,"pdf","演示文稿"),(hwpx,"pdf","HWP/HWPX"),(hwp,"pdf","HWP/HWPX"),(txt,"pdf","文本与 Markdown"),(pdf,"directory","PDF"),(video,"mp4","视频"),(folder,"zip","文件夹")]
        cmd=[str(exe)] if exe else [sys.executable,str(Path("run_qt.py").resolve())]
        p=sp.Popen([*cmd,"--data-dir",str(data)],env={**os.environ,"QY_OLE_DIAGNOSTIC":"1"})
        try:
            hwnd=until(lambda:win("轻延 · 3.0."),60,"real application startup")
            import ctypes as C
            U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)]
            U.SendMessageTimeoutW.restype=C.c_ssize_t
            result=C.c_size_t()
            until(lambda:U.SendMessageTimeoutW(W.HWND(hwnd),0,0,0,3,500,C.byref(result)),20,"application message loop ready")
            for i,(srcfile,ext,profile) in enumerate(cases):
                prev={x.name for x in srcfile.parent.iterdir()}
                original=hash(srcfile) if srcfile.is_file() else hash(srcfile/"hello.txt")
                sp.Popen(["explorer.exe","/n,/select,"+str(srcfile)])
                wh=until(lambda:win(srcfile.parent.name),20,"source Explorer "+profile)
                try:
                    sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
                    U.ShowWindow(W.HWND(wh),9);U.MoveWindow(W.HWND(wh),sw//6,20,(sw*2)//3,sh-60,True);time.sleep(.25)
                    activate(wh)
                    a=until(lambda:item(wh,srcfile.name),12,"real source file "+profile)
                    ring=begin_direct(a)
                    snap(ring,f"{i:02d}-matched-profile.png")
                    slide(cursor(),target(ring),15);time.sleep(.09)
                    snap(ring,f"{i:02d}-first-target.png")
                    finish()
                    if ext=="directory":
                        out=until(lambda:next((x for x in srcfile.parent.iterdir() if x.name not in prev and x.is_dir() and not x.name.startswith(".qingyan-convert-") and any(x.glob("*.png"))),None),60,"actual PDF raster output")
                    else:
                        out=until(lambda:next_output(srcfile,ext,prev),65,"actual profile-specific "+ext+" output")
                        if ext=="pdf":assert len(PdfReader(out).pages)
                        elif ext=="webp":
                            with Image.open(out) as im:assert im.format=="WEBP"
                        elif ext=="zip":
                            with zipfile.ZipFile(out) as z:assert z.read(folder.name+"/hello.txt")==b"QY folder"
                        elif ext=="mp4":
                            info=json.loads(sp.check_output([probe,"-v","error","-show_entries","stream=codec_type","-of","json",str(out)]))
                            assert any(v["codec_type"]=="video" for v in info["streams"])
                    assert (hash(srcfile) if srcfile.is_file() else hash(srcfile/"hello.txt"))==original
                    print("PASS genuine OLE automatic new profile",profile,srcfile.suffix,"->",ext,"original retained",flush=True)
                finally:
                    escape();U.PostMessageW(W.HWND(wh),0x10,0,0)
            # Two DIFFERENT actual Office inputs selected together share only
            # valid targets; the mixed profile's first PDF action writes both.
            mix=root/"QY-11-mixed";mix.mkdir();a=mix/"A.docx";b=mix/"B.pptx"
            a.write_bytes(writer.read_bytes());b.write_bytes(slides.read_bytes());before=[hash(a),hash(b)]
            sp.Popen(["explorer.exe","/n,/select,"+str(a)]);wh=until(lambda:win(mix.name),20,"actual mixed source folder")
            try:
                sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1)
                U.ShowWindow(W.HWND(wh),9);U.MoveWindow(W.HWND(wh),sw//6,20,(sw*2)//3,sh-60,True);time.sleep(.25);activate(wh)
                aa=until(lambda:item(wh,a.name),12,"mixed Word item")
                bb=until(lambda:item(wh,b.name),12,"mixed Slide item")
                move(aa);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
                key(17);key(65);key(65,False);key(17,False);time.sleep(.25)
                if not all(selected(wh,p.name) for p in (a,b)):
                    move(aa);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0)
                    key(16);move(bb);U.mouse_event(2,0,0,0,0);U.mouse_event(4,0,0,0,0);key(16,False);time.sleep(.25)
                assert all(selected(wh,p.name) for p in (a,b)),"real Explorer mixed items not selected"
                ring=begin_direct(aa);slide(cursor(),target(ring),15);time.sleep(.09);snap(ring,"10-mixed-office-pdf.png");finish()
                for path in (a,b):
                    out=until(lambda p=path:p.with_suffix(".pdf") if p.with_suffix(".pdf").is_file() else None,65,"shared PDF result")
                    assert len(PdfReader(out).pages)
                assert [hash(a),hash(b)]==before
                print("PASS genuine Explorer mixed DOCX + PPTX, both selected, common PDF output, source bytes retained",flush=True)
            finally:escape();U.PostMessageW(W.HWND(wh),0x10,0,0)
            print("PASS ten consecutive real file-type drops plus mixed selection on one instance, never selecting profile manually",flush=True)
        finally:
            escape()
            if p.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(p.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
if __name__=="__main__":main()
