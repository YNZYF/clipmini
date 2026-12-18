import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import updater as u

DATA = b"MZ-test"
SHA = hashlib.sha256(DATA).hexdigest()
ASSET = dict(name="clipmini.exe", state="uploaded", size=len(DATA), digest="sha256:"+SHA,
             browser_download_url=f"https://github.com/{u.REPO}/releases/download/v1.10.0/clipmini.exe")
META = dict(tag_name="v1.10.0", assets=[ASSET])


class Update(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(u.parse(META,"1.9.99").tag,"v1.10.0")
        for current in ("1.10.0","2.0.0"):
            self.assertIsNone(u.parse(META,current))
        for flag in ("draft", "prerelease"):
            self.assertIsNone(u.parse(dict(META, **{flag: True}),"1.0.0"))
        for change in (dict(name="other.exe"),dict(size=0),dict(size=u.LIMIT+1),dict(digest=None),
                       dict(browser_download_url="https://example.com/clipmini.exe")):
            with self.assertRaises(ValueError):
                u.parse(dict(META,assets=[dict(ASSET,**change)]),"1.0.0")
        for bad in ("http://github.com/a", "https://github.com.evil.invalid", "https://a@github.com"):
            with self.assertRaises(ValueError):
                u.TrustedRedirect().redirect_request(None,None,302,"",{},bad)

    def test_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp).resolve()/"截图 工具.exe"
            exe.write_bytes(b"old")
            release = u.parse(META, "1.0.0")
            for body in (b"", DATA[:-1], DATA+b"x", b"x"*len(DATA)):
                with patch.object(u, "fetch", return_value=io.BytesIO(body)), self.assertRaises(ValueError):
                    u.prepare(exe,release,lambda _:None)
                self.assertEqual(list(exe.parent.iterdir()),[exe])
                self.assertEqual(exe.read_bytes(),b"old")
            with patch.object(u,"fetch",return_value=io.BytesIO(DATA)):
                stage = u.prepare(exe, release, lambda _:None)
            (stage/"release.bin").write_bytes(b"edited")
            with self.assertRaises(ValueError):
                u.handoff(exe, stage, release.digest)
            self.assertEqual(exe.read_bytes(),b"old")

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp).resolve()/"clipmini.exe"
            exe.write_bytes(b"old")
            stage = Path(tempfile.mkdtemp(prefix=".clipmini-update-",dir=exe.parent))
            helper = stage/exe.name
            helper.write_bytes(b"old")
            (stage/"release.bin").write_bytes(DATA)
            dead = Mock()
            dead.poll.return_value = 1
            with patch.object(u,"launch",return_value=dead) as launcher:
                self.assertFalse(u.install(helper,SHA))
            self.assertEqual(exe.read_bytes(),b"old")
            self.assertEqual(launcher.call_count,2)

    def test_defer_on_unsaved_changes(self):
        widget = Mock()
        manager = u.Controller(widget, "1.0.0", widget, widget, widget, lambda:"请先保存",
                               widget, widget)
        manager.pending = u.parse(META,"1.0.0"), Path("unused")
        with patch.object(u,"handoff") as replace:
            manager.offer(manual=True)
            replace.assert_not_called()
            manager.blocked = lambda:""
            manager.finish = lambda:False
            manager.offer(manual=True)
            replace.assert_not_called()


def live():
    release = u.latest("0.0.0")
    if not release:
        raise RuntimeError("No published version")
    with tempfile.TemporaryDirectory() as tmp:
        u.download(release, Path(tmp)/"test.bin",lambda _:None)
        print("LIVE verified",release.tag,release.size,release.digest)


if __name__ == "__main__":
    live()
