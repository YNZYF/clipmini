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

    def test_recover_only_incomplete_or_non_binary_response(self):
        from clipmini_qt.update_check import check_release
        release = u.parse(META, "1.0.0")
        for data, mime, recovered, reason in (
            (DATA[:-1], "application/octet-stream", True, "下载不完整"),
            (b"<html>proxy login</html>", "text/html; charset=utf-8", True, "非安装包"),
            (b"x"*len(DATA), "application/octet-stream", False, "SHA-256"),
            (DATA+b"x", "application/octet-stream", False, "超出预期"),
        ):
            first = io.BytesIO(data)
            first.headers = {"Content-Type": mime}
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp, \
                 patch.object(u, "latest", return_value=release), patch("time.sleep"), \
                 patch.object(u, "fetch", side_effect=[first, io.BytesIO(DATA)]) as fetch:
                exe = Path(tmp)/"clipmini.exe"
                exe.write_bytes(b"old")
                log = Mock()
                result = check_release("1.0.0", exe, Mock(), log)
                self.assertEqual(exe.read_bytes(), b"old")
                self.assertIn(reason, str(log.mock_calls))
                self.assertIn("route=GitHub", str(log.mock_calls))
                self.assertIn("expected=7", str(log.mock_calls))
                self.assertNotIn("proxy login", str(log.mock_calls))
                if recovered:
                    self.assertEqual(fetch.call_args.args[0], u.MIRROR+"/v1.10.0/clipmini.exe")
                    self.assertEqual((result[1]/"release.bin").read_bytes(), DATA)
                    u.discard(result[1], exe.name)
                else:
                    self.assertEqual(fetch.call_count, 1)
                    self.assertIn(reason, result)
                self.assertEqual(list(exe.parent.iterdir()), [exe])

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



class ResumeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.exe=Path(tmp.name)/"old.exe"
        self.exe.write_bytes(b"old")
        chunk=patch.object(u,"CHUNK",4)
        chunk.start()
        self.addCleanup(chunk.stop)
        self.data=b"MZ01234567"
        self.release=u.Release("v3.0.4","https://github.com/test",10,hashlib.sha256(self.data).hexdigest(),0,
            tuple(hashlib.sha256(self.data[i:i+4]).hexdigest() for i in range(0,10,4)))
        self.calls=[]

    def reply(self,url,span):
        self.calls.append(span)
        start,end=span
        r=io.BytesIO(self.data[start:end+1])
        r.getcode=lambda:206
        r.headers={"Content-Range":f"bytes {start}-{end}/10"}
        return r

    def interrupt(self):
        def fail(url,span):
            if span[0]==8: raise ConnectionResetError
            return self.reply(url,span)
        with patch.object(u,"fetch",fail), self.assertRaises(ConnectionResetError):
            u.prepare(self.exe,self.release,lambda p:None)
        self.calls.clear()

    def test_resume_and_repair(self):
        self.interrupt()
        cache=next(self.exe.parent.glob(".clipmini-parts-*"))
        (cache/"000.part").write_bytes(b"x"*36)
        with patch.object(u,"fetch",self.reply):
            stage=u.prepare(self.exe,self.release,lambda p:None)
        self.assertEqual(self.calls,[(0,3),(8,9)])
        self.assertEqual((stage/"release.bin").read_bytes(),self.data)
        self.assertFalse(cache.exists())

    def test_resume_across_channel(self):
        from clipmini_qt.update_check import check_release
        self.interrupt()
        with patch.object(u,"latest",return_value=self.release),patch.object(u,"fetch",self.reply):
            release,stage=check_release("3.0.3",self.exe,Mock(),Mock())
        self.assertEqual(self.calls,[(8,9)])
        self.assertEqual((stage/"release.bin").read_bytes(),self.data)

    def test_ignored_range_starts_fresh(self):
        self.interrupt()
        r=io.BytesIO(self.data)
        r.getcode=lambda:200
        r.headers={}
        with patch.object(u,"fetch",return_value=r):
            stage=u.prepare(self.exe,self.release,lambda p:None)
        self.assertEqual((stage/"release.bin").read_bytes(),self.data)

    def test_invalid_range_and_wrong_digest(self):
        from dataclasses import replace
        for field in ["bytes 0-3/11","bytes 1-4/10",""]:
            r=self.reply("",(0,3))
            r.headers["Content-Range"]=field
            with patch.object(u,"fetch",return_value=r), self.assertRaises(u.DownloadError):
                u.prepare(self.exe,self.release,lambda p:None)
        with patch.object(u,"fetch",self.reply), self.assertRaises(u.DownloadError):
            u.prepare(self.exe,replace(self.release,digest="a"*64),lambda p:None)
        self.assertEqual(self.exe.read_bytes(),b"old")

    def test_corrupt_segment_retries_only_failed_part(self):
        from clipmini_qt.update_check import check_release
        def bad(url,span):
            r=self.reply(url,span)
            if span==(4,7) and url==self.release.url:r.write(b"bad!");r.seek(0)
            return r
        with patch.object(u,"latest",return_value=self.release),patch.object(u,"fetch",bad),patch("time.sleep"):
            release,stage=check_release("3.0.3",self.exe,Mock(),Mock())
        self.assertEqual(self.calls,[(0,3),(4,7),(4,7),(8,9)])
        self.assertEqual((stage/"release.bin").read_bytes(),self.data)


def live():
    release = u.latest("0.0.0")
    if not release:
        raise RuntimeError("No published version")
    with tempfile.TemporaryDirectory() as tmp:
        u.download(release, Path(tmp)/"test.bin",lambda _:None)
        print("LIVE verified",release.tag,release.size,release.digest)


if __name__ == "__main__":
    live()
