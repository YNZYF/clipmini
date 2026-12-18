"""Encrypted snapshots. Network code runs on a daemon thread, never touches Tk."""
import base64
import gzip
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import queue
import threading
from urllib import request, error

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

from journal import document, fingerprints, merge

AAD = b"clipmini/journal/v1"
MAX_BYTES = 32 * 1024 * 1024


def read_pair(raw):
    fields = json.loads(raw)
    if not isinstance(fields, dict) or not re.fullmatch(
            r"https://[a-z0-9.-]+\.workers\.dev/v1/notes", str(fields.get("url", ""))):
        raise ValueError("同步地址无效")
    if not re.fullmatch(r"[a-f0-9]{64}", str(fields.get("token", ""))) or not re.fullmatch(
            r"[a-f0-9]{64}", str(fields.get("encryption", ""))):
        raise ValueError("配对文件不完整")
    return {k: fields[k] for k in ("url", "token", "encryption")}


def protect(data, decrypt=False):
    """Use the current Windows user's DPAPI key, never store the token in clipmini.json."""
    import ctypes as c
    from ctypes import wintypes as w

    class Blob(c.Structure):
        _fields_ = [("size", w.DWORD), ("ptr", c.c_void_p)]
    memory = c.create_string_buffer(data)
    src, dest = Blob(len(data), c.addressof(memory)), Blob()
    fn = c.windll.crypt32.CryptUnprotectData if decrypt else c.windll.crypt32.CryptProtectData
    if not fn(c.byref(src), None, None, None, None, 1, c.byref(dest)):
        raise c.WinError()
    try:
        return c.string_at(dest.ptr, dest.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dest.ptr))


def credential_file():
    return Path(os.environ["LOCALAPPDATA"]) / "Lennycopy" / "pair.bin"


def store_pair(pair):
    path = credential_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(protect(json.dumps(pair).encode()))
    os.replace(tmp, path)


def load_pair():
    if sys.platform == "win32" and credential_file().exists():
        return read_pair(protect(credential_file().read_bytes(), True))
    return None


def seal(doc, pair):
    raw = json.dumps(document(**doc), ensure_ascii=False, separators=(",", ":")).encode()
    if len(raw) > MAX_BYTES:
        raise OverflowError
    nonce = os.urandom(12)
    box = AESGCM(bytes.fromhex(pair["encryption"]))
    payload = base64.b64encode(nonce + box.encrypt(nonce, gzip.compress(raw), AAD)).decode()
    if len(payload) > 1800000:
        raise OverflowError
    return payload


def unseal(payload, pair):
    raw = base64.b64decode(payload, validate=True)
    box = AESGCM(bytes.fromhex(pair["encryption"]))
    compressed = box.decrypt(raw[:12], raw[12:], AAD)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise OverflowError
    return document(**json.loads(raw))


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def exchange(pair, data=None):
    req = request.Request(pair["url"], method="GET" if data is None else "PUT",
                          data=None if data is None else json.dumps(data).encode(),
                          headers={"Authorization": "Bearer " + pair["token"],
                                   "Content-Type": "application/json"})
    with request.build_opener(NoRedirect).open(req, timeout=12) as response:
        return json.loads(response.read(2000000))


def sync(pair, local, state, api=exchange):
    remote = api(pair)
    rev = remote["rev"]
    if type(rev) is not int or rev < state.get("rev", 0):
        raise ValueError("云端版本回退")
    cloud = unseal(remote["payload"], pair) if rev else document([], [])
    merged, conflicts = merge(state.get("base", {}), local, cloud)
    if merged != cloud:
        receipt = api(pair, {"rev": rev, "payload": seal(merged, pair)})
        if receipt["rev"] != rev + 1:
            raise ValueError("写入未确认")
        rev += 1
    return merged, {"rev": rev, "base": fingerprints(merged)}, conflicts


class SyncLoop:
    def __init__(self, state, snapshot, apply, show):
        self.state, self.snapshot, self.apply, self.show = state, snapshot, apply, show
        self.box = queue.SimpleQueue()
        self.busy = False
        self.due = 0
        self.pair = None
        try:
            self.pair = load_pair()
        except (OSError, ValueError, KeyError):
            show("请重新配对")

    def schedule(self, delay=1.2):
        if self.pair:
            self.due = time.monotonic() + delay
            self.show("等待同步")

    def run(self, pair, snap, state):
        try:
            self.box.put((snap, sync(pair, snap, state), None))
        except error.HTTPError as exc:
            self.box.put((snap, None, {401: "配对失效", 409: "版本变化 · 重试中",
                                      413: "超出容量"}.get(exc.code, "服务异常 · 将重试")))
        except OverflowError:
            self.box.put((snap, None, "超出容量"))
        except (InvalidTag, ValueError, TypeError, KeyError, gzip.BadGzipFile):
            self.box.put((snap, None, "版本或密钥异常"))
        except Exception:
            self.box.put((snap, None, "离线 · 将重试"))

    def tick(self):
        if not self.pair:
            return
        if self.busy:
            try:
                original, result, msg = self.box.get_nowait()
            except queue.Empty:
                return
            self.busy = False
            if msg:
                self.due = time.monotonic() + (3 if "版本变化" in msg else 45)
                self.show(msg)
                return
            cloud, self.state, conflicts = result
            current = self.snapshot()
            rebased, concurrent = merge(fingerprints(original), current, cloud)
            self.apply(rebased, current != rebased, conflicts + concurrent)
            if rebased != cloud:
                self.schedule()
            else:
                self.due = time.monotonic() + 90
                self.show(time.strftime("已同步  %H:%M"))
        elif time.monotonic() >= self.due:
            self.busy = True
            self.show("同步中…")
            threading.Thread(target=self.run, args=(self.pair, self.snapshot(), self.state),
                             daemon=True).start()
