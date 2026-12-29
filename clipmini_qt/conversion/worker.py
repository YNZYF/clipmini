"""One explicit conversion operation in an isolated subprocess; all inputs remain local."""
import json
from pathlib import Path
import sys
import os
from .registry import local_file, targets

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
        if not paths or not all(local_file(p) and action in targets(p) for p in paths):
            raise ValueError("所选文件或格式已发生变化")
        out=Path(config["out"])
        if not out.is_absolute() or not out.name.startswith(".qingyan-convert-") or out.is_symlink():
            raise ValueError("输出临时文件无效")
        from .image_adapter import convert
        warnings=convert(paths,action,out,config.get("settings",{}),cancel,progress)
        cancel();write(result,{"ok":True,"warnings":warnings});return 0
    except Exception as exc:
        # Only local result text is written; do not include source paths or raw file contents in logs.
        note=str(exc) if isinstance(exc,(ValueError,InterruptedError)) else "转换失败（"+type(exc).__name__+"）"
        write(result,{"ok":False,"message":note[:220]});return 1

if __name__=="__main__":
    raise SystemExit(run(sys.argv[1:]))
