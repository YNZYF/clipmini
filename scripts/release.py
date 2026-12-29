"""Prepare both builds identically, using the installed client's manifest parser."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import updater

URL = f"https://github.com/{updater.REPO}/releases"
SERVICE = "clipmini_qt/platform_services.py"
WINDOW = "clipmini_qt/qml/Main.qml"
CHANNEL = "release-channel.json"


def manual_channel():
    path = ROOT / CHANNEL
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def legacy_only():
    require(manual_channel() is None, "manual installer channel: legacy single-EXE publishing is disabled until a complete-package updater is verified")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def write(path, data):
    (ROOT / path).write_text(data, encoding="utf-8", newline="\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check():
    current = read("VERSION").strip()
    release = updater.parse(json.loads(read("cloud/current.json")), "0.0.0")
    require(release and release.chunks, "manifest mismatch")
    channel = manual_channel()
    if channel is None:
        require(release.tag == "v" + current, "manifest mismatch")
    else:
        require(isinstance(channel, dict) and channel.get("mode") == "manual-installer"
                and channel.get("version") == current
                and release.tag == "v" + str(channel.get("legacy_auto_version", ""))
                and updater.version(current) > updater.version(release.tag.removeprefix("v")),
                "manual / automatic release channel mismatch")
    for path, marker in [(SERVICE, f'check_release("{current}"'),
                         (WINDOW, f'轻延 · {current}"'),
                         ("README.md", f'<!-- stable -->\n**[v{current}]'),
                         ("CHANGELOG.md", f'<!-- releases -->\n## [v{current}]')]:
        require(read(path).count(marker) == 1, f"version mismatch in {path}")
    return current


def download_url(version):
    return f"{URL}/download/v{version}/Qingyan-v{version}-Windows-x64.exe"


def prepare(version, notes):
    old = check()
    legacy_only()
    numbers = updater.version(version)
    require(numbers > updater.version(old) and version == ".".join(map(str, numbers)),
            "expected a newer X.Y.Z version")
    lines = [line.strip() for line in notes.splitlines() if line.strip()]
    require(lines and len(lines[0]) <= 100 and len(notes) <= 4000 and "<" not in notes,
            "supply plain release notes with a short first line")
    link = f"[v{version}]({URL}/tag/v{version})"
    for path in (SERVICE, WINDOW):
        require(read(path).count(old) == 1, f"ambiguous version in {path}")
        write(path, read(path).replace(old, version))
    before, rest = read("README.md").split("<!-- stable -->")
    _, after = rest.split("<!-- /stable -->")
    previous = download_url(old) if download_url(old) in before else f"{URL}/latest/download/clipmini.exe"
    legacy = download_url(old).replace("/Qingyan-v", "/Lenny-v")
    if legacy in before:
        previous = legacy
    require(before.count(previous) == 1, "missing manual download link")
    before = before.replace(previous, download_url(version))
    write("README.md", before + f"<!-- stable -->\n**{link}** · {lines[0]}\n<!-- /stable -->" + after)
    body = "\n".join("- " + line for line in lines)
    marker = "<!-- releases -->\n"
    write("CHANGELOG.md", read("CHANGELOG.md").replace(marker, marker + f"## {link}\n\n{body}\n\n"))
    write("VERSION", version + "\n")
    return (f"[下载 Windows 安装版 · v{version}]({updater.MIRROR}/v{version}/setup.exe)"
            f" · [GitHub 安装版]({URL}/download/v{version}/Qingyan-v{version}-Setup.exe)"
            f" · [下载便携版]({download_url(version)})\n\n" + body)


def manifest(binary, expected):
    legacy_only()
    version = read("VERSION").strip()
    tag = "v" + version
    digest = hashlib.sha256()
    chunks = []
    with binary.open("rb") as stream:
        while block := stream.read(updater.CHUNK):
            digest.update(block)
            chunks.append(hashlib.sha256(block).hexdigest())
    require(digest.hexdigest() == expected, "artifact differs from scanned file")
    asset = dict(name="clipmini.exe", state="uploaded", size=binary.stat().st_size,
                 digest="sha256:" + expected, chunks=chunks,
                 browser_download_url=f"{URL}/download/{tag}/clipmini.exe")
    data = dict(tag_name=tag, assets=[asset])
    require(updater.parse(data, "0.0.0"), "invalid candidate")
    write("cloud/current.json", json.dumps(data, indent=2) + "\n")
    check()


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        print(check())
    elif sys.argv[1:] == ["prepare"]:
        body = prepare(os.environ["VERSION"], os.environ["NOTES"])
        write("release-notes.txt", body + "\n")
    elif sys.argv[1:] == ["manifest"]:
        manifest(ROOT / "clipmini.exe", os.environ["SCANNED_SHA"])
    else:
        raise SystemExit("expected check, prepare or manifest")
