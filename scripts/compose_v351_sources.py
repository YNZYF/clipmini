"""Preserve the verified expanded engine source archive and add calendar source/license."""
import hashlib,sys,zipfile
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()
old,lunar,out=map(Path,sys.argv[1:4])
assert sha(old.read_bytes())=="1b6115eb983803ae2de38133d6cebdf52253f33f08fd30a3372371184dc0d980"
assert sha(lunar.read_bytes())=="5a6a11bbadf8a8f9cdfcbc5825422dfd27520aeb4b1e58df2bf01bff38531cd6"
with zipfile.ZipFile(old) as z:
    assert z.testzip() is None
    oldsum={line.split("  ",1)[1]:line.split("  ",1)[0] for line in z.read("SHA256SUMS.txt").decode().splitlines()}
    assert set(oldsum)==set(z.namelist())-{"SHA256SUMS.txt"}
    for name,digest in oldsum.items():assert sha(z.read(name))==digest,name
    files={name:z.read(name) for name in oldsum if name!="README.md"}
assert sha(files["media-source.zip"])=="6123140f799a67e2d345e3b8775706e4429558c1ac6e34c021e1238b38515c8b"
license=Path("clipmini_qt/qml/calendar-data-LICENSE.txt").read_bytes()
assert sha(license)=="a9d04f47f0615c0ce48bdbe2ff58d5c174279d9f20f044ef29249632302a4ab3"
files["lunar-python-1.5.0.tar.gz"]=lunar.read_bytes()
files["calendar-data-LICENSE.txt"]=license
files["README.md"]=Path("docs/releases/v3.0.51-third-party.md").read_bytes()
files["SHA256SUMS.txt"]="".join(f"{sha(data)}  {name}\n" for name,data in sorted(files.items())).encode()
with zipfile.ZipFile(out,"w") as z:
    for name,data in sorted(files.items()):
        info=zipfile.ZipInfo(name,(2026,12,30,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o644<<16
        z.writestr(info,data)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for name,data in files.items():assert sha(z.read(name))==sha(data),name
print(out.name,out.stat().st_size,sha(out.read_bytes()),flush=True)
