"""Source provenance and exact byte manifests; never execute frozen payload."""
from collections import defaultdict
import ast,base64,configparser,hashlib,io,json,os,re,shutil,subprocess,sys,zipfile
from importlib.metadata import distribution
from pip._vendor import distlib
from pip._internal.operations.install.wheel import PipScriptMaker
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
wheel_hashes=defaultdict(list);runtime_hashes=defaultdict(list);wheel_report=[];entrypoints=defaultdict(list)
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
            elif entry.endswith(".dist-info/entry_points.txt"):
                parser=configparser.ConfigParser(interpolation=None)
                parser.optionxform=str
                parser.read_string(z.read(entry).decode("utf8"))
                for section in ("console_scripts","gui_scripts"):
                    if not parser.has_section(section):continue
                    for cname,target in parser.items(section):
                        module,func=target.split("[",1)[0].strip().split(":",1)
                        entrypoints[cname.lower()].append((p.name,module.strip(),func.strip(),section))
assert len(wheel_report)==len(allowed),("wheel set not exact",len(wheel_report),len(allowed))
base=Path(sys.base_prefix)
for p in list(base.glob("*.dll"))+list(base.glob("*.exe"))+list((base/"DLLs").glob("*.pyd"))+list((base/"DLLs").glob("*.dll")):
    runtime_hashes[digest(p)].append("CPython:"+p.name)
origins=[];unknown=[];host_sources={};launcher_checks={}
def member_key(name):return name.replace("\\","/").casefold()

def build_toc(tag):
    result=defaultdict(list)
    folder=ROOT/"build"/("clipmini" if tag=="app" else "QingyanMigration")
    def walk(node):
        if not isinstance(node,(tuple,list)):return
        if len(node)>=3 and all(isinstance(x,str) for x in node[:3]) and node[2] in ("BINARY","EXTENSION","DATA","EXECUTABLE"):
            result[member_key(node[0])].append(Path(node[1]))
        for part in node:walk(part)
    for path in (folder/"Analysis-00.toc",folder/"PKG-00.toc"):
        if path.is_file():walk(ast.literal_eval(path.read_text(encoding="utf8")))
    assert result,(tag,"missing dependency source TOC")
    return result
tocs={tag:build_toc(tag) for tag in ("app","migration")}
pf=Path(os.environ["ProgramFiles"]);pf86=Path(os.environ.get("ProgramFiles(x86)",str(pf)))
windows=Path(os.environ["SystemRoot"])
sdk_roots=[pf86/"Windows Kits"/"10"/"Redist",pf/"Windows Kits"/"10"/"Redist",
           windows/"System32",windows/"WinSxS"]
# The two earlier independent Windows builds identified exactly the same
# 45 distinct native DLL digests. No arbitrary PATH source is accepted.
pins=json.loads((ROOT/"docs/releases/v3.0.48-host-native-sha256.json").read_text())
jdk_suffix=Path("Java_Temurin-Hotspot_jdk/17.0.21-100000002/x64/bin")
jdk_roots=[Path(os.environ.get("RUNNER_TOOL_CACHE","C:/hostedtoolcache/windows"))/jdk_suffix,Path("C:/hostedtoolcache/windows")/jdk_suffix]
mysql_root=pf/"MySQL"/"MySQL Server 8.4"/"bin"
openssl_roots=[pf/"OpenSSL-Win64"/"bin",pf86/"OpenSSL-Win64"/"bin",
               pf/"Git"/"mingw64"/"bin",pf/"Git"/"usr"/"bin",mysql_root]
assert len(pins["microsoft_runtime"])==43 and len(pins["openssl_runtime"])==2
def beneath(p,roots):
    return any(p.is_relative_to(q.resolve()) for q in roots)

