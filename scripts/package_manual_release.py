"""Package only the pinned, already-accepted runtime payload; never build an updater."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def manifest(entries):
    return "".join(f"{digest(p)}  {name}\n" for name, p in sorted(entries.items())).encode("utf-8")

def build(candidate, source_dir, out):
    meta = json.loads((ROOT / "docs/releases/v3.0.40.json").read_text(encoding="utf-8"))
    v = meta["version"]
    setup = candidate / f"Qingyan-v{v}-Setup.exe"
    exe = candidate / "clipmini.exe"
    assert digest(exe) == meta["exe_sha256"], "Frozen accepted EXE changed"
    assert digest(setup) == meta["setup_sha256"] and setup.stat().st_size == meta["setup_bytes"], "Accepted installer changed"
    entries = {"clipmini.exe": exe}
    for name in ("conversion_tools", "conversion_deps"):
        folder = candidate / name
        assert folder.is_dir()
        for p in folder.rglob("*"):
            assert not p.is_symlink(), "Unexpected symlink"
            if p.is_file():
                entries[p.relative_to(candidate).as_posix()] = p
    checks = manifest(entries)
    assert len(entries) == meta["payload_files"]
    assert hashlib.sha256(checks).hexdigest() == meta["payload_manifest_sha256"], "Accepted runtime payload differs"
    out.mkdir(parents=True, exist_ok=False)
    readme = ROOT / "docs/releases/v3.0.40.md"
    shutil.copyfile(setup, out / setup.name)
    portable = out / f"Qingyan-v{v}-Windows-x64.zip"
    with zipfile.ZipFile(portable, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for name,p in sorted(entries.items()):
            z.write(p,name)
        z.writestr("PAYLOAD-SHA256SUMS.txt",checks)
        z.write(readme,"README.md")
        z.write(ROOT / "docs/format-conversion.md","格式转换说明.md")
    with zipfile.ZipFile(portable) as z:
        assert z.testzip() is None
        for name,p in entries.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == digest(p)
    installzip = out / f"Qingyan-v{v}-Setup.zip"
    with zipfile.ZipFile(installzip, "w", zipfile.ZIP_STORED) as z:
        z.write(setup,setup.name)
        z.writestr("SHA256SUMS.txt", f"{meta['setup_sha256']}  {setup.name}\n")
        z.write(readme,"README.md")
    with zipfile.ZipFile(installzip) as z:
        assert z.testzip() is None
        assert hashlib.sha256(z.read(setup.name)).hexdigest() == meta["setup_sha256"]
    source_entries = {name: source_dir/name for name in meta["source_assets"]}
    for name,p in source_entries.items():
        assert p.is_file() and digest(p) == meta["source_assets"][name], "Corresponding source changed: " + name
    sourcezip = out / f"Qingyan-v{v}-ThirdParty-Source.zip"
    with zipfile.ZipFile(sourcezip,"w",zipfile.ZIP_STORED) as z:
        for name,p in sorted(source_entries.items()):
            z.write(p,name)
        z.writestr("SHA256SUMS.txt",manifest(source_entries))
        z.write(ROOT / "docs/releases/v3.0.40-third-party.md","README.md")
    with zipfile.ZipFile(sourcezip) as z:
        assert z.testzip() is None
    files={p.name:p for p in out.iterdir() if p.is_file()}
    (out/"SHA256SUMS.txt").write_bytes(manifest(files))
    print("Verified exact runtime payload",len(entries),"files",meta["payload_manifest_sha256"])
    for p in sorted(out.iterdir()):
        print(p.name, p.stat().st_size, digest(p))

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--source-material",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    build(a.candidate,a.source_material,a.out)
