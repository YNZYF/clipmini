"""Validate both public paths from a Windows runner with no account credentials."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from urllib.error import HTTPError
import logging

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import updater
from clipmini_qt.update_check import check_release


def verify(tag, digest, previous):
    for i in range(22):
        try:
            direct = updater.latest(previous)
            cloud = updater.mirror_latest(previous)
            if not all(r and r.tag == tag and r.digest == digest for r in (direct, cloud)):
                raise ValueError("Publication still propagating")
            assert not updater.latest(tag[1:])
            assert not updater.mirror_latest(tag[1:])
            break
        except Exception as exc:
            print(type(exc).__name__, getattr(exc, "code", None))
            if i == 21:
                raise
            time.sleep(8)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        updater.download(direct, root / "github.bin", lambda p: None)
        print("Verified GitHub public update", direct.tag, direct.size, direct.digest)
        fetch = updater.fetch
        spans=[]
        def offline_github(url, span=None):
            if url == updater.API:
                raise HTTPError(url, 403, "test GitHub unavailable", {}, None)
            assert url in (updater.MIRROR+"/latest", updater.MIRROR+"/"+tag+"/clipmini.exe")
            response=fetch(url,span)
            if span:
                spans.append(span)
                assert response.getcode()==206
            return response
        with patch.object(updater, "fetch", offline_github):
            result = check_release(previous, root / "clipmini.exe", lambda s: None, logging.getLogger("check"))
            assert isinstance(result, tuple), result
            version, stage = result
            assert version.digest == digest and version.tag == tag
            assert updater.sha(stage/"release.bin") == direct.digest
            assert len(spans)==len(cloud.chunks)>1
            print("Verified Cloudflare-only update", version.tag, version.size, version.digest)


if __name__ == "__main__":
    verify(*sys.argv[1:])
