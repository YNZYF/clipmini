"""Qt bindings for the shared journal, portable backups and local-only tools."""
import base64
import json
import hashlib
import sqlite3
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
import tempfile
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl, QEvent, Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication, QCursor
from PySide6.QtQuick import QQuickItem, QQuickWindow
from shiboken6 import isValid
import journal
import productivity as prod
import search_center
from .displays import Displays, nearest, resolve, dock_target

def system_motion_enabled():
    """Read the OS preference, without modifying it or saving it to user data."""
    import sys
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes
        enabled = wintypes.BOOL()
        return bool(enabled.value) if ctypes.windll.user32.SystemParametersInfoW(
            0x1042, 0, ctypes.byref(enabled), 0) else True  # SPI_GETCLIENTAREAANIMATION
    except (AttributeError, OSError):
        return True


DEFAULTS = dict(sidebar_order=[], quick_order=[], memory_order=[], report_time="", edge="right", hover_ms=350, hide_ms=1250, appearance="浅色",
                activation="悬停或点击", mini_leave_ms=120, opacity=100, glass=True, desktop=False, strength=16,
                nag_minutes=0, sensitive_filter=True, tab_opacity=100, dock_face="cloud", dock_size=100, journal_size=17, journal_gap=122, mini_size=15, mini_gap=118,
                journal_space=12, mini_space=9, journal_numbers=True, mini_numbers=True, journal_rules=True, mini_rules=True, translation_key=True, usage_detail=False, ai_history=True, ai_stream=True, image_bar=True, text_bar=False,
                spark_hotkey="Ctrl+Alt+I", clip_hotkey="Alt+V", screenshot_hotkey="Ctrl+Alt+S", clip_width=392, clip_height=472, clip_pinned=False, clip_grid=False, clip_paste_mode="standard", fold_pins=False,
                mini_width=380, mini_height=302, background="液态", flow_strength=1, flow_effect=0, wallpaper="", veil=48,
                mini_hotkey="Ctrl+Alt+M", display_mode=0, hotkey_panel=False, start_docked=False, reduce_motion=False, width=424, height=560, offset=85, enabled=True, screen="", pinned=False)


DOCK_FACES = frozenset(("cloud","cat","bunny","star","panda","frog","penguin","ghost","peach","text",
    "jelly-cat","jelly-shiba","jelly-rabbit","jelly-panda","jelly-fox","jelly-penguin","jelly-bear","jelly-seal"))


ZOOM_SECTIONS = frozenset(("notes", "tasks", "clips", "review", "search", "spark", "memo",
                           "recovery", "conversion", "reports", "snippets", "mini-notes",
                           "mini-tasks", "mini-memo", "mini-clips", "detached-notes", "detached-tasks"))
ZOOM_MIN, ZOOM_MAX = 70, 150
ZOOM_SCOPE = "ui:section-zoom"


def normalized_zoom(raw):
    if not isinstance(raw,dict):return {}
    return {k:max(ZOOM_MIN,min(ZOOM_MAX,v)) for k,v in raw.items()
            if k in ZOOM_SECTIONS and type(v) is int and v!=100}


