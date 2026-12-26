"""Offline, current-user installer helper. Never execute anything from the old folder."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing

DB = "clipmini-v3.sqlite"
LEGACY = "clipmini.json"
FILES = (DB, DB+"-wal", LEGACY, LEGACY+".bak", "clipmini-ai.bin",
         "background-a.jpg", "background-b.jpg")
DIRS = ("clipmini-images", "clipmini-v3-images", "clipmini-memory", "lenny-backups", "desktop-pins", "qingyan-notebook")


def check_path(path):
    for p in (path, *path.parents):
        if p.is_symlink() or getattr(p.lstat(), "st_file_attributes", 0) & 1024:
            raise ValueError("linked directory")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def inventory(folder):
    items = {}
    for name in FILES + DIRS:
        p = folder / name
        if not os.path.lexists(p):
            continue
        check_path(p)
        if name in FILES:
            if not p.is_file():
                raise ValueError(name)
            items[name] = digest(p)
        else:
            if not p.is_dir():
                raise ValueError(name)
            def fail(e):
                raise e
            for root, dirs, files in os.walk(p, onerror=fail):
                for entry in dirs + files:
                    check_path(Path(root) / entry)
                for entry in files:
                    f = Path(root) / entry
                    items[str(f.relative_to(folder))] = digest(f)
    return items


def validate(folder):
    db = folder / DB
    if db.exists():
        # Use a separate working copy. SQLite may checkpoint WAL on close.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            for name in (DB, DB+"-wal"):
                if (folder/name).exists():
                    shutil.copyfile(folder/name, Path(tmp)/name)
            with closing(sqlite3.connect(Path(tmp)/DB)) as con:
                con.execute("PRAGMA trusted_schema=OFF")
                if con.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("integrity")
                version = con.execute("PRAGMA user_version").fetchone()[0]
                if version == 1:
                    data = {k: json.loads(v) for k,v in con.execute("SELECT name,body FROM fields")}
                    if not {"notes","tasks","pages","history","pinned"} <= data.keys():
                        raise ValueError("incomplete")
                elif version == 0:
                    data = json.loads(con.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
                else:
                    raise ValueError("version")
    else:
        p = folder / LEGACY
        if not p.exists():
            p = folder / (LEGACY+".bak")
        data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not any(k in data for k in ("notes","history","tasks","pinned")):
        raise ValueError("wrong document")
    for k in ("notes","tasks","history","pinned"):
        if not isinstance(data.get(k, []), list):
            raise ValueError("invalid list")
    if any(not isinstance(n,dict) or not isinstance(n.get("text"),str) for n in data.get("notes",[])):
        raise ValueError("invalid notes")
    if any(not isinstance(s,str) for s in data.get("history",[])+data.get("pinned",[])):
        raise ValueError("invalid clipboard")


def migrate(src, dest, backup):
    check_path(src)
    check_path(dest.parent)
    if dest.exists():
        check_path(dest)
    same = src == dest
    if not same and dest.exists() and any(dest.iterdir()):
        return 12
    if any((src/name).exists() for name in ("clipmini-v3.lock", DB+"-journal")):
        return 11
    if any(src/d == backup or src/d in backup.parents for d in DIRS):
        return 12
    before = inventory(src)
    backup.parent.mkdir(parents=True, exist_ok=True)
    check_path(backup.parent)
    with tempfile.TemporaryDirectory(dir=backup.parent) as tmp:
        snapshot = Path(tmp)/"data"
        snapshot.mkdir()
        for name in FILES:
            if name in before:
                shutil.copyfile(src/name, snapshot/name)
        for name in DIRS:
            if (src/name).exists():
                shutil.copytree(src/name, snapshot/name, symlinks=True, copy_function=shutil.copyfile)
        if before != inventory(snapshot) or before != inventory(src) or (src/"clipmini-v3.lock").exists():
            return 11
        try:
            validate(snapshot)
        except (ValueError, TypeError, IndexError, sqlite3.Error):
            return 13
        snapshot.rename(backup)
    if same:
        return 0
    # Publish the complete verified tree in one same-volume directory rename.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"data"
        shutil.copytree(backup, stage, symlinks=True, copy_function=shutil.copyfile)
        if inventory(stage) != before:
            return 14
        if (src/"clipmini-v3.lock").exists() or inventory(src) != before:
            return 11
        existed = dest.exists()
        if existed:
            dest.rmdir()  # only empty directories
        try:
            stage.rename(dest)
        except OSError:
            if existed:
                dest.mkdir(exist_ok=True)
            raise
    return 0


def set_privacy(folder, mode):
    """Set the same local preferences as Settings, before the first launch."""
    from clipmini_qt.store import Store
    if mode not in ("local", "offline", "sync"):
        return 15
    check_path(folder)
    if (folder/"clipmini-v3.lock").exists():
        return 11
    for name in (DB, DB+"-wal", DB+"-shm", DB+"-journal", LEGACY, LEGACY+".bak"):
        if os.path.lexists(folder/name):
            check_path(folder/name)
    db = folder/DB
    # Fresh and legacy installations use the application's normal initial schema.
    if not db.exists():
        with closing(Store(db, folder/LEGACY)) as store:
            store.commit(dict(store.data, privacy_mode=mode, qt_sync_enabled=mode=="sync"))
        return 0
    with closing(sqlite3.connect(db)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            with closing(Store(db, folder/LEGACY)) as store:
                store.commit(dict(store.data, privacy_mode=mode, qt_sync_enabled=mode=="sync"))
            return 0
        if version != 1:
            return 13
        with con:
            con.execute("BEGIN IMMEDIATE")
            for key, value in (("privacy_mode", mode), ("qt_sync_enabled", mode=="sync")):
                body = json.dumps(value)
                if con.execute("SELECT body FROM fields WHERE name=?", (key,)).fetchone() != (body,):
                    con.execute("INSERT OR REPLACE INTO fields(name,body) VALUES (?,?)", (key,body))
    return 0


if __name__ == "__main__":
    try:
        if sys.argv[1] == "--privacy":
            result = set_privacy(Path(sys.argv[2]).absolute(), sys.argv[3])
        else:
            result = migrate(*(Path(p).absolute() for p in sys.argv[1:]))
    except Exception:
        result = 14
    sys.exit(result)
