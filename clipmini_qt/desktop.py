"""Scoped, opt-in underlay for a single expanded tool window. No screen files."""
import ctypes
import sys
from time import monotonic

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot, Qt
from PySide6.QtGui import QImage, QGuiApplication
from PySide6.QtQuick import QQuickImageProvider


def crop_for(panel, screen):
    """All coordinates here are logical. Qt applies the target screen's DPR once."""
    if panel.width() < 100 or panel.height() < 80 or not screen.contains(panel):
        return None
    return panel.translated(-screen.topLeft())


class Underlay(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.frame = QImage()

    def requestImage(self, name, size, requested):
        image = QImage(self.frame)
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image


class Exclusion:
    """Only change our own HWND. Always restore its prior affinity."""
    def __init__(self):
        self.handle = None
        self.previous = 0

    def enable(self, hwnd):
        if self.handle == hwnd:
            return True
        self.release()
        if sys.platform != "win32" or sys.getwindowsversion().build < 19041:
            return False
        user = ctypes.windll.user32
        handle = ctypes.c_void_p(hwnd)
        prior = ctypes.c_uint()
        if not user.GetWindowDisplayAffinity(handle, ctypes.byref(prior)):
            return False
        if not user.SetWindowDisplayAffinity(handle, 0x11):
            return False
        self.previous, self.handle = prior.value, hwnd
        check = ctypes.c_uint()
        if not user.GetWindowDisplayAffinity(handle, ctypes.byref(check)) or check.value != 0x11:
            self.release()
            return False
        return True

    def release(self):
        if self.handle is not None:
            ctypes.windll.user32.SetWindowDisplayAffinity(ctypes.c_void_p(self.handle), self.previous)
            self.handle = None


class DesktopGlass(QObject):
    frameChanged = Signal()
    stateChanged = Signal()

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.provider = None
        self.panel = None
        self.affinity = Exclusion()
        self.serial = 0
        self.idle = 0
        self.failures = 0
        self._state = ""
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.sample)

    def install(self, engine):
        self.provider = Underlay()
        engine.addImageProvider("underlay", self.provider)

    @Property(bool, constant=True)
    def supported(self):
        return (sys.platform == "win32" and sys.getwindowsversion().build >= 19041
                and QGuiApplication.platformName() == "windows")

    @Property(str, notify=frameChanged)
    def source(self):
        return f"image://underlay/{self.serial}" if self.provider is not None and not self.provider.frame.isNull() else ""

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    def status(self, value):
        if self._state != value:
            self._state = value
            self.stateChanged.emit()

    def clear(self):
        if self.provider is not None and not self.provider.frame.isNull():
            self.provider.frame = QImage()
            self.frameChanged.emit()

    @Slot()
    def stop(self):
        self.timer.stop()
        self.panel = None
        self.affinity.release()
        self.clear()
        self.status("")
        self.idle = self.failures = 0

    @Slot(QObject)
    def start(self, panel):
        if self.panel is panel and self.timer.isActive():
            return
        self.stop()
        if not self.supported or self.provider is None or not self.host.tools.prefs["desktop"]:
            return
        self.panel = panel
        self.timer.start(40)

    def sample(self):
        panel = self.panel
        if panel is None:
            return
        try:
            if not panel.isVisible() or not panel.property("liveRequested") or not self.host.tools.prefs["desktop"]:
                self.stop()
                return
            if not panel.isExposed():
                self.clear()
                self.timer.start(750)
                return
            screen = panel.screen()
            crop = crop_for(panel.geometry(), screen.geometry()) if screen else None
            if not crop or crop.width()*crop.height()*screen.devicePixelRatio()**2 > 8500000:
                raise ValueError("geometry")
            if self.affinity.handle != int(panel.winId()):
                if not self.affinity.enable(int(panel.winId())):
                    raise OSError("exclusion")
                # Give DWM time to composite without the panel before the first read.
                self.timer.start(85)
                return
            start = monotonic()
            pixmap = screen.grabWindow(0, *crop.getRect())
            if pixmap.isNull():
                raise OSError("capture")
            # Downsample before exposing pixels to QML. Keep one frame, never cache URLs.
            image = pixmap.toImage().scaled(max(1,crop.width()//3), max(1,crop.height()//3),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            image.setDevicePixelRatio(1)
            if image.isNull():
                raise OSError("frame")
            if image != self.provider.frame:
                self.provider.frame = image
                self.serial += 1
                self.frameChanged.emit()
                self.idle = 0
            else:
                self.idle += 1
            self.failures = 0
            self.status("桌面折射")
            interval = 1150 if self.idle>=45 else 550 if self.idle>=8 else 100
            if self.host.tools.prefs["reduce_motion"]:
                interval = max(interval,650)
            self.timer.start(max(interval, min(2000, int((monotonic()-start)*6000))))
        except (OSError, ValueError, RuntimeError, OverflowError) as exc:
            self.affinity.release()
            self.clear()
            self.failures += 1
            if self.failures == 1:
                self.host.log.warning("desktop fallback %s", type(exc).__name__)
            self.status("桌面暂不可用 · 本地玻璃")
            self.timer.start(min(30000, 1000 << min(5,self.failures)))
