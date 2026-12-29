import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from clipmini_qt.conversion import profiles
from clipmini_qt.conversion.registry import targets
class Profiles(unittest.TestCase):
    def test_categories_and_valid_layout_slots(self):
        self.assertIn("字幕",profiles.PROFILES)
        self.assertEqual(profiles.profile_for(["a.png","b.jpg"]),"图片")
        self.assertEqual(profiles.profile_for(["a.png","b.pdf"]),"混合文件")
        self.assertEqual(profiles.profile_for(["a.srt","b.vtt"]),"字幕")
        self.assertEqual(profiles.profile_for(["a.bin"]),"其他文件")
        self.assertIn("png",profiles.possible("图片"))
        self.assertIn("vtt",profiles.possible("字幕"))
        self.assertIn("pdf_merge",profiles.possible("混合文件"))
        self.assertNotIn("mp3",profiles.possible("图片"))
        p=profiles.normalized({"图片":{"front":["webp","webp","mp3","qoi"],"back":["qoi","jpg","@pack"]},
                               "字幕":{"front":[],"back":["vtt"]},"fake":{"front":["png"]}})
        self.assertEqual(p,{"图片":{"front":["webp","qoi"],"back":["jpg","@pack"]},"字幕":{"front":[],"back":["vtt"]}})
