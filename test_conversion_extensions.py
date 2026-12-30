"""Synthetic fixtures for all added local conversion routes and catalog coverage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,struct,tarfile,unittest
from PIL import Image
from clipmini_qt.conversion.registry import *
from clipmini_qt.conversion.image_adapter import convert as image
from clipmini_qt.conversion.doc_adapter import data_read,data_write
from clipmini_qt.conversion.archive_adapter import pack,extract
from clipmini_qt.conversion.subtitle_adapter import convert as subtitle

def nop(*_):pass
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Extensions(unittest.TestCase):
    def test_catalog_complete(self):
        rows=capability_catalog([])
        self.assertEqual(set(LABELS),{a["action"] for g in rows for a in g["actions"]})
        self.assertGreaterEqual(len(LABELS),75)
        self.assertTrue(all(not a["ready"] for g in rows for a in g["actions"]))
        self.assertNotIn("heic",LABELS);self.assertNotIn("rar",LABELS);self.assertNotIn("svg",LABELS)
        with TemporaryDirectory() as d:
            a=Path(d)/"i.heic";a.touch();p=Path(d)/"b.mp4";p.touch()
            rows=capability_catalog([str(a)])
            self.assertTrue(next(a for g in rows for a in g["actions"] if a["action"]=="avif")["ready"])
            self.assertFalse(next(a for g in rows for a in g["actions"] if a["action"]=="pdf_merge")["ready"])
            rows=capability_catalog([str(a),str(p)])
            self.assertEqual({a["action"] for g in rows for a in g["actions"] if a["ready"]},set(ARCHIVES))
    def test_new_image_valid_pixels_and_metadata(self):
        with TemporaryDirectory() as d:
            d=Path(d);a=d/"a.png";Image.new("RGBA",(32,24),(220,80,10,155)).save(a)
            before=sha(a)
            for fmt in ("apng","tga","ppm","qoi"):
                p=d/("x."+fmt);image([str(a)],fmt,p,{"max_size":16,"gray":True},nop,nop)
                with Image.open(p) as im:
                    self.assertEqual(im.size,(16,12));r,g,b=im.convert("RGB").getpixel((4,4));self.assertLessEqual(max(r,g,b)-min(r,g,b),1)
                back=d/("back-"+fmt+".png");image([str(p)],"png",back,{},nop,nop)
                with Image.open(back) as im:self.assertEqual(im.size,(16,12))
            for fmt in ("pcx","jp2","j2k"):
                p=d/("r."+fmt);Image.new("RGB",(13,12),(24,80,140)).save(p,format="PCX" if fmt=="pcx" else "JPEG2000")
                out=d/("read-"+fmt+".png");image([str(p)],"png",out,{},nop,nop)
                with Image.open(out) as im:self.assertEqual(im.size,(13,12))
            # A generated uncompressed RGB PSD with three simple eight-bit planes.
            p=d/"r.psd"
            p.write_bytes(struct.pack(">4sH6sHIIHH","8BPS".encode(),1,b"\0"*6,3,2,3,8,3)+b"\0"*12+struct.pack(">H",0)+bytes([123]*6+[45]*6+[67]*6))
            out=d/"read-psd.png";image([str(p)],"png",out,{},nop,nop)
            with Image.open(out) as im:self.assertEqual(im.size,(3,2));self.assertEqual(im.convert("RGB").getpixel((0,0)),(123,45,67))
            gif=d/"a.gif";Image.new("RGB",(16,10),"red").save(gif,save_all=True,append_images=[Image.new("RGB",(16,10),"blue")],duration=[120,160],loop=0)
            out=d/"animated.apng";image([str(gif)],"apng",out,{},nop,nop)
            with Image.open(out) as im:self.assertEqual(im.n_frames,2)
            self.assertEqual(sha(a),before)
    def test_data_roundtrip(self):
        with TemporaryDirectory() as d:
            d=Path(d);a=d/"x.tsv";a.write_text("name\tquantity\nalpha\t4\nbeta\t6\n",encoding="utf-8")
            data,_=data_read(a,{})
            self.assertEqual(data[0],{"name":"alpha","quantity":"4"})
            for fmt in ("jsonl","tsv"):
                out=d/("back."+fmt);data_write(data,fmt,out,{})
                back,_=data_read(out,{})
                self.assertEqual(back,data)
    def test_tar_compressed_and_subtitles(self):
        with TemporaryDirectory() as d:
            d=Path(d);a=d/"source.txt";a.write_text("synthetic 文字",encoding="utf-8");before=sha(a)
            for ext,mode in (("tar.gz","w:gz"),("tar.bz2","w:bz2"),("tar.xz","w:xz")):
                p=d/("packed."+ext)
                if ext=="tar.gz":pack([str(a)],"targz",p,nop,nop,{})
                else:
                    with tarfile.open(p,mode) as f:f.add(a,arcname=a.name)
                out=d/("unpack-"+ext);out.mkdir();extract(p,out,nop,nop,{})
                self.assertEqual(sha(out/a.name),before)
            src=d/"source.srt";src.write_text("1\n00:00:01,000 --> 00:00:02,500\n合成字幕\n",encoding="utf-8")
            import pysubs2
            for fmt in ("vtt","ass","ssa"):
                out=d/("converted."+fmt);subtitle(src,fmt,out,{},nop,nop)
                q=pysubs2.load(str(out),format_=fmt);self.assertEqual((q[0].start,q[0].end,q[0].plaintext),(1000,2500,"合成字幕"))
                back=d/("roundtrip-"+fmt+".srt");subtitle(out,"srt",back,{},nop,nop)
                self.assertIn("00:00:01,000 --> 00:00:02,500",back.read_text(encoding="utf-8"))
