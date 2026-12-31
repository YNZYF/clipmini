"""Read-only verification of the public release, homepage, About and update channels."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib import request
import release

ROOT = Path(__file__).resolve().parents[1]
REPO = "YNZYF/clipmini"
API = "https://api.github.com/repos/" + REPO
RELEASE = "https://github.com/" + REPO + "/releases"
MIRROR = "https://clipmini-updates.amberlynnlester058.workers.dev"
DESCRIPTION = "轻延（Qingyan）— Windows 本地效率工具：剪贴板悬浮板与表格直贴、记忆窗格、迷你速记、待办提醒、月历回顾、截图和离线格式转换。"

def require(condition, message):
    if not condition:
        raise ValueError(message)

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected GitHub API redirect")

def github(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "qingyan-release-homepage-check"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = request.Request(API + path, headers=headers)
    with request.build_opener(NoRedirect()).open(req, timeout=35) as response:
        return json.loads(response.read(4 * 1024 * 1024))

def cloud_json(url):
    req = request.Request(url, headers={"User-Agent": "qingyan-release-homepage-check"})
    with request.urlopen(req, timeout=45) as response:
        require(response.url == url, "Unexpected Cloudflare redirect")
        return json.loads(response.read(65536))

def main(strict_about=False, verify_download=False):
    version = release.check()
    tag = "v" + version
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    expected_release = RELEASE + "/tag/" + tag
    setup_name = "Qingyan-" + tag + "-Setup.exe"
    pinned = MIRROR + "/" + tag + "/setup.exe"
    require(expected_release in readme, "README current release link missing")
    require(pinned in readme, "README versioned Cloudflare installer link missing")
    require(RELEASE + "/download/" + tag + "/" + setup_name in readme, "README GitHub installer link missing")
    channel = release.manual_channel()
    latest_expected = tag
    if channel:
        latest_expected = "v" + channel["legacy_auto_version"]
        portable = "Qingyan-" + tag + "-Windows-x64.zip"
        require(RELEASE + "/download/" + tag + "/" + portable in readme, "README complete portable ZIP link missing")
        cloud_doc = (ROOT / "cloud/README.md").read_text(encoding="utf-8")
        require(tag in cloud_doc and pinned in cloud_doc and latest_expected in cloud_doc, "Cloudflare homepage documentation stale")
    else:
        portable = "Qingyan-" + tag + "-Windows-x64.exe"
    data = github("/releases/tags/" + tag)
    require(data["tag_name"] == tag and not data["draft"] and not data["prerelease"], "Official release not publicly available")
    assets = {x["name"]: x for x in data["assets"]}
    required = [setup_name, portable]
    if channel:
        required += ["Qingyan-" + tag + "-ThirdParty-Source.zip", "SHA256SUMS.txt"]
        require("clipmini.exe" not in assets and "update.json" not in assets, "Manual release unexpectedly exposes legacy updater payload")
    else:
        required += ["clipmini.exe", "update.json"]
    for key in required:
        a = assets.get(key)
        require(a and a["state"] == "uploaded" and a["size"] > 0 and re.fullmatch(r"sha256:[a-f0-9]{64}", a.get("digest","")), "Missing or unverified release asset: " + key)
    latest = github("/releases/latest")
    require(latest["tag_name"] == latest_expected, "Latest points at the wrong automatic-update channel")
    tag_ref = github("/git/ref/tags/" + tag)["object"]
    if tag_ref["type"] == "tag":
        tag_ref = github("/git/tags/" + tag_ref["sha"])["object"]
    require(tag_ref["type"] == "commit", "Release tag does not resolve to a commit")
    comparison = github("/compare/" + tag_ref["sha"] + "...main")
    require(comparison["status"] in ("ahead","identical"), "Current source main does not contain the published tag")
    current = json.loads((ROOT / "cloud/current.json").read_text(encoding="utf-8"))
    legacy = cloud_json(MIRROR + "/latest")
    require(current["tag_name"] == latest_expected == legacy["tag_name"], "Cloudflare automatic-update version mismatch")
    require(current["assets"][0]["digest"] == legacy["assets"][0]["digest"] and current["assets"][0]["size"] == legacy["assets"][0]["size"], "Cloudflare legacy asset integrity mismatch")
    a = assets[setup_name]
    # Inspect the same GET request a user makes. Some edge services handle HEAD
    # differently from a streamed download; a push check reads only the PE prefix.
    req = request.Request(pinned, headers={"User-Agent": "qingyan-release-homepage-check", "Accept-Encoding": "identity"})
    with request.urlopen(req, timeout=180 if verify_download else 60) as response:
        require(response.url == pinned and response.status == 200 and int(response.headers["Content-Length"]) == a["size"], "Cloudflare versioned installer size mismatch")
        require(setup_name in response.headers.get("Content-Disposition",""), "Cloudflare installer filename mismatch")
        prefix = response.read(2)
        require(prefix == b"MZ", "Cloudflare installer does not begin with a Windows PE header")
        if verify_download:
            digest = hashlib.sha256(prefix)
            size = len(prefix)
            while block := response.read(1024 * 1024):
                size += len(block)
                require(size <= a["size"], "Unexpected extra installer bytes")
                digest.update(block)
            require(size == a["size"] and "sha256:"+digest.hexdigest() == a["digest"], "Cloudflare installer hash mismatch")
            print("Complete Cloudflare installer bytes and SHA-256 verified",size,a["digest"])
    repo = github("")
    about_ok = (repo.get("description") or "").strip() == DESCRIPTION and (repo.get("homepage") or "").rstrip("/") == expected_release
    print("Current complete release",tag,"| automatic-update compatibility channel",latest_expected)
    print("Official assets, tag ancestry, current links, Cloudflare channel and actual installer GET verified.")
    if not about_ok:
        message = "GitHub About/Website needs owner metadata synchronization. Expected Description: "+DESCRIPTION+" | Website: "+expected_release
        if strict_about:
            raise ValueError(message)
        print("WARNING:",message)
    else:
        print("GitHub About and Website verified.")
    return about_ok

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-about", action="store_true")
    parser.add_argument("--verify-download", action="store_true")
    args = parser.parse_args()
    main(args.require_about,args.verify_download)
