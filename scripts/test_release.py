import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for path in ("VERSION", "README.md", "CHANGELOG.md", "cloud/current.json",
                     release.SERVICE, release.WINDOW):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(release.ROOT / path, self.root / path)
        if (release.ROOT / release.CHANNEL).is_file():
            shutil.copyfile(release.ROOT / release.CHANNEL, self.root / release.CHANNEL)
        change = patch.object(release, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)
        self.old = release.check()
        major, minor, micro = release.updater.version(self.old)
        self.new = f"{major}.{minor}.{micro + 1}"

    def legacy_fixture(self):
        channel = release.manual_channel()
        if channel is None:
            return
        old = channel["legacy_auto_version"]
        current = self.old
        (self.root / release.CHANNEL).unlink()
        release.write("VERSION", old + "\n")
        for path in (release.SERVICE, release.WINDOW):
            release.write(path, release.read(path).replace(current, old))
        release.write("README.md", f"[安装版]({release.updater.MIRROR}/download) [便携版]({release.download_url(old)})\n<!-- stable -->\n**[v{old}]({release.URL}/tag/v{old})** · 旧版\n<!-- /stable -->\n")
        release.write("CHANGELOG.md", f"<!-- releases -->\n## [v{old}]({release.URL}/tag/v{old})\n")
        self.old = release.check()
        major, minor, micro = release.updater.version(self.old)
        self.new = f"{major}.{minor}.{micro + 1}"

    def test_manual_channel_guard(self):
        if release.manual_channel() is None:
            return
        previous = release.read("cloud/current.json")
        self.assertEqual(release.check(), self.old)
        with self.assertRaisesRegex(ValueError, "legacy single-EXE publishing is disabled"):
            release.prepare(self.new, "不应发布裸 EXE")
        binary = self.root / "example"
        binary.write_bytes(b"example")
        with self.assertRaisesRegex(ValueError, "legacy single-EXE publishing is disabled"):
            release.manifest(binary, hashlib.sha256(b"example").hexdigest())
        self.assertEqual(release.read("cloud/current.json"), previous)

    def test_rehearsal(self):
        self.legacy_fixture()
        notes = release.prepare(self.new, "主标题\n更多内容")
        url = f"{release.URL}/download/v{self.new}/Qingyan-v{self.new}-Windows-x64.exe"
        self.assertTrue(notes.startswith(f"[下载 Windows 安装版 · v{self.new}]({release.updater.MIRROR}/v{self.new}/setup.exe)"))
        self.assertIn(f"{release.updater.MIRROR}/download", release.read("README.md").split(url)[0])
        self.assertIn(url, notes)
        self.assertIn(url, release.read("README.md"))
        self.assertIn("主标题", release.read("README.md"))
        self.assertIn("更多内容", release.read("CHANGELOG.md"))
        binary = self.root / "example"
        binary.write_bytes(b"x" * (release.updater.CHUNK + 1))
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):
            release.manifest(binary, "0" * 64)
        release.manifest(binary, digest)
        self.assertEqual(release.check(), self.new)
        data = release.json.loads(release.read("cloud/current.json"))
        result = release.updater.parse(data, self.old)
        self.assertTrue(result.url.endswith("/clipmini.exe"))
        self.assertEqual(result.digest, digest)
        self.assertEqual(len(result.chunks), 2)
        self.assertIsNone(release.updater.parse(data, self.new))

    def test_invalid(self):
        self.legacy_fixture()
        for version in ("0.0.0", self.old, "v1.2.3", "01.2.3", "invalid"):
            with self.assertRaises(ValueError):
                release.prepare(version, "invalid")
        with self.assertRaises(ValueError):
            release.prepare(self.new, " ")
        self.assertEqual(release.check(), self.old)
