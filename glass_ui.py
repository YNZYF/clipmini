"""Original glass surfaces and persisted interaction preferences.

Glass artwork is rendered from local colors; Windows key-color corners are used
only outside the panel. Text and controls remain opaque, unlike a screenshot or
a whole-window blur.
"""
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter, ImageTk


@dataclass(frozen=True)
class Palette:
    surface: str
    base: str
    rim: str
    edge: str
    paper: str
    ink: str
    muted: str
    accent: str
    hover: str
    selected: str
    selection: str
    selection_text: str
    success: str
    warn: str


PALETTES = {
    "浅色": Palette("#e5eef9", "#c9ddf2", "#ffffff", "#92b1d2",
                    "#f9fcff", "#18324d", "#48647f", "#175fbf",
                    "#d4e6fa", "#ffffff", "#c5defb", "#173a69", "#176e58", "#9d4d1b"),
    "深色": Palette("#29394d", "#172536", "#7a9ab9", "#101e2d",
                    "#202e40", "#e9f2fc", "#b3c5db", "#a2ccff",
                    "#3f5771", "#47617d", "#3d6390", "#ffffff", "#8ad8b3", "#ffc183"),
    "暖色": Palette("#f3eae1", "#e0cfc0", "#fffcf7", "#c1ab97",
                    "#fffaf4", "#4b3a2f", "#796351", "#995c35",
                    "#ead7c8", "#fff8ee", "#ecd7bf", "#513c2d", "#427159", "#a34c20"),
}
HOVER_CHOICES = {"灵敏 · 250 ms":250, "标准 · 350 ms":350, "从容 · 650 ms":650}
HIDE_CHOICES = {"0.8 秒":800, "1.3 秒":1250, "2.5 秒":2500, "5 秒":5000}
ALPHA_CHOICES = {"100%":100, "96%":96, "92%":92}
EDGE_CHOICES = {"右侧":"right", "左侧":"left", "顶部":"top", "底部":"bottom"}


def floating_preferences(raw):
    """Repair invalid older preferences without altering unrelated keys."""
    result = dict(raw) if isinstance(raw, dict) else {}
    choices = {
        "appearance": (PALETTES, "浅色"),
        "activation": (("悬停或点击","仅点击"), "悬停或点击"),
        "hover_ms": (HOVER_CHOICES.values(), 350),
        "hide_ms": (HIDE_CHOICES.values(), 1250),
        "opacity": (ALPHA_CHOICES.values(), 100),
        "edge": (EDGE_CHOICES.values(), "right"),
    }
    for key, (valid, fallback) in choices.items():
        value = result.get(key)
        if not isinstance(value, (str, int)) or value not in valid:
            result[key] = fallback
    for key, default in (("reduced_motion",False),("keep_editing",True)):
        value = result.get(key)
        result[key] = value if type(value) is bool else default
    for key, low, high, default in (("width",282,900,360),("height",256,960,380),
                                     ("offset",0,100000,196)):
        value = result.get(key)
        result[key] = max(low,min(high,value)) if type(value) is int else default
    return result


def _rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))


@lru_cache(maxsize=12)
def material_image(w, h, palette, radius=22, key=None):
    """2x antialiased gradient, diffuse reflection and a double specular rim."""
    if w < 2 or h < 2:
        return Image.new("RGB",(max(1,w),max(1,h)),palette.surface)
    s=2
    W,H=w*s,h*s
    im=Image.new("RGB",(W,H))
    a,b=_rgb(palette.surface),_rgb(palette.base)
    draw=ImageDraw.Draw(im)
    for y in range(H):
        k=y/max(1,H-1)
        k=.18*k+.82*k*k
        c=tuple(round(x+(z-x)*k) for x,z in zip(a,b))
        draw.line((0,y,W,y), fill=c)
    glow=Image.new("L",(W,H))
    g=ImageDraw.Draw(glow)
    g.ellipse((-W*.36,-H*.6,W*.98,H*.47),fill=95)
    glow=glow.filter(ImageFilter.GaussianBlur(max(8, min(W,H)//9)))
    im=Image.composite(Image.new("RGB",(W,H),palette.rim),im,glow)
    draw=ImageDraw.Draw(im)
    r=min(radius*s,W//2,H//2)
    for inset,color,width in ((1,palette.edge,2),(3,palette.rim,2)):
        if W>2*inset and H>2*inset:
            draw.rounded_rectangle((inset,inset,W-1-inset,H-1-inset),
                                   radius=max(1,r-inset),outline=color,width=width)
    mask=Image.new("L",(W,H))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,W-1,H-1),radius=r,fill=255)
    im=im.resize((w,h),Image.Resampling.LANCZOS)
    mask=mask.resize((w,h),Image.Resampling.LANCZOS)
    if key:
        # Avoid dark keyed halos. Use a one-bit cutout only for external corners.
        mask=mask.point(lambda p: 255 if p>=128 else 0)
        out=Image.new("RGB",(w,h),key)
        out.paste(im,mask=mask)
        return out
    out=Image.new("RGB",(w,h),palette.surface)
    out.paste(im,mask=mask)
    return out


def photo(master, width, height, palette, radius=22, key=None):
    return ImageTk.PhotoImage(material_image(width,height,palette,radius,key),master=master)
