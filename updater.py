"""GitHub Releases updater. The download never receives application data or credentials."""
from dataclasses import dataclass
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib import request
from urllib.parse import urlsplit

REPO = "YNZYF/clipmini"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
MIRROR = "https://clipmini-updates.amberlynnlester058.workers.dev"
CHUNK = 4 * 1024 * 1024
LIMIT = 128 * 1024 * 1024
STAGE = re.compile(r"\.clipmini-update-[a-z0-9_]{8,32}")
INSTALL = "--clipmini-install"
ACK = "--clipmini-started"


@dataclass(frozen=True)
class Release:
    tag: str
    url: str
    size: int
    digest: str
    asset_id: int = 0
    chunks: tuple = ()


def version(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", text):
        raise ValueError("版本号无效")
    return tuple(map(int, text.split(".")))


def parse(data, current):
    tag = data.get("tag_name")
    if data.get("draft") or data.get("prerelease"):
        return None
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise ValueError("无法识别发布版本")
    if version(tag[1:]) <= version(current):
        return None
    url = f"https://github.com/{REPO}/releases/download/{tag}/clipmini.exe"
    for asset in data.get("assets", []):
        if asset.get("name") != "clipmini.exe" or asset.get("state") != "uploaded":
            continue
        size, digest = asset.get("size"), asset.get("digest") or ""
        if (asset.get("browser_download_url") == url and type(size) is int and
                0 < size <= LIMIT and re.fullmatch(r"sha256:[a-f0-9]{64}", digest)):
            number = asset.get("id")
            parts = asset.get("chunks", [])
            if parts and (not isinstance(parts, list) or len(parts) != (size+CHUNK-1)//CHUNK
                          or any(not isinstance(h,str) or not re.fullmatch("[0-9a-f]{64}",h) for h in parts)):
                raise ValueError("分段清单无效")
            return Release(tag, url, size, digest[7:],
                           number if type(number) is int and 0 < number < 2**63 else 0, tuple(parts or ()))
    raise ValueError("正式版文件或校验值不可用")


class UnsafeRedirect(ValueError):
    pass


class DownloadError(ValueError):
    def __init__(self, kind, received, expected):
        self.kind = kind
        self.received = received
        self.expected = expected
        super().__init__(kind)


class TrustedRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req is not None and req.full_url.startswith(MIRROR + "/"):
            raise UnsafeRedirect("更新服务不接受重定向")
        dest = urlsplit(newurl)
        if dest.scheme != "https" or dest.netloc not in (
                "release-assets.githubusercontent.com", "objects.githubusercontent.com",
                "github.com", "api.github.com"):
            raise UnsafeRedirect("更新地址不受信任")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, span=None):
    req = request.Request(url, headers={"User-Agent": "Clipmini-Windows-Updater",
                                         "Accept": "application/vnd.github+json" if url in (API, MIRROR + "/latest") else
                                         "application/octet-stream", "Cache-Control": "no-cache"})
    if span is not None:
        req.add_header("Range", "bytes=%d-%d" % span)
        req.add_header("Accept-Encoding", "identity")
    return request.build_opener(TrustedRedirect).open(req, timeout=10 if url in (API, MIRROR + "/latest") else 30)


def latest(current):
    with fetch(API) as response:
        data = json.loads(response.read(2**20))
    release = parse(data, current)
    if not release:
        return None
    # A release created before chunk manifests still supports Range downloads.
    for a in data.get("assets", []):
        if a.get("name") != "update.json" or a.get("state") != "uploaded":
            continue
        url = release.url.removesuffix("clipmini.exe") + "update.json"
        if a.get("browser_download_url") != url:
            continue
        try:
            with fetch(url) as response:
                raw = response.read(65537)
            if len(raw) <= 65536 and a.get("digest") == "sha256:" + hashlib.sha256(raw).hexdigest():
                detail = parse(json.loads(raw), current)
                if detail and (detail.tag, detail.size, detail.digest) == (release.tag, release.size, release.digest):
                    return Release(release.tag, release.url, release.size, release.digest, release.asset_id, detail.chunks)
        except (OSError, ValueError, AttributeError, TypeError, http.client.HTTPException):
            pass
    return release


def mirror_latest(current):
    with fetch(MIRROR + "/latest") as response:
        return parse(json.loads(response.read(65536)), current)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(release, dest, progress):
    with fetch(release.url) as source:
        _full_body(source, release, dest, progress)