class Features(QObject):
    changed = Signal()
    automaticDone=Signal(object,str)
    zoomChanged = Signal()

    @Property("QVariantMap", notify=zoomChanged)
    def sectionZooms(self):
        return dict(self._section_zooms)

    @Slot(str,int,result=int)
    def setSectionZoom(self,section,percent):
        # Local UI scaling never edits/flushes the note document or schedules a
        # cloud sync. Existing local-placement table is backward compatible.
        if section not in ZOOM_SECTIONS:return 100
        percent=max(ZOOM_MIN,min(ZOOM_MAX,int(percent)))
        previous=self._section_zooms.get(section,100)
        if percent==previous:return previous
        values=dict(self._section_zooms)
        if percent==100:values.pop(section,None)
        else:values[section]=percent
        if not self.storePlacement(ZOOM_SCOPE,values):return previous
        self._section_zooms=values
        self.zoomChanged.emit()
        return percent
    orderChanged = Signal()

    @Slot(QObject)
    def releaseHiddenScene(self,window):
        if isinstance(window,QQuickWindow) and not window.isVisible():
            window.setPersistentSceneGraph(False)
            window.setPersistentGraphics(False)
            window.releaseResources()

    @Slot(QObject)
    def registerZoomPane(self,pane):
        if not isinstance(pane,QQuickItem):return
        key=id(pane)
        if key in self._zoom_panes:return
        self._zoom_panes[key]=pane
        self._zoom_scroll[key]=("",0)
        def remove(*_):
            self._zoom_panes.pop(key,None)
            self._zoom_scroll.pop(key,None)
        def attach(*_):
            if isValid(pane) and pane.window():pane.window().installEventFilter(self)
        pane.destroyed.connect(remove)
        pane.windowChanged.connect(attach)
        attach()

    def eventFilter(self,watched,event):
        # Only wheel events delivered to one of our own windows are intercepted.
        # A nested Flickable would otherwise consume Ctrl+wheel before an
        # ancestor WheelHandler. Plain wheel, other modifiers, and other apps
        # take their original paths unchanged.
        if event.type()!=QEvent.Type.Wheel or event.modifiers()!=Qt.ControlModifier or not isinstance(watched,QQuickWindow):
            return False
        focus=watched.activeFocusItem()
        while focus:
            if "PopupItem" in focus.metaObject().className():return False
            focus=focus.parentItem()
        angle=event.angleDelta().y()
        delta=angle or event.pixelDelta().y()*4
        if not delta:return False
        for key,pane in tuple(self._zoom_panes.items()):
            if not isValid(pane) or pane.window()!=watched or not pane.isVisible():continue
            section=pane.property("section")
            if section not in ZOOM_SECTIONS:continue
            where=pane.mapFromScene(event.position())
            if not (0<=where.x()<pane.width() and 0<=where.y()<pane.height()):continue
            old,acc=self._zoom_scroll.get(key,("",0))
            acc=(acc if old==section else 0)+delta
            steps=int(acc/120)
            self._zoom_scroll[key]=(section,acc-120*steps)
            if steps:self.setSectionZoom(section,self._section_zooms.get(section,100)+10*steps)
            event.accept()
            return True
        return False

    @Slot(str,result=str)
    def layoutId(self,value):
        # Never store clipboard text or search phrases as placement keys.
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    @Slot(str,result="QVariantMap")
    def readPlacement(self,scope):
        try:
            row=self.host.work.store.db.execute("SELECT layout FROM local_placement WHERE scope=?",(self.layoutId(scope),)).fetchone()
            data=json.loads(row[0]) if row else {}
            return data if isinstance(data,dict) else {}
        except (ValueError,TypeError,sqlite3.Error):
            return {}

    @Slot(str,"QVariantMap",result=bool)
    def storePlacement(self,scope,layout):
        if not scope:return False
        try:
            db=self.host.work.store.db
            key=self.layoutId(scope)
            packed=json.dumps(layout,allow_nan=False,separators=(",",":"))
            with db:
                if layout:db.execute("INSERT OR REPLACE INTO local_placement VALUES(?,?)",(key,packed))
                else:db.execute("DELETE FROM local_placement WHERE scope=?",(key,))
            return True
        except (TypeError,ValueError,sqlite3.Error):
            self.message.emit("排布未保存，请检查本机存储")
            return False

    @Slot(result="QVariantList")
    def placementNotes(self):
        if self.host.kind!="notes" or not self.host.flush():return []
        return [dict(uid=r["id"],title=r["text"].strip(),kind=r["time"]) for r in self.host.work.rows()]

    @Property("QVariantList",notify=orderChanged)
    def cardOrder(self):
        return self.data.get("card_order",[])

    @Slot("QVariantList")
    def sortCards(self,keys):
        if not keys or len(set(keys))!=len(keys):return
        def apply(d):
            old=d.get("card_order",[])
            d["card_order"]=keys+[i for i in old if i not in keys]
        if self.change("card.order",apply):self.orderChanged.emit()

    @Slot(str,str)
    def sortClips(self,source,target):
        if source==target:return
        def apply(d):
            pins=d["pinned"]
            # Store only positions. A manual move never changes clipboard retention.
            items=[r["text"] for r in self.host.clips]
            if source not in items or target not in items:return
            items.insert(items.index(target),items.pop(items.index(source)))
            fixed=set(pins)
            d["clip_slots"]=[i for i,v in enumerate(items) if v in fixed]
            d["pinned"]=[v for v in items if v in fixed]
            d["history"]=[v for v in items if v not in fixed]
        self.change("clipboard.order",apply)

    def _search_clip(self,key):
        # Search results carry an opaque stable id rather than a whole long
        # clipboard entry. Revalidate against the current local history.
        prefix="@search-clip:"
        if not key.startswith(prefix):return key
        digest=key[len(prefix):]
        return next((text for bucket in ("pinned","history") for text in self.data[bucket]
                     if self.layoutId("剪贴板|"+text)==digest),"")

    @Slot(str,str,result=str)
    def resultText(self,kind,key):
        if kind=="剪贴板":return self._search_clip(key)
        if kind in ("备忘录","灵机一动"):return self.host.notebook.row(key).get("body","")
        rows=self.snippets if kind=="常用" else self.data["tasks" if kind=="待办" else "notes"]
        return next((r["text"] for r in rows if r["id"]==key),"")

    @Slot(str,str,result=str)
    @Slot(str,str,str,result=str)
    def resultPreview(self,kind,key,query=""):
        if kind in ("备忘录","灵机一动"):
            row=self.host.notebook.row(key)
            if not row:return ""
            links="\n".join(l.get("name","") for l in row.get("links",[]))
            value="\n\n".join(s for s in (row.get("title",""),row.get("body",""),links) if s)
        else:value=self.resultText(kind,key)
        return self._limited_preview(value,query)

    @staticmethod
    def _limited_preview(value,query):
        # The preview does not lay out megabytes of wrapped text. The direct
        # copy/open paths always resolve the complete original on demand.
        limit=16000
        if len(value)<=limit:return value
        folded=value.casefold()
        hits=[p for t in query.casefold().split() if (p:=folded.find(t))>=0]
        start=min(max(0,min(hits)-limit//3) if hits else 0,len(value)-limit)
        return "【仅预览部分内容；复制原内容可取得全文】\n\n"+("…\n" if start else "")+value[start:start+limit]+("\n…" if start+limit<len(value) else "")

    @Slot(str,result=bool)
    def rowPinned(self,key):
        return key in self.data.get("row_pins",[])

    @Slot(int,result=str)
    def lineKey(self,line):
        if self.host.kind!="notes" or not self.host.flush():return ""
        return next((r["id"] for i,r in journal.page_lines(self.host.work.rows()) if i==line and "\n" not in r["text"].strip("\n")),"")

    @Slot(str,str,str,result=bool)
    def arrangeRow(self,key,target,action):
        if not key or not self.host.flush():return False
        kind=self.host.kind
        if kind not in ("tasks","notes"):return False
        def apply(d):
            rows=journal.page_rows(d[kind],dict(kind=kind,id=self.host.work.page),self.host.day)
            if kind=="tasks":
                rows.sort(key=lambda r:(r.get("position",10**9),bool(r["completed"]),r["due"] or "9999"))
            ids=[r["id"] for r in rows]
            if key not in ids:raise ValueError
            pins=d.setdefault("row_pins",[])
            row=rows[ids.index(key)]
            if action=="remove" and kind=="notes":
                rows.remove(row)
                d[kind].remove(row)
                if key in pins:pins.remove(key)
            elif action=="pin":
                rows.remove(row)
                if key in pins:
                    pins.remove(key)
                    rows.append(row)
                else:
                    pins.append(key)
                    rows.insert(0,row)
            elif action=="move" and target in ids:
                if key in pins and target not in pins:pins.remove(key)
                elif target in pins and key not in pins:pins.append(key)
                rows.insert(ids.index(target),rows.pop(ids.index(key)))
            else:raise ValueError
            rows.sort(key=lambda r:r["id"] not in pins)
            for i,r in enumerate(rows):r["position"]=i
        ok=self.change("task.details" if kind=="tasks" else "note.order",apply,True)
        if ok:self.orderChanged.emit()
        return ok

    prefsChanged = Signal()
    systemMotionChanged = Signal()

    @Property(bool, notify=systemMotionChanged)
    def systemMotion(self):
        return self._system_motion

    @Slot()
    def refreshSystemMotion(self):
        enabled=system_motion_enabled()
        if enabled!=self._system_motion:
            self._system_motion=enabled
            self.systemMotionChanged.emit()

    message = Signal(str)
    topologyChanged = Signal()
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self._system_motion=system_motion_enabled()
        QGuiApplication.instance().applicationStateChanged.connect(self.refreshSystemMotion)
        host.work.store.db.execute("CREATE TABLE IF NOT EXISTS sheet_bounds(page TEXT PRIMARY KEY,x INTEGER,y INTEGER,w INTEGER,h INTEGER)")
        host.work.store.db.execute("CREATE TABLE IF NOT EXISTS local_placement(scope TEXT PRIMARY KEY, layout TEXT NOT NULL)")
        self._section_zooms=normalized_zoom(self.readPlacement(ZOOM_SCOPE))
        self._zoom_panes={}
        self._zoom_scroll={}
        self.displays = Displays(self)
        self.displays.changed.connect(self.topologyChanged)
        self.folder = host.folder/"lenny-backups"/"qt"
        self._temp = tempfile.TemporaryDirectory()
        lens = Path(self._temp.name)/"lens.frag.qsb"
        lens.write_bytes(base64.b64decode((Path(__file__).parent/"qml/lens.qsb.b64").read_bytes()))
        # Qt Quick caches a reused shader URL across windows on D3D11.
        # Each lens needs its own compilation status for desktop capture.
        self._lenses={}
        for key in ("main","floating","clipboard"):
            path=lens.with_name(key+"-lens.frag.qsb")
            path.write_bytes(lens.read_bytes())
            self._lenses[key]=QUrl.fromLocalFile(str(path))
        self._shader = self._lenses["main"]
        flow=Path(self._temp.name)/"liquid.frag.qsb"
        flow.write_bytes(base64.b64decode((Path(__file__).parent/"qml/liquid.qsb.b64").read_bytes()))
        self._liquid=QUrl.fromLocalFile(str(flow))
        self._cue_shader=None
        self._recovery_excerpts={}
        self.removed = []
        self.last_backup = None
        self._automatic_busy=False
        self.automaticDone.connect(self._automatic_finished)
        self._layout_state=(self.prefs,deepcopy(self.data.get("dock_profiles",{})))
        host.changed.connect(self._refresh_layout)
        host.changed.connect(self.changed)

    def _refresh_layout(self):
        # A page selection emits host.changed too. Avoid invalidating every
        # settings, palette, window geometry and background binding on each click.
        state=(self.prefs,self.data.get("dock_profiles",{}))
        if state!=self._layout_state:
            self._layout_state=(state[0],deepcopy(state[1]))
            self.prefsChanged.emit()

    @Property(QUrl, constant=True)
    def shader(self): return self._shader

    @Slot(str,result=QUrl)
    def lensShader(self,key):return self._lenses[key]

    @Property(QUrl,constant=True)
    def liquidShader(self):return self._liquid

    @Property(QUrl,constant=True)
    def cueShader(self):
        # Load only when the first real animated button needs the GPU cue.
        if self._cue_shader is None:
            path=Path(self._temp.name)/"motioncue.frag.qsb"
            path.write_bytes(base64.b64decode((Path(__file__).parent/"qml/motioncue.qsb.b64").read_bytes()))
            self._cue_shader=QUrl.fromLocalFile(str(path))
        return self._cue_shader


    @Property(QUrl,notify=changed)
    def wallpaperUrl(self):
        name=self.prefs["wallpaper"]
        if name not in ("background-a.jpg","background-b.jpg"):return QUrl()
        path=self.host.folder/name
        return QUrl.fromLocalFile(str(path)) if path.is_file() and not path.is_symlink() else QUrl()

    @Slot(QUrl,result=bool)
    def chooseWallpaper(self,url):
        from PySide6.QtCore import QSaveFile,QIODevice,QSize,Qt
        from PySide6.QtGui import QImageReader
        if not url.isLocalFile() or url.host():return False
        reader=QImageReader(url.toLocalFile())
        reader.setAutoTransform(True)
        size=reader.size()
        if (bytes(reader.format()).lower() not in (b"png",b"jpeg",b"webp")
                or not size.isValid() or size.isEmpty() or size.width()*size.height()>48000000):
            return False
        if max(size.width(),size.height())>2560:
            reader.setScaledSize(size.scaled(QSize(2560,2560),Qt.KeepAspectRatio))
        image=reader.read()
        if image.isNull():return False
        old=self.wallpaperUrl.toLocalFile()
        name="background-b.jpg" if old.endswith("background-a.jpg") else "background-a.jpg"
        path=self.host.folder/name
        out=QSaveFile(str(path))
        if not out.open(QIODevice.WriteOnly) or not image.save(out,"JPEG",92) or not out.commit():return False
        ok=self.change("appearance.wallpaper",lambda d:d.update(floating={**self.prefs,"wallpaper":name,"background":"图片"}))
        try:
            if not ok:path.unlink()
            elif old:Path(old).unlink(missing_ok=True)
        except OSError:pass
        return ok

    @property
    def data(self): return self.host.work.data

    @Property("QVariantMap", notify=prefsChanged)
    def prefs(self):
        raw=self.data.get("floating",{})
        values={k:raw.get(k,v) if isinstance(raw,dict) and type(raw.get(k)) is type(v) else v
                for k,v in DEFAULTS.items()}
        for key,low in (("opacity",40),("tab_opacity",10)):
            if isinstance(raw,dict) and type(raw.get(key)) in (float,int) and low<=raw[key]<=100:
                values[key]=round(raw[key],1)
        for prefix in ("journal","mini"):
            for suffix,lo,hi in (("_size",12,28),("_gap",100,220),("_space",0,36)):
                key=prefix+suffix
                values[key]=max(lo,min(hi,values[key]))
        from .clip_paste import paste_mode
        # Old files keep their clip_grid field for backward compatibility. Never
        # infer Shift+Insert from that formerly misleading web-grid switch.
        values["clip_paste_mode"]=paste_mode(values["clip_paste_mode"])
        values["dock_size"]=max(75,min(200,values["dock_size"]))
        if values["dock_face"] not in DOCK_FACES:values["dock_face"]="cloud"
        if values["display_mode"]==2:values.update(display_mode=0,pinned=True)
        elif values["display_mode"] not in (0,1):values["display_mode"]=0
        return values

    def change(self,event,fn,cloud=False):
        def perform():
            data=deepcopy(self.data)
            fn(data)
            self.host.work.store.commit(data)
        return self.host.mutate(event,perform,cloud)

    @Slot()
    def refreshDisplays(self): self.displays.refresh()

    @Property("QVariantList",notify=topologyChanged)
    def screens(self):
        return self.displays.areas

    @Slot(QObject,int)
    def roundWindow(self,window,radius):
        from PySide6.QtGui import QPainterPath, QRegion
        if not window or not window.isVisible():return
        shape=QRegion()
        if radius>0:
            # This region only excludes the transparent tips from hit testing.
            # Its binary pixel grid must stay outside the antialiased Qt arc.
            radius=max(8,radius-7) if radius>=12 else radius
            path=QPainterPath()
            path.addRoundedRect(0,0,window.width(),window.height(),radius,radius)
            shape=QRegion(path.toFillPolygon().toPolygon())
        if window.mask()!=shape:
            window.setMask(shape)

    @Slot(int,result=bool)
    def saveMode(self,mode):
        if mode not in (0,1):return False
        if self.prefs["display_mode"]==mode:return self.host.flush()
        return self.change("panel.mode",lambda d:d.update(floating={**self.prefs,"display_mode":mode}))

    @Slot("QVariantMap")
    def configure(self,values):
        if "dock_face" in values and (not isinstance(values["dock_face"],str) or values["dock_face"] not in DOCK_FACES):
            values={**values,"dock_face":self.prefs["dock_face"]}
        for key in ("journal_size","mini_size","journal_gap","mini_gap","journal_space","mini_space"):
            if type(values.get(key)) in (float,int):values[key]=round(values[key])
        if "dock_size" in values:
            size=values["dock_size"]
            values={**values,"dock_size":max(75,min(200,int(size))) if type(size) in (int,float) and 75<=size<=200 else self.prefs["dock_size"]}
        def apply(d):
            prefs={**self.prefs,**values}
            profiles=d.setdefault("dock_profiles",{})
            if {"edge","offset","width","height"} & values.keys():
                area=resolve(self.screens,prefs,profiles)
                name=area["name"]
                new={**area,**values}
                layout=resolve(self.screens,{**prefs,**{k:new[k] for k in ("edge","offset","width","height")}}, {})
                profiles[name]={k:layout[k] for k in ("edge","offset","span","width","height")}
            d["floating"]=prefs
        self.change("panel.preferences",apply)

    @Slot(result="QVariantMap")
    def clipArea(self):
        point=QCursor.pos()
        area=(QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()).availableGeometry()
        return dict(x=area.x(),y=area.y(),w=area.width(),h=area.height(),cx=point.x(),cy=point.y())

    @Slot(result="QVariantMap")
    def cursorScreen(self):
        screen=QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area=screen.geometry()
        return dict(name=screen.name(),x=area.x(),y=area.y(),w=area.width(),h=area.height())

    @Slot("QVariantList",result=bool)
    def readRegion(self,box):
        from PySide6.QtCore import QRect
        if len(box)!=5 or self.host.assistant.busy:return False
        screen=next((s for s in QGuiApplication.screens() if s.name()==box[0]),None)
        if not screen:return False
        rect=QRect(*[round(v) for v in box[1:]])
        if rect.isEmpty() or not QRect(0,0,screen.size().width(),screen.size().height()).contains(rect):return False
        if rect.width()*rect.height()*screen.devicePixelRatio()**2>24000000:return False
        image=screen.grabWindow(0,*rect.getRect()).toImage()
        if image.isNull():return False
        self.host.assistant.vision.load(image)
        return True

    @Slot(QObject,int,int)
    def movePanel(self,window,x,y):
        # Move both axes in one native operation. Duplicate pointer events are common.
        if window.x()!=x or window.y()!=y:
            window.setPosition(x,y)

    @Slot(float,float,float,float,str,str,result="QVariantMap")
    def dragTarget(self,x,y,gx,gy,screen,edge):
        if QGuiApplication.platformName()=="windows":
            # Window-local event coordinates may still be in the old monitor's DPI.
            pos=QCursor.pos()
            x,y=pos.x(),pos.y()
        areas=self.screens
        target=dock_target(areas,x,y,gx,gy,screen,edge)
        target["area"]=next(a for a in areas if a["name"]==target["screen"])
        return target

    @Slot(int,int,result="QVariantMap")
    def screenAt(self,x,y):
        if x!=-99999:return nearest(self.screens,x,y)
        return resolve(self.screens,self.prefs,self.data.get("dock_profiles",{}))

    @Property(str,notify=changed)
    def space(self):
        return self.data.get("page_spaces",{}).get(self.host.pageId,"")

    @Property("QVariantList",notify=changed)
    def spaces(self):
        groups=self.data.get("page_spaces",{})
        return list(dict.fromkeys([""]+[groups[p["id"]] for p in self.host.pages if p["id"] in groups]))

    @Property("QVariantList",notify=changed)
    def spacePages(self):
        groups=self.data.get("page_spaces",{})
        current=self.space
        return [p for p in self.host.pages if groups.get(p["id"],"")==current]

    @Slot(str,result=bool)
    def createSpace(self,name):
        name=name.strip()
        if not name or name in self.spaces or name=="默认空间" or len(name)>24:return False
        def create():
            d=deepcopy(self.data)
            first=journal.identifier()
            for kind,title,key in (("notes","记录",first),("tasks","待办",journal.identifier())):
                d["pages"].append(dict(id=key,kind=kind,title=name+" · "+title))
                d.setdefault("page_spaces",{})[key]=name
            self.host.work.store.commit(d)
            self.host.work.select(first)
        return self.host.mutate("space.create",create)

    @Slot(str,str,result=bool)
    def switchSpace(self,name,kind):
        groups=self.data.get("page_spaces",{})
        pages=[p for p in self.host.pages if groups.get(p["id"],"")==name]
        if not pages:return False
        key=next((p["id"] for p in pages if p["kind"]==kind),None)
        if key is None and kind in ("notes","tasks") and name:
            return self.host.newPage(kind,name+(" · 待办" if kind=="tasks" else " · 记录"))
        return self.host.selectPage(key if key is not None else pages[0]["id"])

    @Slot(str,int,result="QVariantList")
    def references(self,query,days):
        terms=list(dict.fromkeys(query.casefold().split()))[:8]
        if not terms:return []
        from heapq import nlargest
        today=journal.today()
        first=str(date.today()-timedelta(days=days-1)) if days in (7,30,90) else ""
        pages={p["id"]:p["title"] for p in self.spacePages}
        def candidates():
            for kind in ("notes","tasks"):
                for row in self.data[kind]:
                    task=kind=="tasks"
                    page=row.get("page") or ("@tasks" if task else "")
                    if page not in pages:continue
                    day=(row["completed"] or row["due"]) if task else row["date"]
                    if day<first or day>today:continue
                    body=row["text"]
                    text=(body+" "+" ".join(row.get("tags",[]))).casefold()
                    score=sum(term in text for term in terms)
                    if not score or self.host.assistant.containsKey(body):continue
                    yield dict(key=row["id"],kind="待办" if task else "记录",page=pages[page],
                               day=day or "未排期",body=body[:1200],score=score)
        return nlargest(24,candidates(),key=lambda r:(r["score"],r["day"]))

    @Slot(str,bool,int,result="QVariantList")
    def dateGrid(self,day,month,step):
        import calendar
        value=date.fromisoformat(day)
        if month:
            index=value.year*12+value.month-1+step
            year,m=divmod(index,12)
            start=date(year,m+1,1)
            count=calendar.monthrange(year,m+1)[1]
            length=((count+start.weekday()+6)//7)*7
        else:
            start=value+timedelta(days=7*step)
            length=7
        monday=start-timedelta(days=start.weekday())
        return [str(monday+timedelta(days=i)) for i in range(length)]

    @Slot(str,int)
    def page(self,title,step):
        def apply(d):
            rows=d["pages"]
            positions=[i for i,p in enumerate(rows) if d.get("page_spaces",{}).get(p["id"],"")==self.space]
            i=next(i for i in positions if rows[i]["id"]==self.host.pageId)
            if title.strip(): rows[i]["title"]=title.strip()
            rows.insert(positions[max(0,min(len(positions)-1,positions.index(i)+step))],rows.pop(i))
        self.change("page.modify",apply,True)

    @Slot(result=int)
    def sheetRevision(self):return self.host.work.store.journal_revision

    @Slot(str,result="QVariantMap")
    def sheetBounds(self,key):
        db=self.host.work.store.db
        row=db.execute("SELECT x,y,w,h FROM sheet_bounds WHERE page=?",(key,)).fetchone()
        return dict(zip(("x","y","w","h"),row)) if row else {}

    @Slot(str,int,int,int,int)
    def saveBounds(self,key,x,y,w,h):
        import sqlite3
        db=self.host.work.store.db
        try:
            with db:db.execute("INSERT OR REPLACE INTO sheet_bounds VALUES(?,?,?,?,?)",(key,x,y,w,h))
        except sqlite3.Error:self.message.emit("未能记住悬浮页位置")

    @Slot(str,str,result="QVariantMap")
    def sheet(self,key,day):
        page=next((p for p in self.host.pages if p["id"]==key),None)
        if not page:return {}
        rows=journal.page_rows(self.data[page["kind"]],dict(page,id="" if key=="@tasks" else key),day)
        if page["kind"]=="tasks":return dict(page,rows=rows)
        return dict(page,text=journal.page_text(rows),revision=journal.digest(rows))

    @Slot(str,str,str,str,result=bool)
    def writeSheet(self,key,day,revision,text):
        if not self.host.flush():return False
        page=self.sheet(key,day)
        if not page or page.get("revision")!=revision:return False
        def save():
            from .store import Workspace
            other=Workspace(self.host.work.store)
            other.select(key)
            other.day=date.fromisoformat(day).isoformat()
            other.histories=self.host.work.histories
            other.write(text)
        return self.host.mutate("sheet.edit",save)

    @Slot(str,str,result=bool)
    def sheetTask(self,key,text):
        if not text.strip() or len(text)>500:return False
        def apply(d):
            if not any(p["id"]==key and p["kind"]=="tasks" for p in self.host.pages):raise ValueError
            task=journal.new_task(text)
            if key!="@tasks":task["page"]=key
            d["tasks"].append(task)
        return self.change("task.save",apply,True)

    @Slot(str,result="QVariantMap")
    def quickTime(self,text):
        from .quick_time import parse
        return parse(text)

    @Slot(str,result="QVariantList")
    @Slot(str,str,result="QVariantList")
    def search(self,query,scope="全部"):
        d=self.data
        clips=[(s,k=="pinned") for k in ("pinned","history") for s in d[k]] if scope in ("全部","剪贴板") else []
        if scope in ("备忘录","灵机一动"):
            result=self.host.notebook.search_results(query,scope,200)
        else:
            kinds=("记录","待办","常用","剪贴板") if scope=="全部" else (scope,)
            result=[]
            for kind in kinds:
                result.extend(search_center.search(query,d["notes"],d["tasks"],clips,
                    lambda t:d.get("clip_tags",{}).get(t,[]),limit=50 if scope=="全部" else 200,
                    pages=d["pages"],snippets=prod.snippets(d.get("snippets")),kind=kind))
            if scope=="全部" and query.strip():
                # Both kinds remain independently visible even when a record
                # query returns hundreds of matches. No notebook I/O on empty search.
                for kind in ("备忘录","灵机一动"):
                    result.extend(self.host.notebook.search_results(query,kind,40))
        rows=[]
        for row in result:
            key=self.layoutId(row.kind+"|"+str(row.value))
            value="@search-clip:"+key if row.kind=="剪贴板" else row.value
            rows.append(dict(kind=row.kind,title=search_center.excerpt(row.title,query,164),
                             detail=search_center.excerpt(row.detail,query,150),preview=row.preview,
                             value=value,sortKey=key))
        return rows

    @Slot(str,str)
    def jump(self,kind,key):
        if kind=="剪贴板":
            value=self._search_clip(key)
            if value:self.host.copyClip(value)
            else:self.message.emit("该剪贴板内容已移除，请刷新搜索")
            return
        if kind=="常用":
            for r in self.snippets:
                if r["id"]==key: self.host.copyClip(r["text"])
            return
        def select():
            task=kind=="待办"
            row=next(r for r in self.data["tasks" if task else "notes"] if r["id"]==key)
            self.host.work.select(row.get("page") or ("@tasks" if task else ""))
            if not task: self.host.work.day=row["date"]
        self.host.mutate("search.open",select,False)

    @Property("QVariantList",notify=changed)
    def snippets(self): return prod.snippets(self.data.get("snippets"))

    @Slot(str,str,str,str,result=bool)
    @Slot(str,str,str,str,str,result=bool)
    def snippet(self,key,title,group,text,alias=""):
        import re
        alias=alias.strip().lower().lstrip("/")
        if alias and not re.fullmatch(r"[a-z][a-z0-9_-]{0,23}",alias):return False
        if alias and any(k!=key and a==alias for k,a in self.aliases.items()):return False
        ident=key or journal.identifier()
        def apply(d):
            rows=[r for r in self.snippets if r["id"]!=key]
            mapping=d.setdefault("snippet_aliases",{})
            mapping.pop(ident,None)
            if text.strip():
                if alias:mapping[ident]=alias
                rows.insert(0,dict(id=ident,title=title.strip() or text[:24],group=group,text=text))
            d["snippets"]=rows
        return self.change("snippets.edit",apply)

    @Property("QVariantMap",notify=changed)
    def aliases(self):return self.data.get("snippet_aliases",{})

    @Slot(str,result=str)
    def expansion(self,alias):
        return next((r["text"] for r in self.snippets if self.aliases.get(r["id"])==alias.lower()),"")

    @Property("QVariantList",notify=changed)
    def rules(self):return self.data.get("clip_rules",[])

    @Slot(str,str,str,result=bool)
    def rule(self,keyword,tag,action):
        keyword,tag=keyword.strip(),tag.strip().lstrip("#")
        if not keyword or len(keyword)>80 or action not in ("添加标签","忽略","删除"):return False
        if action=="添加标签" and not 1<=len(tag)<=24:return False
        if self.host.assistant.containsKey(keyword+tag):return False
        def apply(d):
            rows=[r for r in self.rules if r["keyword"].casefold()!=keyword.casefold()]
            if action!="删除":
                if len(rows)>=32:raise ValueError
                rows.insert(0,dict(keyword=keyword,tag=tag if action=="添加标签" else "",action=action))
            d["clip_rules"]=rows
        return self.change("clip.rule",apply)

    def classifyClip(self,text):
        if not self.rules:return []
        body=text.casefold()
        tags=[]
        for r in self.rules:
            if r["keyword"].casefold() not in body:continue
            if r["action"]=="忽略":return None
            if r["tag"] not in tags:tags.append(r["tag"])
        return tags

    @Slot(str,str,str)
    def tag(self,kind,key,tag):
        def apply(d):
            tags=list(dict.fromkeys(tag.replace("，",",").split(",")))
            tags=list(dict.fromkeys(v.strip().lstrip("#") for v in tags if v.strip().lstrip("#")))
            if kind=="clip": d.setdefault("clip_tags",{})[key]=tags
            else: next(n for n in d["notes"] if n["id"]==key)["tags"]=tags
        self.change("tags.edit",apply,kind!="clip")

    @Slot(str,bool,str,result="QVariantList")
    def relations(self,key,browsing,query):
        linked={b if a==key else a for a,b in self.data.get("note_links",[]) if key in (a,b)}
        names={p["id"]:p["title"] for p in self.host.pages}
        result=[]
        for n in sorted(self.data["notes"],key=lambda n:(n["date"],n["time"]),reverse=True):
            if n["id"]==key or (n["id"] in linked)==browsing:continue
            detail=n["date"]+"  "+names.get(n.get("page",""),"今日记录")+"  "+" ".join("#"+x for x in n["tags"])
            if query.strip().casefold() not in (detail+" "+n["text"]).casefold():continue
            result.append(dict(id=n["id"],detail=detail,text=n["text"][:150].replace("\n"," ")))
            if len(result)>=100:break
        return result

    @Slot(str,str,bool,result=bool)
    def linkNotes(self,a,b,add):
        def apply(d):
            if a==b or not {a,b}<={n["id"] for n in d["notes"]}:raise ValueError
            pair=sorted([a,b])
            links=d.setdefault("note_links",[])
            if add and pair not in links:links.append(pair)
            if not add and pair in links:links.remove(pair)
        return self.change("note.link",apply)

    @Slot(str,result=int)
    def noteOffset(self,key):
        offset=0
        for n in self.host.work.rows():
            if n["id"]==key:return offset
            offset+=len(n["text"].encode("utf-16-le"))//2+1
        return 0

    @Slot(int,result="QVariantMap")
    def line(self,index):
        if not self.host.flush(): return {}
        return next((r for i,r in reversed(list(journal.page_lines(self.host.work.rows()))) if i<=index),{})

    @Slot(str,str)
    def transfer(self,kind,text):
        if not text.strip(): return
        def apply(d):
            if kind=="tasks": d["tasks"].append(journal.new_task(text))
            else: d["notes"].append(dict(id=journal.identifier(),date=journal.today(),time=datetime.now().strftime("%H:%M"),text=text,tags=[]))
        if self.change("transfer",apply,True): self.message.emit("已添加至待办" if kind=="tasks" else "已添加至今日记录")

    @Slot("QVariantList",result=bool)
    def clipsToTasks(self,values):
        if not values:return False
        if len(values)>50 or any(not isinstance(x,str) or len(x.strip())>500 for x in values):
            self.message.emit("每批最多 50 条，每条最多 500 字，请缩小选择")
            return False
        if not self.host.flush():return False
        available=set(self.data["history"])|set(self.data["pinned"])
        def key(text):return " ".join(text.split()).casefold()
        seen={key(t["text"]) for t in self.data["tasks"] if not t["completed"] and not t.get("page")}
        rows=[]
        for value in values:
            k=key(value)
            if not k or k in seen or value not in available or search_center.clip_kind(value)=="图片":continue
            rows.append(journal.new_task(value))
            seen.add(k)
        if not rows:
            self.message.emit("没有可新增的待办，重复或失效内容已跳过")
            return False
        if not self.change("task.save",lambda d:d["tasks"].extend(rows),True):return False
        self.message.emit(f"已添加 {len(rows)} 条待办，跳过 {len(values)-len(rows)} 条，可在待办页撤回")
        return True

    @Slot("QVariantList",str)
    def join(self,values,sep):
        text=sep.join(values)
        if not text: return
        def apply(d):
            if text not in d["pinned"]: d["history"]=[text]+[s for s in d["history"] if s!=text][:199]
        if self.change("clip.join",apply): self.host.copyClip(text)

    @Slot(str,QUrl)
    def exportImage(self,key,url):
        from PySide6.QtGui import QImage
        path=self.host.image_path(key)
        if path and QImage(str(path)).save(url.toLocalFile(),"PNG"): self.message.emit("图片已导出")
        else: self.message.emit("图片导出失败")

    @Slot(str,int)
    def snooze(self,key,minutes):
        def apply(d):
            d["task_options"][key]=prod.snooze(d["task_options"][key],datetime.now(),minutes,precise=True)
        if self.change("task.snooze",apply): self.message.emit(f"{minutes} 分钟后提醒")

    @Slot(str,str,str,"QVariantList",result=bool)
    def details(self,key,priority,repeat,children):
        def apply(d):
            task=next(t for t in d["tasks"] if t["id"]==key)
            opt=prod.configure_repeat(d["task_options"].get(key,prod.option()),repeat,task["due"])
            opt.update(priority=priority,checklist=children)
            d["task_options"][key]=prod.option(**opt)
        return self.change("task.details",apply)

    @Slot(str,int,result=str)
    def offsetDay(self,day,delta):
        try:return str(date.fromisoformat(day)+timedelta(days=delta))
        except (ValueError,OverflowError):return journal.today()

    @Slot(str,int,result=bool)
    def moveLane(self,key,lane):
        if lane not in (0,1,2) or self.host.kind!="tasks":return False
        def apply(d):
            row=next(t for t in d["tasks"] if t["id"]==key and t.get("page","")==self.host.work.page)
            if lane==2:
                before=deepcopy(d["tasks"])
                row["completed"]=journal.today()
                prod.advance_repeating(before,d["tasks"],d["task_options"])
                return
            day=journal.today() if lane==0 else (
                row["due"] if row["due"]>journal.today() else str(date.today()+timedelta(days=1)))
            if row["due"]!=day or row["completed"]:
                d["task_options"][key]=prod.reset_schedule(d["task_options"].get(key,{}),day)
            row.update(due=day,completed="")
        return self.change("task.date",apply,True)

    @Slot(str,result=str)
    def material(self,day):
        entries=self.timeline(day)
        if not entries:return ""
        return day+"  工作回顾\n"+"\n".join(
            (e["clock"]+"  " if e["clock"] else "")+"【"+e["kind"]+"】"+e["title"] for e in entries)

    @Slot(result="QVariantMap")
    def diagnostics(self):
        import time
        cloud=self.host.cloud
        last=self.data.get("sync_conflicts",{})
        pairs=[]
        if self.data.get("sync_pairs"):
            index={kind:{r["id"]:r for r in self.data[kind]} for kind in ("tasks","notes")}
            for key,p in self.data["sync_pairs"].items():
                rows=index[p["kind"]]
                a,b=rows.get(key),rows.get(p["original"])
                if not a or not b:continue
                def describe(row):
                    return (row.get("date") or row.get("due") or "")+(" · 已完成" if row.get("completed") else "")+"\n"+row["text"]+" "+" ".join("#"+tag for tag in row.get("tags",[]))
                pairs.append(dict(key=key,local=describe(a),remote=describe(b),
                                  safe=journal.digest(a)==p["local"] and journal.digest(b)==p["remote"]))
        return dict(status=self.host.syncStatus,paired=bool(cloud.pair),busy=cloud.busy,
                    revision=cloud.state.get("rev",0),success=self.data.get("sync_success","暂无"),
                    wait=max(0,int(cloud.due-time.monotonic())),pairs=pairs,
                    conflicts=last.get("count",0),stamp=last.get("stamp",""))

    @Slot(str,str,result=bool)
    def resolveConflict(self,key,choice):
        if choice not in ("local","remote","both") or not self.host.flush():return False
        pair=next((p for p in self.diagnostics()["pairs"] if p["key"]==key),None)
        if not pair or (choice!="both" and not pair["safe"]):return False
        def apply(d):
            p=d["sync_pairs"].pop(key)
            if choice=="both":return
            prod.write_backup(self.folder,self.payload(),manual=True)
            remove=p["original"] if choice=="local" else key
            kind=p["kind"]
            d[kind]=[r for r in d[kind] if r["id"]!=remove]
            if kind=="tasks":d["task_options"].pop(remove,None)
            d["sync_pairs"]={k:v for k,v in d["sync_pairs"].items() if v["kind"]!=kind or remove not in (k,v["original"])}
        return self.change("sync.resolve",apply,choice!="both")

    def _review_index(self):
        # Keep the new month table entirely lazy. No lunar data or journal
        # projection is created during an ordinary app/clipboard startup.
        obj=getattr(self,"_review_projection",None)
        if obj is None:
            from .review_calendar import MonthReview
            obj=self._review_projection=MonthReview()
        return obj

    @Slot(result=int)
    def reviewRevision(self):
        return self.host.work.store.review_revision

    @Slot(str,int,result=str)
    def reviewOffsetMonth(self,day,delta):
        from .review_calendar import offset_month
        try:return offset_month(day,delta)
        except (ValueError,OverflowError):return journal.today()[:7]+"-01"

    @Slot(str,result="QVariantList")
    def reviewMonth(self,day):
        try:return self._review_index().month(day,self.data,self.reviewRevision())
        except (ValueError,OverflowError):return []

    @Slot(str,result="QVariantMap")
    def reviewDay(self,day):
        try:return self._review_index().day(day,self.data,self.reviewRevision())
        except (ValueError,OverflowError):return dict(day=day,entries=[],hasLunar=False)

    @Slot(str,str,result="QVariantMap")
    def reviewZodiac(self,day,selected):
        from .review_zodiac import read_zodiac
        try:return read_zodiac(day,selected)
        except (ValueError,TypeError):return {}

    @Slot(str,result=str)
    def reviewMaterial(self,day):
        entries=self.reviewDay(day).get("entries",[])
        if not entries:return ""
        return day+"  工作回顾\n"+"\n".join(
            (e["clock"]+"  " if e["clock"] else "")+"【"+e["kind"]+"】"+e["title"]+
            (" ("+e["status"]+")" if e.get("status") else "") for e in entries)

    @Slot()
    def clearReview(self):
        obj=getattr(self,"_review_projection",None)
        if obj is not None:obj.clear()

    @Slot(str,result="QVariantList")
    def timeline(self,day):
        names={p["id"]:p["title"] for p in self.host.pages}
        rows=[]
        for n in self.data["notes"]:
            if n["date"]==day:
                rows.append(dict(key=n["id"],kind="记录",clock=n["time"],title=n["text"],
                                 page=names.get(n.get("page",""),"今日记录")))
        for task in self.data["tasks"]:
            done=task["completed"]==day
            if not done and (task["due"]!=day or task["completed"]):continue
            opt=self.data["task_options"].get(task["id"],{})
            rows.append(dict(key=task["id"],kind="已完成" if done else "待办",
                             clock="" if done else opt.get("reminder",""),title=task["text"],
                             page=names.get(task.get("page") or "@tasks","待办事项")))
        return sorted(rows,key=lambda r:r["clock"] or "99:99")

    @Slot(str,str,result=bool)
    def reorderTask(self,source,target):
        if source==target or self.host.kind!="tasks":return False
        return self.arrangeRow(source,target,"move")

    @Slot(str,int,result=bool)
    def reorderPage(self,key,position):
        def apply(d):
            pages=d["pages"]
            item=next(p for p in pages if p["id"]==key)
            ids=[p["id"] for p in self.spacePages[2:]]
            if key not in ids:raise ValueError
            target=ids[max(0,min(position,len(ids)-1))]
            dest=next(i for i,p in enumerate(pages) if p["id"]==target)
            pages.remove(item)
            pages.insert(dest,item)
        return self.change("page.modify",apply,True)

    @Slot(str,str,result=bool)
    def moveDue(self,key,day):
        def apply(d):
            t=next(t for t in d["tasks"] if t["id"]==key)
            t["due"]=journal.parse_due(day)
            d["task_options"][key]=prod.reset_schedule(d["task_options"].get(key,{}),day)
        return self.change("task.date",apply,True)

    @Slot(str,result="QVariantList")
    def calendar(self,day):
        v=date.fromisoformat(day)
        _,cells=prod.calendar_days(v.year,v.month,self.data["notes"],self.data["tasks"])
        return [dict(day=k,count=len(c["notes"]),tasks=len(c["tasks"])) for k,c in cells.items()]

    @Slot(str)
    def goDay(self,day):
        self.host.mutate("calendar.select",lambda:setattr(self.host.work,"day",date.fromisoformat(day).isoformat()),False)

    @Slot(str,result=str)
    @Slot(str,str,result=str)
    def report(self,mode,selected=""):
        if not self.host.flush():return ""
        day=date.fromisoformat(selected or self.host.day)
        start=day-timedelta(days=day.weekday()) if mode=="周报" else day.replace(day=1) if mode=="月报" else day
        end=start+timedelta(days=6) if mode=="周报" else (start+timedelta(days=32)).replace(day=1)-timedelta(days=1) if mode=="月报" else day
        a,b=map(str,(start,end))
        rows=sorted([r for r in self.data["notes"] if a<=r["date"]<=b],key=lambda r:(r["date"],r.get("position",999999),r["time"]))
        done=prod.completed_for_report(self.data["tasks"],rows,a,b)
        lines=[a+(" 至 "+b if a!=b else "")+"  工作"+mode]
        for n in rows: lines.append(n["text"]+"".join(" #"+tag for tag in n["tags"]))
        if done: lines+=["","已完成"]+[t["text"] for t in done]
        return "\n".join(lines)

    @Slot(str,"QVariantList",QUrl,result=str)
    def editPicture(self,key,steps,url):
        return self._renderPicture(self.host.image_path(key),steps,url)

    @Slot(str,"QVariantList",QUrl,result=str)
    def editMemory(self,uid,steps,url):
        vault=self.host.memory
        if not vault.db.execute("SELECT 1 FROM memory_entries WHERE uid=? AND picture=1",(uid,)).fetchone():
            return "收藏已移除"
        path=vault.path(uid)
        if path.is_symlink() or vault.folder.is_symlink():return "收藏路径无效"
        return self._renderPicture(path,steps,url)

    def _renderPicture(self,path,steps,url):
        from . import picture
        if not path:return "原图已失效"
        try:
            image=picture.render(path,steps)
            if url.isEmpty():
                self.host.clipboard.setImage(image)
                return "已复制到剪贴板"
            dest=url.toLocalFile()
            if not dest.lower().endswith(".png"):return "请选择 PNG 文件"
            picture.export(image,dest)
            return "已另存 PNG"
        except (TypeError,ValueError,KeyError,OSError,RuntimeError,OverflowError):
            return "请检查选框、原图和保存路径"

    @Slot(QUrl,str)
    def exportReport(self,url,text):
        try: Path(url.toLocalFile()).write_text(text,encoding="utf-8-sig")
        except OSError: self.message.emit("导出失败"); return
        self.message.emit("报表已导出")

    def payload(self):
        return prod.payload(self.host.work.snapshot(),self.snippets,self.data["task_options"])

    @Slot(str,result=str)
    def markdown(self,text):
        from PySide6.QtGui import QTextDocument
        import re
        # Suppress HTML and embedded images, including reference-style images.
        doc=QTextDocument()
        doc.setMarkdown(re.sub(r"!(?=\[)",r"\\!",text.replace("<","&lt;")),
                        QTextDocument.MarkdownFeature.MarkdownDialectGitHub |
                        QTextDocument.MarkdownFeature.MarkdownNoHTML)
        return doc.toHtml()

    @Slot(str,result="QVariantList")
    def versions(self,query):
        db=self.host.work.store.db
        pages={p["id"]:p["title"] for p in self.host.pages}
        result=[]
        metadata=db.execute("SELECT id,stamp,page,day,kind FROM recovery ORDER BY id DESC").fetchall()
        # Recovery rows are append-only; cache only small excerpts, not
        # full personal documents. Entries deleted/pruned from SQLite are
        # discarded before reuse. Names continue to reflect current pages.
        current={row[0] for row in metadata}
        self._recovery_excerpts={k:v for k,v in self._recovery_excerpts.items() if k in current}
        needle=query.casefold()
        def read_meta(row):
            uid,stamp,page,day,kind=row
            task=kind=="已删除待办"
            title=pages.get(page,"原页面已移除") if page else ("待办事项" if task else "今日记录")
            cached=self._recovery_excerpts.get(uid)
            if cached and len(cached)==5 and cached[4]==stamp:
                saved_day,saved_time=cached[2:4]
            else:
                saved_day,saved_time=datetime.fromtimestamp(stamp).isoformat(sep=" ",timespec="seconds").split(" ")
                if cached:self._recovery_excerpts[uid]=(cached[0],saved_day[5:]+" "+saved_time,saved_day,saved_time,stamp)
            searchable=title+" "+day+" "+kind+" "+saved_day+" "+saved_time
            return title,saved_day,saved_time,searchable
        info={row[0]:read_meta(row) for row in metadata}
        needed={uid for uid,stamp,page,day,kind in metadata
                if uid not in self._recovery_excerpts or needle and needle not in info[uid][3].casefold()}
        # Fetch lazily in stable id order; no list of all full version bodies.
        bodies=iter(db.execute("SELECT id,body FROM recovery ORDER BY id DESC")) if needed else iter(())
        body=next(bodies,None)
        for uid,stamp,page,day,kind in metadata:
            title,saved_day,saved_time,searchable=info[uid]
            hit=self._recovery_excerpts.get(uid)
            if uid in needed:
                while body and body[0]>uid:body=next(bodies,None)
                text=self._version_text(body[1],kind,page,day) if body and body[0]==uid else ""
                if not hit:
                    hit=(search_center.excerpt(text,"",136),saved_day[5:]+" "+saved_time,saved_day,saved_time,stamp)
                    self._recovery_excerpts[uid]=hit
                if needle and needle not in (searchable+" "+text).casefold():continue
                preview=search_center.excerpt(text,query,136) if needle else hit[0]
            else:preview=hit[0]
            result.append(dict(uid=uid,title=title,day=day,kind=kind,excerpt=preview,stamp=hit[1],
                               savedDay=saved_day,savedTime=saved_time,savedStamp=stamp))
        return result

    @staticmethod
    def _version_text(body,kind,page,day):
        rows=json.loads(body)
        if kind=="已删除待办":return rows[0]["text"]
        return journal.page_text(journal.page_rows(rows,dict(kind="notes",id=page),day))

    @Slot(int,result=str)
    def versionText(self,uid):
        row=self.host.work.store.db.execute("SELECT body,kind,page,day FROM recovery WHERE id=?",(uid,)).fetchone()
        if not row:return ""
        return self._version_text(*row)

    @Slot(int,str,result=str)
    def versionPreview(self,uid,query):
        return self._limited_preview(self.versionText(uid),query)

    @Slot(int,result=bool)
    def recover(self,uid):
        def apply(d):
            page,day,kind,body=self.host.work.store.db.execute(
                "SELECT page,day,kind,body FROM recovery WHERE id=?",(uid,)).fetchone()
            rows=json.loads(body)
            tasks=kind=="已删除待办"
            if not any(p["id"]==page and p["kind"]==("tasks" if tasks else "notes") for p in d["pages"]):page=""
            if tasks:
                old,opt=rows
                item=dict(old,id=journal.identifier(),page=page)
                d["tasks"].append(item)
                d["task_options"][item["id"]]=opt
            else:
                info=dict(kind="notes",id=page)
                current=journal.page_rows(d["notes"],info,day)
                for i,n in enumerate(current):n["position"]=i
                for i,n in enumerate(journal.page_rows(rows,dict(kind="notes",id=rows[0].get("page","")),day)):
                    d["notes"].append(dict(n,id=journal.identifier(),page=page,position=len(current)+i))
        ok=self.change("recovery.copy",apply,True)
        if ok:self.message.emit("已恢复副本，原有内容已保留")
        return ok

    @Slot(int,result=bool)
    def purgeVersion(self,uid):
        db=self.host.work.store.db
        try:
            with db:db.execute("DELETE FROM recovery WHERE id=?",(uid,))
            return True
        except Exception:return False

    def scheduleAutomatic(self):
        """Copy a private allowlisted snapshot on the GUI thread; do JSON
        encoding, digest and durable backup I/O on one background worker."""
        if self._automatic_busy:return
        import threading
        snap=self.host.work.snapshot()
        snips=self.snippets
        opts=deepcopy(self.data["task_options"])
        folder=self.folder
        previous=self.last_backup
        self._automatic_busy=True
        def work():
            key=None;error=""
            try:
                body=prod.payload(snap,snips,opts)
                key=(journal.today(),journal.digest(body))
                if key!=previous:prod.write_backup(folder,body)
            except Exception as exc:
                error=type(exc).__name__
            try:self.automaticDone.emit(key,error)
            except RuntimeError:pass
        # Finish an already started atomic backup when Python exits. No Qt
        # widgets or SQLite connection are touched on this worker.
        try:threading.Thread(target=work,name="local-automatic-backup").start()
        except Exception:
            self._automatic_busy=False
            raise

    @Slot(object,str)
    def _automatic_finished(self,key,error):
        self._automatic_busy=False
        if error:self.host.log.warning("automatic backup failed %s",error)
        elif key:self.last_backup=key

    def automatic(self):
        data=self.payload()
        key=(journal.today(),journal.digest(data))
        if self.last_backup!=key:
            prod.write_backup(self.folder,data)
            self.last_backup=key

    @Slot()
    def backup(self):
        if not self.host.flush(): return
        try:
            prod.write_backup(self.folder,self.payload(),manual=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder)))
        except OSError: self.message.emit("备份写入失败")

    @Slot(QUrl)
    def restore(self,url):
        def apply(d):
            backup=prod.read_backup(url.toLocalFile())
            prod.write_backup(self.folder,self.payload(),manual=True)
            result=prod.merge_missing(self.payload(),backup)
            d.update(result["journal"],snippets=result["snippets"],task_options=result["task_options"])
        if self.change("backup.restore",apply,True): self.message.emit("已补回缺失数据，保留现有修改")

    @Slot()
    def disconnectSync(self):
        if self.host.cloud.busy:
            self.message.emit("正在同步，请稍后重试")
            return
        if self.change("sync.pause",lambda d:d.update(qt_sync_enabled=False)):
            self.host.cloud.pair=None
            self.host.sync_status("同步已暂停")

    @Slot("QVariantList",str,result=bool)
    def batch(self,keys,action):
        if not keys:return False
        ids=set(keys)
        def apply(d):
            if action=="删除剪贴":
                for k in ("history","pinned"): d[k]=[s for s in d[k] if s not in ids]
                for key in ids:d.get("clip_tags",{}).pop(key,None)
                return
            tasks=[t for t in d["tasks"] if t["id"] in ids]
            if action=="删除":
                d["tasks"]=[t for t in d["tasks"] if t["id"] not in ids]
                for key in ids:d["task_options"].pop(key,None)
            elif action=="记入日报":
                if any(not t["completed"] for t in tasks):raise ValueError
                seen={" ".join(n["text"].split()).casefold() for n in d["notes"] if n["date"]==journal.today()}
                for t in tasks:
                    key=" ".join(t["text"].split()).casefold()
                    if key not in seen:
                        d["notes"].append(dict(id=journal.identifier(),date=journal.today(),time=datetime.now().strftime("%H:%M"),text=t["text"],tags=[]))
                        seen.add(key)
            elif action in ("完成","重新打开"):
                old=deepcopy(d["tasks"])
                for t in tasks:t["completed"]=journal.today() if action=="完成" else ""
                prod.advance_repeating(old,d["tasks"],d["task_options"])
            else:
                day={"今天":journal.today(),"明天":str(date.today()+timedelta(days=1)),"取消排期":""}[action]
                for t in tasks:
                    if t["completed"] or t["due"]==day:continue
                    t["due"]=day
                    key=t["id"]
                    d["task_options"][key]=prod.reset_schedule(d["task_options"].get(key,{}),day)
        event={"删除剪贴":"clipboard.delete","记入日报":"note.transfer"}.get(action,"task.date")
        ok=self.change(event,apply,action!="删除剪贴")
        if action=="记入日报":
            if ok:self.message.emit("已记入今日记录")
            else:self.host.set_error("请只选择已完成的待办")
        return ok
