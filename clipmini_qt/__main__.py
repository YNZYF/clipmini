import argparse
from pathlib import Path
import sys
import os
import shutil
import image_cache
import updater
from .platform_services import acknowledge, FROZEN, EXE

from PySide6.QtCore import Qt, QMetaObject, QLockFile, QTimer, QUrl, qInstallMessageHandler
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon
from PySide6.QtQml import QQmlApplicationEngine

from .controller import Controller
from .diagnostics import configure, failure, watch
from .store import Store, Workspace


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--convert-shell")
    parser.add_argument("shell_files", nargs="*")
    params=sys.argv[1:]
    if FROZEN and len(params)==2 and params[0]==updater.INSTALL:
        return 0 if updater.install(EXE,params[1]) else 1
    ack=params if FROZEN and params[:1]==[updater.ACK] else []
    args=parser.parse_args([] if ack else params)
    root=Path(__file__).resolve().parent
    folder=(args.data_dir or (Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else root.parent)).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
    app=QApplication([sys.argv[0]])
    app.setApplicationName("轻延")
    app.setQuitOnLastWindowClosed(False)
    log=configure(folder)
    log.info("v3 preview startup")
    lock=QLockFile(str(folder/"clipmini-v3.lock"))
    if not lock.tryLock(0):
        if args.convert_shell:
            from .conversion.shell import send_existing
            return 0 if send_existing(folder,args.convert_shell,args.shell_files) else 3
        if not args.smoke: QMessageBox.information(None,"轻延","轻延已在运行，请使用系统托盘。")
        return 2
    def qt_message(mode, context, message):
        # Raw QML errors can include text values and filesystem paths.
        log.warning("Qt diagnostic type=%s line=%s",mode,context.line)
        if args.smoke: print(message,file=sys.stderr)
    qInstallMessageHandler(qt_message)
    store=None
    try:
        store=Store(folder/"clipmini-v3.sqlite",folder/"clipmini.json")
        # Copy referenced legacy images exactly once, leaving the old cache untouched.
        if not store.data.get("qt_images_imported"):
            source=folder/"clipmini-images"
            dest=folder/"clipmini-v3-images"
            for entry in store.data["history"]+store.data["pinned"]:
                if not entry.startswith("[图片] "): continue
                name=entry[5:]
                if not image_cache.NAME.fullmatch(name): continue
                original=source/name
                if original.is_file() and not original.is_symlink():
                    dest.mkdir(exist_ok=True)
                    if not (dest/name).exists(): shutil.copy2(original,dest/name)
            data=store.data.copy(); data["qt_images_imported"]=True
            store.commit(data)
        backend=Controller(Workspace(store),folder,log,account_api=FROZEN and not args.smoke)
        if args.smoke:
            backend.poll.stop()
        icon=QIcon(str(root.parent/"icon.ico"))
        app.setWindowIcon(icon)
        engine=QQmlApplicationEngine()
        backend.desktop.install(engine)
        backend.desktopPins.install(engine)
        app.aboutToQuit.connect(backend.desktop.stop)
        app.aboutToQuit.connect(backend.desktopPins.beginShutdown)
        app.aboutToQuit.connect(backend.assistant.cancel)
        app.aboutToQuit.connect(backend.stopCleanup)
        engine.rootContext().setContextProperty("backend",backend)
        engine.load(QUrl.fromLocalFile(str(root/"qml"/"Main.qml")))
        if not engine.rootObjects():
            raise RuntimeError("QML failed to create root")
        window=engine.rootObjects()[0]
        backend.services.flushSheets=window.flushSheets
        window.setIcon(icon)
        tray=QSystemTrayIcon(icon,app)
        if args.smoke:
            for surface in (app.windowIcon(), window.icon(), tray.icon()):
                if surface.isNull() or surface.cacheKey()!=icon.cacheKey():
                    raise RuntimeError("Inconsistent desktop icon")
                for size in (16,20,24,32,40,48,64,256):
                    image=surface.pixmap(size,size).toImage()
                    if image.isNull() or image.pixelColor(0,0).alpha()>5:
                        raise RuntimeError(f"Invalid icon transparency at {size}px")
        menu=QMenu()
        show=menu.addAction("打开轻延")
        def show_main():
            QMetaObject.invokeMethod(window,"restoreMain")
        show.triggered.connect(show_main)
        commands=menu.addAction("快捷指令  Ctrl+Alt+K")
        commands.triggered.connect(lambda:backend.services.commandRequested.emit())
        chat=menu.addAction("独立 AI 对话")
        chat.triggered.connect(lambda:QMetaObject.invokeMethod(window,"openDesk"))
        conversion=menu.addAction("格式转换    Ctrl+Alt+Y")
        conversion.triggered.connect(backend.conversion.requestPanel)
        clips=menu.addAction("剪贴板悬浮板")
        clips.triggered.connect(lambda:backend.services.clipRequested.emit())
        panel=menu.addAction("展开悬浮窗")
        panel.triggered.connect(lambda:QMetaObject.invokeMethod(window,"openPanel"))
        tray.messageClicked.connect(show_main)
        app.aboutToQuit.connect(backend.flush)
        if not args.smoke:
            backend.services.start()
            backend.conversion.start()
            if args.convert_shell:
                from .conversion.shell import ACTIONS
                if args.convert_shell in ACTIONS:
                    QTimer.singleShot(0,lambda:backend.conversion.enqueue(args.shell_files,args.convert_shell,"默认"))
            acknowledge(ack)
        quit_action=menu.addAction("退出")
        def quit_app():
            QMetaObject.invokeMethod(window,"quitSafely")
        quit_action.triggered.connect(quit_app)
        tray.setContextMenu(menu)
        tray.setToolTip("轻延")
        tray.activated.connect(lambda reason:show.trigger() if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            tray.show()
        from .windows_alarm import WindowsAlarm, document
        alarm=WindowsAlarm(backend)
        app.aboutToQuit.connect(alarm.hide)
        if args.smoke and sys.platform=="win32":
            from winrt.windows.ui.notifications import ToastNotification
            ToastNotification(document())
        def remind(title,text):
            if title=="待办提醒":
                if not alarm.show():QApplication.beep()
                return
            if tray.isVisible() and tray.supportsMessages():
                tray.showMessage(title,text,QSystemTrayIcon.MessageIcon.Information,12000)
            else:
                notice=QMessageBox(QMessageBox.Icon.Information,title,text)
                notice.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
                notice.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
                notices.append(notice)
                notice.destroyed.connect(lambda: notices.remove(notice) if notice in notices else None)
                notice.show()
        notices=[]
        backend.notification.connect(remind)
        if args.smoke:
            QTimer.singleShot(650,app.quit)
        heartbeat=QTimer(interval=1000)
        beat,stop=watch(log)
        heartbeat.timeout.connect(beat)
        heartbeat.start()
        if FROZEN and not args.smoke and sys.platform=="win32":
            # Only remember a successfully opened user workspace for the next installer.
            try:
                import winreg
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Qingyan") as key:
                    winreg.SetValueEx(key, "LastDataDir", 0, winreg.REG_SZ, str(folder))
            except OSError:
                log.warning("Could not remember installation folder")
        result=app.exec()
        stop()
        backend.conversion.stop()
        backend.services.stop()
        backend.poll.stop()
        log.info("shutdown code=%d",result)
        return result
    except Exception as exc:
        failure(log,"startup",exc)
        if not args.smoke:
            QMessageBox.critical(None,"轻延启动失败","无法打开数据或界面。旧版文件保持原样，请查看运行日志。")
        return 1
    finally:
        if store: store.close()
        lock.unlock()

if __name__=="__main__":
    sys.exit(main())
