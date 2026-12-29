"""Compose side-by-side real captured UI frames, without synthesizing movement."""
import json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
before,after,dest=map(Path,sys.argv[1:4]);dest.mkdir(parents=True,exist_ok=True)
fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
font_path=next((fonts/n for n in ("msyh.ttc","msyh.ttf","simhei.ttf") if (fonts/n).exists()),None)
def font(size):
    return ImageFont.truetype(str(font_path),size) if font_path else ImageFont.load_default(size=size)
F45=font(38);F27=font(24);F22=font(20)
# Crop choices use actual captured window coordinates, shown unaltered except
# for scaling the region. Full screenshot PNGs are also retained for review.
chapters=[
 ("01_glass","Liquid Glass React","真实背景图弯折 · 边缘色散和鼠标高光",(.0,.05,.30,.995)),
 ("02_motion","Motion","共享选中胶囊 · 弹簧位移与反向",(.0,.04,.51,.76)),
 ("03_number","NumberFlow","真实 Ctrl+滚轮 · 90 → 100，9 → 0 连续进位",(.68,.73,1,.995)),
 ("04_drag","dnd kit","按住拖拽 · 抬升、目标占位、相邻让位",(.0,.065,.31,.73)),
 ("05_switch","Animate UI","实际设置开关 · 拉伸、挤压和回弹",(.22,.23,.59,.62)),
 ("05_menu","Animate UI · Dropdown","键盘选项切换 · 滑动高亮",(.42,.13,.985,.81)),
 ("06_spark","React Bits · Click Spark","实际开始转换 · 主题色散射火花",(.69,.73,1,.995)),
 ("07_shine","Magic UI · Shimmer","鼠标悬停 · 沿圆角边缘流动的光束",(.69,.73,1,.995)),
 ("08_easing","Bézier Easing","环形菜单 · 曲线响应信号、实时高光转向",(0,0,1,1)),
]
def fit(im,box,crop):
    im=im.convert("RGB")
    w,h=im.size
    a,b,c,d=crop;im=im.crop((int(w*a),int(h*b),int(w*c),int(h*d)))
    # Large crop for studying details, not invented imagery.
    k=min((box[2]-box[0]-18)/im.width,(box[3]-box[1]-18)/im.height)
    im=im.resize((round(im.width*k),round(im.height*k)),Image.Resampling.LANCZOS)
    return im,(box[0]+(box[2]-box[0]-im.width)//2,box[1]+(box[3]-box[1]-im.height)//2)
frames=dest/"video-frames";frames.mkdir(exist_ok=True)
number=0
preview=[]
for name,lib,caption,crop in chapters:
    aa=sorted((before/name).glob("*.png"));bb=sorted((after/name).glob("*.png"))
    assert aa and bb,name
    n=max(len(aa),len(bb))
    # Equal-length capture series per chapter. Initial/final hold use
    # genuine stills; no generated transition or interpolated fake motion.
    indices=[0]*6+list(range(n))+[n-1]*9
    for i in indices:
        art=Image.new("RGB",(1600,900),"#edf3f8")
        d=ImageDraw.Draw(art)
        d.rounded_rectangle((26,20,1574,120),radius=20,fill="#152a42")
        d.text((58,32),lib,font=F45,fill="#ffffff")
        d.text((58,79),caption,font=F27,fill="#cce0f5")
        for j,(ff,lab) in enumerate(((aa,"v3.0.43 原版"),(bb,"v3.0.44 新版"))):
            x=25+790*j
            d.rounded_rectangle((x,140,x+760,838),radius=18,fill="#ffffff",outline="#c0d2e3",width=2)
            d.text((x+24,151),lab,font=F27,fill="#203e5d")
            f=ff[min(i,len(ff)-1)]
            im,pt=fit(Image.open(f),(x+12,188,x+748,824),crop)
            art.paste(im,pt)
        d.text((32,854),"Windows D3D11 WARP · 实际轻延截图连续回放（为辨认细节放慢，不表示实测 FPS） · 无个人数据",font=F22,fill="#466580")
        art.save(frames/f"frame-{number:05d}.png");number+=1
        if i==min(n-1,4) and len(preview)<len(chapters):
            # Each chapter's full window frame retained for independent review.
            shot=dest/f"{name}-comparison.png";art.save(shot);preview.append(shot)
    for prefix,ff in (("old",aa),("new",bb)):
        for i in sorted(set((0,len(ff)//3,len(ff)-1))):
            Image.open(ff[i]).save(dest/f"{name}-{prefix}-{i:02d}.png")
ffmpeg=sys.argv[4]
out=dest/"Qingyan-v3.0.44-eight-effects-Windows.mp4"
subprocess.run([ffmpeg,"-y","-hide_banner","-loglevel","error","-framerate","15","-i",str(frames/"frame-%05d.png"),"-c:v","mpeg4","-q:v","3","-pix_fmt","yuv420p","-movflags","+faststart","-an",str(out)],check=True)
assert out.stat().st_size>100000
subprocess.run([ffmpeg,"-v","error","-i",str(out),"-f","null","-"],check=True)
for p in frames.glob("*.png"):p.unlink()
frames.rmdir()
for d,name in ((before,"before"),(after,"after")):
    (dest/f"{name}-reference-report.json").write_bytes((d/"reference-report.json").read_bytes())
print("Actual Windows frame comparison",number,"video frames",out.stat().st_size,flush=True)
