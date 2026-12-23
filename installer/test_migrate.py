import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from migrate import migrate, DB, LEGACY


class Upgrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.src, self.dest, self.backup = [self.base/k for k in ("旧", "new", "snapshot")]
        self.src.mkdir()
        self.notes = json.dumps({"notes":[{"text":"保留"}], "history":["测试"]})
        (self.src/LEGACY).write_text(self.notes)
        (self.src/"private.doc").write_text("not app data")

    def run_upgrade(self):
        return migrate(self.src,self.dest,self.backup)

    def test_legacy(self):
        self.assertEqual(self.run_upgrade(), 0)
        for root in [self.dest,self.backup]:
            self.assertEqual((root/LEGACY).read_text(), self.notes)
            self.assertFalse((root/"private.doc").exists())

    def test_desktop_pins_migrated_and_backed_up(self):
        folder=self.src/"desktop-pins"
        folder.mkdir()
        (folder/"cards.json").write_text('[{"id":"fixture"}]')
        (folder/"fixture.png").write_bytes(b"local pin")
        self.assertEqual(self.run_upgrade(),0)
        for root in (self.dest,self.backup):
            self.assertEqual((root/"desktop-pins"/"cards.json").read_text(),'[{"id":"fixture"}]')
            self.assertEqual((root/"desktop-pins"/"fixture.png").read_bytes(),b"local pin")

    def test_rollback_after_backup(self):
        self.dest.mkdir()
        original = Path.rename
        def fail(path, target):
            if target == self.dest:
                raise OSError("simulated disk error")
            return original(path, target)
        with patch.object(Path,'rename',fail), self.assertRaises(OSError):
            self.run_upgrade()
        self.assertEqual(list(self.dest.iterdir()), [])
        for folder in (self.src,self.backup):
            self.assertEqual((folder/LEGACY).read_text(), self.notes)

    def test_never_merge(self):
        self.dest.mkdir()
        (self.dest/DB).write_bytes(b"existing")
        self.assertEqual(self.run_upgrade(), 12)
        self.assertEqual((self.dest/DB).read_bytes(), b"existing")
