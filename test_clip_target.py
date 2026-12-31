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
            self.assertEqual(native.target_state(target,77),'changed')
        with patch.object(native,'focus_target',return_value=None),patch.object(native,'native_window',return_value=88):
            self.assertEqual(native.target_state(target,77),'changed')

    def test_panel_is_never_a_valid_paste_target_even_after_focus_loss(self):
        target=native.Target(101,12,10,104)
        with patch.object(native,'focus_target',return_value=native.Target(77,22,11,77)):
            self.assertEqual(native.target_state(target,77),'changed')

    def test_native_panel_position_and_style_changes_cannot_activate(self):
        import ctypes as C
        pos=native.WindowPosition()
        pos.flags=0x0040
        native.protect_panel_message(0x0046,0,C.addressof(pos))
        self.assertEqual(pos.flags,0x0040|0x0010|0x0200)
        style=native.WindowStyle(old=0x08000000,new=0x00000008)
        native.protect_panel_message(0x007c,-20,C.addressof(style))
        self.assertEqual(style.new,0x08000008)
        style.new=8
        native.protect_panel_message(0x007c,-16,C.addressof(style))
        self.assertEqual(style.new,8)

    def test_partial_send_releases_only_and_never_retries_v(self):
        dll=MagicMock()
        dll.user32.SendInput.side_effect=[2,2]
        with patch.object(clip_paste.ctypes,'windll',dll,create=True):
            self.assertFalse(clip_paste.paste_keys())
        calls=dll.user32.SendInput.call_args_list
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[1].args[0],2)
        self.assertTrue(all(ev.payload.keyboard.flags&clip_paste.KEYEVENTF_KEYUP for ev in calls[1].args[1]))


    def test_exact_standard_values_and_legacy_scancodes(self):
        for mode,scans in (("standard",[29,47,47,29]),("values",[29,42,47,47,42,29]),
                           ("legacy",[42,82,82,42]),("invalid",[29,47,47,29])):
            dll=MagicMock()
            dll.user32.SendInput.side_effect=lambda n,events,_size:n
            with patch.object(clip_paste.ctypes,'windll',dll,create=True):
                self.assertTrue(clip_paste.paste_keys(mode))
            count,events,_=dll.user32.SendInput.call_args.args
            self.assertEqual([ev.payload.keyboard.scan for ev in events],scans)
            self.assertEqual([bool(ev.payload.keyboard.flags&clip_paste.KEYEVENTF_KEYUP) for ev in events],
                             [False]*(count//2)+[True]*(count//2))

    def test_partial_values_gesture_releases_exactly_held_keys(self):
        for n,expected in ((1,[29]),(2,[42,29]),(3,[47,42,29]),(4,[42,29]),(5,[29])):
            dll=MagicMock()
            dll.user32.SendInput.side_effect=[n,len(expected)]
            with patch.object(clip_paste.ctypes,'windll',dll,create=True):
                self.assertFalse(clip_paste.paste_keys("values"))
            calls=dll.user32.SendInput.call_args_list
            self.assertEqual(len(calls),2)
            self.assertEqual([ev.payload.keyboard.scan for ev in calls[1].args[1]],expected)
            self.assertTrue(all(ev.payload.keyboard.flags&clip_paste.KEYEVENTF_KEYUP for ev in calls[1].args[1]))
