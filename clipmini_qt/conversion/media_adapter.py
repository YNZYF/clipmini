"""Offline FFmpeg audio/video conversions via a separately invoked local engine."""
import subprocess as sp
from .tools import find_tool,run_program
from .registry import MEDIA_PRESETS,MEDIA_EXPANDED
AUDIO={"mp3":["-c:a","libmp3lame"],"wav":["-c:a","pcm_s16le"],"flac":["-c:a","flac"],
       "aac":["-c:a","aac"],"ogg":["-c:a","libopus"],"m4a":["-c:a","aac"],"wma":["-c:a","wmav2"],"aiff":["-c:a","pcm_s16be"],"ac3":["-c:a","ac3"],"opus":["-c:a","libopus"]}
VIDEO={"mp4":"aac","mov":"aac","mkv":"aac","webm":"libopus","avi":"libmp3lame","wmv":"wmav2","flv":"libmp3lame","mpg":"mp2","ts":"aac","3gp":"aac"}

def convert(path,action,out,settings,cancel,progress):
    preset=action if action in MEDIA_PRESETS else ""; settings=dict(settings)
    if preset:
        action,height=MEDIA_PRESETS[preset]
        if preset=="audio_mp3_128":settings["audio_bitrate"]=128
        if preset=="video_mp4_small":settings["video_bitrate"]=1200
    if action in MEDIA_EXPANDED:settings.update(prefer_system=False,ffmpeg_path="")
    ff=find_tool("ffmpeg",settings)
    duration=0
    try:
        probe=find_tool("ffprobe",settings)
        r=sp.run([probe,"-v","error","-protocol_whitelist","file,pipe","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,timeout=12,creationflags=getattr(sp,"CREATE_NO_WINDOW",0))
        if not r.returncode:duration=float(r.stdout.strip())
    except (OSError,ValueError,sp.TimeoutExpired):pass
    start=[ff,"-nostdin","-hide_banner","-loglevel","error","-y","-protocol_whitelist","file,pipe","-i",str(path)]
    tail=["-progress","pipe:1","-nostats",str(out)]
    rate=max(32,min(512,int(settings.get("audio_bitrate",192))))
    action={"extract_mp3":"mp3","extract_aac":"aac"}.get(action,action)
    if action in AUDIO:
        args=start+["-map","0:a:0","-vn"]+AUDIO[action]
        if action not in ("wav","flac","aiff"):args+=["-b:a",str(rate)+"k"]
        run_program(args+tail,cancel,progress,duration=duration);return []
    if action=="extract_srt":
        import json
        probe=find_tool("ffprobe",settings)
        info=sp.run([probe,"-v","error","-protocol_whitelist","file,pipe","-select_streams","s","-show_entries","stream=index,codec_name","-of","json",str(path)],capture_output=True,timeout=20,creationflags=getattr(sp,"CREATE_NO_WINDOW",0))
        streams=json.loads(info.stdout).get("streams",[])
        sub=next((row for row in streams if row.get("codec_name") in ("subrip","ass","ssa","mov_text","webvtt","text")),None)
        if sub is None:raise ValueError("没有内嵌文本字幕；不支持图片字幕OCR或语音转录")
        run_program(start+["-map","0:"+str(sub["index"]),"-c:s","srt"]+tail,cancel,progress,duration=duration)
        return ["仅提取已有文本字幕，部分样式可能简化"]
    if action=="video_gif":
        fps=max(6,min(30,int(settings.get("gif_fps",12))));width=max(160,min(1920,int(settings.get("gif_width",640))))
        # Per-frame palette shares a bounded graph, avoiding a PNG intermediate and
        # unbounded buffering of the entire video until a global palette is ready.
        # The pinned LGPL minimal build intentionally has no PNG/zlib encoder.
        vf=f"fps={fps},scale=min(iw\\,{width}):-2:flags=lanczos"
        graph=f"[0:v]{vf},split[pixels][stats];[stats]palettegen=max_colors=256:stats_mode=single[pal];[pixels][pal]paletteuse=new=1:dither=sierra2_4a[gif]"
        run_program(start+["-filter_complex",graph,"-map","[gif]","-an","-loop","0"]+tail,cancel,progress,duration=duration)
        return []
    if action not in VIDEO:raise ValueError("未知媒体格式")
    vbit=max(200,min(50000,int(settings.get("video_bitrate",4000))))
    max_size=max(0,min(7680,int(settings.get("max_size",0))))
    vf=(f"scale='min(iw,{max_size})':'min(ih,{max_size})':force_original_aspect_ratio=decrease:force_divisible_by=2" if max_size else "scale=trunc(iw/2)*2:trunc(ih/2)*2")
    if preset.startswith("video_mp4_"):
        width=height*16//9;vf=f"scale='min(iw,if(gte(iw,ih),{width},{height}))':'min(ih,if(gte(iw,ih),{height},{width}))':force_original_aspect_ratio=decrease:force_divisible_by=2"
    common=start+["-map","0:v:0","-map","0:a:0?","-vf",vf,"-pix_fmt","yuv420p","-b:v",str(vbit)+"k","-c:a",VIDEO[action],"-b:a",str(rate)+"k"]
    if action in ("wmv","flv","mpg","ts","3gp"):
        codec={"wmv":"wmv2","flv":"flv","mpg":"mpeg1video","ts":"mpeg2video","3gp":"mpeg4"}[action]
        extra=["-r","25"] if action in ("mpg","ts") else []
        run_program(common+["-c:v",codec]+extra+tail,cancel,progress,duration=duration)
        return ["MPEG 兼容输出 25fps"] if extra else []
    if action=="webm":
        run_program(common+["-c:v","libvpx-vp9"]+tail,cancel,progress,duration=duration);return []
    if action=="avi":
        run_program(common+["-c:v","mpeg4"]+tail,cancel,progress,duration=duration);return ["使用 MPEG-4 编码（AVI 兼容方案）"]
    if settings.get("hardware",True):
        for enc in (["h264_mf","-hw_encoding","1"],["h264_nvenc"],["h264_qsv"],["h264_amf"]):
            cancel()
            try:run_program(common+["-c:v"]+enc+tail,cancel,progress,duration=duration);return []
            except ValueError:pass
    for enc in (["h264_mf","-hw_encoding","0"],["libx264"],["mpeg4"]):
        cancel()
        try:
            run_program(common+["-c:v"]+enc+tail,cancel,progress,duration=duration)
            return ["硬件编码不可用，已回退到软件 "+enc[0]]
        except ValueError:pass
    raise ValueError("硬件与软件编码器均无法转换此视频")
