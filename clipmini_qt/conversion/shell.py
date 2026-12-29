"""Current-user Explorer menu plus an owner-scoped local single-instance request pipe."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

KEY=r"Software\Classes\*\shell\QingyanConvert"
ACTIONS={"ring":"打开环形转换菜单…","panel":"打开格式转换工作台…","jpg":"转换为 JPG","png":"转换为 PNG","pdf":"转换为 PDF","mp3":"转换为 MP3","mp4":"转换为 MP4","zip":"打包 ZIP","7z":"打包 7Z","extract":"解压压缩包"}

def pipe_name(folder):
    return "Qingyan.convert."+hashlib.sha256(os.path.normcase(str(Path(folder).resolve())).encode()).hexdigest()[:30]

def send_existing(folder,action,files):
    from PySide6.QtNetwork import QLocalSocket
    socket=QLocalSocket();socket.connectToServer(pipe_name(folder))
    if socket.state()!=QLocalSocket.ConnectedState and not socket.waitForConnected(2200):return False
    payload=(json.dumps({"action":action,"files":list(files)},ensure_ascii=False)+"\n").encode()
    if len(payload)>65536:return False
    if socket.write(payload)<0:return False
    socket.flush()
    if socket.bytesToWrite():socket.waitForBytesWritten(1200)
    response=bytearray();deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        if socket.bytesAvailable():response.extend(bytes(socket.readAll()))
        if b"\n" in response:break
        if socket.state()==QLocalSocket.UnconnectedState:break
        socket.waitForReadyRead(350)
    ok=bytes(response).startswith(b"ok\n")
    socket.disconnectFromServer();return ok

def server_for(manager,folder):
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtCore import QTimer
    srv=QLocalServer(manager);srv.setSocketOptions(QLocalServer.UserAccessOption)
    name=pipe_name(folder)
    if not srv.listen(name):return None
    def connection():
        while srv.hasPendingConnections():
            sock=srv.nextPendingConnection();buf=bytearray();done=[False]
            def received(s=sock,b=buf,finished=done):
                if finished[0]:s.readAll();return
                b.extend(bytes(s.readAll()))
                if len(b)>65536:s.abort();return
                if b"\n" not in b:return
                finished[0]=True
                try:
                    q=json.loads(bytes(b).split(b"\n",1)[0]);b.clear();files=q["files"];action=q["action"]
                    ok=action in ACTIONS and isinstance(files,list) and len(files)<=100 and all(isinstance(f,str) for f in files)
                    if ok:ok=manager.shell_request(files,action)
                    s.write(b"ok\n" if ok else b"error\n");s.flush()
                    # Let the separate client consume its acknowledgement before closing the pipe.
                    QTimer.singleShot(5000,s,lambda:s.disconnectFromServer())
                except (ValueError,KeyError,TypeError):s.abort()
            sock.readyRead.connect(received);sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():received()
    srv.newConnection.connect(connection);return srv

def executable_owner():
    return str(Path(sys.executable).resolve())

def menu(enable,folder):
    if os.name!="nt":return False
    import winreg as r
    owner=executable_owner()
    def delete_tree(path):
        try:
            with r.OpenKey(r.HKEY_CURRENT_USER,path,0,r.KEY_READ|r.KEY_WRITE) as k:
                children=[];i=0
                while True:
                    try:children.append(r.EnumKey(k,i));i+=1
                    except OSError:break
            for child in children:delete_tree(path+"\\"+child)
            r.DeleteKey(r.HKEY_CURRENT_USER,path)
        except FileNotFoundError:pass
    try:
        previous=""
        try:
            with r.OpenKey(r.HKEY_CURRENT_USER,KEY) as k:previous=r.QueryValueEx(k,"QingyanOwner")[0]
        except FileNotFoundError:pass
        if previous and os.path.normcase(previous)!=os.path.normcase(owner):return False
        if not enable:
            if previous:delete_tree(KEY)
            return True
        # A pre-existing key we cannot attribute is not ours to replace.
        try:
            with r.OpenKey(r.HKEY_CURRENT_USER,KEY):exists=True
        except FileNotFoundError:exists=False
        if exists and not previous:return False
        with r.CreateKey(r.HKEY_CURRENT_USER,KEY) as k:
            r.SetValueEx(k,"QingyanOwner",0,r.REG_SZ,owner)
            r.SetValueEx(k,"MUIVerb",0,r.REG_SZ,"用轻延转换…")
            r.SetValueEx(k,"SubCommands",0,r.REG_SZ,"")
            r.SetValueEx(k,"Icon",0,r.REG_SZ,owner)
        base=[owner] if getattr(sys,"frozen",False) else [owner,str(Path(__file__).resolve().parents[2]/"run_qt.py")]
        for action,label in ACTIONS.items():
            path=KEY+"\\shell\\"+action
            with r.CreateKey(r.HKEY_CURRENT_USER,path) as k:r.SetValueEx(k,"MUIVerb",0,r.REG_SZ,label)
            with r.CreateKey(r.HKEY_CURRENT_USER,path+"\\command") as k:
                command=subprocess.list2cmdline(base+["--data-dir",str(folder),"--convert-shell",action])+' "%1"'
                r.SetValueEx(k,"",0,r.REG_SZ,command)
        return True
    except OSError:return False
