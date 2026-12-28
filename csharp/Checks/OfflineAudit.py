"""Exercise the shipped offline validator against files written by the old Windows store."""
import hashlib,json,sys,tempfile,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'Legacy'))
from clipmini_qt import store,archive
import journal
exe=Path(sys.argv[1]).resolve()
def audit(path,code):
    result=subprocess.run([exe,'--check',path],timeout=70)
    if result.returncode!=code:raise RuntimeError(f'Expected {code}, got {result.returncode}')
def hashes(folder):
    return {p.name:hashlib.sha256(p.read_bytes()).digest() for p in folder.rglob('*') if p.is_file()}
with tempfile.TemporaryDirectory() as t:
    root=Path(t)/'中文 路径';root.mkdir()
    old=root/'clipmini.json'
    old.write_text(json.dumps(dict(history=['hello'],pinned=['sample'],notes=[dict(text='测试',tags=['A'])],tasks=[journal.new_task('demo')])),encoding='utf8')
    db=root/archive.DB
    legacy=store.Store(db,old)
    backup=archive.export(db,root)[0]
    legacy.db.close()
    before=hashes(root)
    for path in (old,db,backup): audit(path,0)
    if hashes(root)!=before: raise RuntimeError('Source changed')
    bad=root/'bad.sqlite';bad.write_bytes(b'not a database')
    audit(bad,2)
print('PASS offline validator on JSON, Windows legacy SQLite, archive and damaged input')
