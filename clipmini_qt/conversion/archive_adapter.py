"""Safe local archive packing and unpacking, no source changes or external commands from archives."""
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path,PurePosixPath
from .tools import find_tool,run_program

MAX_TOTAL=4*1024**3
MAX_FILES=50000
BAD={"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}

def safe_name(name,seen):
    value=name.replace("\\","/").rstrip("/")
    while value.startswith("./"):value=value[2:]
    p=PurePosixPath(value)
    if not value or value.startswith("/") or any(v in ("",".","..") or ":" in v or v.endswith((" ",".")) or
            v.split(".")[0].upper() in BAD for v in value.split("/")):
        raise ValueError("压缩包内包含危险或不可用的路径")
    key=str(p).casefold()
    if key in seen:raise ValueError("压缩包中存在重复或大小写冲突路径")
    seen.add(key);return p

def validate(entries):
    seen=set();total=0;out=[]
    for name,size,link in entries:
        if link:raise ValueError("拒绝解压符号链接、硬链接或设备")
        p=safe_name(name,seen);total+=max(0,int(size))
        if len(seen)>MAX_FILES or total>MAX_TOTAL:raise ValueError("压缩包解压超过安全数量或 4 GiB 上限")
        out.append(p)
    return out

def names(paths):
    used=set();out=[]
    for source in paths:
        p=Path(source);n=p.name;i=2
        while n.casefold() in used:n=f"{p.stem} ({i}){p.suffix}";i+=1
        safe_name(n,used);out.append((p,n))
    return out

def copy_stream(inp,dst,cancel,limit):
    total=0
    with dst.open("xb") as f:
        while True:
            cancel();block=inp.read(256*1024)
            if not block:break
            total+=len(block)
            if total>limit:raise ValueError("压缩内容超出预期安全限制")
            f.write(block)
    return total

def archive_rows(paths,cancel):
    """Enumerate only safe local directory descendants in worker; no links, devices or cycles."""
    from .registry import local_source
    rows=[];seen=set();size=0
    def walk(p,n):
        nonlocal size
        cancel()
        if not local_source(p):raise ValueError("拒绝压缩链接、重解析点或非普通文件")
        safe_name(n,seen)
        st=p.lstat();directory=stat.S_ISDIR(st.st_mode)
        size+=0 if directory else st.st_size
        if len(seen)>MAX_FILES or size>MAX_TOTAL:raise ValueError("打包超过 50000 项或 4 GiB，请分批")
        rows.append((p,n,directory))
        if directory:
            for child in sorted(p.iterdir(),key=lambda q:q.name.casefold()):
                walk(child,n+"/"+child.name)
    for p,n in names(paths):walk(p,n)
    return rows,max(1,size)

def pack(paths,action,out,cancel,progress,settings):
    out=Path(out)
    for src in paths:
        p=Path(src)
        if p.is_dir() and out.resolve().is_relative_to(p.resolve()):raise ValueError("不能在被打包文件夹内部创建输出")
    rows,total=archive_rows(paths,cancel);done=0
    def update(n):
        nonlocal done
        done+=n;progress(min(99,done*100//total))
    if action=="zip":
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p,n,directory in rows:
                cancel()
                if directory:z.mkdir(n+"/");continue
                with p.open("rb") as src,z.open(n,"w",force_zip64=True) as dst:
                    while chunk:=src.read(256*1024):cancel();dst.write(chunk);update(len(chunk))
    elif action in ("tar","targz"):
        with tarfile.open(out,"w:gz" if action=="targz" else "w",format=tarfile.PAX_FORMAT) as z:
            for p,n,directory in rows:
                cancel();info=z.gettarinfo(str(p),arcname=n)
                if directory:z.addfile(info);continue
                if not info.isfile():raise ValueError("只允许普通文件")
                with p.open("rb") as f:
                    class Reader:
                        def read(self,count):
                            cancel();value=f.read(count);update(len(value));return value
                    z.addfile(info,Reader())
    elif action=="7z":
        exe=find_tool("7z",settings)
        with tempfile.TemporaryDirectory(prefix="QY-archive-",dir=out.parent) as base:
            scratch=Path(base)
            for p,n,directory in rows:
                cancel();dest=scratch/n
                if directory:dest.mkdir(parents=True,exist_ok=True);continue
                dest.parent.mkdir(parents=True,exist_ok=True)
                with p.open("rb") as f:copy_stream(f,dest,cancel,MAX_TOTAL)
                update(p.stat().st_size)
            out.unlink(missing_ok=True)
            run_program([exe,"a","-t7z","-mx=5","-y","--",str(out),*[v.name for v in scratch.iterdir()]],cancel,progress,cwd=scratch)
    else:raise ValueError("RAR 仅支持解压")
    progress(100);return []

def extract(path,out,cancel,progress,settings):
    from .registry import extension
    kind=extension(path);out=Path(out);used=0
    if kind=="zip":
        with zipfile.ZipFile(path) as z:
            rows=z.infolist();entries=validate((i.filename,i.file_size,stat.S_ISLNK(i.external_attr>>16) or bool(i.flag_bits&1)) for i in rows)
            for i,(info,name) in enumerate(zip(rows,entries)):
                cancel();dest=out/str(name)
                if info.is_dir():dest.mkdir(parents=True,exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(info) as f:used+=copy_stream(f,dest,cancel,min(info.file_size,MAX_TOTAL-used))
                progress((i+1)*100//max(1,len(rows)))
    elif kind in ("tar","targz","tarbz2","tarxz"):
        with tarfile.open(path,"r:*") as z:
            rows=z.getmembers();entries=validate((i.name,i.size,not(i.isreg() or i.isdir())) for i in rows)
            for i,(info,name) in enumerate(zip(rows,entries)):
                cancel();dest=out/str(name)
                if info.isdir():dest.mkdir(parents=True,exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    f=z.extractfile(info)
                    if not f:raise ValueError("压缩内容缺失")
                    with f:used+=copy_stream(f,dest,cancel,min(info.size,MAX_TOTAL-used))
                progress((i+1)*100//max(1,len(rows)))
    elif kind in ("7z","rar"):
        exe=find_tool("7z",settings)
        cancel()
        raw=subprocess.run([exe,"l","-slt","-ba","-sccUTF-8","--",str(path)],capture_output=True,timeout=30,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if raw.returncode or len(raw.stdout)>16*1024*1024:raise ValueError("无法读取压缩包结构")
        blocks=re.split(r"\r?\n\r?\n",raw.stdout.decode("utf-8","strict").strip())
        entries=[]
        for block in blocks:
            data=dict(line.split(" = ",1) for line in block.splitlines() if " = " in line)
            if "Path" in data:
                attrs=data.get("Attributes","")
                link=any(k in data for k in ("Symbolic Link","Hard Link","Alternate Stream")) or any(a.startswith(("l","b","c","p","s")) and len(a)>=10 for a in attrs.split()) or data.get("Encrypted")=="+" or data.get("Folder")=="-" and "Reparse" in attrs
                entries.append((data["Path"],int(data.get("Size",0)),link))
        validate(entries)
        if not entries:raise ValueError("压缩包没有安全可读取条目")
        run_program([exe,"x","-y","-o"+str(out),"--",str(path)],cancel,progress)
        total=0
        for p in out.rglob("*"):
            st=p.lstat()
            if p.is_symlink() or getattr(st,"st_file_attributes",0)&0x400:raise ValueError("压缩结果包含危险链接")
            if p.is_file():total+=st.st_size
            if total>MAX_TOTAL:raise ValueError("解压超过安全上限")
    else:raise ValueError("不支持此压缩格式")
    return []
