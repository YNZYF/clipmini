"""Exact installed worker/UI, optional engine absence and actual local office engines."""
import hashlib,json,os,subprocess as sp,sys,tempfile,time,zipfile
from pathlib import Path
from pypdf import PdfReader
from openpyxl import Workbook,load_workbook
from clipmini_qt.conversion.outputs import staging
from clipmini_qt.conversion.registry import DIR_ACTIONS
from clipmini_qt.conversion.text_packages import write_docx,plain_text
from clipmini_qt.conversion.office_adapter import rhwp_env,check_rhwp,available
from clipmini_qt.store import Store
from test_conversion_profile_expansion import fixture_odp
from scripts.ole_ring_smoke import U,W,win,until,item,activate,begin_direct,slide,cursor,target,finish,escape,snap,hash as sha,next_output

if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":raise RuntimeError("Disposable Windows runner only")

exe=Path(sys.argv[1]).resolve();mode=sys.argv[2]
VERSION=(Path(__file__).resolve().parents[1]/"VERSION").read_text(encoding="utf8").strip()
assert mode in {"missing","present"}

def operation(root,source,action,ext,settings,expected=True):
    origin=sha(source);job=Path(tempfile.mkdtemp(dir=root));out=staging(root,ext,action in DIR_ACTIONS)
    config={"paths":[str(source.resolve())],"action":action,"out":str(out),"settings":{"prefer_system":False,"hardware":False,**settings}}
    path=job/"job.json";path.write_text(json.dumps(config),encoding="utf8")
    p=sp.run([str(exe),"--conversion-worker",str(path)],timeout=100);r=json.loads((job/"result.json").read_text(encoding="utf8"))
    assert sha(source)==origin
    if expected:
        assert p.returncode==0 and r.get("ok"),(action,p.returncode,r)
        assert out.is_dir() or out.is_file() and out.stat().st_size
        print("FROZEN OFFICE PASS",source.suffix,"->",action,flush=True)
    else:
        assert p.returncode!=0 and not r.get("ok"),(action,p.returncode,r)
        assert not out.is_file() or not out.stat().st_size
        print("FROZEN OPTIONAL ENGINE ABSENT rejects",action,flush=True)
    return out
def readpdf(p):
    return len(PdfReader(p).pages)
