"""Run with the paths to a previous preview and Preview 6 Checks.dll. Uses generated data only."""
import json, sys, tempfile, sqlite3, subprocess, hashlib
from pathlib import Path
old,new=sys.argv[1:]
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    def run(dll,src,name):
        dst=root/name
        backup=root/(name+'.qybackup')
        digest=lambda:hashlib.sha256(src.read_bytes()).digest()
        before=digest()
        subprocess.run(['dotnet',dll,src,dst,backup],check=True)
        assert digest()==before
        return dst/'clipmini-v3.sqlite',backup
    sample={'pinned':['固定项'],'history':['abc','🚀中文'],'notes':[{'text':'今天','date':'2026-12-28','page':'p','id':'note01','tags':['记录']}],
            'tasks':[{'text':'开会','id':'task01','due':'2026-12-29'}],'task_options':{'task01':{'reminder':'17:59:59','lead_minutes':8,'repeat':'每周'}},
            'pages':[{'kind':'notes','title':'日报','id':'p'}],'row_pins':['note01'],'page_spaces':{'p':'工作'},
            'preview4':{'draft':'草稿内容'},'floating':{'p4_dock':True,'p4_check_updates':True,'p5_direct':True,'p5_live':True,'unknown':12}}
    path=root/'clipmini.json'
    path.write_text(json.dumps(sample),encoding='utf8')
    db,backup=run(old,path,'旧版')
    def read(f):
        with sqlite3.connect(f.as_uri()+'?mode=ro',uri=True) as c:
            assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
            return {k:json.loads(v) for k,v in c.execute('select name,body from fields')}
    expected=read(db)
    expected['floating'].pop('p5_direct',None)
    expected['floating'].pop('p5_live',None)
    for i,source in enumerate([db,backup]):
        current,export=run(new,source,'重构'+str(i))
        assert read(current)==expected
        reloaded,_=run(old,export,'回读'+str(i))
        assert read(reloaded)==expected
        print('PASS old -> Preview6 -> old',source.suffix,'all fields, non-destructive import, isolated preferences')
