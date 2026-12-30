"""Real file-type routing plus office, optional-engine and expanded media regressions."""
import os,unittest,tempfile,zipfile,hashlib,subprocess,json,gzip,wave,struct,math
from pathlib import Path
from clipmini_qt.conversion import registry as r,profiles
from clipmini_qt.conversion.text_packages import plain_text,write_docx,write_epub,convert
from clipmini_qt.conversion.office_adapter import office_convert,rhwp_convert,engine_path,check_package
from clipmini_qt.conversion.archive_adapter import pack
def nop(*_):pass
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def fixture_odp(p):
    ns='xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"'
    with zipfile.ZipFile(p,"w") as z:
        z.writestr("mimetype","application/vnd.oasis.opendocument.presentation")
        z.writestr("content.xml",f'<office:document-content {ns} office:version="1.2"><office:body><office:presentation><draw:page draw:name="one"><draw:frame svg:x="1cm" svg:y="1cm" svg:width="20cm" svg:height="4cm"><draw:text-box><text:p>QY Synthetic Presentation</text:p></draw:text-box></draw:frame></draw:page></office:presentation></office:body></office:document-content>')
        z.writestr("META-INF/manifest.xml",'<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
class ProfilesExpansion(unittest.TestCase):
    def test_real_paths_and_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            cases={"photo.JPG":"图片","document.DOCX":"文档","legacy.DOC":"文档","file.XLSX":"电子表格","x.XLS":"电子表格","data.csv":"电子表格","file.PPTX":"演示文稿","file.PPT":"演示文稿","sample.HWP":"HWP/HWPX","sample.HWPX":"HWP/HWPX","doc.PDF":"PDF","notes.MARKDOWN":"文字","book.EPUB":"电子书","movie.MP4":"视频","old.WMV":"视频","wave.FLAC":"音频","design.SVGZ":"矢量图形","bundle.TAR.GZ":"压缩包","map.DWG":"CAD 图纸","pattern.PES":"刺绣","unknown":"其他文件"}
            for n,g in cases.items():
                p=d/n;p.touch();self.assertEqual(profiles.profile_for([p]),g,n)
            folder=d/"report.docx";folder.mkdir()
            self.assertEqual(profiles.profile_for([folder]),"文件夹")
            self.assertEqual(profiles.profile_for([d/"x.XLS",d/"data.csv"]),"电子表格")
            self.assertEqual(profiles.profile_for([d/"document.DOCX",d/"file.PPTX"]),"混合文件")
            self.assertEqual(profiles.profile_for([d/"design.SVGZ"],profiles.normalized_mapping({"svgz":"图片"})),"图片")
            self.assertEqual(profiles.normalized_mapping({"pptx":"图片","bin":"视频"}),{})
            for kind in ("legacy.DOC","file.PPT","x.XLS"):
                self.assertEqual(r.targets(d/kind),set(r.ARCHIVES))
                self.assertIn("office_pdf",r.targets(d/kind,True))
            self.assertNotIn("hwp_pdf",r.targets(d/"sample.HWP",True,False))
            self.assertIn("hwp_pdf",r.targets(d/"sample.HWP",False,True))
            _,_,rows=r.options([str(d/"document.DOCX"),str(d/"file.PPTX")],True,True)
            self.assertIn("office_pdf",{x["action"] for x in rows})
            self.assertNotIn("office_docx",{x["action"] for x in rows})
            self.assertEqual({x["action"] for x in r.options([str(folder)])[2]},set(r.ARCHIVES))
            self.assertNotIn("office_pdf",{x["action"] for x in r.options([str(d/"document.DOCX")])[2]})
            row=next(a for cat in r.capability_catalog([str(d/"document.DOCX")]) for a in cat["actions"] if a["action"]=="office_pdf")
            self.assertFalse(row["engineReady"]);self.assertIn("LibreOffice",row["reason"])
    def test_legacy_migration_and_mapping(self):
        old={"数据":{"front":["csv","json"],"back":["xlsx"]},"图片":{"front":["webp","pdf"],"back":["ico"]}}
        layouts,groups=profiles.migrate_layouts(old,{},1)
        mapped=profiles.normalized(layouts)
        self.assertEqual(mapped["数据"],old["数据"])
        self.assertEqual(mapped["电子表格"],old["数据"])
        self.assertEqual(mapped["图片"],old["图片"])
        self.assertEqual(mapped["矢量图形"],old["图片"])
        self.assertNotIn("矢量图形",profiles.migrate_layouts(old,{},2)[0])
    def test_native_reflow_and_folder(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"a.docx";write_docx("QY synthetic 中文\nSecond line",p);origin=sha(p)
            self.assertIn("QY synthetic 中文",plain_text(p))
            e=d/"a.epub";convert(p,"epub",e,nop,nop);self.assertIn("Second line",plain_text(e))
            o=d/"a.odp";fixture_odp(o);self.assertIn("Synthetic Presentation",plain_text(o))
            h=d/"native.hwpx"
            with zipfile.ZipFile(h,"w") as z:z.writestr("Contents/section0.xml",'<sec xmlns:hp="urn:test"><hp:p><hp:run><hp:t>QY 中文 한글</hp:t></hp:run></hp:p></sec>')
            self.assertIn("한글",plain_text(h))
            self.assertEqual(sha(p),origin)
            f=d/"nested.folder";(f/"empty").mkdir(parents=True);(f/"sub").mkdir();(f/"sub"/"x.txt").write_bytes(b"content")
            a=d/"packed.zip";pack([str(f)],"zip",a,nop,nop,{})
            with zipfile.ZipFile(a) as z:
                self.assertEqual(z.read("nested.folder/sub/x.txt"),b"content");self.assertIn("nested.folder/empty/",z.namelist())
            self.assertEqual((f/"sub"/"x.txt").read_bytes(),b"content")
            with self.assertRaisesRegex(ValueError,"内部"):pack([str(f)],"zip",f/"out.zip",nop,nop,{})
    def test_external_relationship_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"link.docx"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("word/_rels/document.xml.rels",'<Relationships><Relationship TargetMode="External" Type="image" Target="https://example.invalid/private"/></Relationships>')
            with self.assertRaisesRegex(ValueError,"外部"):check_package(p)
    @unittest.skipUnless(os.getenv("QY_OFFICE_TEST")=="1","Real installed LibreOffice integration")
    def test_office_interconversion(self):
        from pypdf import PdfReader
        from openpyxl import Workbook,load_workbook
        settings={}
        self.assertIsNotNone(engine_path(settings,"office"))
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);doc=d/"seed.docx";write_docx("QY-SYNTHETIC-OFFICE 2026\nSecond paragraph",doc)
            sheet=d/"seed.xlsx";wb=Workbook();ws=wb.active;ws.append(["Name","Value"]);ws.append(["QY synthetic",17]);wb.save(sheet);wb.close()
            slides=d/"seed.odp";fixture_odp(slides)
            def op(src,action,name):
                origin=sha(src);out=d/name
                office_convert(src,action,out,settings,nop,nop);self.assertEqual(sha(src),origin)
                self.assertTrue(out.is_file() and out.stat().st_size>0)
                print("OFFICE PASS",src.suffix,"->",action,flush=True);return out
            for a,ext in (("office_doc","doc"),("office_odt","odt"),("office_rtf","rtf")):
                out=op(doc,a,"writer."+ext);back=op(out,"office_docx","back-"+ext+".docx")
                self.assertIn("QY-SYNTHETIC-OFFICE",plain_text(back))
            pdf=op(doc,"office_pdf","doc.pdf");self.assertIn("QY-SYNTHETIC-OFFICE",PdfReader(pdf).pages[0].extract_text())
            editable=d/"pdf-body.docx";convert(pdf,"docx_text",editable,nop,nop);self.assertIn("QY-SYNTHETIC-OFFICE",plain_text(editable))
            from clipmini_qt.conversion.pdf_slides import convert as pdf_slides
            deck=d/"from-pdf.odp";pdf_slides(pdf,deck,{},nop,nop)
            with zipfile.ZipFile(deck) as z:self.assertIn("Pictures/page-0001.png",z.namelist())
            ppt=op(pdf,"pdf_pptx_images","from-pdf.pptx")
            with zipfile.ZipFile(ppt) as z:self.assertTrue(any(n.startswith("ppt/media/") for n in z.namelist()))
            self.assertTrue(len(PdfReader(op(ppt,"office_pdf","roundtrip-pdf-slides.pdf")).pages)==1)
            for ext in ("txt","md","html"):
                f=d/("text."+ext);f.write_text("QY text route",encoding="utf8")
                self.assertIn("QY text route",plain_text(op(f,"office_docx","text-"+ext+".docx")))
            for a,ext in (("office_xls","xls"),("office_ods","ods")):
                out=op(sheet,a,"sheet."+ext);back=op(out,"office_xlsx","back-"+ext+".xlsx")
                wb=load_workbook(back,read_only=True);self.assertEqual(wb.active["B2"].value,17);wb.close()
            for a,ext in (("office_csv","csv"),("office_tsv","tsv")):
                out=op(sheet,a,"sheet."+ext);self.assertIn("QY synthetic",out.read_text(encoding="utf-8-sig"))
                back=op(out,"office_ods","back-"+ext+".ods");self.assertTrue(zipfile.is_zipfile(back))
            self.assertTrue(len(PdfReader(op(sheet,"office_pdf","sheet.pdf")).pages))
            for a,ext in (("office_pptx","pptx"),("office_ppt","ppt")):
                out=op(slides,a,"slides."+ext)
                back=op(out,"office_odp","back-"+ext+".odp")
                self.assertIn("QY Synthetic Presentation",plain_text(back))
                self.assertTrue(len(PdfReader(op(out,"office_pdf","slide-"+ext+".pdf")).pages))
    @unittest.skipUnless(os.getenv("QY_MEDIA_TEST")=="1","Existing actual FFmpeg engine")
    def test_media_expanded_presets(self):
        from clipmini_qt.conversion.media_adapter import convert as media
        from clipmini_qt.conversion.tools import find_tool
        settings={"prefer_system":os.name!="nt","hardware":False}
        ff=find_tool("ffmpeg",settings);probe=find_tool("ffprobe",settings)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);src=d/"synthetic.mp4"
            raw=d/"raw.rgb";raw.write_bytes(b"".join(bytes([i*20,80,140])*1600*900 for i in range(5)))
            wav=d/"source.wav"
            with wave.open(str(wav),"wb") as f:
                f.setparams((1,2,16000,0,"NONE","not compressed"));f.writeframes(b"".join(struct.pack("<h",int(5000*math.sin(i*.2))) for i in range(8000)))
            subprocess.run([ff,"-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-video_size","1600x900","-framerate","10","-i",str(raw),"-i",str(wav),"-t","0.5","-c:v","mpeg4","-c:a","aac",str(src)],check=True)
            original=sha(src)
            for a,maxw,maxh in (("video_mp4_720",1280,720),("video_mp4_1080",1600,900),("video_mp4_small",1280,720)):
                out=d/(a+".mp4");media(src,a,out,settings,nop,nop)
                stream=json.loads(subprocess.check_output([probe,"-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","json",str(out)]))["streams"][0]
                self.assertEqual((stream["width"],stream["height"]),(maxw,maxh));self.assertEqual(sha(src),original)
                print("MEDIA PASS",a,stream,flush=True)
            out=d/"audio.wav";media(src,"extract_wav",out,settings,nop,nop);self.assertEqual(out.read_bytes()[:4],b"RIFF")
            out2=d/"audio.mp3";media(out,"audio_mp3_128",out2,settings,nop,nop);self.assertGreater(out2.stat().st_size,0)

    @unittest.skipUnless(os.getenv("QY_RHWP_TEST"),"Hash-verified rhwp official engine integration")
    def test_real_hwp_hwpx_and_pdf(self):
        from clipmini_qt.conversion.office_adapter import rhwp_env,check_rhwp
        from pypdf import PdfReader
        exe=os.environ["QY_RHWP_TEST"];check_rhwp(exe)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);spec=d/"spec.json";spec.write_text(json.dumps({"version":"1","title":"QY Synthetic","blocks":[{"type":"paragraph","text":"QY Synthetic Hangul 한글"}]},ensure_ascii=False),encoding="utf8")
            original=d/"scaffold.hwpx"
            subprocess.run([exe,"scaffold",str(spec),"-o",str(original),"--json"],env=rhwp_env(d),check=True)
            self.assertIn("QY Synthetic Hangul",plain_text(original))
            hwp=d/"binary.hwp";rhwp_convert(original,"hwpx_to_hwp",hwp,{"rhwp_path":exe},nop,nop)
            back=d/"roundtrip.hwpx";rhwp_convert(hwp,"hwp_to_hwpx",back,{"rhwp_path":exe},nop,nop)
            self.assertIn("QY Synthetic Hangul",plain_text(back))
            for f in (original,hwp):
                h=sha(f);pdf=d/(f.stem+".pdf");rhwp_convert(f,"hwp_pdf",pdf,{"rhwp_path":exe},nop,nop)
                self.assertEqual(len(PdfReader(pdf).pages),1);self.assertEqual(sha(f),h)
                print("HWP PASS",f.suffix,"-> PDF",flush=True)
            docx=d/"text.docx";convert(back,"docx_text",docx,nop,nop);self.assertIn("QY Synthetic Hangul",plain_text(docx))
            print("HWP PASS HWPX <-> genuine HWP5, genuine HWPX -> editable DOCX body",flush=True)
            pdf=d/"scaffold.pdf"
            for a,ext in (("pdf_hwpx","hwpx"),("pdf_hwp","hwp")):
                dest=d/("reconstructed."+ext);rhwp_convert(pdf,a,dest,{"rhwp_path":exe},nop,nop)
                self.assertGreater(dest.stat().st_size,0);print("HWP PASS PDF ->",ext,"editable reconstruction",flush=True)
    @unittest.skipUnless(os.getenv("QY_EXPANDED_MEDIA_TEST")=="1","New pinned expanded engine actual formats")
    def test_new_video_audio_outputs(self):
        from clipmini_qt.conversion.tools import find_tool,expanded_media_available
        from clipmini_qt.conversion.media_adapter import convert as media
        settings={"prefer_system":False,"hardware":False}
        assert expanded_media_available(settings)
        ff=find_tool("ffmpeg",settings);probe=find_tool("ffprobe",settings)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);raw=d/"raw.rgb";raw.write_bytes(b"".join(bytes([i*10,60,160])*160*90 for i in range(25)))
            wav=d/"tone.wav"
            with wave.open(str(wav),"wb") as f:
                f.setparams((1,2,44100,0,"NONE","not compressed"));f.writeframes(b"".join(struct.pack("<h",int(5000*math.sin(i*.2))) for i in range(44100)))
            src=d/"source.mp4"
            subprocess.run([ff,"-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-video_size","160x90","-framerate","25","-i",str(raw),"-i",str(wav),"-t","1","-c:v","mpeg4","-c:a","aac",str(src)],check=True)
            def streams(p):return json.loads(subprocess.check_output([probe,"-v","error","-show_entries","stream=codec_type,codec_name","-of","json",str(p)]))["streams"]
            for ext,codec in (("wmv","wmv2"),("flv","flv1"),("mpg","mpeg1video"),("ts","mpeg2video"),("3gp","mpeg4")):
                origin=sha(src);out=d/("output."+ext);media(src,ext,out,settings,nop,nop)
                self.assertTrue(any(v.get("codec_name")==codec and v.get("codec_type")=="video" for v in streams(out)),streams(out))
                self.assertEqual(sha(src),origin)
                back=d/("back-"+ext+".mp4");media(out,"video_mp4_720",back,settings,nop,nop)
                self.assertTrue(any(v["codec_type"]=="video" for v in streams(back)));print("EXPANDED VIDEO PASS",ext,flush=True)
            for ext,codec in (("wma","wmav2"),("aiff","pcm_s16be"),("ac3","ac3"),("opus","opus")):
                out=d/("audio."+ext);media(wav,ext,out,settings,nop,nop);self.assertTrue(any(v.get("codec_name")==codec and v.get("codec_type")=="audio" for v in streams(out)),streams(out))
                back=d/("back-"+ext+".wav");media(out,"wav",back,settings,nop,nop);self.assertEqual(back.read_bytes()[:4],b"RIFF")
                print("EXPANDED AUDIO PASS",ext,flush=True)
            text=d/"captions.srt";text.write_text("1\n00:00:00,100 --> 00:00:00,800\nQY synthetic caption\n",encoding="utf8")
            mkv=d/"sub.mkv"
            subprocess.run([ff,"-y","-v","error","-i",str(src),"-i",str(text),"-map","0:v","-map","0:a","-map","1:s","-c","copy",str(mkv)],check=True)
            out=d/"out.srt";media(mkv,"extract_srt",out,settings,nop,nop);self.assertIn("QY synthetic caption",out.read_text())
            with self.assertRaisesRegex(ValueError,"没有内嵌"):media(src,"extract_srt",d/"bad.srt",settings,nop,nop)
            print("EXPANDED VIDEO PASS embedded SRT exact text and no false transcript",flush=True)
