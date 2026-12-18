"""Exercise the actual Tk buttons and bindings against a temporary profile."""
from pathlib import Path
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import clipmini
import cloud_sync


class Desktop(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows credential store")
    def test_credentials(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            test = {"url": "https://example.workers.dev/v1/notes", "token": "a"*64, "encryption": "b"*64}
            cloud_sync.store_pair(test)
            self.assertEqual(cloud_sync.load_pair(), test)
            self.assertNotIn(test["token"].encode(), cloud_sync.credential_file().read_bytes())

    @unittest.skipUnless(sys.platform == "win32", "WinINet integration")
    def test_wininet_transfer(self):
        """Run the real native request lifecycle against a disposable loopback server."""
        import ctypes
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from urllib.error import HTTPError
        import system_http

        token = "test-only"
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.headers.get("Authorization") != "Bearer " + token:
                    self.send_error(401)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(self.server.body)

            def do_PUT(self):
                self.server.body = self.rfile.read(int(self.headers["Content-Length"]))
                self.do_GET()

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.body = b"{}"
            threading.Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.shutdown)
            native = ctypes.WinDLL("wininet", use_last_error=True)
            # Only the test fixture uses plaintext loopback. Production always uses HTTPS.
            class LocalLibrary:
                def __getattr__(self, name):
                    if name not in ("InternetConnectW", "HttpOpenRequestW", "InternetOpenW"):
                        return getattr(native,name)
                    original = getattr(native,name)
                    def call(*args):
                        original.argtypes, original.restype = call.argtypes,call.restype
                        args = list(args)
                        if name == "InternetConnectW":
                            assert args[1] == "127.0.0.1" and args[2] == 443
                            args[2] = server.server_port
                        elif name == "InternetOpenW":
                            assert args[1] == 0
                            args[1] = 1
                        else:
                            assert args[6] & 0x00800000 and args[6] & 0x00200000
                            args[6] &= ~0x00800000
                        return original(*args)
                    return call
            with patch.object(ctypes, "WinDLL", return_value=LocalLibrary()):
                url = "https://127.0.0.1/v1/notes"
                self.assertEqual(system_http.exchange(url, token, None), b"{}")
                data = b"x" * 150000
                self.assertEqual(system_http.exchange(url, token, data), data)
                self.assertEqual(system_http.exchange(url, token, None), data)
                with self.assertRaises(HTTPError) as denied:
                    system_http.exchange(url, "wrong", None)
                self.assertEqual(denied.exception.code, 401)
            server.shutdown()

    @unittest.skipUnless(sys.platform == "win32" or os.getenv("DISPLAY"), "requires desktop")
    def test_inputs(self):
        def run(root):
            # Capture the widgets after initialization. No Win32 hooks or real clipboard.
            ui = sys._getframe(1).f_locals
            failures = []
            root.report_callback_exception = lambda typ, error, tb: failures.append(error)
            root.update()
            try:
                def spin(ms):
                    token = tk.BooleanVar()
                    root.after(ms, lambda: token.set(True))
                    root.wait_variable(token)
                mini = ui["mini"]
                self.assertFalse(root.winfo_viewable())
                self.assertTrue(mini.tab.winfo_viewable())
                self.assertFalse(mini.panel.winfo_viewable())
                mini._enter(None)
                mini._cancel()
                spin(375)
                self.assertEqual(mini.state, "folded")
                mini._enter(None)
                spin(720)
                self.assertEqual(mini.state, "open")
                self.assertTrue(mini.panel.winfo_viewable())
                self.assertFalse(root.winfo_viewable())
                mini.edit()
                mini.input.insert("1.0", "from float")
                mini.submit()
                self.assertEqual(ui["note_store"].today()[0]["text"], "from float")
                mini.edit(mini.items[0])
                mini.input.insert("end"," edited")
                mini.submit()
                self.assertEqual(mini.items[0]["text"],"from float edited")
                mini.revert()
                self.assertEqual(mini.items[0]["text"],"from float")
                mini.revert()
                self.assertFalse(mini.items)
                mini.edit()
                mini.input.insert("1.0","pending")
                root.update()
                with patch("floating.inside", return_value=False):
                    mini.pin()
                    spin(1850)
                    self.assertEqual(mini.state, "open")
                    mini.pin()
                    spin(2300)
                self.assertEqual(mini.state, "folded")
                self.assertEqual(ui["prefs"]["draft"]["text"],"pending")
                mini.expand()
                spin(300)
                self.assertEqual(mini.input.get("1.0","end-1c"),"pending")
                mini.cancel()
                mini.full()
                root.update()
                self.assertTrue(root.winfo_viewable())
                self.assertFalse(mini.tab.winfo_viewable())
                self.assertFalse(mini.panel.winfo_viewable())
                box, field = ui["notes_listbox"], ui["note_input"]
                field.insert("1.0", "A\nB")
                ui["add_note_btn"].invoke()
                self.assertEqual(box.size(), 2)
                box.selection_set(0, 1)
                box.focus_force()
                root.update()
                box.event_generate("<Delete>")
                root.update()
                self.assertEqual(box.size(), 0)
                field.focus_force()
                field.insert("1.0", "draft")
                ui["note_undo_btn"].invoke()
                self.assertEqual(box.size(), 2)
                self.assertEqual(field.get("1.0", "end-1c"), "draft")
                field.event_generate("<Control-z>")
                root.update()
                self.assertEqual(box.size(), 2)
                self.assertEqual(field.get("1.0", "end-1c"), "")
                ui["delete_one_note"](0)
                field.focus_force()
                root.update()
                field.event_generate("<Control-z>")
                root.update()
                self.assertEqual(box.size(), 2)
                ui["move_day"](-1)
                field.insert("1.0", "yesterday")
                ui["add_note_btn"].invoke()
                self.assertEqual(box.size(), 1)
                ui["notebook"].select(ui["tasks_frame"])
                ui["task_input"].insert("1.0", "task")
                ui["task_save"].invoke()
                ui["task_action"]("切换", 0)
                self.assertTrue(ui["tasks"][0]["completed"])
                ui["task_undo_btn"].invoke()
                self.assertFalse(ui["tasks"][0]["completed"])
                ui["notebook"].select(ui["clips_frame"])
                ui["notebook"].select(ui["notes_frame"])
                ui["use_float"].set(False)
                spin(250)
                ui["collapse_to_edge"]()
                spin(400)
                self.assertTrue(ui["dock"]["collapsed"])
                ui["expand_from_edge"]()
                spin(500)
                self.assertFalse(ui["dock"]["collapsed"])
                self.assertFalse(ui["dock"]["animating"])
                self.assertGreater(root.winfo_width(), 350)
                ui["do_report"]()
                ui["open_settings"]()
                root.update()
                self.assertEqual(failures, [])
            finally:
                root.destroy()

        with tempfile.TemporaryDirectory() as tmp, patch.object(tk.Tk, "mainloop", run), \
                patch.object(clipmini, "DATA_FILE", Path(tmp)/"clipmini.json"), \
                patch.object(clipmini, "debug_log"), patch.object(cloud_sync, "load_pair", return_value=None), \
                patch.object(clipmini, "read_clipboard_text", return_value=None), \
                patch.object(clipmini, "clipboard_seq", return_value=0), \
                patch.object(sys, "platform", "linux"):
            clipmini.main()
            data = json.loads(clipmini.DATA_FILE.read_text(encoding="utf-8"))
            self.assertEqual(len(data["notes"]), 3)
            self.assertEqual(len(data["tasks"]), 1)


if __name__ == "__main__":
    unittest.main()
