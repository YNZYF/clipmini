"""Exercise exact frozen app's conversion-worker dispatch, with all runtime sidecars."""
import base64,binascii,hashlib,json,math,os,struct,subprocess as sp,sys,tempfile,wave
from pathlib import Path
from PIL import Image
from pypdf import PdfReader
from openpyxl import load_workbook
from clipmini_qt.conversion.outputs import staging
from clipmini_qt.conversion.registry import DIR_ACTIONS
if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":raise SystemExit("Disposable Windows only")
exe=Path(sys.argv[1]).resolve()
ff=exe.parent/"conversion_tools/ffmpeg/ffmpeg.exe"
probe=ff.with_name("ffprobe.exe")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_stream(p,kind):
    r=sp.run([str(probe),"-v","error","-show_entries","stream=codec_type","-of","csv=p=0",str(p)],capture_output=True,check=True)
    assert kind.encode() in r.stdout,(p.name,r.stdout)
def main():
    with tempfile.TemporaryDirectory(prefix="qy-frozen-conversion-") as tmp:
        root=Path(tmp)
        def operation(paths,action,suffix="",**settings):
            paths=[Path(p).resolve() for p in paths]
            hashes=[sha(p) for p in paths]
            j=Path(tempfile.mkdtemp(dir=root));out=staging(root,suffix,action in DIR_ACTIONS)
            config={"paths":[str(p) for p in paths],"action":action,"out":str(out),"settings":{"prefer_system":False,"hardware":False,**settings}}
            job=j/"job.json";job.write_text(json.dumps(config),encoding="utf-8")
            p=sp.run([str(exe),"--conversion-worker",str(job)],timeout=90)
            res=json.loads((j/"result.json").read_text(encoding="utf-8"))
            assert p.returncode==0 and res.get("ok"),(action,p.returncode,res)
            assert all(sha(p)==h for p,h in zip(paths,hashes))
            print("FROZEN PASS",action,flush=True)
            return out
        shard=os.environ.get("QY_FROZEN_SHARD","all")
        assert shard in ("all","image-doc","media-archive","expanded-media")
        if shard in ("all","image-doc"):
            a=root/"a.png";Image.new("RGBA",(24,18),(100,80,220,150)).save(a)
            b=operation([a],"jpg",".jpg",max_size=12)
            with Image.open(b) as im:assert im.size==(12,9)
            for fmt in ("apng","tga","ppm","qoi"):
                out=operation([a],fmt,"."+fmt)
                with Image.open(out) as im:assert im.size==(24,18)
                back=operation([out],"png",".png")
                with Image.open(back) as im:assert im.size==(24,18)
            out=operation([a],"image_edit",".png",max_size=12,gray=True)
            with Image.open(out) as im:
                assert im.size==(12,9)
                r,g,bv=im.convert("RGB").getpixel((1,1));assert r==g==bv
            import pysubs2
            sub=root/"generated.srt"
            sub.write_text("1\n00:00:01,000 --> 00:00:02,500\nSynthetic subtitle\n",encoding="utf-8")
            for fmt in ("vtt","ass","ssa"):
                out=operation([sub],fmt,"."+fmt)
                q=pysubs2.load(str(out),format_=fmt);assert (q[0].start,q[0].end,q[0].plaintext)==(1000,2500,"Synthetic subtitle")
                back=operation([out],"srt",".srt");assert "00:00:01,000 --> 00:00:02,500" in back.read_text()
            heic=root/"native.heic";heic.write_bytes(base64.b64decode(Path("tests/fixtures/reader-only-generated.heic.b64").read_text()))
            out=operation([heic],"avif",".avif")
            with Image.open(out) as im:assert im.size==(32,24)
            svg=root/"vector.svg";svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="15"><rect width="20" height="15" fill="#0055dd"/></svg>')
            out=operation([svg],"png",".png")
            with Image.open(out) as im:assert im.size==(20,15)
            pdf=operation([a,b],"pdf_merge",".pdf")
            assert len(PdfReader(pdf).pages)==2
            parts=operation([pdf],"pdf_split");assert len(list(parts.glob("*.pdf")))==2
            compressed=operation([pdf],"pdf_compress",".pdf");assert len(PdfReader(compressed).pages)==2
            raster=operation([pdf],"pdf_png",pages="1",dpi=144)
            with Image.open(next(raster.glob("*.png"))) as im:assert im.size==(48,36)
            csv=root/"a.csv";csv.write_text("name,quantity\nalpha,4\nbeta,6\n",encoding="utf-8")
            xlsx=operation([csv],"xlsx",".xlsx")
            w=load_workbook(xlsx,read_only=True);assert w.active["A2"].value=="alpha";w.close()
            j=operation([xlsx],"json",".json");assert json.loads(j.read_text(encoding="utf-8"))[0]["name"]=="alpha"
            for fmt in ("yaml","toml","xml","tsv","jsonl"):
                alt=operation([j],fmt,"."+fmt)
                back=operation([alt],"json",".json");value=json.loads(back.read_text(encoding="utf-8"))
                assert (value["items"] if fmt=="toml" else value)[0]["name"]=="alpha"
            md=root/"a.md";md.write_text("# Heading\n\n**Bold text**",encoding="utf-8")
            html=operation([md],"html",".html");assert "<h1>Heading</h1>" in html.read_text(encoding="utf-8")
            md2=operation([html],"md",".md");assert "Heading" in md2.read_text(encoding="utf-8")
            txt=operation([html],"txt",".txt");assert "Bold text" in txt.read_text(encoding="utf-8")
        if shard in ("all","media-archive"):
            csv=root/"a.csv"
            if not csv.exists():csv.write_text("name,quantity\nalpha,4\nbeta,6\n",encoding="utf-8")
            for ext in ("zip","7z","tar","targz"):
                ar=operation([csv],ext,".tar.gz" if ext=="targz" else "."+ext);d=operation([ar],"extract")
                assert (d/csv.name).read_bytes()==csv.read_bytes()
            rar=root/"safe.rar";lines=Path("tests/fixtures/safe-rar.uu").read_bytes().splitlines()[1:]
            rar.write_bytes(b"".join(binascii.a2b_uu(x) for x in lines if x not in (b"end",b"`",b" ")))
            d=operation([rar],"extract");assert (d/"test.txt").read_bytes()==b"test text document\r\n"
            # Generated basic sine is a diagnostic test signal, not musical content.
            wav=root/"single.wav"
            with wave.open(str(wav),"wb") as w:
                w.setparams((1,2,16000,0,"NONE","not compressed"))
                w.writeframes(b"".join(struct.pack("<h",int(7000*math.sin(i*.15))) for i in range(16000)))
            for ext in ("mp3","flac","aac","ogg","m4a"):
                out=operation([wav],ext,"."+ext);verify_stream(out,"audio")
            raw=root/"raw.rgb";raw.write_bytes(b"".join(bytes([i*20,100,220])*96*64 for i in range(12)))
            clip=root/"clip.avi"
            sp.run([str(ff),"-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-video_size","96x64","-framerate","12","-i",str(raw),"-i",str(wav),"-t","1","-c:v","mpeg4","-c:a","libmp3lame",str(clip)],check=True)
            for ext in ("mp4","mkv","mov","webm","video_gif","extract_mp3","extract_aac"):
                suffix={"video_gif":"gif","extract_mp3":"mp3","extract_aac":"aac"}.get(ext,ext)
                out=operation([clip],ext,"."+suffix,max_size=240);verify_stream(out,"audio" if ext.startswith("extract") else "video")
            avi=operation([operation([clip],"mp4",".mp4")],"avi",".avi");verify_stream(avi,"video")
        if shard in ("all","expanded-media"):
            marker=json.loads((ff.parent/"capabilities.json").read_text(encoding="utf8"));assert marker.get("expanded_media") is True
            raw=root/"expanded.rgb";raw.write_bytes(b"".join(bytes([i*10,60,160])*160*90 for i in range(25)))
            wav=root/"expanded.wav"
            with wave.open(str(wav),"wb") as f:
                f.setparams((1,2,44100,0,"NONE","not compressed"));f.writeframes(b"".join(struct.pack("<h",int(5000*math.sin(i*.2))) for i in range(44100)))
            src=root/"expanded.mp4";sp.run([str(ff),"-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-video_size","160x90","-framerate","25","-i",str(raw),"-i",str(wav),"-t","1","-c:v","mpeg4","-c:a","aac",str(src)],check=True)
            def streams(p):return json.loads(sp.check_output([str(probe),"-v","error","-show_entries","stream=codec_type,codec_name,width,height","-of","json",str(p)]))["streams"]
            for ext,codec in (("wmv","wmv2"),("flv","flv1"),("mpg","mpeg1video"),("ts","mpeg2video"),("3gp","mpeg4")):
                out=operation([src],ext,"."+ext);assert any(v.get("codec_name")==codec and v.get("codec_type")=="video" for v in streams(out)), streams(out)
                back=operation([out],"video_mp4_720",".mp4");verify_stream(back,"video")
            for ext,codec in (("wma","wmav2"),("aiff","pcm_s16be"),("ac3","ac3"),("opus","opus")):
                out=operation([wav],ext,"."+ext);assert any(v.get("codec_name")==codec and v.get("codec_type")=="audio" for v in streams(out)),streams(out)
                back=operation([out],"wav",".wav");assert back.read_bytes()[:4]==b"RIFF"
            text=root/"captions.srt";text.write_text("1\n00:00:00,100 --> 00:00:00,800\nQY synthetic caption\n",encoding="utf8")
            mkv=root/"embedded.mkv";sp.run([str(ff),"-y","-v","error","-i",str(src),"-i",str(text),"-map","0:v","-map","0:a","-map","1:s","-c","copy",str(mkv)],check=True)
            out=operation([mkv],"extract_srt",".srt");assert "QY synthetic caption" in out.read_text()
            for action in ("video_mp4_720","video_mp4_1080","video_mp4_small"):
                out=operation([src],action,".mp4")
                assert any((v.get("width"),v.get("height"))==(160,90) for v in streams(out))
            out=operation([src],"extract_wav",".wav");assert out.read_bytes()[:4]==b"RIFF"
        print("Exact frozen worker outputs and source preservation passed, shard:",shard,flush=True)
if __name__=="__main__":main()