def toc_origin(name,h,group):
    candidates=tocs.get(group,{}).get(member_key(name),[])
    basename=PureWindowsPath(name).name.casefold()
    for source in candidates:
        if not source.is_file():continue
        source=source.resolve()
        if digest(source)!=h:continue
        if pins["microsoft_runtime"].get(basename)==h and beneath(source,sdk_roots+jdk_roots):
            kind="Microsoft SDK/UCRT" if beneath(source,sdk_roots) else "Hosted Temurin 17.0.21 bundled Microsoft UCRT"
            host_sources[str(source)]={"kind":kind,"sha256":h}
            return [kind+" exact source and two independent prior Windows matching SHA256:"+str(source)]
        if pins["openssl_runtime"].get(basename)==h and beneath(source,openssl_roots):
            kind="Hosted MySQL Server 8.4 bundled OpenSSL" if beneath(source,[mysql_root]) else "Hosted OpenSSL toolchain"
            host_sources[str(source)]={"kind":kind,"sha256":h}
            return [kind+" exact source and two independent prior Windows matching SHA256:"+str(source)]
    return None

pipdist=distribution("pip");stub_dir=Path(distlib.__file__).resolve().parent
stubs={}
for kind in ("t64.exe","w64.exe"):
    p=stub_dir/kind
    record=next((f for f in pipdist.files or [] if f.name==kind and "distlib" in str(f)),None)
    assert record and record.hash and record.hash.mode=="sha256"
    recorded=base64.urlsafe_b64decode(record.hash.value+"="*(-len(record.hash.value)%4)).hex()
    assert digest(p)==recorded,("pip launcher RECORD mismatch",kind)
    stubs[kind]=p.read_bytes()

def generated_launcher(path):
    key=path.stem.casefold()
    for wheel,module,func,section in entrypoints.get(key,[]):
        kind="t64.exe" if section=="console_scripts" else "w64.exe"
        raw=path.read_bytes();stub=stubs[kind]
        checks={"entrypoint":module+":"+func,"wheel":wheel,"stub_match":raw.startswith(stub)}
        launcher_checks.setdefault(path.name,[]).append(checks)
        if not checks["stub_match"]:continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            checks["zip_match"]=z.namelist()==["__main__.py"] and z.testzip() is None
            if not checks["zip_match"]:continue
            expected=(PipScriptMaker.script_template % dict(module=module,import_name=func.split(".")[0],func=func)).encode("utf8")
            checks["entry_script_match"]=z.read("__main__.py")==expected
            if not checks["entry_script_match"]:continue
            header=z.getinfo("__main__.py").header_offset
            shebang=raw[len(stub):header]
            checks["shebang_format"]=shebang.startswith(b"#!") and shebang.endswith(b"\n")
            if not checks["shebang_format"]:continue
            runner=shebang[2:].strip().decode("utf8").strip('"')
            checks["interpreter_match"]=Path(runner).resolve()==Path(sys.executable).resolve()
            if not checks["interpreter_match"]:continue
        return ["pip "+pipdist.version+" verified "+kind+" RECORD + exact locked wheel entrypoint "+wheel+":"+module+":"+func]
    return None

def origin(name,h,group,path=None):
    found=wheel_hashes.get(h) or runtime_hashes.get(h)
    if not found:
        system=windows/"System32"/PureWindowsPath(name).name
        if system.is_file() and digest(system)==h:found=["WindowsSystem32:"+system.name]
    if not found:found=toc_origin(name,h,group)
    if not found and group=="conversion_deps" and path is not None and path.parent.name.lower()=="bin":
        found=generated_launcher(path)
    if found:origins.append({"group":group,"member":name,"sha256":h,"origin":found})
    else:unknown.append({"group":group,"member":name,"sha256":h,"toc_candidates":[str(p) for p in tocs.get(group,{}).get(member_key(name),[])],"launcher_checks":launcher_checks.get(path.name,[]) if path else []})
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
# Prove the data and MIT license are inside the exact frozen executable,
# not just present in the checkout or beside the installer.
calendar_data={}
calendar_expected={
    "clipmini_qt/qml/calendar-data.zip":"76ba5788b3c8748e4d1cc6e33916e9a5cf024b88e0b708bce75f10b1e6d07234",
    "clipmini_qt/qml/calendar-data-LICENSE.txt":"a9d04f47f0615c0ce48bdbe2ff58d5c174279d9f20f044ef29249632302a4ab3",
}
by_member={member_key(r["member"]):r for r in records if r["group"]=="app"}
for name,expected in calendar_expected.items():
    assert digest(ROOT/name)==expected,("calendar source bytes",name)
    item=by_member[member_key(name)]
    assert item["sha256"]==expected and item["bytes"]==(ROOT/name).stat().st_size,("calendar frozen bytes",name)
    calendar_data[name]=item
