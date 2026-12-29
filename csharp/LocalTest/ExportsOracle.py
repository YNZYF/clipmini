from pathlib import Path
import json, subprocess as sp, sys, hashlib, os
if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted": raise RuntimeError("Synthetic VM only")
root=Path("out/media-only").resolve()
ff=os.environ["FFMPEG_EXE"]; probe=os.environ["FFPROBE_EXE"]
src=root/"sample.partial.mp4"
def run(*a): return sp.check_output(list(a),stderr=sp.DEVNULL)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stream(p):return json.loads(run(probe,"-v","error","-show_streams","-show_format","-of","json",str(p)))
if sys.argv[1]=="create":
    root.mkdir(parents=True,exist_ok=False)
    vault=Path(os.environ["LOCALAPPDATA"])/"Qingyan"/"Preview4-P1"
    if vault.exists():raise RuntimeError("Refuse nonempty profile")
    vault.mkdir(parents=True)
    run(ff,"-hide_banner","-nostdin","-v","error","-n","-f","lavfi","-i","testsrc2=size=800x450:rate=30","-f","lavfi","-i","sine=frequency=660:sample_rate=48000","-t","4","-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p","-c:a","aac","-movflags","+frag_keyframe+empty_moov",str(src))
    (root/"source-sha.txt").write_text(sha(src))
    (vault/"recording-v1.json").write_text(json.dumps(dict(ff=ff,folder=str(root),gifrate="0",gifwidth="0",palette="0")),encoding="utf-8")
else:
    assert sha(src)==(root/"source-sha.txt").read_text()
    gif=next(root.glob("*.gif")); mov=next(root.glob("*.trim.mp4")); rec=root/"sample.partial (2).mp4"
    q=stream(gif);v=q["streams"][0]; assert v["codec_name"]=="gif" and v["width"]==480 and v["height"]==270
    n=int(v["nb_frames"]); dur=float(q["format"]["duration"]); assert 3.8<dur<4.2 and 7.7<n/dur<8.3
    rgb=run(ff,"-v","error","-i",str(gif),"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","pipe:1")
    palette=len({rgb[i:i+3] for i in range(0,len(rgb),3)});assert 4<=palette<=64
    q=stream(mov);assert {a["codec_name"] for a in q["streams"]}=={"h264","aac"};d=float(q["format"]["duration"]);assert 1.1<=d<=1.35
    q=stream(rec);assert {a["codec_name"] for a in q["streams"]}=={"h264","aac"}
    def signature(p):return run(ff,"-v","error","-i",str(p),"-map","0:v:0","-f","hash","-hash","sha256","-")
    assert signature(rec)==signature(src)
    print(f"PASS independently decoded production GIF {v['width']}x{v['height']}, {n/dur:.2f} fps, {palette} colors; trimmed H.264/AAC {d:.3f}s; recovered MP4 matches decoded source; source SHA unchanged")
