"""Native clipboard API boundary, transaction and lock failures (no real clipboard)."""
import ctypes as C
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject
from clipmini_qt import clip_target as native, clip_paste
from clipmini_qt import platform_services as platform

class NativeBuffer(unittest.TestCase):
    def test_exact_chinese_multiline_non_bmp_and_terminator(self):
        v="中文\t单元格\n第二行\r\n第三行🙂"
        raw=native.unicode_clipboard_bytes(v)
        self.assertEqual(raw.decode("utf-16-le"),"中文\t单元格\r\n第二行\r\n第三行🙂\0")
        self.assertEqual(native.unicode_clipboard_bytes("记录"*500000)[-2:],b"\0\0")
        with self.assertRaises(ValueError):native.unicode_clipboard_bytes("截断\0保护")

    def test_busy_and_competing_writer_never_empty_clipboard(self):
        dll=MagicMock()
        with patch.object(native.C,"windll",dll,create=True),patch.object(native,"clipboard_sequence",return_value=17):
            dll.user32.OpenClipboard.return_value=False
            self.assertEqual(native.put_unicode_text("甲",101,17),("busy",None))
            dll.user32.EmptyClipboard.assert_not_called()
            dll.user32.OpenClipboard.return_value=True
            self.assertEqual(native.put_unicode_text("甲",101,16),("changed",None))
            dll.user32.EmptyClipboard.assert_not_called()
            dll.user32.CloseClipboard.assert_called_once()

    def test_native_write_transfers_exact_buffer_and_not_ole(self):
        dll=MagicMock();value="中文\n第二行🙂"
        raw=native.unicode_clipboard_bytes(value)
        buf=C.create_string_buffer(len(raw))
        dll.user32.OpenClipboard.return_value=True
        dll.kernel32.GlobalAlloc.return_value=222
        dll.kernel32.GlobalLock.return_value=C.addressof(buf)
        dll.user32.EmptyClipboard.return_value=True
        dll.user32.SetClipboardData.return_value=222
        with patch.object(native.C,"windll",dll,create=True),patch.object(native,"clipboard_sequence",side_effect=[10,12]),patch.object(native,"clipboard_owner",return_value=101):
            self.assertEqual(native.put_unicode_text(value,101,10),("ready",12))
        self.assertEqual(buf.raw,raw)
        self.assertEqual(dll.user32.SetClipboardData.call_args.args[0],13)
        self.assertEqual(dll.user32.SetClipboardData.call_args.args[1].value,222)
        dll.kernel32.GlobalFree.assert_not_called()
        dll.user32.CloseClipboard.assert_called_once()
        dll.ole32.OleFlushClipboard.assert_not_called()

    def test_failed_set_frees_untransferred_handle(self):
        dll=MagicMock();buf=C.create_string_buffer(64)
        dll.user32.OpenClipboard.return_value=True;dll.user32.EmptyClipboard.return_value=True
        dll.kernel32.GlobalAlloc.return_value=222;dll.kernel32.GlobalLock.return_value=C.addressof(buf)
        dll.user32.SetClipboardData.return_value=0
        with patch.object(native.C,"windll",dll,create=True),patch.object(native,"clipboard_sequence",return_value=10):
            self.assertEqual(native.put_unicode_text("甲",101,10),("failed",None))
        dll.kernel32.GlobalFree.assert_called_once();dll.user32.CloseClipboard.assert_called_once()

    def test_native_probe_busy_distinct_from_mismatch_and_sequence(self):
        dll=MagicMock()
        raw=native.unicode_clipboard_bytes("原文\n第二行🙂")
        buf=C.create_string_buffer(raw)
        dll.user32.GetClipboardData.return_value=222
        dll.kernel32.GlobalLock.return_value=C.addressof(buf)
        dll.kernel32.GlobalSize.return_value=len(raw)
        with patch.object(native.C,"windll",dll,create=True),patch.object(native,"clipboard_sequence",return_value=7):
            dll.user32.OpenClipboard.return_value=False
            self.assertEqual(native.probe_unicode_text("原文\n第二行🙂",7),"busy")
            dll.user32.OpenClipboard.return_value=True
            self.assertEqual(native.probe_unicode_text("原文\n第二行🙂",7),"ready")
            self.assertEqual(native.probe_unicode_text("不同值",7),"changed")
            self.assertEqual(native.probe_unicode_text("原文\n第二行🙂",8),"changed")

