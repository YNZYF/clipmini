import journal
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
import image_cache
import time
import struct
from datetime import datetime
import cloud_sync


def screenshot(folder, days, now):
    stamp = now - days*86400
    dib = struct.pack("<IiiHHIIiiII",40,1,1,1,24,0,4,0,0,0,0) + bytes(4)
    with patch.object(clipmini, "IMAGE_DIR", folder):
        entry = clipmini.save_clipboard_image(dib, datetime.fromtimestamp(stamp))
        path = clipmini.image_path_for_entry(entry)
        os.utime(path, (stamp, stamp))
        return entry, path


class Desktop(unittest.TestCase):
    def test_image_retention(self):
        now = int(time.time())
        config = image_cache.settings({})
        self.assertEqual(config["days"], 7)
        config["last"] = now
        self.assertFalse(image_cache.due(config, now+86399))
        self.assertTrue(image_cache.due(config, now+86400))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            _, old = screenshot(folder, 8, now)
            _, recent = screenshot(folder, 6, now)
            _, pinned = screenshot(folder, 8, now)
            _, changed = screenshot(folder, 9, now)
            os.utime(changed, (now,now))
            other = folder/"family.bmp"
            other.write_bytes(old.read_bytes())
            invalid = folder/"20220101-101010.bmp"
            invalid.write_bytes(b"other")
            os.utime(invalid, (now-900000, now-900000))
            def scan(days):
                return list(image_cache.scan(folder, days, lambda n: n == pinned.name, now))
            self.assertFalse(scan(0))
            self.assertTrue(old.exists())
            self.assertIn(old.name, scan(7))
            self.assertFalse(old.exists())
            for path in (recent, pinned, changed, other, invalid):
                self.assertTrue(path.exists())
            self.assertFalse(any(scan(7)))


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
                def until(check, timeout=4):
                    deadline = time.monotonic() + timeout
                    while not check() and time.monotonic() < deadline:
                        spin(40)
                    self.assertTrue(check(), failures)
                mini = ui["mini"]
                self.assertFalse(root.winfo_viewable())
                self.assertTrue(mini.tab.winfo_viewable())
                self.assertFalse(mini.panel.winfo_viewable())
                mini.tab.withdraw()
                mini.ensure_visible(time.monotonic())
                root.update()
                self.assertTrue(mini.tab.winfo_viewable())
                mini.tab.geometry("+5000+5000")
                root.update()
                mini.ensure_visible(time.monotonic())
                root.update()
                self.assertLess(mini.tab.winfo_rootx(), mini.area[2])
                mini.state = "closing"
                mini.motion_start = time.monotonic()-4
                mini.ensure_visible(time.monotonic())
                self.assertEqual(mini.state, "folded")
                mini._enter(None)
                mini._cancel()
                spin(375)
                self.assertEqual(mini.state, "folded")
                mini._enter(None)
                until(lambda: mini.state == "open")
                self.assertEqual(mini.state, "open")
                self.assertTrue(mini.panel.winfo_viewable())
                self.assertFalse(root.winfo_viewable())
                body = mini.body
                body.focus_force()
                root.update()
                def key(event):
                    body.focus_force()
                    root.update()
                    body.event_generate(event)
                    root.update()
                body.insert("1.0", "待办")
                until(lambda: not mini.dirty())
                self.assertEqual(ui["note_store"].today()[0]["text"], "待办")
                key("<BackSpace>")
                self.assertEqual(mini.text(), "待")
                key("<BackSpace>")
                until(lambda: not mini.dirty())
                self.assertEqual(mini.text(), "")
                self.assertFalse(ui["note_store"].today())
                key("<Control-z>")
                self.assertEqual(mini.text(), "待办")
                key("<Control-a>")
                key("<Delete>")
                mini.flush()
                self.assertFalse(ui["note_store"].today())
                self.assertEqual(json.loads(clipmini.DATA_FILE.read_text(encoding="utf-8"))["notes"], [])
                # Both plus controls present the same choice, without creating an entry.
                with patch.object(mini, "popup_menu") as popup:
                    mini.add_tab.event_generate("<Button-1>", x=10, y=10)
                    root.update()
                    choices = popup.call_args.args[0]
                    self.assertEqual([c[0] for c in choices], ["新建今日记录页", "新建待办页"])
                    choices[0][1]()
                note_page = mini.page
                body.insert("1.0", "新的日报")
                key("<Return>")
                body.insert("insert", "第二行")
                choices[1][1]()
                task_page = mini.page
                self.assertEqual(mini.text(), "")
                body.insert("1.0", "发货\n盘点")
                mini.flush()
                root.update()
                self.assertEqual(len(ui["tasks"]), 2)
                info = body.dlineinfo("1.0")
                mini.checks.event_generate("<Button-1>", x=14, y=info[1]+info[3]//2)
                root.update()
                self.assertTrue(ui["tasks"][0]["completed"])
                self.assertFalse(ui["tasks"][1]["completed"])
                mini.new_page("tasks")
                self.assertEqual(mini.text(), "")
                mini.new_page("notes")
                self.assertEqual(mini.text(), "")
                self.assertEqual(len(mini.choices()), 5)
                mini.switch(note_page)
                self.assertEqual(mini.text(), "新的日报\n第二行")
                key("<Control-a>")
                key("<Delete>")
                mini.switch(task_page)
                self.assertTrue(mini.items[0]["completed"])
                key("<Control-a>")
                key("<Delete>")
                mini.switch(mini.daily)
                self.assertFalse(ui["tasks"])
                self.assertFalse(ui["note_store"].today())
                body.insert("1.0","pending")
                root.update()
                with patch("floating.inside", return_value=False):
                    mini.pin()
                    spin(1850)
                    self.assertEqual(mini.state, "open")
                    mini.pin()
                    until(lambda: mini.state == "folded")
                self.assertEqual(mini.state, "folded")
                self.assertEqual(ui["note_store"].today()[0]["text"], "pending")
                mini.expand()
                until(lambda: mini.state == "open")
                self.assertEqual(mini.text(),"pending")
                body.delete("1.0","end")
                mini.full()
                root.update()
                self.assertTrue(root.winfo_viewable())
                self.assertFalse(mini.tab.winfo_viewable())
                self.assertFalse(mini.panel.winfo_viewable())
                with patch.object(root, "state", return_value="iconic"):
                    ui["restore_minimized"]()
                root.update()
                self.assertTrue(mini.tab.winfo_viewable())
                self.assertEqual(mini.state, "folded")
                if os.name == "nt":
                    with patch.object(sys, "platform", "win32"):
                        mini.tab.attributes("-topmost", True)
                        root.update()
                        mini.ensure_visible(time.monotonic())
                ui["open_main"]("notes")
                root.update()
                self.assertFalse(mini.tab.winfo_viewable())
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
                ui["priority"].set("高")
                ui["task_save"].invoke()
                self.assertEqual(ui["task_options"][ui["tasks"][0]["id"]]["priority"],"高")
                ui["task_action"]("切换", 0)
                self.assertTrue(ui["tasks"][0]["completed"])
                ui["task_undo_btn"].invoke()
                self.assertFalse(ui["tasks"][0]["completed"])
                ui["task_query"].set("no match")
                self.assertEqual(ui["task_listbox"].size(),0)
                ui["task_query"].set("")
                ui["mode"].set("未排期")
                ui["refresh_tasks"]()
                self.assertEqual(ui["task_listbox"].size(),1)
                ui["task_listbox"].selection_set(0)
                ui["reschedule_tasks"](journal.today())
                self.assertEqual(ui["task_listbox"].size(),0)
                ui["mode"].set("今天")
                ui["refresh_tasks"]()
                self.assertEqual(ui["task_listbox"].size(),1)
                ui["task_undo_btn"].invoke()
                self.assertFalse(ui["tasks"][0]["due"])
                ui["mode"].set("待处理")
                ui["refresh_tasks"]()
                ui["toggle_capture"]()
                self.assertTrue(ui["capture"].paused)
                self.assertTrue(json.loads(clipmini.DATA_FILE.read_text(encoding="utf-8"))["capture_paused"])
                ui["toggle_capture"]()
                self.assertFalse(ui["capture"].paused)
                ui["notebook"].select(ui["clips_frame"])
                ui["notebook"].select(ui["notes_frame"])
                ui["use_float"].set(False)
                spin(250)
                ui["collapse_to_edge"]()
                until(lambda: ui["dock"]["collapsed"] and not ui["dock"]["animating"])
                self.assertTrue(ui["dock"]["collapsed"])
                ui["expand_from_edge"]()
                until(lambda: not ui["dock"]["collapsed"] and not ui["dock"]["animating"])
                self.assertFalse(ui["dock"]["collapsed"])
                self.assertFalse(ui["dock"]["animating"])
                self.assertGreater(root.winfo_width(), 350)
                store = ui["store"]
                now = int(time.time())
                stale, path = screenshot(clipmini.IMAGE_DIR, 8, now)
                keep, pinned = screenshot(clipmini.IMAGE_DIR, 8, now)
                pending, undo = screenshot(clipmini.IMAGE_DIR, 8, now)
                _, orphan = screenshot(clipmini.IMAGE_DIR, 10, now)
                store.add(stale)
                store.add_tag(stale, "old")
                store.toggle_pin(keep)
                store.add(pending)
                ui["clip_undo_stack"].push("clips",clipmini.deleted_clips(store,[pending]))
                store.remove(pending)
                store.add("text")
                ui["schedule_cleanup"](1)
                until(lambda: ui["cleanup"]["count"] == 2)
                self.assertFalse(path.exists())
                self.assertFalse(orphan.exists())
                self.assertTrue(pinned.exists())
                self.assertTrue(undo.exists())
                self.assertEqual(store.history, ["text"])
                self.assertNotIn(stale, store.clip_tags)
                self.assertEqual(ui["cleanup"]["count"], 2)
                ui["retention"].set("不自动清理")
                ui["change_retention"]()
                # Verify the actual two actions without downloading or exiting this test process.
                updates = ui["manager"]
                self.assertFalse(ui["update_blocked"]())
                def click_update(label):
                    def click():
                        def visit(w):
                            if isinstance(w, tk.ttk.Button) and w.cget("text") == label:
                                w.invoke()
                                return True
                            return any(visit(c) for c in w.winfo_children())
                        for win in root.winfo_children():
                            if isinstance(win,tk.Toplevel) and win.title()=="Clipmini 更新":
                                if not visit(win):
                                    win.destroy()
                                break
                    root.after(200, click)
                    return updates.prompt("v2.0.0")
                self.assertFalse(click_update("稍后"))
                self.assertTrue(click_update("立即更新"))
                # Image preview and type/query filters use the real clipboard panel.
                ui["notebook"].select(ui["clips_frame"])
                root.update()
                ui["store"].add("https://example.com/item")
                ui["refresh"]()
                ui["clip_category"].set("链接")
                self.assertEqual(ui["listbox"].size(),1)
                ui["clip_query"].set("missing")
                self.assertEqual(ui["listbox"].size(),0)
                ui["clip_query"].set("")
                ui["clip_category"].set("图片")
                ui["listbox"].selection_set(0)
                ui["preview_clip"]()
                self.assertIsNotNone(ui["preview_image"].image)
                self.assertIn("1 × 1",ui["preview_detail"].cget("text"))
                ui["clip_category"].set("全部")
                ui["open_search"]()
                root.update()
                search = next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=="搜索工作台")
                field = next(w for w in search.winfo_children()[0].winfo_children() if isinstance(w,tk.ttk.Entry))
                field.insert(0,"https://example.com/item")
                root.update()
                field.event_generate("<Return>")
                root.update()
                self.assertFalse(search.winfo_exists())
                self.assertEqual(ui["selected_texts"](),["https://example.com/item"])
                ui["transfer_clip"]("tasks")
                self.assertEqual(ui["task_input"].get("1.0","end-1c"),"https://example.com/item")
                ui["reset_task"]()
                ui["notebook"].select(ui["clips_frame"])
                ui["listbox"].selection_set(next(i for i,(t,_) in enumerate(ui["displayed"]) if t=="https://example.com/item"))
                ui["transfer_clip"]("notes")
                self.assertEqual(ui["note_input"].get("1.0","end-1c"),"https://example.com/item")
                ui["clear_input"](ui["note_input"])
                ui["notebook"].select(ui["snippets_frame"])
                ui["edit_snippet"](initial="template text")
                root.update()
                editor_win = next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=="新增常用内容")
                panel = editor_win.winfo_children()[0]
                next(w for w in panel.winfo_children() if isinstance(w,tk.ttk.Button) and w.cget("text")=="保存").invoke()
                self.assertFalse(editor_win.winfo_exists())
                self.assertEqual(ui["snippet_list"].size(),1)
                ui["snippet_query"].set("template")
                self.assertEqual(ui["snippet_list"].size(),1)
                ui["snippet_query"].set("missing")
                self.assertEqual(ui["snippet_list"].size(),0)
                ui["snippet_query"].set("")
                persisted = json.loads(clipmini.DATA_FILE.read_text(encoding="utf-8"))
                self.assertEqual(persisted["snippets"][0]["text"], "template text")
                self.assertTrue(list(ui["backup_folder"].glob("lenny-*.json")))
                ui["notebook"].select(ui["notes_frame"])
                ui["do_report"]()
                self.assertTrue(ui["update_blocked"]())
                ui["open_settings"]()
                root.update()
                self.assertEqual(failures, [])
            finally:
                root.destroy()

        with tempfile.TemporaryDirectory() as tmp, patch.object(tk.Tk, "mainloop", run), \
                patch.object(clipmini, "IMAGE_DIR", Path(tmp)/"clipmini-images"), \
                patch.object(clipmini, "DATA_FILE", Path(tmp)/"clipmini.json"), \
                patch.object(clipmini, "debug_log"), patch.object(cloud_sync, "load_pair", return_value=None), \
                patch.object(clipmini, "read_clipboard_text", return_value=None), \
                patch.object(clipmini, "clipboard_seq", return_value=0), \
                patch.object(sys, "platform", "linux"):
            clipmini.main()
            data = json.loads(clipmini.DATA_FILE.read_text(encoding="utf-8"))
            self.assertEqual(data["image_cleanup"]["days"], 0)
            self.assertEqual(len(data["notes"]), 3)
            self.assertEqual(len(data["tasks"]), 1)


if __name__ == "__main__":
    unittest.main()
