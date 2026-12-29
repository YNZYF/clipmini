import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import unittest
import wave
import zipfile
from PIL import Image
from clipmini_qt.conversion import doc_adapter as doc
from clipmini_qt.conversion import archive_adapter as archive
from clipmini_qt.conversion import media_adapter as media
from clipmini_qt.conversion.outputs import staging,publish

def no():pass
def progress(x):pass
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Formats(unittest.TestCase):
    def test_pdf_actual_page_pixels_merge_split_compress(self):
        from pypdf import PdfReader
        with TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"a.png";b=d/"b.png"
            Image.new("RGB",(36,24),(230,30,20)).save(a);Image.new("RGB",(36,24),(20,80,200)).save(b)
            p=d/"combined.pdf";doc.pdf([str(a),str(b)],"pdf_merge",p,{},no,progress)
            self.assertEqual(len(PdfReader(p).pages),2);before=sha(p)
            r=d/"images";r.mkdir();doc.pdf([p],"pdf_png",r,{"dpi":144,"pages":"2"},no,progress)
            with Image.open(r/"第 0002 页.png") as im:
                self.assertEqual(im.size,(72,48));x=im.getpixel((30,20));self.assertGreater(x[2],150)
            split=d/"pages";split.mkdir();doc.pdf([p],"pdf_split",split,{},no,progress)
            self.assertEqual(len(list(split.glob("*.pdf"))),2)
            merged=d/"merged.pdf";doc.pdf([p,a],"pdf_merge",merged,{},no,progress);self.assertEqual(len(PdfReader(merged).pages),3)
            c=d/"compressed.pdf";doc.pdf([p],"pdf_compress",c,{},no,progress);self.assertEqual(len(PdfReader(c).pages),2)
            self.assertEqual(sha(p),before)
            with self.assertRaises(ValueError):doc.pages("1-9",2)
    def test_text_html_no_external_active_content(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"a.md";a.write_text("# 标题\n\n**文字**\n\n<img src='https://example.invalid/a' onerror='alert(1)'>\n<script>bad()</script>",encoding="utf-8")
            b=d/"b.html";doc.text_convert(a,"html",b)
            s=b.read_text();self.assertIn("<h1>标题</h1>",s);self.assertNotIn("https://",s);self.assertNotIn("<script",s);self.assertNotIn("onerror",s)
            c=d/"c.txt";doc.text_convert(b,"txt",c);self.assertIn("文字",c.read_text())
            e=d/"e.md";doc.text_convert(b,"md",e);self.assertIn("标题",e.read_text())
    def test_structured_data_roundtrips_and_literal_formulas(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);data=[{"name":"甲","qty":3,"nest":{"k":"v"}},{"name":"=2+2","qty":5,"nest":{"k":"w"}}]
            for ext in ("json","yaml","xml","toml"):
                p=d/("a."+ext);doc.data_write(data,ext,p,{})
                got,_=doc.data_read(p,{})
                self.assertEqual(got["items"] if ext=="toml" else got,data,ext)
            csv=d/"a.csv";doc.data_write(data,"csv",csv,{})
            got,_=doc.data_read(csv,{});self.assertEqual(got[0]["name"],"甲");self.assertTrue(got[1]["name"].startswith("'="))
            xlsx=d/"a.xlsx";doc.data_write(data,"xlsx",xlsx,{})
            got,_=doc.data_read(xlsx,{})
            self.assertEqual(got[1]["name"],"=2+2")
            from openpyxl import load_workbook
            wb=load_workbook(xlsx,read_only=True,data_only=False);self.assertEqual(wb.active["A3"].data_type,"s");wb.close()
            bad=d/"bad.xml";bad.write_text('<!DOCTYPE a [<!ENTITY x SYSTEM "file:///not-allowed">]><a>&x;</a>')
            with self.assertRaises(Exception):doc.data_read(bad,{})
    def test_safe_zip_tar_and_traversal(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"a.txt";b=d/"b.txt";a.write_bytes(b"alpha");b.write_bytes(b"beta")
            for kind in ("zip","tar"):
                p=d/("out."+kind);archive.pack([a,b],kind,p,no,progress,{})
                dst=d/("extract-"+kind);dst.mkdir();archive.extract(p,dst,no,progress,{})
                self.assertEqual((dst/a.name).read_bytes(),a.read_bytes());self.assertEqual((dst/b.name).read_bytes(),b.read_bytes())
            evil=d/"bad.zip"
            with zipfile.ZipFile(evil,"w") as z:z.writestr("../escape.txt","NO")
            dst=d/"unsafe";dst.mkdir()
            with self.assertRaises(ValueError):archive.extract(evil,dst,no,progress,{})
            self.assertFalse((d/"escape.txt").exists());self.assertFalse(any(dst.iterdir()))
            tar=d/"bad.tar"
            with tarfile.open(tar,"w") as t:
                obj=tarfile.TarInfo("link");obj.type=tarfile.SYMTYPE;obj.linkname="../escape.txt";t.addfile(obj)
            with self.assertRaises(ValueError):archive.extract(tar,dst,no,progress,{})
    @unittest.skipUnless(shutil.which("ffmpeg") or os.environ.get("QY_MEDIA_TEST"),"Local tested FFmpeg engine required")
    def test_audio_video_real_outputs(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);wav=d/"voice.wav"
            import math,struct
            with wave.open(str(wav),"wb") as w:
                w.setparams((1,2,16000,0,"NONE","not compressed"))
                w.writeframes(b"".join(struct.pack("<h",int(7000*math.sin(i*.15))) for i in range(16000)))
            import clipmini_qt.conversion.tools as tools
            before=sha(wav)
            settings={"hardware":False,"max_size":240,"prefer_system":not bool(os.environ.get("QY_MEDIA_TEST"))}
            for ext in ("mp3","flac","aac","ogg","m4a"):
                p=d/("a."+ext);media.convert(wav,ext,p,settings,no,progress);self.assertGreater(p.stat().st_size,500)
                probe=tools.find_tool("ffprobe",settings)
                r=subprocess.run([probe,"-v","error","-show_entries","stream=codec_type","-of","csv=p=0",str(p)],capture_output=True)
                self.assertIn(b"audio",r.stdout,ext);self.assertEqual(r.returncode,0)
            raw=d/"clip.rgb";raw.write_bytes(b"".join(bytes([i*20,100,220])*96*64 for i in range(12)))
            ff=tools.find_tool("ffmpeg",settings);clip=d/"clip.avi"
            subprocess.run([ff,"-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-video_size","96x64","-framerate","12","-i",str(raw),"-i",str(wav),"-t","1","-c:v","mpeg4","-c:a","libmp3lame",str(clip)],check=True)
            for ext in ("mp4","mkv","mov","webm","video_gif","extract_mp3","extract_aac"):
                suffix={"video_gif":"gif","extract_mp3":"mp3","extract_aac":"aac"}.get(ext,ext)
                p=d/(ext+"."+suffix);media.convert(clip,ext,p,settings,no,progress);self.assertGreater(p.stat().st_size,100,ext)
                r=subprocess.run([probe,"-v","error","-show_entries","stream=codec_type","-of","csv=p=0",str(p)],capture_output=True)
                self.assertEqual(r.returncode,0,(ext,r.stderr));self.assertIn(b"audio" if ext.startswith("extract") else b"video",r.stdout)
            self.assertEqual(sha(wav),before)

    @unittest.skipUnless(os.environ.get("QY_7ZIP_TEST"),"Official verified 7-Zip fixture required")
    def test_real_7z_and_rar_only_read(self):
        import binascii
        with TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"test.txt";a.write_bytes(b"Qingyan-generated")
            packed=d/"a.7z";archive.pack([a],"7z",packed,no,progress,{})
            self.assertTrue(packed.read_bytes().startswith(b"7z"))
            dest=d/"unpack";dest.mkdir();archive.extract(packed,dest,no,progress,{})
            self.assertEqual((dest/"test.txt").read_bytes(),a.read_bytes())
            for name in ("safe","link"):
                fixture=Path(__file__).resolve().parent/"tests/fixtures"/(name+"-rar.uu")
                lines=fixture.read_bytes().splitlines()[1:]
                out=d/(name+".rar");out.write_bytes(b"".join(binascii.a2b_uu(x) for x in lines if x not in (b"end",b"`",b" ")))
                dst=d/(name+"-out");dst.mkdir()
                if name=="safe":
                    archive.extract(out,dst,no,progress,{})
                    self.assertEqual((dst/"test.txt").read_bytes(),b"test text document\r\n")
                else:
                    with self.assertRaises(ValueError):archive.extract(out,dst,no,progress,{})
                    self.assertFalse(any(dst.iterdir()))
