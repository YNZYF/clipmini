"""Create separately installed lazy-dependency directories and embed immutable manifests."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
root=Path(__file__).resolve().parents[1];dist=root/"dist";build=root/"build"
dist.mkdir(exist_ok=True);build.mkdir(exist_ok=True)
deps=dist/"conversion_deps";tools=dist/"conversion_tools"
if deps.exists() or tools.exists():raise SystemExit("Fresh build requires new sidecar folders")
subprocess.run([sys.executable,"-m","pip","install","--only-binary=:all:","--no-deps","--no-compile","--require-hashes","-r",str(root/"requirements-conversion-win.lock"),"--target",str(deps)],check=True)
# pip target includes corresponding wheel license files. Ensure no GPL HEVC encoder ships.
if any("x265" in str(p).lower() or "pillow_heif" in str(p).lower() for p in deps.rglob("*")):
    raise SystemExit("Unexpected GPL HEVC encoder wheel")
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
m={p.relative_to(deps).as_posix():digest(p) for p in deps.rglob("*") if p.is_file()}
(build/"conversion-deps-manifest.json").write_text(json.dumps(m,sort_keys=True),encoding="utf-8")
shutil.copytree(root/"conversion_tools",tools)
seal={}
for group in ("ffmpeg","heif","7zip"):
    folder=tools/group;manifest=folder/"manifest.json"
    values=json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not values:raise SystemExit("Missing "+group)
    for name,h in values.items():
        p=folder/name
        if p.name!=name or digest(p)!=h.lower():raise SystemExit("Engine seal failed: "+group)
    seal[group]=digest(manifest)
(build/"conversion-engine-seal.json").write_text(json.dumps(seal,sort_keys=True),encoding="utf-8")
for folder in (deps,tools):print(folder.name,sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()),"bytes")
