"""Find bundled, hash-checked tools or an explicitly local pre-existing system installation."""
from pathlib import Path
import hashlib
import json
import os
import subprocess as sp
import sys
import threading
import time
from .registry import local_file

def find_tool(name,settings):
    filename=name+(".exe" if os.name=="nt" else "")
    explicit=str(settings.get("ffmpeg_path",""))
    if name in ("ffmpeg","ffprobe") and explicit:
        p=Path(explicit)
        q=p if name=="ffmpeg" else p.with_name(filename)
        if not local_file(q):raise ValueError("指定 FFmpeg 安装不完整，请选可信的本机程序")
        return str(q)
    if name in ("ffmpeg","ffprobe") and settings.get("prefer_system",True):
        # Use only absolute local PATH entries, never the current directory or network share.
        for root in os.environ.get("PATH","").split(os.pathsep):
            p=Path(root.strip('"'))
            if p.is_absolute() and local_file(p/filename):return str(p/filename)
    folder=verified_folder("7zip" if name=="7z" else "ffmpeg")
    p=folder/filename
    if not local_file(p):raise ValueError(f"本机没有可用的 {name} 引擎")
    return str(p)

def expanded_media_available(settings):
    # Only a matching built-in curated engine advertises the expanded output set.
    # Versioned capability marker is sealed/verified again by worker find_tool.
    root=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[2]
    marker=root/"conversion_tools"/"ffmpeg"/"capabilities.json"
    try:
        if marker.stat().st_size>8192:return False
        d=json.loads(marker.read_text(encoding="utf8"))
        return d.get("schema")==1 and d.get("expanded_media") is True
    except (OSError,ValueError,AttributeError):return False

def verified_folder(group):
    # Large native engines live next to the EXE, not in its one-file startup extraction.
    root=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[2]
    folder=root/"conversion_tools"/group
    try:
        manifest=folder/"manifest.json"
        if getattr(sys,"frozen",False):
            seal=json.loads((Path(sys._MEIPASS)/"conversion-engine-seal.json").read_text(encoding="utf-8"))
            if hashlib.sha256(manifest.read_bytes()).hexdigest()!=seal[group]:raise ValueError()
        m=json.loads(manifest.read_text(encoding="utf-8-sig"))
        for entry,digest in m.items():
            v=folder/entry
            if v.name!=entry or not local_file(v):raise ValueError()
            with v.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=digest.lower():raise ValueError()
        if not m or any(p.is_file() and p.name!="manifest.json" and p.name not in m for p in folder.iterdir()):raise ValueError()
    except (OSError,ValueError,AttributeError,KeyError):raise ValueError("内置转换引擎校验失败或尚未安装")
    return folder

def process_job(p):
    # Keep owned media/archive descendants in a kill-on-close job where Windows permits nesting.
    if os.name!="nt":return None
    import ctypes as C
    from ctypes import wintypes as W
    class Basic(C.Structure):
        _fields_=[("per_process",C.c_longlong),("per_job",C.c_longlong),("flags",W.DWORD),("min_work",C.c_size_t),("max_work",C.c_size_t),("active",W.DWORD),("affinity",C.c_size_t),("priority",W.DWORD),("schedule",W.DWORD)]
    class Io(C.Structure):_fields_=[("read_ops",C.c_ulonglong),("write_ops",C.c_ulonglong),("other_ops",C.c_ulonglong),("read_bytes",C.c_ulonglong),("write_bytes",C.c_ulonglong),("other_bytes",C.c_ulonglong)]
    class Limits(C.Structure):
        _fields_=[("basic",Basic),("io",Io),("process",C.c_size_t),("job",C.c_size_t),("peak_process",C.c_size_t),("peak_job",C.c_size_t)]
    k=C.windll.kernel32;k.CreateJobObjectW.restype=W.HANDLE
    handle=k.CreateJobObjectW(None,None)
    if not handle:return None
    limits=Limits();limits.basic.flags=0x2000
    if (not k.SetInformationJobObject(W.HANDLE(handle),9,C.byref(limits),C.sizeof(limits)) or
        not k.AssignProcessToJobObject(W.HANDLE(handle),W.HANDLE(int(p._handle)))):
        k.CloseHandle(W.HANDLE(handle));return None
    return handle

def close_job(handle):
    if handle:
        import ctypes as C
        from ctypes import wintypes as W
        C.windll.kernel32.CloseHandle(W.HANDLE(handle))

def run_program(args,cancel,progress,cwd=None,duration=0,timeout=None,env=None):
    """Cancel and reap the owned child; no shell, and no source paths written to diagnostics."""
    p=sp.Popen([str(x) for x in args],cwd=cwd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL,
               creationflags=getattr(sp,"CREATE_NO_WINDOW",0),text=True,encoding="utf-8",errors="replace",env=env)
    job=process_job(p)
    latest=[0.]
    def drain():
        if p.stdout is None:return
        for line in p.stdout:
            if line.startswith("out_time_us="):
                try:latest[0]=int(line.split("=",1)[1])/1_000_000
                except ValueError:pass
    th=threading.Thread(target=drain,daemon=True);th.start()
    deadline=time.monotonic()+timeout if timeout else None
    try:
        while p.poll() is None:
            cancel()
            if deadline is not None and time.monotonic()>deadline:raise ValueError("转换引擎超时")
            if duration>0:progress(min(98,int(latest[0]*100/duration)))
            time.sleep(.15)
        if p.returncode!=0:raise ValueError("转换引擎无法处理此编码或文件")
        progress(100)
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(4)
            except sp.TimeoutExpired:p.kill();p.wait()
        th.join(1)
        if p.stdout:p.stdout.close()
        close_job(job)
