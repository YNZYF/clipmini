"""Run on the download thread. Only send fixed messages and validated tags to Qt."""
from dataclasses import replace
from http.client import IncompleteRead, RemoteDisconnected
import ssl
import time
from urllib.error import HTTPError, URLError

import updater
from .diagnostics import failure


def describe(exc):
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code}", exc.code in (408, 500, 502, 503, 504) and not (exc.headers or {}).get("Retry-After")
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(reason, ssl.SSLError):
        return "TLS 连接异常", False
    if isinstance(reason, TimeoutError):
        return "连接超时", True
    if isinstance(reason, (ConnectionError, RemoteDisconnected, IncompleteRead)):
        return "连接中断", True
    if isinstance(exc, URLError):
        return "网络不可达", True
    if isinstance(exc, PermissionError):
        return "无写入权限", False
    if isinstance(exc, ValueError):
        return "数据校验失败", False
    return "操作失败", False


def check_release(current, exe, notify, log):
    release = None
    for phase in ("查询", "下载"):
        for attempt in range(3):
            try:
                if phase == "查询":
                    release = updater.latest(current)
                    if release is None:
                        return "没有更高的正式版"
                    if exe is None:
                        return release.tag + " 可用（源码版）"
                    break
                source = release
                if attempt == 1 and release.asset_id:
                    # The API ID comes from the same validated release. Never use
                    # an arbitrary alternate URL or change the expected hash.
                    source = replace(release, url=f"https://api.github.com/repos/{updater.REPO}/releases/assets/{release.asset_id}")
                def progress(percent):
                    notify(f"{release.tag} 下载 {min(percent, 99)}%")
                progress(0)
                stage = updater.prepare(exe, source, progress)
                return release, stage
            except Exception as exc:
                reason, retry = describe(exc)
                event = "update.latest" if phase == "查询" else "update.download"
                failure(log, f"{event} attempt={attempt+1} {reason}", exc)
                if isinstance(exc, HTTPError):
                    exc.close()
                if not retry or attempt == 2:
                    prefix = "查询" if phase == "查询" else release.tag + " 下载"
                    return f"{prefix} · {reason} · 重试"
                notify(f"{phase}中断 · 重试 {attempt+1}/2")
                time.sleep(2 ** (attempt+1))
