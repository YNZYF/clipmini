"""Assemble exact matching upstream source archive, not the previous media build."""
import hashlib,sys,zipfile
from pathlib import Path
def sha(data):return hashlib.sha256(data).hexdigest()
old,new,out=map(Path,sys.argv[1:4])
assert sha(old.read_bytes())=="43ca098cf26ad27e9517a6e57ae66003e27517640287d85eb79ce9cb73231cac"
media=new.read_bytes();assert sha(media)=="6123140f799a67e2d345e3b8775706e4429558c1ac6e34c021e1238b38515c8b"
with zipfile.ZipFile(new) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"build_expanded_ffmpeg.sh","ffmpeg-config.h","ffmpeg.tar.gz","lame.tar.gz","libvpx.tar.gz","opus.tar.gz"}
    assert b"--disable-network" in z.read("build_expanded_ffmpeg.sh") and b"--disable-gpl" in z.read("build_expanded_ffmpeg.sh")
with zipfile.ZipFile(old) as z:
    assert z.testzip() is None
    filenames=("7z2606-src.tar.xz","GCC-COPYING.RUNTIME.txt","GCC-COPYING3.txt","heif-source.zip","winpthreads-COPYING.txt")
    files={k:z.read(k) for k in filenames}
    oldsum={row.split("  ",1)[1]:row.split("  ",1)[0] for row in z.read("SHA256SUMS.txt").decode().splitlines()}
    for k,data in files.items():assert sha(data)==oldsum[k],k
files["media-source.zip"]=media
files["README.md"]=Path("docs/releases/v3.0.50-third-party.md").read_bytes()
files["SHA256SUMS.txt"]="".join(f"{sha(data)}  {k}\n" for k,data in sorted(files.items())).encode()
with zipfile.ZipFile(out,"w") as z:
    for k,data in sorted(files.items()):
        info=zipfile.ZipInfo(k,(2026,12,30,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o644<<16
        z.writestr(info,data)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None and sha(z.read("media-source.zip"))==sha(media)
print(out.name,out.stat().st_size,sha(out.read_bytes()),flush=True)
