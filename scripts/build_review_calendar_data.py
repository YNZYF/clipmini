"""Build the immutable, offline calendar dataset from a reviewed MIT sdist.

No installer or app downloads this dependency. The build consumes an already
downloaded hash-pinned source archive, imports only the upstream Python code
in a temporary directory, and emits a deterministic ZIP of inert JSON.
"""
import argparse
import ast
from datetime import date,timedelta
import hashlib
import json
from pathlib import Path,PurePosixPath
import sys
import tarfile
import tempfile
import zipfile

VERSION="1.5.0"
SOURCE_SHA256="5a6a11bbadf8a8f9cdfcbc5825422dfd27520aeb4b1e58df2bf01bff38531cd6"
SOURCE_URL="https://files.pythonhosted.org/packages/6c/d8/35781f8150850b931b244a31bdbcd54ed243838c03fa8e4457c1f806b673/lunar_python-1.5.0.tar.gz"
LICENSE_BLOB="f02d3b9375ad9cd6eb17cabdc9723b91e257f612"
FIRST,LAST=1901,2100
ROOT=Path(__file__).resolve().parents[1]

def code_from_source(source,folder):
    raw=source.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==SOURCE_SHA256,"upstream exact source mismatch"
    license_data=None;count=0
    with tarfile.open(source,"r:gz") as tf:
        for m in tf.getmembers():
            parts=PurePosixPath(m.name).parts
            if parts==("lunar_python-"+VERSION,) and m.isdir():continue
            if len(parts)<2 or parts[0]!="lunar_python-"+VERSION or any(x in ("..",".") for x in parts):raise ValueError("unexpected archive path")
            rel=parts[1:]
            if rel==("LICENSE",):
                assert m.isfile()
                license_data=tf.extractfile(m).read()
            if rel[0]!="lunar_python" or not m.name.endswith(".py"):continue
            assert m.isfile() and m.size<2_000_000
            data=tf.extractfile(m).read()
            for node in ast.walk(ast.parse(data)):
                if isinstance(node,(ast.Import,ast.ImportFrom)):
                    imports=[n.name for n in node.names] if isinstance(node,ast.Import) else [node.module or ""]
                    assert not any(name.split(".")[0] in {"socket","requests","urllib","http","subprocess","ctypes","ftplib","ssl"} for name in imports)
            dst=folder.joinpath(*rel);dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data);count+=1
    assert count>=20 and license_data
    blob=hashlib.sha1(f"blob {len(license_data)}\0".encode()+license_data).hexdigest()
    assert blob==LICENSE_BLOB,"MIT license differs from immutable upstream tag"
    print("Audited pinned source Python modules",count,"MIT license matched",flush=True)
    return license_data

def audit_event(event,args):
    if event.startswith(("socket.","subprocess.","ctypes.")) or event in ("os.system","os.exec","os.posix_spawn"):
        raise RuntimeError("Offline date-data generation may not perform network or spawn programs")

def pack(z,name,value):
    info=zipfile.ZipInfo(name,(2026,12,30,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o644<<16
    z.writestr(info,json.dumps(value,ensure_ascii=False,separators=(",",":")).encode(),compresslevel=9)

def row_for(d,Solar):
    lunar=Solar.fromYmdHms(d.year,d.month,d.day,12,0,0).getLunar()
    month=lunar.getMonthInChinese()+"月"
    return [lunar.getYearInGanZhi(),lunar.getYearShengXiao(),month,lunar.getDayInChinese(),
            lunar.getJieQi(),list(dict.fromkeys(lunar.getFestivals())),
            list(dict.fromkeys(lunar.getDayYi(1))),list(dict.fromkeys(lunar.getDayJi(1))),lunar.getMonth()<0]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--out",type=Path,default=ROOT/"clipmini_qt/qml/calendar-data.zip")
    args=parser.parse_args();args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="qingyan-calendar-source-") as tmp:
        folder=Path(tmp);license_data=code_from_source(args.source,folder)
        sys.path.insert(0,str(folder))
        sys.dont_write_bytecode=True
        sys.addaudithook(audit_event)
        import lunar_python
        assert lunar_python.__version__==VERSION
        from lunar_python import Solar
        # Independent Hong Kong Observatory almanac spot checks (GMT+8).
        for day,m,dom,term in (("2025-07-25","闰六月","初一",""),("2026-02-17","正月","初一",""),
                              ("2027-02-06","正月","初一",""),("2026-02-04","腊月","十七","立春")):
            r=row_for(date.fromisoformat(day),Solar)
            # Upstream may call the 12th lunar month 十二月 rather than 腊月.
            assert r[2].replace("十二月","腊月")==m and r[3]==dom and r[4]==term,(day,r[:6])
        total=0
        # Generate exactly 73,049 local civil dates; one independently compressed
        # record per year so the app only opens selected years.
        with zipfile.ZipFile(args.out,"w") as z:
            pack(z,"manifest.json",dict(schema=1,source="lunar-python",version=VERSION,sha256=SOURCE_SHA256,
                                       first=FIRST,last=LAST,sect=1,timeZone="UTC+08:00"))
            for y in range(FIRST,LAST+1):
                start,end=date(y,1,1),date(y+1,1,1)
                rows=[row_for(start+timedelta(days=i),Solar) for i in range((end-start).days)]
                pack(z,f"{y}.json",rows);total+=len(rows)
                if y%20==0:print("Generated through",y,"days",total,flush=True)
        args.out.with_name("calendar-data-LICENSE.txt").write_bytes(license_data)
        assert total==(date(LAST+1,1,1)-date(FIRST,1,1)).days
        with zipfile.ZipFile(args.out) as z:
            assert z.testzip() is None
        print("Generated offline data",total,"days",args.out.stat().st_size,"bytes",
              hashlib.sha256(args.out.read_bytes()).hexdigest(),flush=True)

if __name__=="__main__":
    main()
