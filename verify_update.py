"""Windows packaged integration test. Never run against a user's profile."""
import json
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import time
import updater as u

def exercise(fail):
    with tempfile.TemporaryDirectory(prefix="Clipmini 测试 ") as tmp:
        folder = Path(tmp).resolve()
        os.environ["LOCALAPPDATA"] = tmp
        exe = folder / "便签 app.exe"
        shutil.copyfile("dist/clipmini.exe", exe)
        original = u.sha(exe)
        profile = folder / "clipmini.json"
        profile.write_text(json.dumps({"auto_update":False, "notes":[dict(
            id="preserved",text="work",tags=[],date="2026-12-18",time="10:15")]}), encoding="utf8")
        stage = Path(tempfile.mkdtemp(prefix=".clipmini-update-",dir=folder))
        payload = stage / "release.bin"
        if fail:
            payload.write_bytes(b"invalid executable")
        else:
            shutil.copyfile(exe, payload)
        proc = u.handoff(exe,stage,u.sha(payload))
        try:
            assert proc.wait(75)==0
            assert u.sha(exe)==original
            for _ in range(80):
                if (stage/"ready").is_file():
                    break
                time.sleep(.25)
            else:
                raise RuntimeError("No launch acknowledgement")
            assert json.loads(profile.read_text(encoding="utf8"))["notes"][0]["id"]=="preserved"
            assert not payload.exists()
            print("UPDATE OK", "restore" if fail else "restart", flush=True)
        finally:
            subprocess.run(["taskkill.exe","/IM",exe.name,"/T","/F"],check=False)
            time.sleep(1)

if __name__ == "__main__":
    assert os.environ.get("GITHUB_ACTIONS") == "true"
    exercise(False)
    exercise(True)
