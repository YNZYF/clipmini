"""Publish completed local output without overwriting any existing source or result."""
from pathlib import Path
import os
import tempfile

def staging(folder,suffix,directory=False):
    folder=Path(folder)
    if directory:return Path(tempfile.mkdtemp(prefix=".qingyan-convert-",dir=folder))
    fd,name=tempfile.mkstemp(prefix=".qingyan-convert-",suffix=suffix,dir=folder)
    os.close(fd)
    return Path(name)

def publish(temp,wanted,rename=True):
    temp,wanted=Path(temp),Path(wanted)
    directory=temp.is_dir()
    if not directory and (not temp.is_file() or not temp.stat().st_size):raise ValueError("转换器没有生成有效文件")
    for n in range(1,10000):
        target=wanted if n==1 else wanted.with_name(f"{wanted.stem} ({n}){wanted.suffix}")
        try:
            if os.name=="nt":os.rename(temp,target) # Windows rename does not replace an existing destination.
            elif directory:
                target.mkdir()
                try:os.rename(temp,target)
                except BaseException:
                    try:target.rmdir()
                    except OSError:pass
                    raise
            else:
                os.link(temp,target) # exclusive publication for POSIX tests
                temp.unlink()
            return target
        except FileExistsError:
            if not rename:raise
    raise FileExistsError("同名文件过多，请换一个输出目录")
