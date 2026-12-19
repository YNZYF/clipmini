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
        self.supported = sys.platform == "win32"

    def read(self):
        if not self.supported:
            return None
        try:
            with self.path.open("rb") as f:
                blob = f.read(16385)
        except FileNotFoundError:
            return None
        if not 1 <= len(blob) <= 16384:
            raise ValueError
        record = json.loads(protect(blob, decrypt=True))
        if not isinstance(record, dict) or record.get("format") != "clipmini.ai.1":
            raise ValueError
        return record["endpoint"], record["model"], record["key"]

    def save(self, endpoint, model, key):
        if not self.supported:
            raise OSError
        data = dict(format="clipmini.ai.1", endpoint=endpoint, model=model, key=key)
        encrypted = protect(json.dumps(data).encode("utf-8"))
        if not 1 <= len(encrypted) <= 16384:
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
