"""Source provenance and exact byte manifests; never execute frozen payload."""
from collections import defaultdict
import hashlib,json,os,re,shutil,subprocess,sys,zipfile
from pathlib import Path,PureWindowsPath
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/"dist"
OUT=ROOT/"staged"
version=(ROOT/"VERSION").read_text(encoding="utf-8").strip()
if os.getenv("RUNNER_ENVIRONMENT")!="github-hosted" or sys.platform!="win32":
    raise SystemExit("Disposable Windows build host only")
def digest_bytes(data):return hashlib.sha256(data).hexdigest()
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def files(p):return sorted(x for x in p.rglob("*") if x.is_file())
def native(name):return PureWindowsPath(name).suffix.lower() in (".dll",".pyd",".exe",".ocx")
def assert_safe(p):assert not p.is_symlink(),p.name
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT,text=True).strip()
OUT.mkdir(exist_ok=False)
payload=OUT/"payload";payload.mkdir()
scan=OUT/"scan";scan.mkdir()
for name in ("clipmini.exe","QingyanMigration.exe",f"Qingyan-v{version}-Setup.exe"):
    shutil.copyfile(DIST/name,payload/name)
for name in ("conversion_deps","conversion_tools"):shutil.copytree(DIST/name,payload/name)
wheel_hashes=defaultdict(list);runtime_hashes=defaultdict(list);wheel_report=[]
allowed=set()
for lock in ("requirements-qt-win.lock","requirements-conversion-win.lock"):
    allowed.update(re.findall(r"--hash=sha256:([a-f0-9]{64})",(ROOT/lock).read_text(encoding="utf8")))
for p in sorted((ROOT/"build"/"wheels").glob("*.whl")):
    h=digest(p);assert h in allowed,("unlocked wheel",p.name)
    wheel_report.append({"name":p.name,"sha256":h})
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        for entry in z.namelist():
            if native(entry):wheel_hashes[digest_bytes(z.read(entry))].append(p.name+":"+entry)
assert len(wheel_report)==len(allowed),("wheel set not exact",len(wheel_report),len(allowed))
base=Path(sys.base_prefix)
for p in list(base.glob("*.dll"))+list(base.glob("*.exe"))+list((base/"DLLs").glob("*.pyd"))+list((base/"DLLs").glob("*.dll")):
    runtime_hashes[digest(p)].append("CPython:"+p.name)
origins=[];unknown=[]
def origin(name,h,group):
    found=wheel_hashes.get(h) or runtime_hashes.get(h)
    if not found:
        system=Path(os.environ["SystemRoot"])/"System32"/PureWindowsPath(name).name
        if system.is_file() and digest(system)==h:found=["WindowsSystem32:"+system.name]
    if found:origins.append({"group":group,"member":name,"sha256":h,"origin":found})
    else:unknown.append({"group":group,"member":name,"sha256":h})
records=[]
def save(group,name,data,index):
    assert isinstance(data,bytes)
    label=re.sub(r"[^a-zA-Z0-9._-]","_",PureWindowsPath(name).name)[:80] or "member"
    dest=scan/group;dest.mkdir(exist_ok=True)
    p=dest/(f"{index:06d}-{label}")
    assert not p.exists();p.write_bytes(data)
    h=digest_bytes(data)
    records.append({"group":group,"member":name,"bytes":len(data),"sha256":h})
    return h
for exe,tag in (("clipmini.exe","app"),("QingyanMigration.exe","migration")):
    archive=CArchiveReader(str(payload/exe));i=0
    for name,entry in archive.toc.items():
        kind=entry[-1]
        raw=archive.extract(name)
        if raw is None or raw==b"":continue
        i+=1;h=save(tag,name,raw,i)
        if native(name):origin(name,h,tag)
        if kind=="z":
            pyz=archive.open_embedded_archive(name)
            for member in pyz.toc:
                code=pyz.extract(member,raw=True)
                if code is not None and code!=b"":
                    i+=1;save(tag,member+".pyc",code,i)
for p in files(payload/"conversion_deps"):
    assert_safe(p)
    if native(p.name):origin(p.relative_to(payload).as_posix(),digest(p),"conversion_deps")
engine_report={}
for group in ("ffmpeg","heif","7zip"):
    path=payload/"conversion_tools"/group
    manifest=json.loads((path/"manifest.json").read_text(encoding="utf-8-sig"))
    for name,h in manifest.items():
        assert Path(name).name==name and digest(path/name)==h.lower(),(group,name)
    for p in files(path):
        assert_safe(p)
        if native(p.name):assert p.parent==path and p.name in manifest,("unsealed native engine",group,p.name)
    engine_report[group]={"manifest_sha256":digest(path/"manifest.json"),"files":manifest}
report=dict(version=version,commit=git("rev-parse","HEAD"),tree=git("rev-parse","HEAD^{tree}"),
            python=sys.version,compiler=json.loads((ROOT/"build"/"compiler-provenance.json").read_text(encoding="utf-8-sig")),wheels=wheel_report,engine_report=engine_report,
            embedded_entries=records,native_origins=origins,unmatched_native=unknown,
            setup_sha256=digest(payload/f"Qingyan-v{version}-Setup.exe"))
(OUT/"provenance.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
print("Locked wheels:",len(wheel_report),"archive entries:",len(records),"native origins:",len(origins),"unknown:",len(unknown),flush=True)
if unknown:
    print(json.dumps(unknown,ensure_ascii=False),flush=True)
    raise SystemExit("Unmatched native payload origin; stop before execution")
# The portable distribution contains precisely the same runtime and all
# companion engines/sidecars. The migration helper stays installer-internal.
runtime=[payload/"clipmini.exe"]+files(payload/"conversion_deps")+files(payload/"conversion_tools")
manifest="".join(f"{digest(p)}  {p.relative_to(payload).as_posix()}\n" for p in runtime)
portable=payload/f"Qingyan-v{version}-Windows-x64.zip"
with zipfile.ZipFile(portable,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for p in runtime:z.write(p,p.relative_to(payload).as_posix())
    z.writestr("PAYLOAD-SHA256SUMS.txt",manifest)
    z.write(ROOT/"docs/releases/v3.0.48-candidate.md","README.md")
    z.write(ROOT/"docs/format-conversion.md","格式转换说明.md")
with zipfile.ZipFile(portable) as z:
    assert z.testzip() is None
    for p in runtime:assert digest_bytes(z.read(p.relative_to(payload).as_posix()))==digest(p)
(OUT/"runtime-sha256.txt").write_text(manifest,encoding="utf8",newline="\n")
all_files=files(OUT)
with (OUT/"SHA256SUMS.txt").open("w",encoding="utf8",newline="\n") as f:
    for p in all_files:
        assert_safe(p)
        f.write(f"{digest(p)}  {p.relative_to(OUT).as_posix()}\n")
print("Installer",version,(payload/f"Qingyan-v{version}-Setup.exe").stat().st_size,report["setup_sha256"])
print("Verified exact portable payload files:",len(runtime))
