"""Create a synthetic v3 database with the original writer, keep its WAL live, then reopen the resulting profile."""
from pathlib import Path
import hashlib,json,sys,subprocess,tempfile,time,uuid
sys.path.insert(0,str(Path(__file__).parent/'Legacy'))
from clipmini_qt import store,archive
import journal
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    source=root/'旧版 3.0.42';source.mkdir()
    old=source/'clipmini.json'; dbfile=source/archive.DB
    doc=dict(notes=[dict(id=uuid.uuid4().hex,text=f'项目 {n} 💡\n第二行',tags=['智利','经销'],date=f'2026-11-{n%30+1:02}',time='11:30:10') for n in range(10000)],
             tasks=[journal.new_task(f'第 {i} 项','2026-12-29') for i in range(1000)],
             pinned=['A','B','C'],history=[f'消息 {i}' for i in range(200)],pages=[])
    old.write_text(json.dumps(doc,ensure_ascii=False),encoding='utf8')
    legacy=store.Store(dbfile,old)
    legacy.db.execute('INSERT INTO local_draft VALUES(?,?)',('draft','未完成的事项'))
    legacy.db.commit()
    inputs=[dbfile,old,Path(str(dbfile)+'-wal')]
    before=list(map(digest,inputs))
    dest=root/'迁移结果';backup=root/'full.qybackup'
    start=time.monotonic()
    subprocess.run(['dotnet',sys.argv[1],dbfile,dest,backup],check=True)
    elapsed=time.monotonic()-start
    assert before==list(map(digest,inputs))
    read=store.Store(dest/archive.DB,dest/'empty')
    for field in doc:
        assert legacy.data[field]==read.data[field] and len(read.data[field])==len(doc[field]),field
    assert read.db.execute('select body from local_draft where page=?',('draft',)).fetchone()[0]=='未完成的事项'
    read.db.close();legacy.db.close()
    print(f'PASS synthetic v3.0.42 live WAL, 10000 notes, 1000 tasks, 200 history items, 3 pins and a draft. Inputs unchanged. Import, audit and export {elapsed:.2f}s on build host.')
