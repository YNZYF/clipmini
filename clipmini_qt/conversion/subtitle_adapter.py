"""Local subtitle text and timecode conversion using the MIT-licensed pysubs2."""
from .doc_adapter import read_text
from .registry import extension

def convert(path,action,out,settings,cancel,progress):
    import pysubs2
    cancel()
    formats={"srt":"srt","vtt":"vtt","ass":"ass","ssa":"ssa"}
    try:
        subs=pysubs2.SSAFile.from_string(read_text(path),format_=formats[extension(path)])
        if not len(subs) or len(subs)>100000:raise ValueError("字幕为空或条目超过安全上限")
        progress(60);cancel()
        subs.save(str(out),encoding="utf-8",format_=formats[action])
        cancel();progress(100)
    except (KeyError,UnicodeError,pysubs2.Pysubs2Error) as exc:
        raise ValueError("无法读取字幕格式或时间轴") from exc
    return ["时间轴和正文已转换；样式与定位可能因目标字幕格式而简化"]
