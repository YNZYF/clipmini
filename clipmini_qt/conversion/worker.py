"""One explicit conversion operation in an isolated subprocess; all inputs remain local."""
import json
import hashlib
from pathlib import Path
import sys
import os
from .registry import local_source,targets,extension,ARCHIVES,IMAGE,TEXT,DATA,AUDIO,VIDEO,SUBTITLES,DIR_ACTIONS,OFFICE_ACTIONS,HWP_ACTIONS,MEDIA_PRESETS,MEDIA_EXPANDED

def load_extra():
    """Optional Python/native dependencies are never unpacked or imported by the desktop process."""
    if not getattr(sys,"frozen",False):return
    root=Path(sys.executable).resolve().parent/"conversion_deps"
    try:
        m=json.loads((Path(sys._MEIPASS)/"conversion-deps-manifest.json").read_text(encoding="utf-8"))
        actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if actual!=set(m):raise ValueError()
        for rel,expected in m.items():
            p=root/rel
            if not p.resolve().is_relative_to(root.resolve()) or p.is_symlink():raise ValueError()
            with p.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=expected:raise ValueError()
    except (OSError,ValueError,AttributeError):raise ValueError("转换依赖文件缺失或校验失败，请使用完整安装包或完整便携文件夹")
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(root))

def run(args):
    if len(args)!=1:return 3
    job=Path(args[0]);base=job.parent
    result=base/"result.json";status=base/"progress.json";cancelled=base/"cancel"
    def write(path,value):
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")
        os.replace(tmp,path)
    def cancel():
        if cancelled.exists():raise InterruptedError("已取消")
    def progress(p):
        write(status,{"percent":max(0,min(100,int(p)))})
    try:
        config=json.loads(job.read_text(encoding="utf-8"));paths=config["paths"];action=config["action"]
        settings=config.get("settings",{})
        from .office_adapter import available
        office,rhwp=available(settings)
        from .tools import expanded_media_available
        expanded=expanded_media_available(settings)
        if not paths or not all(local_source(p) and action in targets(p,office,rhwp,expanded) for p in paths):
            raise ValueError("所选文件或格式已发生变化")
        out=Path(config["out"])
        if not out.is_absolute() or not out.name.startswith(".qingyan-convert-") or out.is_symlink():
            raise ValueError("输出临时文件无效")
        load_extra()
        settings=config.get("settings",{})
        if action in DIR_ACTIONS and not out.is_dir():raise ValueError("转换输出文件夹无效")
        if action in ARCHIVES or action=="extract":
            from .archive_adapter import pack,extract
            warnings=extract(paths[0],out,cancel,progress,settings) if action=="extract" else pack(paths,action,out,cancel,progress,settings)
        elif action in ("pdf_merge","pdf_png","pdf_jpg","pdf_split","pdf_compress"):
            from .doc_adapter import pdf
            warnings=pdf(paths,action,out,settings,cancel,progress)
        elif action=="pdf_odp_images":
            from .pdf_slides import convert
            warnings=convert(paths[0],out,settings,cancel,progress)
        elif action in OFFICE_ACTIONS:
            from .office_adapter import office_convert
            warnings=office_convert(paths[0],action,out,settings,cancel,progress)
        elif action in HWP_ACTIONS:
            from .office_adapter import rhwp_convert
            warnings=rhwp_convert(paths[0],action,out,settings,cancel,progress)
        elif action in ("docx_text","epub","pdf_text") or action in TEXT and extension(paths[0]) not in TEXT:
            from .text_packages import convert
            if extension(paths[0])=="hwp":
                import tempfile
                from .office_adapter import rhwp_convert
                with tempfile.TemporaryDirectory(prefix="QY-hwp-text-") as temporary:
                    staged=Path(temporary)/"source.hwpx"
                    rhwp_convert(paths[0],"hwp_to_hwpx",staged,settings,cancel,lambda n:progress(n//2))
                    warnings=convert(staged,action,out,cancel,lambda n:progress(50+n//2))
            else:warnings=convert(paths[0],action,out,cancel,progress)
        elif action in TEXT:
            from .doc_adapter import text_convert
            warnings=text_convert(paths[0],action,out);progress(100)
        elif action in SUBTITLES:
            from .subtitle_adapter import convert
            warnings=convert(paths[0],action,out,settings,cancel,progress)
        elif action in DATA:
            from .doc_adapter import data_read,data_write
            d,warnings=data_read(paths[0],settings);cancel();warnings+=data_write(d,action,out,settings);progress(100)
        elif action in (*AUDIO,*VIDEO,"extract_mp3","extract_aac","video_gif",*MEDIA_PRESETS,*MEDIA_EXPANDED):
            from .media_adapter import convert
            warnings=convert(paths[0],action,out,settings,cancel,progress)
        else:
            from .image_adapter import convert
            warnings=convert(paths,extension(paths[0]) if action=="image_edit" else action,out,settings,cancel,progress)
        cancel();write(result,{"ok":True,"warnings":warnings});return 0
    except Exception as exc:
        # Only local result text is written; do not include source paths or raw file contents in logs.
        note=str(exc) if isinstance(exc,(ValueError,InterruptedError)) else "转换失败（"+type(exc).__name__+"）"
        if isinstance(exc,ModuleNotFoundError):
            module=exc.name or ""
            if module and all(c.isascii() and (c.isalnum() or c in "_.") for c in module):
                note="转换依赖模块缺失（"+module+"），请核对完整安装包"

        write(result,{"ok":False,"message":note[:220]});return 1

if __name__=="__main__":
    raise SystemExit(run(sys.argv[1:]))
