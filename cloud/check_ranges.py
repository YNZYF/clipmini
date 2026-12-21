"""Real interrupted Windows update. Use only public data and never execute it."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from dataclasses import replace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import updater as u

if __name__=="__main__":
    release=u.latest("0.0.0")
    cloud=replace(release,url=f"{u.MIRROR}/{release.tag}/clipmini.exe")
    fetch=u.fetch
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/"old.exe"
        def drop(url,span):
            if span[0]: raise ConnectionResetError("simulated disconnect")
            stream=fetch(url,span)
            assert stream.status==206
            return stream
        with patch.object(u,"fetch",drop):
            try: u.prepare(exe,release,lambda p:None)
            except ConnectionResetError: pass
            else: raise AssertionError("disconnect expected")
        spans=[]
        def resume(url,span):
            assert span[0]>=u.CHUNK
            spans.append(span)
            stream=fetch(url,span)
            assert stream.status==206
            return stream
        with patch.object(u,"fetch",resume):
            stage=u.prepare(exe,cloud,lambda p:None)
        assert spans[0][0]==u.CHUNK and spans[-1][1]==release.size-1
        assert u.sha(stage/"release.bin")==release.digest
        print("Resumed via Cloudflare",release.tag,spans[0],spans[-1],len(spans),"ranges. SHA-256 verified.")
