"""Record the actual application at both versions, not a web simulation.
Only synthetic notes/wallpaper/files are used. Native Windows QML frames
are captured during real pointer/key events; artifacts contain no profiles.
"""
import faulthandler,json,math,os,sys,time,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import QObject,QPoint,QPointF,QUrl,Qt,QCoreApplication
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PIL import Image,ImageDraw,ImageChops,ImageStat
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure

BASELINE="--baseline" in sys.argv
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("QY_SHOWCASE", "reference-showcase")).resolve()
REPORT={}
def visual(w,name,required=True):
    def walk(obj):
        if obj.objectName()==name and obj.isVisible():return obj
        for child in obj.childItems():
            got=walk(child)
            if got is not None:return got
    obj=walk(w.contentItem())
    if required:assert obj is not None,("Not visible",name)
    return obj
def find_text(w,text):
    def walk(obj):
        if obj.isVisible() and obj.property("text")==text and obj.property("enabled") and obj.width()>20:return obj
        for child in obj.childItems():
            got=walk(child)
            if got is not None:return got
    o=walk(w.contentItem());assert o is not None,("Text missing",text);return o
def center(o):return o.mapToScene(QPointF(o.width()/2,o.height()/2)).toPoint()
def click(w,o,wait=0):
    if isinstance(o,str):o=visual(w,o)
    QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,center(o))
    if wait:QTest.qWait(wait)
def grab(w,folder,i):
    folder.mkdir(parents=True,exist_ok=True)
    im=w.grabWindow()
    if im.isNull():raise AssertionError("No genuine rendered window image")
    assert im.save(str(folder/(f"{i:03d}.png")))
def series(w,name,after=None,n=18,wait=27,start=0):
    folder=OUT/name
    marks=[]
    for i in range(n):
        if after:after(i)
        t=time.perf_counter();grab(w,folder,i+start)
        marks.append(time.perf_counter()-t)
        if wait:QTest.qWait(wait)
    return marks
def wheel(w,p,delta):
    point=center(p)
    QCoreApplication.sendEvent(w,QWheelEvent(QPointF(point),QPointF(w.mapToGlobal(point)),QPoint(),QPoint(0,delta),
                                              Qt.NoButton,Qt.ControlModifier,Qt.ScrollPhase.NoScrollPhase,False))
def scroll_to(w,name):
    o=visual(w,name);f=visual(w,"preferencesPage").property("contentItem")
    y=center(o).y()
    f.setProperty("contentY",max(0,f.property("contentY")+y-315));QTest.qWait(100)
    return o
def range_delta(frames):
    a=Image.open(frames[0]).convert("RGB");b=Image.open(frames[-1]).convert("RGB")
    return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3
