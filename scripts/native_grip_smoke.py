"""Actual Windows packaged pointer/hotkey tests on a disposable profile.
No direct public updater, cloud data or real user records are used.
"""
import ctypes as C, json, os, sqlite3, subprocess as sp, sys, tempfile,time
from ctypes import wintypes as W
from pathlib import Path
from PIL import ImageGrab
from clipmini_qt.store import Store,Workspace
from clipmini_qt.features import system_motion_enabled
from scripts.ole_ring_smoke import U,win,until,rect,activate,slide,key
from scripts.frozen_workbench_smoke import shown_control,click,snap
from scripts.native_zoom_smoke import grips,midpoint,own_pid,stop,actual_right
from scripts.native_packaged_motion import hotkey
import journal
if os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':raise SystemExit('Disposable hosted Windows only')
NOTE='第一条合成记录\n第二条合成记录\n第三条合成记录'
TASKS=['上午合成待办','中午合成待办','晚上合成待办']
OUT=Path(os.environ.get('QY_UI_PREVIEW','grip-preview'));OUT.mkdir(parents=True,exist_ok=True)
def read_data(db):
    c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=3)
    try:return {k:json.loads(v) for k,v in c.execute('select name,body from fields')}
    finally:c.close()
def ordered(data,kind):return [r['text'] for r in journal.page_rows(data[kind],{'id':'','kind':kind},journal.today())]
def tap(p):U.SetCursorPos(*p);U.mouse_event(2,0,0,0,0);time.sleep(.034);U.mouse_event(4,0,0,0,0)
def frame(h,folder,i):
    path=OUT/folder;path.mkdir(exist_ok=True);ImageGrab.grab(bbox=rect(h)).save(path/('%03d.png'%i))
def hold_drag(h,p,q,delay,folder=None):
    U.SetCursorPos(*p);time.sleep(.06);U.mouse_event(2,0,0,0,0)
    try:
        time.sleep(delay)
        for i in range(1,14):
            k=i/13;U.SetCursorPos(round(p[0]+(q[0]-p[0])*k),round(p[1]+(q[1]-p[1])*k));time.sleep(.024)
            if folder:frame(h,folder,i)
    finally:U.mouse_event(4,0,0,0,0)
    time.sleep(.35)
    if folder:frame(h,folder,14)
def positions(h,n=3,exact=True):
    g=until(lambda:g if len(g:=grips(h))>=n else None,8,'single grips for visible rows')
    assert (len(g)==n if exact else n<=len(g)<=3),('expected one six-dot control per visible row',len(g),n)
    return [midpoint(v) for v in g]
def wait_tray(h):return until(lambda:shown_control(h,'收起操作'),6,'single click unfolded the full row operations')
def close(h):click(h,'收起操作')
def actual_open(h,p,folder):
    frame(h,folder,0);tap(p)
    for i in range(1,10):frame(h,folder,i);time.sleep(.025)
    wait_tray(h);snap(h,folder+'-expanded.png')
