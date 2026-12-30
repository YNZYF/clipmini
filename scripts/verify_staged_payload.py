"""Verify every runtime component and installer against the scanned artifact."""
from pathlib import Path
import hashlib,json,sys
folder=Path(sys.argv[1]).resolve()
payload=folder/"payload"
version=Path(__file__).resolve().parents[1].joinpath("VERSION").read_text(encoding="utf8").strip()
report=json.loads((folder/"provenance.json").read_text(encoding="utf8"))
assert report["version"]==version and not report["unmatched_native"]
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
h=report["setup_sha256"]
assert sha(payload/f"Qingyan-v{version}-Setup.exe")==h
count=0
for line in (folder/"runtime-sha256.txt").read_text(encoding="utf8").splitlines():
    digest,rel=line.split("  ",1)
    p=(payload/rel).resolve()
    assert p.is_relative_to(payload) and p.is_file() and sha(p)==digest,rel
    count+=1
assert count>=500
print("Verified scanned complete runtime:",count,"files; exact installer SHA256",h)
