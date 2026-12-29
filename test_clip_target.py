"""Unit regression for the native target lease and a partial clipboard gesture."""
import unittest
from unittest.mock import patch, MagicMock
from clipmini_qt import clip_target as native, clip_paste


class FocusTests(unittest.TestCase):
    def test_same_window_different_child_not_same_target(self):
        target=native.Target(101,12,10,104)
        with patch.object(native,'focus_target',return_value=target):
            self.assertEqual(native.target_state(target,77),'ready')
        with patch.object(native,'focus_target',return_value=target._replace(focus=109)),patch.object(native,'native_window',return_value=101):
            self.assertEqual(native.target_state(target,77),'changed')
        with patch.object(native,'focus_target',return_value=None),patch.object(native,'native_window',return_value=77):
            self.assertEqual(native.target_state(target,77),'panel')
        with patch.object(native,'focus_target',return_value=None),patch.object(native,'native_window',return_value=88):
            self.assertEqual(native.target_state(target,77),'changed')

    def test_refuse_restore_from_other_window(self):
        target=native.Target(101,12,10,104)
        with patch.object(native,'target_state',return_value='changed'),patch.object(native.C,'windll',create=True) as dll:
            self.assertFalse(native.restore_from_panel(target,77))
            dll.user32.SetForegroundWindow.assert_not_called()

    def test_partial_send_releases_only_and_never_retries_v(self):
        dll=MagicMock()
        dll.user32.SendInput.side_effect=[2,2]
        with patch.object(clip_paste.ctypes,'windll',dll,create=True):
            self.assertFalse(clip_paste.paste_keys())
        calls=dll.user32.SendInput.call_args_list
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[1].args[0],2)
        self.assertTrue(all(ev.payload.keyboard.flags&clip_paste.KEYEVENTF_KEYUP for ev in calls[1].args[1]))
