using System.Text.Json.Nodes;
using System.IO.Compression;
using Qingyan;
internal static class MigrationTests
{
    internal static void Run(Action<bool,string> test){
        string root=Directory.CreateTempSubdirectory().FullName;
        string PathOf(string name)=>Path.Combine(root,name);
        void Reject(string path,string reason){
            string target=PathOf("reject");
            bool rejected=false;
            try{Migration.Import(path,target);}catch{rejected=true;}
            test(rejected&&!Directory.Exists(target)&&!Directory.GetDirectories(root,"*.partial").Any(),reason);
        }
        try{
            string old=PathOf("clipmini.json.bak");
            File.WriteAllText(old,"""{"pinned":["置顶2","置顶1"],"history":["一","二"],"notes":[{"text":"a"},{"text":"a"}],"settings":{"later":12},"sync":{"token":"preserve only at source"}}""");
            string original=J.HashFile(old);
            File.WriteAllText(PathOf("clipmini-v3.lock"),"busy");Reject(old,"Refuse live profile");File.Delete(PathOf("clipmini-v3.lock"));
            var source=Migration.Import(old,PathOf("test"));var p=source.Profile;
            var f=p.Load();
            test(f.S("privacy_mode")=="offline"&&f.O("sync").Count==0&&f.O("settings").N("later")==12,"Offline default and unknown fields");
            var dup=Migration.Import(old,PathOf("again"));
            test(dup.Fingerprint==source.Fingerprint&&JsonNode.DeepEquals(dup.Profile.Load(),f)&&f.A("notes")[0].S("id")!=f.A("notes")[1].S("id"),"Deterministic identifiers and duplicates");
            test(J.HashFile(old)==original&&f.A("pinned")[0]!.ToString()=="置顶2","Original intact and pins ordered");
            try{Migration.Import(old,p.Root);test(false,"Existing");}catch(IOException){test(JsonNode.DeepEquals(f,p.Load()),"Never overwrite existing destination");}
            var v0=new Profile(PathOf("early"));Directory.CreateDirectory(v0.Root);
            using(var c=v0.Connect(true)){
                Profile.Exec(c,"CREATE TABLE state(id INTEGER PRIMARY KEY,body TEXT);INSERT INTO state VALUES(1,$p0)",f.ToJsonString());
            }
            test(JsonNode.DeepEquals(Migration.Import(v0.DbFile,PathOf("from-state")).Profile.Load(),f),"Legacy state database");
            var journal=PathOf("journal.json");
            File.WriteAllText(journal,"""{"format":"lenny-backup-1","journal":{"notes":[{"text":"demo"}],"tasks":[]},"snippets":[],"task_options":{}}""");
            test(Migration.Import(journal,PathOf("journal")).Profile.Load().A("notes").Count==1,"Journal format");
            string id=J.Id();string png="qingyan-notebook/"+id+".png";
            J.Replace(p.Asset(png),"byte fixture");
            J.Replace(p.Asset("qingyan-notebook/"+id+".json"),new JsonObject{["uid"]=id,["body"]="原文",["rich"]="file:///C:/old/"+png,["links"]=new JsonArray(new JsonObject{["url"]="file:///D:/external.pdf"})}.ToJsonString());
            J.Replace(p.Asset("desktop-pins/cards.json"),"[{\"text\":\"hello\"}]");
            J.Replace(p.Asset("clipmini-v3-images/20261227-012345.bmp"),"image fixture");
            p.Transaction(c=>{
                Profile.Exec(c,"INSERT INTO ai_history VALUES('id','today','kind','model',$p0)",new byte[]{3,4,255});
                Profile.Exec(c,"INSERT INTO local_draft VALUES('page','draft')");
                Profile.Exec(c,"INSERT INTO focus_clock VALUES(1,'task',30,24.25,0,0)");
            });
            string backup=PathOf("sample.qybackup");
            Migration.Backup(p,backup);var q=Migration.Import(backup,PathOf("check"),audit:true).Profile;
            test(!Directory.EnumerateDirectories(Path.GetDirectoryName(q.Root)!,"*.verify").Any(),"Pre-switch restore audit checks full package and removes scratch copy");
            test(JsonNode.DeepEquals(p.Pack(),q.Pack()),"11 auxiliary tables, encrypted bytes, timers and drafts round-trip");
            test(q.Books().Single().S("rich")==new Uri(q.Asset(png)).AbsoluteUri&&q.Books().Single().A("links")[0].S("url")=="file:///D:/external.pdf","Rebase owned image only");
            test(q.Cards().Count==1&&J.HashFile(q.Asset(png))==J.HashFile(p.Asset(png)),"Cards and image hash");
            Recovery.AuditAssets(p,q);
            test(true,"Notebook audit accepts only internal path relocation");
            var book=q.Books().Single();book["body"]="改动";J.Replace(q.Asset("qingyan-notebook/"+id+".json"),book.ToJsonString());
            bool bad=false;try{Recovery.AuditAssets(p,q);}catch(InvalidDataException){bad=true;}
            test(bad,"Detect notebook body divergence after restore");
            var session=J.Id();
            Recovery.Draft(q,session,"notes","中途中文输入","demo",J.Now);
            Recovery.Draft(q,session,"notes","中途中文输入2","demo",J.Now);
            test(q.Pack().O("tables").A("local_draft").Count==2,"Draft autosave preserves existing v3 page and updates one session");
            var options=new JsonObject{["lead"]="15",["clock"]="15:00:30",["repeat"]="每周",["children"]="[x] A\n[ ] B",["priority"]="高",["page"]="demo"};
            Recovery.Draft(q,session,"tasks","开会","demo",J.Now,options);
            var saved=q.Pack().O("tables").A("local_draft").Single(x=>x![0]!.ToString()=="preview-editor/"+session);
            test(JsonNode.DeepEquals(JsonNode.Parse(saved![1]!.ToString())!["form"],options),"Recovery preserves page, lead time, seconds, priority and checklist");
            Recovery.Clear(q,session);
            test(q.Pack().O("tables").A("local_draft").Single()![1]!.ToString()=="draft","Clean up session draft without deleting legacy drafts");
            string small=PathOf("no-clips.qybackup");Migration.Backup(p,small,false);
            var partial=Migration.Import(small,PathOf("small")).Profile;
            test(partial.Load().A("pinned").Count==0&&partial.Load().A("history").Count==0&&partial.Image("[图片] 20261227-012345.bmp")==null,"Optional clipboard exclusion");
            using(var z=ZipFile.Open(backup,ZipArchiveMode.Update)){
                z.GetEntry(png)!.Delete();using var s=new StreamWriter(z.CreateEntry(png).Open());s.Write("tampered");
            }
            Reject(backup,"Tamper rejection and rollback");
            using(var z=ZipFile.Open(small,ZipArchiveMode.Update))z.CreateEntry("../spill");
            Reject(small,"Reject archive traversal");
            File.WriteAllText(journal,"{\"notes\":[null]}");Reject(journal,"Reject invalid records");
            File.WriteAllText(journal,"{}");Reject(journal,"Reject wrong JSON");
            File.WriteAllText(PathOf("bad.sqlite"),"broken");Reject(PathOf("bad.sqlite"),"Reject corrupt database");
        }finally{Directory.Delete(root,true);}
    }
}
