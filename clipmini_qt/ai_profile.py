"""Windows user-scoped AI configuration, kept outside the workspace database."""
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from cloud_sync import protect


def previous_folder():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Qingyan") as key:
            value, kind = winreg.QueryValueEx(key, "LastDataDir")
            if kind == winreg.REG_SZ and Path(value).is_absolute() and not value.startswith("\\\\"):
                return Path(value)
    except OSError:
        pass
    return None


class Profile:
    def __init__(self, folder, account=False):
        self.legacy = Path(folder) / "clipmini-ai.bin"
        self.account = account and sys.platform == "win32"
        self.path = (Path(os.environ["LOCALAPPDATA"]) / "Qingyan" / "clipmini-ai.bin"
                     if self.account else self.legacy)
        self.imported = False
        self.others = []
        self.supported = sys.platform == "win32"

    def read(self):
        if not self.supported:
            return None
        source = self.path
        if self.account and not self.path.exists():
            source = self.legacy
            if not source.exists():
                previous = previous_folder()
                if previous:
                    source = previous / self.legacy.name
        try:
            with source.open("rb") as f:
                blob = f.read(131073)
        except FileNotFoundError:
            return None
        if not 1 <= len(blob) <= 131072:
            raise ValueError
        record = json.loads(protect(blob, decrypt=True))
        # A deliberate deletion must not re-import stale copies from old folders.
        if record == {"format": "clipmini.ai.cleared"}:
            return None
        if not isinstance(record, dict) or record.get("format") not in ("clipmini.ai.1","clipmini.ai.2"):
            raise ValueError
        others = record.get("others", [])
        if (not isinstance(others, list) or len(others)>15 or
                any(not isinstance(row,list) or len(row)!=3 for row in others)):
            raise ValueError
        self.imported = source != self.path
        self.others = others
        return record["endpoint"], record["model"], record["key"]

    def save(self, endpoint, model, key, others=()):
        if not self.supported:
            raise OSError
        data = dict(format="clipmini.ai.2", endpoint=endpoint, model=model, key=key, others=others)
        self._write(data)

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encrypted = protect(json.dumps(data).encode("utf-8"))
        if not 1 <= len(encrypted) <= 131072:
            raise OSError
        # Never write the unprotected JSON, even to the temporary file.
        tmp = NamedTemporaryFile(dir=self.path.parent, suffix=".bin", delete=False)
        try:
            with tmp:
                tmp.write(encrypted)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name, self.path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    def clear(self):
        if self.account:
            if self.legacy != self.path:
                self.legacy.unlink(missing_ok=True)
            self._write({"format": "clipmini.ai.cleared"})
        elif self.supported:
            self.path.unlink(missing_ok=True)