def _full_body(source, release, dest, progress):
    digest = hashlib.sha256()
    received = 0
    with dest.open("xb") as out:
        headers = getattr(source, "headers", {})
        mime = headers.get("Content-Type", "").split(";")[0].strip().lower()
        if mime.startswith("text/") or mime in ("application/json", "application/xhtml+xml"):
            raise DownloadError("返回了非安装包内容", 0, release.size)
        while block := source.read(256 * 1024):
            received += len(block)
            if received > release.size:
                raise DownloadError("文件超出预期大小", received, release.size)
            digest.update(block)
            out.write(block)
            progress(received * 100 // release.size)
        out.flush()
        os.fsync(out.fileno())
    if received < release.size:
        raise DownloadError("下载不完整", received, release.size)
    if digest.hexdigest() != release.digest:
        raise DownloadError("SHA-256 校验失败", received, release.size)


def _part_file(cache, index):
    return cache / ("%03d.part" % index)


def _cached_part(path, expected, digest):
    try:
        if path.is_symlink() or path.stat().st_size != expected + 32:
            return None
        with path.open("rb") as stream:
            saved, data = stream.read(32), stream.read(expected+1)
        if len(data) != expected or hashlib.sha256(data).digest() != saved:
            return None
        if digest and saved.hex() != digest:
            return None
        return data
    except FileNotFoundError:
        return None


def _store_part(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix="pending-", delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(hashlib.sha256(data).digest())
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _clear_parts(cache):
    if cache.is_symlink() or cache.resolve() != cache:
        return
    try:
        for entry in cache.iterdir():
            if re.fullmatch(r"[0-9]{3}\.part|pending-[a-z0-9_]{8,32}", entry.name):
                entry.unlink(missing_ok=True)
        cache.rmdir()
    except OSError:
        pass


def segmented(release, dest, progress, folder):
    """Only complete, validated chunks survive an interrupted transfer."""
    folder = folder.resolve()
    key = hashlib.sha256(f"{release.tag}/{release.size}/{release.digest}".encode()).hexdigest()
    cache = folder / (".clipmini-parts-" + key)
    cache.mkdir(mode=0o700, exist_ok=True)
    if cache.is_symlink() or cache.resolve() != cache:
        raise ValueError("续传目录异常")
    for old in folder.glob(".clipmini-parts-*"):
        if old != cache and re.fullmatch(r"\.clipmini-parts-[a-f0-9]{64}", old.name):
            _clear_parts(old)
    count = (release.size+CHUNK-1)//CHUNK
    missing = []
    completed = 0
    for index in range(count):
        length = min(CHUNK, release.size-index*CHUNK)
        expected = release.chunks[index] if release.chunks else None
        if _cached_part(_part_file(cache,index), length, expected) is None:
            missing.append(index)
        else:
            completed += length
    progress(completed*100//release.size)
    for index in missing:
        start = index*CHUNK
        end = min(release.size, start+CHUNK)-1
        size = end-start+1
        with fetch(release.url, (start,end)) as response:
            status = response.getcode()
            mime = response.headers.get("Content-Type","").split(";")[0].strip().lower()
            if mime.startswith("text/") or mime in ("application/json","application/xhtml+xml"):
                raise DownloadError("返回了非安装包内容", 0, size)
            if status == 200:
                # Never append a full-body response at a nonzero offset.
                _full_body(response, release, dest, progress)
                _clear_parts(cache)
                return
            if (status != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{release.size}"
                    or response.headers.get("Content-Encoding","identity").lower() != "identity"):
                raise DownloadError("分段响应异常", 0, size)
            data = response.read(size+1)
            if len(data) != size:
                raise DownloadError("下载不完整" if len(data)<size else "分段响应异常",len(data),size)
            if release.chunks and hashlib.sha256(data).hexdigest() != release.chunks[index]:
                raise DownloadError("分段校验失败",len(data),size)
        _store_part(_part_file(cache,index), data)
        completed += size
        progress(completed*100//release.size)
    with dest.open("xb") as out:
        for index in range(count):
            expected = release.chunks[index] if release.chunks else None
            length = min(CHUNK,release.size-index*CHUNK)
            data = _cached_part(_part_file(cache,index), length, expected)
            if data is None:
                raise DownloadError("分段校验失败",0,length)
            out.write(data)
        out.flush()
        os.fsync(out.fileno())
    _clear_parts(cache)
    if dest.stat().st_size != release.size or sha(dest) != release.digest:
        raise DownloadError("SHA-256 校验失败", dest.stat().st_size, release.size)


def discard(stage, name):
    if not STAGE.fullmatch(stage.name) or stage.is_symlink():
        return
    for file in ("release.bin", "ready", "restore.bin", name):
        (stage / file).unlink(missing_ok=True)
    stage.rmdir()


def prepare(exe, release, progress):
    stage = Path(tempfile.mkdtemp(prefix=".clipmini-update-", dir=exe.parent))
    try:
        if release.size > CHUNK:
            segmented(release, stage / "release.bin", progress, exe.parent)
        else:
            download(release, stage / "release.bin", progress)
        return stage
    except Exception:
        discard(stage, exe.name)
        raise


def launch(path, *args):
    # PyInstaller onefile must unpack independently after its parent exits.
    return subprocess.Popen([str(path), *args], cwd=path.parent, close_fds=True,
                            env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))


def handoff(exe, stage, digest):
    if stage.parent != exe.parent or not STAGE.fullmatch(stage.name) or stage.resolve() != stage:
        raise ValueError("更新目录异常")
    if sha(stage / "release.bin") != digest:
        raise ValueError("安装前校验失败")
    helper = stage / exe.name
    with exe.open("rb") as src, helper.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if sha(helper) != sha(exe):
        raise ValueError("备份校验失败")
    return launch(helper, INSTALL, digest)


def replace_when_free(src, dest, timeout=30):
    end = time.monotonic() + timeout
    while True:
        try:
            os.replace(src, dest)
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(.25)


def install(helper, digest):
    """The running helper is a byte-for-byte backup, next to the verified download."""
    stage = helper.parent
    exe = stage.parent / helper.name
    payload = stage / "release.bin"
    if (not STAGE.fullmatch(stage.name) or helper.suffix.lower() != ".exe"
            or exe.resolve() != exe or helper.resolve() != helper or sha(helper) != sha(exe)):
        raise ValueError("无法确认原程序")
    swapped = False
    try:
        if payload.resolve() != payload or sha(payload) != digest:
            raise ValueError("文件校验失败")
        replace_when_free(payload, exe)
        swapped = True
        proc = launch(exe, ACK, stage.name)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if (stage / "ready").exists():
                return True
            if proc.poll() is not None:
                raise OSError("新版启动失败")
            time.sleep(.25)
        # Never overwrite a still-running program. Keep the backup for recovery.
        raise TimeoutError("新版未确认启动，已保留旧版备份")
    except TimeoutError:
        raise
    except (ValueError, OSError):
        if swapped:
            shutil.copyfile(helper, stage / "restore.bin")
            replace_when_free(stage / "restore.bin", exe)
        launch(exe, ACK, stage.name, "rollback")
        return False


def acknowledge(root, exe, args):
    if len(args) not in (2, 3) or args[0] != ACK or not STAGE.fullmatch(args[1]):
        return
    stage = exe.parent / args[1]
    if stage.resolve() != stage or not (stage / exe.name).is_file():
        return

    def tidy(retries=15):
        try:
            discard(stage, exe.name)
        except OSError:
            if retries:
                root.after(2000, lambda: tidy(retries-1))

    def ready():
        try:
            (stage / "ready").touch()
        except OSError:
            return
        root.after(5000, tidy)
        if len(args) == 3:
            from tkinter import messagebox
            messagebox.showwarning("更新未完成", "已重新启动旧版。请到设置中重试。")

    root.after(1200, ready)


class Controller:
    """Workers only touch the network, staging files and queue. Tk owns installation."""
    def __init__(self, root, current, enabled, note, button, blocked, finish, stop):
        from queue import SimpleQueue
        self.root, self.current, self.enabled = root, current, enabled
        self.note, self.button, self.blocked, self.finish = note, button, blocked, finish
        self.stop = stop
        self.events = SimpleQueue()
        self.exe = Path(sys.executable).resolve()
        self.pending = self.timer = None
        self.busy = self.closed = self.notified = False
        self.frozen = bool(getattr(sys, "frozen", False) and sys.platform == "win32")
        self.button.configure(command=self.click)
        if self.frozen:
            self.schedule(12000)

    def schedule(self, delay):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = None
        if self.enabled.get() and self.frozen and not self.closed:
            self.timer = self.root.after(delay, self.automatic)

    def automatic(self):
        self.timer = None
        if not self.enabled.get() or self.closed:
            return
        if self.pending:
            if not self.notified:
                self.offer()
        elif not self.busy:
            self.check()

    def click(self):
        if not self.frozen:
            self.note.set("请在 Windows 正式版中检查更新")
        elif self.pending:
            self.offer(manual=True)
        elif not self.busy:
            self.check()

    def check(self):
        import threading
        self.busy = True
        self.button.configure(state="disabled")
        self.note.set("正在检查 GitHub…")
        threading.Thread(target=self.worker, daemon=True).start()
        self.root.after(150, self.receive)

    def worker(self):
        from urllib.error import HTTPError
        try:
            release = latest(self.current)
            if release is None:
                self.events.put(("latest", None))
                return
            def report(percent):
                if self.closed:
                    raise InterruptedError
                self.events.put(("progress", f"{release.tag} · 下载中 {percent}%"))
            stage = prepare(self.exe, release, report)
            if self.closed:
                discard(stage, self.exe.name)
            else:
                self.events.put(("ready", (release, stage)))
        except HTTPError as exc:
            self.events.put(("error", f"GitHub HTTP {exc.code} · 请稍后重试"))
        except PermissionError:
            self.events.put(("error", "目录无法写入，请检查权限"))
        except ValueError:
            self.events.put(("error", "更新信息或文件校验失败"))
        except Exception:
            self.events.put(("error", "检查或下载失败，请稍后重试"))

    def receive(self):
        if self.closed:
            return
        while not self.events.empty():
            kind, data = self.events.get()
            if kind == "progress":
                self.note.set(data)
                continue
            self.busy = False
            self.button.configure(state="normal")
            if kind == "ready":
                self.pending = data
                self.note.set(data[0].tag + " 已下载并校验")
                self.button.configure(text="立即更新")
                self.offer()
            else:
                self.note.set("已是最新正式版" if kind == "latest" else data)
                self.schedule((12 if kind == "latest" else 1) * 3600000)
            return
        self.root.after(150, self.receive)

    def prompt(self, tag):
        import tkinter as tk
        from tkinter import ttk
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.title("Clipmini 更新")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        box = ttk.Frame(win, padding=(24, 20))
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=f"新版 {tag} 已就绪", style="Title.TLabel").pack(anchor="w")
        ttk.Label(box, text=f"当前版本 v{self.current}    ·    已通过 SHA-256 校验",
                  style="Muted.TLabel").pack(anchor="w", pady=(5,14))
        ttk.Label(box, text="更新将保存当前记录，替换程序并自动重启。").pack(anchor="w")
        ttk.Label(box, text="选择稍后，可在「设置与同步」中继续更新。").pack(anchor="w")
        actions = ttk.Frame(box)
        actions.pack(fill="x", pady=(20,0))
        accepted = False

        def accept():
            nonlocal accepted
            accepted = True
            win.destroy()

        ttk.Button(actions, text="立即更新", command=accept,
                   style="Accent.TButton").pack(side="right")
        ttk.Button(actions, text="稍后", command=win.destroy).pack(side="right", padx=8)
        win.bind("<Escape>", lambda _:win.destroy())
        win.update_idletasks()
        x = max(0,(win.winfo_screenwidth()-win.winfo_reqwidth())//2)
        y = max(0,(win.winfo_screenheight()-win.winfo_reqheight())//2)
        win.geometry(f"+{x}+{y}")
        win.deiconify()
        win.lift()
        win.grab_set()
        self.root.wait_window(win)
        return accepted

    def offer(self, manual=False):
        reason = self.blocked()
        if reason:
            self.note.set(reason)
            if not self.notified:
                self.schedule(15000)
            return
        release, stage = self.pending
        if not manual:
            self.notified = True
            self.note.set(release.tag + " 已就绪")
            if not self.prompt(release.tag) or self.closed:
                return
        reason = self.blocked()
        if reason:
            self.note.set(reason)
            return
        if not self.finish():
            self.note.set("无法保存，已暂停安装")
            return
        try:
            handoff(self.exe, stage, release.digest)
        except (OSError, ValueError):
            self.note.set("更新未启动，请检查目录权限后重试")
            self.clear()
            self.button.configure(text="检查更新")
            self.notified = False
            self.schedule(3600000)
            return
        self.pending = None
        self.closed = True
        self.stop()

    def clear(self):
        if self.pending:
            try:
                discard(self.pending[1], self.exe.name)
            except OSError:
                pass
            self.pending = None