class ClipLease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.value="合成测试中文\t列2\n下一行🙂"+"长文本"*8000
        self.host=QObject()
        self.host.work=SimpleNamespace(data={"pinned":[self.value],"history":["第二条"]})
        self.host.tools=SimpleNamespace(prefs={"clip_paste_mode":"standard","clip_hotkey":"Alt+V"})
        self.host.copyClip=Mock();self.host.copySucceeded=Mock();self.host.log=Mock()
        self.host._ignore_clip=False;self.host.ignoreNativeClipboard=Mock()
        self.s=platform.Services(self.host)
        self.s.clipHandle=101
        self.s.clipOrigin=native.Target(99,12,7,98)
        self.seq=10
        self.result=[]
        self.s.clipResult.connect(self.result.append)
        self.patches=[patch.object(platform,"WIN",True),patch.object(platform.QGuiApplication,"platformName",return_value="windows"),patch.object(native,"clipboard_sequence",side_effect=lambda:self.seq),patch.object(native,"clipboard_owner",return_value=101),patch.object(native,"target_state",return_value="ready"),patch.object(native,"physical_keys_held",return_value=False),patch.object(native,"put_unicode_text"),patch.object(native,"probe_unicode_text",return_value="ready"),patch.object(clip_paste,"paste_keys",return_value=True)]
        [q.start() for q in self.patches]
    def tearDown(self):
        self.s.clipTimer.stop()
        for q in self.patches[::-1]:q.stop()
        self.s.deleteLater()
    def successful_write(self,v,owner,expected):
        self.assertEqual(expected,10);self.assertEqual(owner,101)
        self.assertTrue(self.host._ignore_clip)
        self.seq=12
        return "ready",12

    def test_busy_write_then_busy_read_then_single_paste_no_qt_ole(self):
        pending=[("busy",None),("busy",None)]
        def put(*args):return pending.pop(0) if pending else self.successful_write(*args)
        native.put_unicode_text.side_effect=put
        native.probe_unicode_text.side_effect=["busy","ready"]
        self.assertTrue(self.s.insertClips([self.value],""))
        self.assertFalse(self.s.insertClips(["第二条"],""))
        for _ in range(5):self.s.sendClip()
        self.assertEqual(self.result,[""])
        self.assertEqual(native.put_unicode_text.call_count,3)
        self.assertEqual(native.probe_unicode_text.call_count,2)
        clip_paste.paste_keys.assert_called_once_with("standard")
        self.host.copyClip.assert_not_called()
        self.host.ignoreNativeClipboard.assert_called_once_with(12,101)
        self.assertIsNone(self.s.clipPending)

    def test_competing_writer_during_busy_does_not_overwrite(self):
        native.put_unicode_text.return_value=("busy",None)
        self.s.insertClips([self.value],"");self.s.sendClip()
        self.seq=11;self.s.sendClip()
        self.assertIn("改变",self.result[-1])
        native.put_unicode_text.assert_called_once();clip_paste.paste_keys.assert_not_called()

    def test_changed_clipboard_after_write_never_pastes(self):
        native.put_unicode_text.side_effect=self.successful_write
        self.s.insertClips([self.value],"");self.s.sendClip()
        self.seq=13;native.clipboard_owner.return_value=991;self.s.sendClip()
        self.assertIn("改变",self.result[-1])
        native.put_unicode_text.assert_called_once();clip_paste.paste_keys.assert_not_called()

    def test_changed_focus_after_write_never_pastes(self):
        native.put_unicode_text.side_effect=self.successful_write
        self.s.insertClips([self.value],"");self.s.sendClip()
        native.target_state.return_value="changed";self.s.sendClip()
        self.assertIn("位置",self.result[-1])
        clip_paste.paste_keys.assert_not_called()

    def test_busy_probe_timeout_never_rewrites(self):
        native.put_unicode_text.side_effect=self.successful_write
        native.probe_unicode_text.return_value="busy"
        self.s.insertClips([self.value],"");self.s.sendClip();self.s.sendClip()
        self.s.clipPending["deadline"]=0;self.s.sendClip()
        self.assertIn("占用",self.result[-1])
        native.put_unicode_text.assert_called_once()
        clip_paste.paste_keys.assert_not_called()

    def test_multicell_join_and_value_mode_preserve_full_text(self):
        self.host.tools.prefs["clip_paste_mode"]="values"
        native.put_unicode_text.side_effect=self.successful_write
        self.s.insertClips([self.value,"第二条"],"\n");self.s.sendClip();self.s.sendClip()
        self.assertEqual(native.put_unicode_text.call_args.args[0],self.value+"\n第二条")
        clip_paste.paste_keys.assert_called_once_with("values")
        self.assertEqual(self.result,[""])


    def test_deleted_selection_while_locked_is_not_written(self):
        native.put_unicode_text.return_value=("busy",None)
        self.s.insertClips([self.value],"");self.s.sendClip()
        self.host.work.data["pinned"].clear();self.s.sendClip()
        self.assertIn("所选内容已变化",self.result[-1])
        native.put_unicode_text.assert_called_once()
        clip_paste.paste_keys.assert_not_called()

    def test_repeated_successive_clicks_have_one_paste_per_choice(self):
        def put(v,owner,initial):
            self.assertEqual(initial,self.seq)
            self.seq+=2
            return "ready",self.seq
        native.put_unicode_text.side_effect=put
        for i in range(18):
            self.assertTrue(self.s.insertClips([self.value if i%2==0 else "第二条"],""))
            self.s.sendClip();self.s.sendClip()
        self.assertEqual(self.result,[""]*18)
        self.assertEqual(clip_paste.paste_keys.call_count,18)
        self.assertEqual(native.put_unicode_text.call_count,18)

    def test_focus_from_other_window_during_lock_wait_never_restores_blindly(self):
        native.put_unicode_text.return_value=("busy",None)
        self.s.insertClips([self.value],"");self.s.sendClip()
        native.target_state.return_value="changed";self.s.sendClip()
        self.assertIn("位置",self.result[-1])
        clip_paste.paste_keys.assert_not_called()


    def test_format_synthesis_same_owner_exact_value_updates_sequence_only(self):
        native.put_unicode_text.side_effect=self.successful_write
        self.s.insertClips([self.value],"");self.s.sendClip()
        self.seq=13;self.s.sendClip()
        native.put_unicode_text.assert_called_once()
        native.probe_unicode_text.assert_called_once_with(self.value,13)
        clip_paste.paste_keys.assert_called_once_with("standard")
        self.host.ignoreNativeClipboard.assert_called_with(13,101)

    def test_same_owner_changed_value_still_refuses_paste(self):
        native.put_unicode_text.side_effect=self.successful_write
        self.s.insertClips([self.value],"");self.s.sendClip()
        self.seq=13;native.probe_unicode_text.return_value="changed";self.s.sendClip()
        self.assertIn("改变",self.result[-1])
        clip_paste.paste_keys.assert_not_called()

    def test_lease_invalidated_even_when_native_window_returns(self):
        self.s.invalidateClipTarget()
        self.assertFalse(self.s.insertClips([self.value],""))
        self.assertIn("改变",self.result[-1])
        native.put_unicode_text.assert_not_called()
        clip_paste.paste_keys.assert_not_called()

    def test_no_reactivation_or_blind_paste_when_panel_receives_focus(self):
        native.target_state.return_value="changed"
        self.assertFalse(self.s.insertClips([self.value],""))
        self.assertTrue(self.s.clipTargetLost)
        native.put_unicode_text.assert_not_called()
        clip_paste.paste_keys.assert_not_called()

    def test_invalidated_foreground_during_clipboard_lock_never_retries(self):
        native.put_unicode_text.return_value=("busy",None)
        self.assertTrue(self.s.insertClips([self.value],""))
        self.s.sendClip()
        self.s.invalidateClipTarget()
        self.s.sendClip()
        self.assertIn("位置",self.result[-1])
        native.put_unicode_text.assert_called_once()
        clip_paste.paste_keys.assert_not_called()

    def test_cancel_keeps_native_handle_until_window_really_hides(self):
        self.assertTrue(self.s.insertClips([self.value],""))
        self.s.cancelClipPanel()
        self.assertEqual(self.s.clipHandle,101)
        self.assertIsNone(self.s.clipPending)
        self.assertIsNone(self.s.clipOrigin)
        self.assertFalse(self.s.clipTimer.isActive())
        self.s.watchClipPanel(None)
        self.assertEqual(self.s.clipHandle,0)