def main():
    with tempfile.TemporaryDirectory(prefix="QY-frozen-office-",ignore_cleanup_errors=True) as temp:
        root=Path(temp)
        a=root/"writer.docx";write_docx("QY frozen office Chinese 中文 selection",a)
        h=root/"native.hwpx"
        with zipfile.ZipFile(h,"w") as z:z.writestr("Contents/section0.xml",'<sec xmlns:hp="urn:test"><hp:p><hp:run><hp:t>QY synthetic 한글</hp:t></hp:run></hp:p></sec>')
        missing={"office_path":str(root/"missing"/"soffice.exe"),"rhwp_path":str(root/"missing"/"rhwp.exe")}
        if mode=="missing":
            assert available(missing)==(False,False)
            out=operation(root,a,"txt",".txt",missing);assert "QY frozen office" in out.read_text(encoding="utf8")
            out=operation(root,h,"docx_text",".docx",missing);assert "QY synthetic" in plain_text(out)
            operation(root,a,"office_pdf",".pdf",missing,False)
            operation(root,h,"hwp_pdf",".pdf",missing,False)
            # Actual installed app, not registry simulation: use deliberately absent engine paths
            # and an old v3.0.49 Data face. Fresh CSV must select the migrated spreadsheet face.
            data=root/"data";data.mkdir();db=Store(data/"clipmini-v3.sqlite",data/"unused.json")
            d=dict(db.data);d.update(privacy_mode="offline",auto_update=False,conversion_settings={**missing,"modifier":"Ctrl","ring_profiles":{"数据":{"front":["json"],"back":["xlsx"]}}})
            d["floating"]={**d.get("floating",{}),"reduce_motion":True};db.commit(d);db.close()
            f=root/"source-csv";f.mkdir();csv=f/"source.CSV";csv.write_text("name,value\nQY,17\n",encoding="utf8")
            q=root/"source-doc";q.mkdir();doc=q/"source.DOCX";doc.write_bytes(a.read_bytes())
            proc=sp.Popen([str(exe),"--data-dir",str(data)])
            try:
                hwnd=until(lambda:win("轻延 · "+VERSION),60,"installed application")
                import ctypes as C
                U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)];U.SendMessageTimeoutW.restype=C.c_ssize_t
                result=C.c_size_t();until(lambda:U.SendMessageTimeoutW(W.HWND(hwnd),0,0,0,3,500,C.byref(result)),20,"installed message loop")
                for i,(src,ext) in enumerate(((csv,"json"),(doc,"txt"))):
                    before={p.name for p in src.parent.iterdir()};origin=sha(src)
                    sp.Popen(["explorer.exe","/n,/select,"+str(src)]);wh=until(lambda:win(src.parent.name),20,"real Explorer fixture")
                    try:
                        sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1);U.ShowWindow(W.HWND(wh),9);U.MoveWindow(W.HWND(wh),sw//6,20,(sw*2)//3,sh-60,True);time.sleep(.25);activate(wh)
                        point=until(lambda:item(wh,src.name),15,"native file item")
                        ring=begin_direct(point);snap(ring,f"missing-{i}-profile.png");slide(cursor(),target(ring),15);time.sleep(.09);finish()
                        out=until(lambda:next_output(src,ext,before),75,"real compatible target without engine")
                        assert ("QY" in out.read_text(encoding="utf8")) and sha(src)==origin
                        print("FROZEN MISSING-ENGINE NATIVE OLE PASS",src.suffix,"->",ext,flush=True)
                    finally:escape();U.PostMessageW(W.HWND(wh),0x10,0,0)
            finally:
                escape()
                if proc.poll() is None:sp.run(["taskkill","/F","/T","/PID",str(proc.pid)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
            return
        rhwp=os.environ["QY_RHWP_TEST"];check_rhwp(rhwp);settings={"rhwp_path":rhwp}
        assert available(settings)==(True,True)
        for action,ext in (("office_doc",".doc"),("office_odt",".odt"),("office_rtf",".rtf")):
            b=operation(root,a,action,ext,settings)
            b=operation(root,b,"office_docx",".docx",settings);assert "QY frozen office" in plain_text(b)
        pdf=operation(root,a,"office_pdf",".pdf",settings);assert readpdf(pdf)==1
        bod=operation(root,pdf,"docx_text",".docx",settings);assert "QY frozen office" in plain_text(bod)
        deck=operation(root,pdf,"pdf_pptx_images",".pptx",settings)
        with zipfile.ZipFile(deck) as z:assert any(n.startswith("ppt/media/") for n in z.namelist())
        deck=operation(root,pdf,"pdf_odp_images",".odp",settings)
        with zipfile.ZipFile(deck) as z:assert "Pictures/page-0001.png" in z.namelist()
        sheet=root/"sheet.xlsx";wb=Workbook();ws=wb.active;ws.append(["Name","Value"]);ws.append(["QY",17]);wb.save(sheet);wb.close()
        for action,ext in (("office_xls",".xls"),("office_ods",".ods")):
            b=operation(root,sheet,action,ext,settings);b=operation(root,b,"office_xlsx",".xlsx",settings)
            wb=load_workbook(b,read_only=True);assert wb.active["B2"].value==17;wb.close()
        for a1,ext in (("office_csv",".csv"),("office_tsv",".tsv")):
            b=operation(root,sheet,a1,ext,settings);assert "QY" in b.read_text(encoding="utf-8-sig")
        slides=root/"slides.odp";fixture_odp(slides)
        for action,ext in (("office_ppt",".ppt"),("office_pptx",".pptx")):
            b=operation(root,slides,action,ext,settings)
            b=operation(root,b,"office_odp",".odp",settings);assert "Synthetic Presentation" in plain_text(b)
        spec=root/"scaffold.json";spec.write_text(json.dumps({"version":"1","title":"QY","blocks":[{"type":"paragraph","text":"QY exact Korean synthetic 한글"}]},ensure_ascii=False),encoding="utf8")
        valid=root/"real.hwpx";sp.run([rhwp,"scaffold",str(spec),"-o",str(valid)],env=rhwp_env(root),check=True)
        binary=operation(root,valid,"hwpx_to_hwp",".hwp",settings)
        out=operation(root,binary,"hwp_to_hwpx",".hwpx",settings);assert "QY exact Korean" in plain_text(out)
        for f in (valid,binary):assert readpdf(operation(root,f,"hwp_pdf",".pdf",settings))>=1
        for action,ext in (("pdf_hwpx",".hwpx"),("pdf_hwp",".hwp")):
            out=operation(root,pdf,action,ext,settings);assert out.stat().st_size
        print("Exact installed optional office worker matrix passed",flush=True)
if __name__=="__main__":main()
