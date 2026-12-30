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

import system_http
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
    body = None if data is None else json.dumps(data, separators=(",", ":")).encode()
    try:
        if sys.platform == "win32":
            raw = system_http.exchange(pair["url"], pair["token"], body)
        else:
            req = request.Request(pair["url"], method="GET" if data is None else "PUT",
                                  data=body, headers={"Authorization": "Bearer " + pair["token"],
                                                     "User-Agent": system_http.AGENT,
                                                     "Accept": "application/json",
                                                     "Content-Type": "application/json"})
            with request.build_opener(NoRedirect).open(req, timeout=12) as response:
                raw = response.read(system_http.MAX_RESPONSE + 1)
    except error.HTTPError as exc:
        exc.phase = "读取" if body is None else "上传"
        raise
    if len(raw) > system_http.MAX_RESPONSE:
        raise OverflowError
    if not raw.lstrip().startswith(b"{"):
        raise ConnectionError("Invalid sync response")
    return json.loads(raw)


def network_message(exc):
    if isinstance(exc, error.HTTPError):
        reason = {400: "请求无效", 401: "请重新配对", 403: "访问被拒，请检查网络",
                  404: "请核对服务地址", 407: "代理需认证", 409: "版本变化 · 重试中",
                  413: "超出容量", 429: "请求过频", 502: "网关异常",
                  503: "云服务暂不可用", 504: "网关超时"}.get(exc.code, "连接失败")
        return f"{getattr(exc, 'phase', '同步')} HTTP {exc.code} · {reason}"
    code = getattr(exc, "winerror", None)
    reason = {12002: "请求超时", 12007: "域名解析失败", 12029: "连接失败",
              12030: "连接中断", 12037: "证书过期", 12038: "证书域名不符",
              12045: "证书不受信任", 12175: "安全连接失败"}.get(code, "网络异常")
    return f"{reason} ({code}) · 将重试" if code else "网络异常 · 将重试"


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
        self.cancelled = threading.Event()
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

    def pause(self):
        # Discard late results and prevent a GET already in progress from starting a PUT.
        self.cancelled.set()
        self.cancelled = threading.Event()
        self.box = queue.SimpleQueue()
        self.busy = False
        self.pair = None
        self.due = 0

    def run(self, pair, snap, state, box=None, cancelled=None):
        if box is None: box = self.box
        if cancelled is None: cancelled = self.cancelled
        def guarded_exchange(*args):
            if cancelled.is_set():
                raise InterruptedError()
            return exchange(*args)
        try:
            box.put((snap, sync(pair, snap, state, api=guarded_exchange), None))
        except OSError as exc:
            box.put((snap, None, network_message(exc)))
        except OverflowError:
            box.put((snap, None, "超出容量"))
        except (InvalidTag, ValueError, TypeError, KeyError, gzip.BadGzipFile):
            box.put((snap, None, "版本或密钥异常"))
        except Exception as exc:
            box.put((snap, None, f"同步异常 · {type(exc).__name__}"))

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
            # If nothing changed during the worker, the already merged
            # validated remote document is exactly the three-way rebase.
            # Avoid hashing every historical row again on the UI thread.
            if current==original:rebased,concurrent=cloud,0
            else:rebased, concurrent = merge(fingerprints(original), current, cloud)
            self.apply(rebased, current != rebased, conflicts + concurrent)
            if rebased != cloud:
                self.schedule()
            else:
                self.due = time.monotonic() + 90
                self.show(time.strftime("已同步  %H:%M"))
        elif time.monotonic() >= self.due:
            self.busy = True
            self.show("同步中…")
            threading.Thread(target=self.run, args=(self.pair, self.snapshot(), self.state, self.box, self.cancelled),
                             daemon=True).start()
