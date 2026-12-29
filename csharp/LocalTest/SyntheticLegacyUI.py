import os,json,uuid,sys
from pathlib import Path
if os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted": raise RuntimeError("Hosted only")
sys.path.insert(0,str(Path("Checks/Legacy").resolve()))
from clipmini_qt import store,archive
vault=Path(os.environ["LOCALAPPDATA"])/"Qingyan"/"Preview4-P1"
if vault.exists(): raise RuntimeError("Fresh temporary Windows profile required")
ident=uuid.uuid4().hex
root=vault/"Workspaces"/ident
root.mkdir(parents=True)
doc={"notes":[],"tasks":[],"history":[],"pinned":[],"pages":[]}
legacy=root/"clipmini.json";legacy.write_text(json.dumps(doc),encoding="utf8")
o=store.Store(root/archive.DB,legacy);o.db.close()
(vault/"active.id").write_text(ident,encoding="utf8")
print("Synthetic database created by old v3.0.42 storage library")
