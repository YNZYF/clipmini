"""Local retention for BMPs produced by clipmini.save_clipboard_image."""
from datetime import datetime
import os
import re
import stat
import struct
import time

DEFAULT_DAYS = 7
OPTIONS = {"1 天": 1, "3 天": 3, "7 天": 7, "15 天": 15, "30 天": 30,
           "60 天": 60, "90 天": 90, "不自动清理": 0}
NAME = re.compile(r"([0-9]{8}-[0-9]{6})(?:-[1-9][0-9]?)?\.bmp")


def settings(raw):
    raw = raw if isinstance(raw, dict) else {}
    days = raw.get("days", DEFAULT_DAYS)
    last = raw.get("last", 0)
    count = raw.get("count", 0)
    return dict(days=days if type(days) is int and days in OPTIONS.values() else DEFAULT_DAYS,
                last=last if type(last) is int and 0 < last <= time.time() else 0,
                count=count if type(count) is int and count >= 0 else 0)


def due(config, now):
    return config["days"] and (not config["last"] or now - config["last"] >= 86400)


def regular(info):
    return not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def owned_bmp(path, info):
    # Match the exact DIB layout we write. Don't read or decode the pixel data.
    with path.open("rb") as file:
        header = file.read(54)
    if len(header) != 54:
        return False
    w, h, planes, bits = struct.unpack_from("<iiHH", header, 18)
    if w <= 0 or not h or planes != 1 or bits not in (24, 32):
        return False
    size = ((w * bits + 31) // 32) * 4 * abs(h)
    return (info.st_size == size + 54 <= 0xffffffff and
            header == struct.pack("<2sIHHIIiiHHIIiiII", b"BM", size+54, 0, 0, 54,
                                  40, w, h, 1, bits, 0, size, 0, 0, 0, 0))


def scan(folder, days, protected, now):
    """Yield once per entry so the UI can pause, change settings or pin a file."""
    if not days or days not in OPTIONS.values():
        return
    cutoff = now - days * 86400
    try:
        base = folder.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISDIR(base.st_mode) or not regular(base):
        raise OSError("Unsafe image directory")
    with os.scandir(folder) as entries:
        for entry in entries:
            name = entry.name
            match = NAME.fullmatch(name)
            if not match or protected(name):
                yield None
                continue
            path = folder / name
            try:
                stamp = datetime.strptime(match[1], "%Y%m%d-%H%M%S").timestamp()
                info = path.lstat()
                if (stamp > cutoff or info.st_mtime > cutoff or not stat.S_ISREG(info.st_mode)
                        or not regular(info) or info.st_nlink != 1 or not owned_bmp(path, info)):
                    yield None
                    continue
                # A directory can be replaced between UI batches.
                current = folder.lstat()
                if not regular(current) or not os.path.samestat(base, current):
                    raise OSError("Image directory changed")
                path.unlink()
            except (ValueError, OverflowError, FileNotFoundError):
                yield None
            except OSError:
                yield False
            else:
                yield name