def main():
    exe=Path(sys.argv[1]).resolve();old=system_motion_enabled()
    if not old:assert U.SystemParametersInfoW(0x1043,0,C.c_void_p(1),0)
    try:
        assert system_motion_enabled()
        with tempfile.TemporaryDirectory(prefix='QY45-grips-',ignore_cleanup_errors=True) as temp:
            data=Path(temp)/'data';data.mkdir();db=data/'clipmini-v3.sqlite';s=Store(db,data/'none');w=Workspace(s)
            w.write(NOTE);w.select('@tasks')
            for title in TASKS:w.save_task('',title,'','',0)
            w.select('');d=dict(s.data);d.update(privacy_mode='offline',auto_update=False,qt_sync_enabled=False)
            d['floating']={**d.get('floating',{}),'reduce_motion':False,'start_docked':False,'display_mode':1,'pinned':True,'journal_numbers':True,'mini_numbers':True,'text_bar':False,'image_bar':False}
            s.commit(d);s.close()
            # The glass is translucent: use a clean synthetic Windows backdrop
            # rather than recording a hosted runner's console text under it.
            backdrop=sp.Popen([sys.executable,'-c',"import tkinter as t;r=t.Tk();r.title('轻延合成验收背景');r.configure(bg='#e9f0f5');r.state('zoomed');r.mainloop()"])
            until(lambda:win('轻延合成验收背景'),10,'synthetic neutral backdrop ready')
            proc=sp.Popen([str(exe),'--data-dir',str(data)],env={**os.environ,'QT_ACCESSIBILITY':'1'})
            try:
                h=until(lambda:win('轻延 · 3.0.45'),45,'new exact Windows main');activate(h)
                sw,sh=U.GetSystemMetrics(0),U.GetSystemMetrics(1);U.MoveWindow(W.HWND(h),10,10,min(sw-25,1000),min(sh-35,680),True)
                until(lambda:shown_control(h,'今日记录'),8,'main ready');time.sleep(.4)
                a=positions(h);actual_open(h,a[0],'01-note-open');close(h)
                # A short vertical drag on the one handle must not reorder.
                a=positions(h);hold_drag(h,a[0],a[1],.04)
                assert ordered(read_data(db),'notes')==NOTE.splitlines()
                # Body drag/right click retains native selection semantics.
                actual_right(h,(a[0][0]-125,a[0][1]));wait_tray(h);close(h)
                a=positions(h);hold_drag(h,a[0],a[1],.42,'02-note-reorder')
                moved=[NOTE.splitlines()[1],NOTE.splitlines()[0],NOTE.splitlines()[2]]
                until(lambda:ordered(read_data(db),'notes')==moved,6,'actual note reorder committed')
                # Restore original order with the same physical one-handle gesture.
                a=positions(h);hold_drag(h,a[0],a[1],.42);until(lambda:ordered(read_data(db),'notes')==NOTE.splitlines(),6,'note reordered back')
                click(h,'待办事项');a=positions(h);before=ordered(read_data(db),'tasks')
                snap(h,'03-task-single-handle.png');actual_open(h,a[0],'04-task-open');close(h)
                a=positions(h);hold_drag(h,a[0],a[1],.04);assert ordered(read_data(db),'tasks')==before
                a=positions(h);hold_drag(h,a[0],a[1],.42,'05-task-reorder');swapped=[before[1],before[0],before[2]]
                until(lambda:ordered(read_data(db),'tasks')==swapped,6,'real task reorder')
                # Resize and verify same interaction in a compact main window.
                U.MoveWindow(W.HWND(h),10,10,min(sw-20,660),min(sh-35,580),True);time.sleep(.35)
                a=positions(h);tap(a[0]);wait_tray(h);snap(h,'06-compact-task-full-width.png');close(h)
                click(h,'今日记录');hotkey();pid=own_pid(h)
                def mini():
                    m=U.GetForegroundWindow()
                    if not m or m==h or own_pid(m)!=pid:return None
                    l,t,r,b=rect(m);return m if 250<r-l<650 and b-t>180 else None
                m=until(mini,10,'real mini hotkey');time.sleep(.25)
                a=positions(m);actual_open(m,a[0],'07-mini-open');close(m)
                # Single six-dot in compact task view, and exact reorder back.
                click(m,'待办事项');a=positions(m,2,False);snap(m,'08-mini-task-handles.png');hold_drag(m,a[0],a[1],.42,'09-mini-task-reorder')
                until(lambda:ordered(read_data(db),'tasks')==before,6,'mini exact task reorder back')
                d=read_data(db);assert ordered(d,'notes')==NOTE.splitlines() and all(not t['completed'] for t in d['tasks'])
                print(json.dumps({'passed':True,'single_grip_per_row':True,'short_drag_unchanged':True,'click_right_click':True,'main_mini_order_persisted':True,'original_data_restored':True},ensure_ascii=False),flush=True)
            except Exception:
                ImageGrab.grab().save(OUT/'99-failure.png');raise
            finally:stop(proc);stop(backdrop)
    finally:
        if not old:U.SystemParametersInfoW(0x1043,0,C.c_void_p(0),0)
if __name__=='__main__':main()