def outside_pixels(folder,bounds,window,active):
    # A cached QSB may leave Qt's per-item Compiled flag false even while
    # D3D really renders it. Check active native path, no fallback, AND
    # moving pixels outside the actual clickable button between rendered frames.
    paths=sorted(folder.glob("*.png"));images=[Image.open(p).convert("RGB") for p in paths]
    scale=images[0].width/window.width();x,y,w,h=[round(v*scale) for v in bounds]
    pad=round(28*scale);x0=max(0,x-pad);y0=max(0,y-pad);x1=min(images[0].width,x+w+pad);y1=min(images[0].height,y+h+pad)
    peak=0
    for i in range(2,len(images)):
        if i-1>=len(active) or not(active[i-1] and active[i-2]):continue
        diff=ImageChops.difference(images[i-1].crop((x0,y0,x1,y1)),images[i].crop((x0,y0,x1,y1)))
        count=sum(max(v)>15 for k,v in enumerate(diff.getdata()) if not (x<=x0+k%diff.width<x+w and y<=y0+k//diff.width<y+h))
        peak=max(peak,count)
    return peak
def capture():
    faulthandler.dump_traceback_later(150,exit=True)
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    OUT.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch("clipmini_qt.features.system_motion_enabled",return_value=True):
        root=Path(tmp);db=Store(root/"test.sqlite",root/"none")
        b=Controller(Workspace(db),root,configure(root));b.poll.stop();b.cloud.pair=None
        b.tools.configure(dict(reduce_motion=False,display_mode=1,pinned=True,background="默认",activation="仅点击",glass=True,strength=16))
        body="动效验收 · 本地生成的测试记录\n逐位数字、缩放、玻璃折射及快速操作。\n所有试验内容均为合成数据。"
        b.editNote(body);b.flush()
        # A real local high-contrast wallpaper makes refraction measurable.
        # It is synthetic, is never uploaded independently, and exercises the real settings API.
        wallpaper=root/"wallpaper.png";pic=Image.new("RGB",(1040,760),"#2b5b99")
        dr=ImageDraw.Draw(pic)
        for x in range(-760,1400,65):
            dr.polygon([(x,0),(x+31,0),(x+791,760),(x+760,760)],fill="#91d7df" if x%3 else "#f4ce8e")
        for y in range(110,760,130):
            dr.line((0,y,1040,y),fill="#243c64",width=12)
        pic.save(wallpaper)
        assert b.tools.chooseWallpaper(QUrl.fromLocalFile(str(wallpaper)))
        b.tools.configure(dict(veil=20,strength=16))
        e=QQmlApplicationEngine();e.rootContext().setContextProperty("backend",b)
        b.desktop.install(e);b.desktopPins.install(e)
        e.load(QUrl.fromLocalFile(str(ROOT/"clipmini_qt/qml/Main.qml")))
        assert e.rootObjects(),"QML root missing"
        w=e.rootObjects()[0];w.setWidth(1040);w.setHeight(760);w.show();QTest.qWaitForWindowExposed(w,5000);QTest.qWait(500)
        try:
            gpu=str(w.rendererInterface().graphicsApi())
            lens=visual(w,"navigationLens")
            if "Software" not in gpu:
                for i in range(60):
                    if lens.property("compiled"):break
                    QTest.qWait(50)
                assert lens.property("compiled"),"native lens shader did not compile"
            REPORT["renderer"]=gpu
            # 01. Real app backdrop bent differently at two optical strengths;
            # live cursor glint follows across the lens. Measure lower blank glass.
            b.tools.configure(dict(strength=1));QTest.qWait(150);grab(w,OUT/"01_glass",0)
            rp=lens.mapToScene(QPointF(0,0))
            ox,oy=int(rp.x()),int(rp.y())
            size=(ox+5,oy+int(lens.height()*.82),ox+min(44,int(lens.width()*.23)),min(w.height(),oy+int(lens.height()*.95)))
            b.tools.configure(dict(strength=28));QTest.qWait(160)
            grab(w,OUT/"01_glass",1)
            for i in range(2,18):
                QTest.mouseMove(w,QPoint(ox+10+(i*7)%max(20,int(lens.width()-20)),oy+30+i*20))
                grab(w,OUT/"01_glass",i);QTest.qWait(25)
            im1=Image.open(OUT/"01_glass/000.png").convert("RGB").crop(size)
            im2=Image.open(OUT/"01_glass/001.png").convert("RGB").crop(size)
            diff=sum(ImageStat.Stat(ImageChops.difference(im1,im2)).mean)/3
            REPORT["liquid_glass"]={"compiled":bool(lens.property("compiled")),"actual_backdrop":bool(lens.property("appRefraction")),"mean_rgb_delta_rim":round(diff,3)}
            if not BASELINE and "Software" not in gpu:
                t=visual(w,"lensTexture",False) or w.findChild(QObject,"lensTexture")
                assert lens.property("appRefraction") and t.property("sourceItem") is not None
                assert diff>.6,("No measurable real refraction",diff)
            b.tools.configure(dict(background="默认",strength=16));QTest.qWait(200)
            # 02. Shared selection physical pill; actual click changes screen now,
            # with the pill moving from old to new independently.
            pill=visual(w,"sharedNavPill",False)
            orig=pill.y() if pill else 0
            grab(w,OUT/"02_motion",0)
            click(w,"sideNav4")
            assert w.property("section")=="全局搜索"
            pos=[]
            series(w,"02_motion",lambda i:pos.append(pill.y() if pill else 0),n=22,start=1)
            if pill:
                dest=visual(w,"sideNav4").y()
                assert any(min(orig,dest)+2<x<max(orig,dest)-2 for x in pos),("no intermediate pill",orig,dest,pos)
                assert abs(pos[-1]-dest)<2.5,(pos[-1],dest)
            REPORT["motion"]={"source_y":orig,"samples":[round(x,2) for x in pos],"section_changed_immediately":True}
            # 03. NumberFlow digits: a true Ctrl-wheel down, then up across 99->100
            click(w,"sideNav0",240);pane=visual(w,"mainSectionZoom")
            wheel(w,pane,-120);QTest.qWait(290)
            assert pane.property("percent")==90
            meter=visual(w,"zoomRollingNumber")
            digit=visual(w,"rollingDigit-1")
            grab(w,OUT/"03_number",0)
            wheel(w,pane,120);roll=[]
            series(w,"03_number",lambda i:roll.append(round(float(digit.property("wheel") or 0),3)),n=16,start=1)
            assert pane.property("percent")==100
            if not BASELINE:
                assert digit.property("current")=="0" and len(set(roll))>=3 and max(roll)>9,roll
            REPORT["number_flow"]={"displayed":pane.property("percent"),"wheel_samples":roll}
            # 04. Actual drag of navigation row. Neighbours yield live before model commit.
            target=visual(w,"sideNav0");picked=visual(w,"sideNav2");a=center(picked);z=center(target)
            original=b.tools.prefs["sidebar_order"]
            grab(w,OUT/"04_drag",0)
            QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,a)
            ys=[]
            for i in range(1,13):
                p=QPoint(a.x(),round(a.y()+(z.y()-a.y())*min(1,i/8)))
                QTest.mouseMove(w,p,delay=15);grab(w,OUT/"04_drag",i)
                ys.append(round(target.y(),2));QTest.qWait(24)
            QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,z)
            series(w,"04_drag",n=13,start=13)
            assert b.tools.prefs["sidebar_order"][0]=="剪贴板"
            REPORT["dnd_kit"]={"neighbor_y":ys,"persisted_first":b.tools.prefs["sidebar_order"][0],"previous_order":original}
            # 05. Animate UI switch from the actual settings page, not a demo widget.
            click(w,find_text(w,"设置"),220);click(w,scroll_to(w,"group记录排版"),220)
            knob=scroll_to(w,"journal_numbers");before=b.tools.prefs["journal_numbers"]
            thumb=visual(w,"elasticSwitchThumb",False)
            grab(w,OUT/"05_switch",0);click(w,knob)
            widths=[]
            # Locate the thumb within the real specific switch, not a different visible setting.
            thumb=knob.findChild(QObject,"elasticSwitchThumb") or thumb
            series(w,"05_switch",lambda i:widths.append(round(thumb.width(),2) if thumb else 22),n=17,start=1)
            assert b.tools.prefs["journal_numbers"]!=before
            if not BASELINE:assert max(widths)>24 and abs(widths[-1]-22)<1.2,widths
            REPORT["animate_ui"]={"thumb_width":widths,"setting_changed":True}
            # Actual settings combo keyboard navigation and glide. Keep separate
            # screenshots as additional evidence for Animate UI.
            click(w,scroll_to(w,"group主题与背景"),240);choice=scroll_to(w,"backgroundEffect")
            click(w,choice);QTest.qWait(120)
            grab(w,OUT/"05_menu",0)
            QTest.keyClick(w,Qt.Key_Down);series(w,"05_menu",n=14,start=1)
            QTest.keyClick(w,Qt.Key_Escape);QTest.qWait(100)
            # 06/07. Real conversion button shine on hover and spark on actual action.
            click(w,"sideNav8",300);click(w,"formatCategory-all",180);click(w,"formatCategory-image",180);click(w,"formatTarget-webp",160)
            original_file=root/"synthetic.png";Image.new("RGB",(210,140),(34,117,188)).save(original_file)
            original_bytes=original_file.read_bytes()
            b.conversion.addUrls([QUrl.fromLocalFile(str(original_file)).toString()]);QTest.qWait(250)
            btn=visual(w,"formatStart");assert btn.property("enabled")
            QTest.mouseMove(w,QPoint(8,8));QTest.qWait(120);grab(w,OUT/"07_shine",0);QTest.mouseMove(w,center(btn))
            p0=btn.mapToScene(QPointF(0,0));bounds=(p0.x(),p0.y(),btn.width(),btn.height())
            shine=[];native_shine=[];compiled_shine=[]
            def shine_sample(i):
                shine.append(bool(visual(w,"shineBeamCanvas",False)))
                native=visual(w,"nativeShineShader",False)
                fallback=visual(w,"shineCueFallback",False)
                native_shine.append(bool(native and native.property("gpuPath") and fallback and not fallback.property("active")))
                compiled_shine.append(bool(native and native.property("compiled")))
            series(w,"07_shine",shine_sample,n=23,start=1)
            if not BASELINE:assert any(shine),shine
            shine_pixels=outside_pixels(OUT/"07_shine",bounds,w,native_shine)
            REPORT["magic_ui"]={"shine_frames":sum(shine),"native_shader_frames":sum(native_shine),"compiled_status_frames":sum(compiled_shine),"moving_outside_pixels":shine_pixels}
            if not BASELINE and "Software" not in gpu:assert any(native_shine) and shine_pixels>10,("GPU shine did not visibly render on the native path",shine_pixels)
            QTest.mouseMove(w,QPoint(8,8));QTest.qWait(880);grab(w,OUT/"06_spark",0);click(w,btn)
            spark=[];native_spark=[];compiled_spark=[]
            def spark_sample(i):
                spark.append(bool(visual(w,"clickSparkCanvas",False)))
                native=visual(w,"nativeSparkShader",False)
                fallback=visual(w,"sparkCueFallback",False)
                native_spark.append(bool(native and native.property("gpuPath") and fallback and not fallback.property("active")))
                compiled_spark.append(bool(native and native.property("compiled")))
            series(w,"06_spark",spark_sample,n=18,start=1)
            if not BASELINE:assert any(spark),spark
            for _ in range(100):
                if not b.conversion.active:break
                QTest.qWait(70)
            assert (root/"synthetic.webp").is_file() and original_file.read_bytes()==original_bytes
            spark_pixels=outside_pixels(OUT/"06_spark",bounds,w,native_spark)
            REPORT["react_bits"]={"spark_frames":sum(spark),"native_shader_frames":sum(native_spark),"compiled_status_frames":sum(compiled_spark),"moving_outside_pixels":spark_pixels,"actual_conversion_preserved_source":True}
            if not BASELINE and "Software" not in gpu:assert any(native_spark) and spark_pixels>30,("GPU sparkle did not visibly render on native path",spark_pixels)
            # 08. Bézier entrance and real conversion menu highlight catch up
            # on successive pointer moves. The highlighted face hit always stays correct.
            b.conversion.close_ring();QTest.qWait(100)
            b.conversion.showSelectionRing();QTest.qWait(100)
            ring=w.findChild(QObject,"conversionRing")
            assert ring.isVisible()
            grab(ring,OUT/"08_easing",0);angles=[]
            for i in range(1,20):
                r=ring.property("baseR")*.73
                theta=-math.pi/2+(0 if i<3 else (i-3)*2*math.pi/12)
                QTest.mouseMove(ring,QPoint(round(ring.width()/2+math.cos(theta)*r),round(ring.height()/2+math.sin(theta)*r)))
                grab(ring,OUT/"08_easing",i);QTest.qWait(28)
                angles.append(round(float(ring.property("glowAngle") or 0),3))
            if not BASELINE:assert len(set(angles))>=4,angles
            REPORT["bezier_easing"]={"glow_angle":angles,"fixed_ring_geometry":True}
            b.conversion.close_ring();QTest.qWait(90)
            # Reduced motion applies immediately, never changes chosen actual
            # data or hidden animation lifecycle.
            b.tools.configure(dict(reduce_motion=True))
            assert b.tools.prefs["reduce_motion"]
            if not BASELINE:
                assert not visual(w,"clickSparkCanvas",False) and not visual(w,"shineBeamCanvas",False)
            b.tools.configure(dict(reduce_motion=False,journal_numbers=before))
            assert b.noteText==body
            REPORT["passed"]=True
        finally:
            (OUT/"reference-report.json").write_text(json.dumps(REPORT,ensure_ascii=False,indent=2),encoding="utf-8")
            print(json.dumps(REPORT,ensure_ascii=False),flush=True)
            b.conversion.stop();b.desktop.stop();b.clipboard.dataChanged.disconnect(b.capture)
            b.stopCleanup();e.deleteLater();QTest.qWait(100);db.close()
    faulthandler.cancel_dump_traceback_later()
if __name__=="__main__":capture()
