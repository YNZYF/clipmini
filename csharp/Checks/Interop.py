from pathlib import Path
import sys,sqlite3,tempfile,json,subprocess,hashlib,os
sys.path.insert(0,str(Path(__file__).parent/"Legacy"))
from clipmini_qt import archive,store
import journal,productivity
exe=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as t:
 root=Path(t)
 jsonfile=root/'clipmini.json'
 doc=dict(history=['A','B'],pinned=['Z','W'],notes=[dict(text='中文💡\n🔗',tags=['设计'])]*2,tasks=[journal.new_task('测试','2026-12-28')],pages=[],future={'x':100},sync={'token':'sentinel'})
 doc.update(floating=dict(dock_face="panda",dock_size=145,background="液态",flow_strength=2,flow_effect=11,clip_pinned=True,memory_order=["pic","txt"],report_time="18:00",sidebar_order=["今日记录","待办事项"]),
            snippets=[dict(id="s",text="您好",group="问候")],snippet_aliases={"s":"hello"},page_spaces={"p":"项目"},row_pins=["n"],
            ai_prompts=[dict(name="日报",body="按日期整理")],clip_tags={"A":["文字","样本"]},clip_slots=[1,3])
 jsonfile.write_text(json.dumps(doc),encoding='utf8')
 a=store.Store(root/archive.DB,jsonfile)
 a.db.execute("insert into local_draft values('测试','草稿')")
 a.db.execute("create table ai_history(id text primary key, updated text,kind text, model text,turns text)")
 a.db.execute("insert into ai_history values('A','now','文本','test',?)",(bytes([0,1,2,253,254]),))
 a.db.commit()
 file=archive.export(root/archive.DB,root)[0]
 for i,src in enumerate([jsonfile,root/archive.DB,file]):
  dst=root/str(i)
  backup=root/(str(i)+'.qybackup')
  def orig():
   return [hashlib.sha256(p.read_bytes()).digest() for p in (src,root/archive.DB,root/(archive.DB+'-wal'))]
  before=orig()
  subprocess.run(['dotnet',str(exe),str(src),str(dst),str(backup)],check=True)
  assert orig()==before
  meta,res,_=archive.unpack(backup)
  assert not res['fields']['sync'] and res['fields']['future']=={'x':100}
  if i:assert res['tables']['local_draft']==[['测试','草稿']] and res['tables']['ai_history'][0][-1]=={'blob':'AAEC/f4='}
  b=store.Store(dst/archive.DB,dst/'no')
  for k in ['notes','tasks','history','pinned','pages','floating','ai_prompts','clip_tags','clip_slots','row_pins','page_spaces','snippets','snippet_aliases']:assert b.data[k]==a.data[k],(k,b.data[k],a.data[k])
  b.db.close()
  meta,token=archive.inspect(backup)
  restored,_=archive.restore(backup,root/('restore'+str(i)),token,archive.schema(a.db))
  c=store.Store(restored/archive.DB,restored/'empty.json')
  for k in ['notes','tasks','history','pinned','pages','floating','ai_prompts','clip_tags','clip_slots','row_pins','page_spaces','snippets','snippet_aliases']:assert c.data[k]==a.data[k]
  c.db.close()
  print("PASS Python 3.0.42 → C# → Python",['JSON','active WAL','qybackup'][i])
 a.db.close()
 print("PASS restored 3 C# backups using the old desktop restoration code")
 native=root/'native.json'
 subprocess.run(['dotnet',str(exe),str(native)],check=True)
 legacy=productivity.read_backup(native)
 assert legacy['journal']['tasks'][1]['due']=='2026-02-28'
 old_task=legacy['journal']['tasks'][0]
 before=[dict(old_task,completed='')]
 task_list=[old_task.copy()]
 prefs={old_task['id']:legacy['task_options'][old_task['id']]}
 productivity.advance_repeating(before,task_list,prefs)
 assert task_list==legacy['journal']['tasks'] and prefs==legacy['task_options']
 print("PASS old reader accepts native journal JSON and recurring tasks with identical successor, time and child state")
import cloud_sync,secrets
with tempfile.TemporaryDirectory() as tmp:
 src=Path(tmp)/'cloud';out=Path(tmp)/'result'
 pair={'url':'https://sample.example.workers.dev/v1/notes','encryption':secrets.token_hex(32),'token':secrets.token_hex(32)}
 before=journal.document(journal.migrate([dict(text='你好',tags=['测试'],date='',time='')]),[journal.new_task('A')],[])
 base=journal.fingerprints(before)
 local=json.loads(json.dumps(before));local['notes'][0]['text']='local'
 before['notes'][0]['text']='中文🌟'
 right,conflicts=journal.merge(base,local,before)
 src.write_text(json.dumps(dict(pair=pair,payload=cloud_sync.seal(before,pair),base=base,local=local)),encoding='utf8')
 subprocess.run(['dotnet',str(exe),str(src),str(out)],check=True)
 result=json.loads(out.read_bytes())
 assert result['conflicts']==conflicts and cloud_sync.unseal(result['payload'],pair)==right and result['base']==journal.fingerprints(right)
 print('PASS v3.0.42 encrypted snapshots in both directions, conflict IDs and base hashes')
 if '--worker' in sys.argv:
  script=Path(__file__).parent/'Legacy/cloud/roundtrip.mjs'
  packet=json.dumps([pair['token'],result['payload']]).encode()
  readback=json.loads(subprocess.check_output(['node',str(script)],input=packet))
  assert cloud_sync.unseal(readback['payload'],pair)==right
  print('PASS C# encrypted merge -> legacy Worker and SQLite -> legacy reader, stale write refused')
