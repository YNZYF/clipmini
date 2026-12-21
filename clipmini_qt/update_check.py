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
    if isinstance(exc, updater.UnsafeRedirect):
        return "已拒绝重定向", False
    if isinstance(exc, updater.DownloadError):
        return exc.kind, exc.kind in ("下载不完整", "返回了非安装包内容", "分段响应异常", "分段校验失败")
    if isinstance(exc, ValueError):
        return "数据校验失败", False
    return "操作失败", False


def check_release(current, exe, notify, log):
    release = None
    via_cloud = False
    for phase in ("查询", "下载"):
        blocked = False
        attempt = 0
        furthest = -1
        last_failure = -1
        while True:
            try:
                if phase == "查询":
                    via_cloud = attempt == 1
                    notify("Cloudflare 查询中…" if via_cloud else "GitHub 查询中…")
                    release = (updater.mirror_latest if via_cloud else updater.latest)(current)
                    if release is None:
                        return "没有更高的正式版"
                    if exe is None:
                        return release.tag + " 可用（源码版）"
                    break
                source = release
                cloud = (attempt == 0 if via_cloud else attempt == 1)
                if cloud:
                    source = replace(release, url=f"{updater.MIRROR}/{release.tag}/clipmini.exe")
                elif attempt == 2 and release.asset_id:
                    # The API ID comes from the same validated release. Never use
                    # an arbitrary alternate URL or change the expected hash.
                    source = replace(release, url=f"https://api.github.com/repos/{updater.REPO}/releases/assets/{release.asset_id}")
                def progress(percent):
                    nonlocal furthest
                    action = "续传" if percent and furthest < 0 else "下载"
                    furthest = max(furthest, percent)
                    notify(f"{release.tag} {'Cloudflare' if cloud else 'GitHub'} {action} {min(percent, 99)}%")
                if release.size <= updater.CHUNK: progress(0)
                stage = updater.prepare(exe, source, progress)
                return release, stage
            except Exception as exc:
                reason, retry = describe(exc)
                event = "update.latest" if phase == "查询" else "update.download"
                route = ("Cloudflare" if via_cloud else "GitHub") if phase == "查询" else (
                    "Cloudflare" if cloud else "GitHub API" if attempt == 2 and release.asset_id else "GitHub")
                counts = (f" received={exc.received} expected={exc.expected}"
                          if isinstance(exc, updater.DownloadError) else "")
                failure(log, f"{event} route={route} attempt={attempt+1} {reason}{counts}", exc)
                if isinstance(exc, HTTPError):
                    exc.close()
                # On a rate limit, switch routes once without retrying the blocked host.
                alternate = isinstance(exc, HTTPError) and exc.code in (403, 429) and attempt == 0
                # New validated progress gets a fresh retry budget. Repeated
                # failures at the same point remain bounded.
                if phase=="下载" and release.size>updater.CHUNK and furthest>last_failure:
                    last_failure=furthest
                    if furthest>0:
                        blocked=False
                        attempt=0
                        via_cloud=cloud
                if blocked or (not retry and not alternate) or attempt == 2:
                    prefix = "查询" if phase == "查询" else release.tag + " 下载"
                    return f"{prefix} · {reason} · 重试"
                blocked = alternate
                notify(f"{phase}中断 · 重试 {attempt+1}/2")
                time.sleep(2 ** (attempt+1))
                attempt+=1
