"""Windows user-scoped AI configuration, kept outside the workspace database."""
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from cloud_sync import protect


class Profile:
    def __init__(self, folder):
        self.path = Path(folder) / "clipmini-ai.bin"
        self.others = []
        self.supported = sys.platform == "win32"

    def read(self):
        if not self.supported:
            return None
        try:
            with self.path.open("rb") as f:
                blob = f.read(131073)
        except FileNotFoundError:
            return None
        if not 1 <= len(blob) <= 131072:
            raise ValueError
        record = json.loads(protect(blob, decrypt=True))
        if not isinstance(record, dict) or record.get("format") not in ("clipmini.ai.1","clipmini.ai.2"):
            raise ValueError
        others = record.get("others", [])
        if (not isinstance(others, list) or len(others)>15 or
                any(not isinstance(row,list) or len(row)!=3 for row in others)):
            raise ValueError
        self.others = others
        return record["endpoint"], record["model"], record["key"]

    def save(self, endpoint, model, key, others=()):
        if not self.supported:
            raise OSError
        data = dict(format="clipmini.ai.2", endpoint=endpoint, model=model, key=key, others=others)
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
        if self.supported:
            self.path.unlink(missing_ok=True)
