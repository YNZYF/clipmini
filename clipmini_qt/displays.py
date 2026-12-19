"""Dock in Qt logical work areas, including gaps on mixed-DPI Windows desktops."""
from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication


def nearest(areas, x, y):
    def distance(a):
        dx=max(a["x"]-x,0,x-(a["x"]+a["w"]-1))
        dy=max(a["y"]-y,0,y-(a["y"]+a["h"]-1))
        return dx*dx+dy*dy
    return min(areas,key=distance)


def resolve(areas, prefs, profiles):
    primary=next((a for a in areas if a["primary"]),areas[0])
    selected=next((a for a in areas if a["name"]==prefs["screen"]),primary) if prefs["screen"] else primary
    profile=profiles.get(selected["name"],{}) if isinstance(profiles,dict) else {}
    if not isinstance(profile,dict): profile={}
    profile={k:v for k,v in profile.items() if k=="edge" or (type(v) is int and abs(v)<1000000)}
    edge=profile.get("edge",prefs["edge"])
    if edge not in ("left","right","top","bottom"): edge="right"
    width=min(selected["w"],max(380,profile.get("width",prefs["width"])))
    height=min(selected["h"],max(510,profile.get("height",prefs["height"])))
    span=selected["h"]-height if edge in ("left","right") else selected["w"]-width
    offset=profile.get("offset",prefs["offset"])
    if profile.get("span",0)>0:
        offset=round(offset*span/profile["span"])
    return dict(selected,edge=edge,width=width,height=height,span=span,offset=max(0,min(span,offset)))


class Displays(QObject):
    changed=Signal()

    def __init__(self,parent):
        super().__init__(parent)
        self.timer=QTimer(self,interval=130,singleShot=True)
        self.timer.timeout.connect(self.refresh)
        self.areas=[]
        app=QGuiApplication.instance()
        app.screenAdded.connect(self.attach)
        app.screenRemoved.connect(self.schedule)
        app.primaryScreenChanged.connect(self.schedule)
        for screen in app.screens(): self.attach(screen)
        self.refresh()

    def attach(self,screen):
        screen.availableGeometryChanged.connect(self.schedule)
        screen.geometryChanged.connect(self.schedule)
        screen.logicalDotsPerInchChanged.connect(self.schedule)
        self.schedule()

    @Slot()
    def schedule(self):
        self.timer.start()

    @Slot()
    def refresh(self):
        screens=QGuiApplication.screens()
        areas=[]
        for i,s in enumerate(screens):
            r=s.availableGeometry()
            if r.isEmpty():continue
            primary=s==QGuiApplication.primaryScreen()
            name=s.name() or f"display-{i}"
            areas.append(dict(x=r.x(),y=r.y(),w=r.width(),h=r.height(),name=name,primary=primary,
                              ratio=s.devicePixelRatio(),label=f'{"主屏" if primary else "屏幕 "+str(i+1)}  {r.width()} × {r.height()} · {round(s.devicePixelRatio()*100)}%'))
        if areas and areas!=self.areas:
            self.areas=areas
            self.changed.emit()
