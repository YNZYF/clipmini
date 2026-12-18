"""Local diagnostic events: no note text, clipboard content, paths or credentials."""
import logging
from logging.handlers import RotatingFileHandler
import traceback

def configure(folder):
    log = logging.getLogger("clipmini.qt")
    log.setLevel(logging.INFO)
    if not log.handlers:
        handler = RotatingFileHandler(folder / "clipmini-v3.log", maxBytes=512*1024,
                                      backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
    return log

def failure(log, event, exc):
    frames = " > ".join(f"{f.name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__))
    log.error("%s %s %s", event, type(exc).__name__, frames)


def watch(log):
    import sys
    import time
    import threading
    stopped = threading.Event()
    ui_thread = threading.get_ident()
    last = time.monotonic()

    def beat():
        nonlocal last
        last = time.monotonic()

    def monitor():
        reported = False
        while not stopped.wait(2):
            elapsed = time.monotonic() - last
            if elapsed > 6 and not reported:
                frame = sys._current_frames().get(ui_thread)
                frames = traceback.extract_stack(frame, limit=12) if frame else []
                log.warning("UI stall %.1fs %s", elapsed,
                            " > ".join(f"{f.name}:{f.lineno}" for f in frames))
                reported = True
            elif elapsed < 3 and reported:
                log.info("UI responsive")
                reported = False

    threading.Thread(target=monitor, daemon=True).start()
    return beat, stopped.set
