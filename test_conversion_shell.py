import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from clipmini_qt.conversion.shell import send_existing,server_for,menu,KEY

class Receiver(QObject):
    def __init__(self):super().__init__();self.calls=[]
    def enqueue(self,files,action,quality):
        self.calls.append((files,action,quality));return True

class Shell(unittest.TestCase):
    def test_local_second_instance_requests_once(self):
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            receiver=Receiver();server=server_for(receiver,tmp)
            if server is None and os.name!="nt":self.skipTest("cloud Linux forbids Unix-domain sockets; Windows named-pipe test remains required")
            self.assertIsNotNone(server)
            code=("from PySide6.QtCore import QCoreApplication; import sys; "
                  "from clipmini_qt.conversion.shell import send_existing; app=QCoreApplication([]); "
                  "raise SystemExit(0 if send_existing(sys.argv[1],'jpg',['C:/synthetic file.png']) else 2)")
            child=subprocess.Popen([sys.executable,"-c",code,tmp])
            for _ in range(140):
                if child.poll() is not None:break
                QTest.qWait(50)
            if child.poll() is None:child.kill()
            self.assertEqual(child.wait(),0,receiver.calls)
            self.assertEqual(receiver.calls,[(['C:/synthetic file.png'],'jpg','默认')])
            server.close()
    @unittest.skipUnless(os.name=="nt" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","Disposable Windows registry")
    def test_context_menu_is_current_user_and_owned(self):
        import winreg as r
        with TemporaryDirectory() as tmp:
            try:
                with r.OpenKey(r.HKEY_CURRENT_USER,KEY):self.fail("Synthetic test requires empty registry key")
            except FileNotFoundError:pass
            try:
                self.assertTrue(menu(True,tmp))
                with r.OpenKey(r.HKEY_CURRENT_USER,KEY) as k:self.assertEqual(r.QueryValueEx(k,"MUIVerb")[0],"用轻延转换…")
                with r.OpenKey(r.HKEY_CURRENT_USER,KEY+r"\shell\jpg\command") as k:
                    cmd=r.QueryValueEx(k,"")[0]
                    self.assertIn('--convert-shell jpg "%1"',cmd)
                self.assertTrue(menu(False,tmp))
                with self.assertRaises(FileNotFoundError):r.OpenKey(r.HKEY_CURRENT_USER,KEY)
                with r.CreateKey(r.HKEY_CURRENT_USER,KEY) as k:r.SetValueEx(k,"QingyanOwner",0,r.REG_SZ,"C:\\Other-Profile\\clipmini.exe")
                self.assertFalse(menu(False,tmp))
                with r.OpenKey(r.HKEY_CURRENT_USER,KEY) as k:self.assertTrue(r.QueryValueEx(k,"QingyanOwner")[0].startswith("C:"))
            finally:
                # Only this generated registry fixture is removed.
                try:
                    with r.OpenKey(r.HKEY_CURRENT_USER,KEY) as k:owner=r.QueryValueEx(k,"QingyanOwner")[0]
                    if owner=="C:\\Other-Profile\\clipmini.exe":r.DeleteKey(r.HKEY_CURRENT_USER,KEY)
                    else:menu(False,tmp)
                except FileNotFoundError:pass
