import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PIL import Image
from clipmini_qt.conversion.registry import options,targets
from clipmini_qt.conversion.outputs import staging,publish
from clipmini_qt.conversion.image_adapter import convert

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

class ConversionTests(unittest.TestCase):
    def test_local_image_formats_and_atomic_no_overwrite(self):
        with TemporaryDirectory() as d:
            folder=Path(d);src=folder/"源.png";Image.new("RGBA",(24,18),(219,30,90,100)).save(src)
            fingerprint=digest(src)
            wanted=folder/"源.jpg";wanted.write_bytes(b"keep existing")
            temp=staging(folder,".jpg")
            convert([str(src)],"jpg",temp,{"quality":90,"max_size":12},lambda:None,lambda _:None)
            out=publish(temp,wanted)
            self.assertEqual(out.name,"源 (2).jpg")
            with Image.open(out) as q:self.assertEqual(q.size,(12,9));self.assertEqual(q.mode,"RGB")
            self.assertEqual(digest(src),fingerprint);self.assertEqual(wanted.read_bytes(),b"keep existing")
            self.assertFalse(temp.exists())
    def test_supported_whole_intersection_and_skip(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"a.png";b=Path(d)/"b.webp";c=Path(d)/"c.exe"
            for p in (a,b):p.write_bytes(b"x")
            valid,skip,rows=options([str(a),str(b),str(c)])
            self.assertEqual(len(valid),2);self.assertEqual(skip,[str(c)])
            r={x["action"] for x in rows};self.assertNotIn("png",r);self.assertNotIn("webp",r);self.assertIn("jpg",r);self.assertIn("pdf_merge",r)
            c.write_bytes(b"x");_,skip,rows=options([str(a),str(c)])
            self.assertFalse(skip);self.assertEqual({x["action"] for x in rows},{"zip","7z","tar","targz"})
    def test_alpha_gray_animation_and_metadata(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"a.gif";out=Path(d)/"b.webp"
            Image.new("RGBA",(20,16),"red").save(a,save_all=True,append_images=[Image.new("RGBA",(20,16),"blue")],duration=[80,140],loop=0)
            convert([str(a)],"webp",out,{},lambda:None,lambda x:None)
            with Image.open(out) as q:self.assertEqual(q.n_frames,2)
            src=Path(d)/"alpha.png";Image.new("RGBA",(8,8),(20,90,150,128)).save(src)
            dst=Path(d)/"gray.webp";convert([str(src)],"webp",dst,{"gray":True,"quality":100},lambda:None,lambda x:None)
            with Image.open(dst) as q:
                r,g,b,a=q.getpixel((1,1));self.assertEqual(a,128);self.assertLess(max(r,g,b)-min(r,g,b),4)
    def test_heic_and_avif(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"x.heic";out=Path(d)/"x.avif"
            import base64
            a.write_bytes(base64.b64decode((Path(__file__).resolve().parent/"tests/fixtures/reader-only-generated.heic.b64").read_text()))
            convert([str(a)],"avif",out,{},lambda:None,lambda x:None)
            with Image.open(out) as q:self.assertEqual(q.size,(32,24))
    def test_cancel_never_writes(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"a.png";out=Path(d)/"b.bmp";Image.new("RGB",(8,8),"red").save(a)
            def cancel():raise InterruptedError("cancel")
            with self.assertRaises(InterruptedError):convert([str(a)],"bmp",out,{},cancel,lambda x:None)
            self.assertFalse(out.exists())