with zipfile.ZipFile(ROOT/"clipmini_qt/qml/calendar-data.zip") as z:
    assert z.testzip() is None and len(z.namelist())==201
    assert sum(len(json.loads(z.read(f"{y}.json"))) for y in range(1901,2101))==73049
print("Frozen exact offline calendar + MIT license confirmed",calendar_data,flush=True)
for name in ("WorkReport.qml","LazySurface.qml","LazyAssistant.qml","LazyFocus.qml","StarDateHero.qml",
             "ZodiacPanel.qml","Knowledge.qml","Organizer.qml","Recovery.qml","SearchMark.qml","SearchPreview.qml",
             "Editor.qml","RecordArea.qml","RecordTimeline.qml","RecordTrackMark.qml","TaskPaperRow.qml","PageWindow.qml",
             "ActionBadge.qml","ActionIcons.js","GlassButton.qml","GlassMenuItem.qml","GlassChoice.qml","GlassDialog.qml",
             "MoveGrip.qml","PinDrag.qml","Preferences.qml","Screenshot.qml","NavKey.qml","FocusPanel.qml","FloatingWindow.qml"):
    path="clipmini_qt/qml/"+name
    assert by_member[member_key(path)]["sha256"]==digest(ROOT/path),("frozen QML source mismatch",name)
print("Exact requested new and migrated QML modules confirmed in the frozen application",flush=True)
color_assets={}
svg_paths=sorted((ROOT/"clipmini_qt/qml/action-icons").glob("*.svg"))
assert len(svg_paths)==57,("exact approved semantic SVG count",len(svg_paths))
for svg in svg_paths:
    name=svg.relative_to(ROOT).as_posix()
    item=by_member[member_key(name)]
    assert item["sha256"]==digest(svg) and item["bytes"]==svg.stat().st_size,("frozen SVG bytes",name)
    color_assets[name]=item
assert sum(x["bytes"] for x in color_assets.values())<70000
print("57 exact approved local-color SVG assets verified, bytes:",sum(x["bytes"] for x in color_assets.values()),flush=True)

for p in files(payload/"conversion_deps"):
    assert_safe(p)
    if native(p.name):origin(p.relative_to(payload).as_posix(),digest(p),"conversion_deps",p)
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
# Record actual signature status and product metadata for the pinned
# redistributable input DLLs. Do not perform antivirus sample submission
# or trust changes. Reject explicitly invalid signatures.
if host_sources:
    paths=ROOT/"build"/"host-native-paths.json"
    paths.write_text(json.dumps(list(host_sources)),encoding="utf8")
    script=r"""
$paths = Get-Content -LiteralPath 'build/host-native-paths.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$result=@(foreach ($p in $paths) {
    $s=Get-AuthenticodeSignature -LiteralPath $p
    $i=(Get-Item -LiteralPath $p).VersionInfo
    $publisher=if($s.SignerCertificate){$s.SignerCertificate.Subject}else{""}
    @{path=$p;status=[string]$s.Status;publisher=$publisher;version=$i.FileVersion;product=$i.ProductName}
})
$result | ConvertTo-Json -Depth 4 -Compress
"""
    signed=json.loads(subprocess.check_output(["pwsh","-NoProfile","-NonInteractive","-Command",script],cwd=ROOT,encoding="utf8"))
    for row in signed:
        assert row["path"] in host_sources
        host_sources[row["path"]].update({k:v for k,v in row.items() if k!="path"})
        if row["status"] in ("HashMismatch","NotTrusted"):
            raise SystemExit("Invalid source-file publisher signature: "+Path(row["path"]).name)
    assert len(signed)==len(host_sources)
report=dict(version=version,commit=git("rev-parse","HEAD"),tree=git("rev-parse","HEAD^{tree}"),
            python=sys.version,pip=pipdist.version,compiler=json.loads((ROOT/"build"/"compiler-provenance.json").read_text(encoding="utf-8-sig")),wheels=wheel_report,engine_report=engine_report,
            embedded_entries=records,calendar_data=calendar_data,color_assets=color_assets,native_origins=origins,host_native_inputs=host_sources,launcher_checks=launcher_checks,unmatched_native=unknown,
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
    z.write(ROOT/f"docs/releases/v{version}-candidate.md","README.md")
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
