using System.Text.Json.Nodes;
using Qingyan;
internal static class WorkspaceTests
{
    internal static void Run(Action<bool,string> check){
        string? Bitmap(int bits,int height,byte reserved,byte color){
            using var stream=new MemoryStream();
            using var bw=new BinaryWriter(stream);
            bw.Write((ushort)0x4d42);bw.Write(62);bw.Write(0);bw.Write(54);bw.Write(40);bw.Write(1);bw.Write(height);bw.Write((ushort)1);bw.Write((ushort)bits);
            bw.Write(new byte[24]);
            var rows=new byte[][]{[color,2,3,reserved],[5,6,7,reserved]};
            foreach(var row in height>0?rows:rows.Reverse())bw.Write(row);
            return ClipImages.Pixels(stream);
        }
        string? first=Bitmap(24,2,255,1);
        check(first!=null&&first==Bitmap(32,-2,0,1)&&first==Bitmap(24,-2,3,1),"Visible BMP pixels independent of padding, stride and origin");
        check(first!=Bitmap(24,2,255,0)&&Bitmap(32,3,255,1)==null&&Bitmap(8,2,0,1)==null,"Changed, truncated or unsupported BMP cannot merge");
        var html=Notebook.Parse("""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd"><html><body><p style="font-size:12pt">中&nbsp;文<span>💡</span></p></body></html>""");
        check(html.Value=="中\u00a0文💡","Qt rich body and nonbreaking space");
        const string oldHtml="""<html><head><style>p{color:red}</style></head><body><table><tr><td><p align="center"><span style="color:#ffc000">产品 B</span><a href="https://example.invalid/B">B</a></p></td></tr></table></body></html>""";
        var update=Notebook.Rewrite(oldHtml,"B","A & <C>");
        check(update.count==2&&Notebook.Parse(update.html).Value=="产品 A & <C>A & <C>"&&update.html.Contains("https://example.invalid/B")&&update.html.Contains("color:#ffc000")&&update.html.Contains("color:red"),"Qt layout-safe edits preserve table, CSS and URLs, escape inserted markup");
        check(Notebook.Rewrite(oldHtml,"not found","").html==oldHtml,"No-match leaves exact original document");
        const string spans="""<html><body><p><span style="color:red">甲</span><b>乙</b>甲乙</p><table><tr><td>甲</td><td>乙</td></tr></table><p>甲<a href="test">乙</a></p></body></html>""";
        var cross=Notebook.Rewrite(spans,"甲乙","🎨蓝");
        var parsed=Notebook.Parse(cross.html);
        check(cross.count==2&&parsed.Value=="🎨蓝🎨蓝甲乙甲乙"&&parsed.Descendants("b").Single().Value=="蓝"&&parsed.Descendants("span").Single().Value=="🎨","Preserve text styles and surrogate pairs across Qt runs");
        check(Notebook.Parse(Notebook.Rewrite(spans,"甲乙","").html).Value=="甲乙甲乙","Delete across styles without crossing cells or links");
        bool refused=false;
        try{Notebook.Parse("<html><body><script>bad</script></body></html>");}catch(InvalidDataException){refused=true;}
        check(refused,"Active content cannot be opened as a note");
        var cleaned=Migration.Normalize(JsonNode.Parse("""{"notes":[],"floating":{"p5_live":true,"p5_direct":true,"p5_mini_direct":true,"p4_check_updates":true,"p4_glass_allowed":true,"p4_auto_sync":"test","p4_clean_history":true,"appearance":"深色"}}""")!.AsObject());
        check(cleaned.S("privacy_mode")=="offline"&&cleaned.O("floating").Count==1&&cleaned.O("floating").S("appearance")=="深色","Restore preferences without permissions for background actions");
        var dir=Directory.CreateTempSubdirectory();
        try{
            var doc=JsonNode.Parse("""
             {"notes":[{"id":"1","date":"2026-12-01","time":"10:02","text":"alpha","page":"a","tags":["test"],"future":true},
             {"id":"2","date":"2026-12-01","time":"10:01","text":"beta","page":"a","tags":[]},
             {"id":"3","date":"2026-12-01","time":"11:01","text":"gamma","page":"b","tags":[]}],
             "tasks":[{"id":"7","page":"a","text":"今天","due":"2026-12-31"}],
             "pages":[{"id":"a","kind":"notes","title":"工作"},{"id":"b","kind":"notes","title":"工作"}],
             "snippets":[],"page_spaces":{"a":"A","b":"B"},"task_options":{"7":{"repeat":"每月","reminder":"08:00:00","extra":"value"}}}
             """)!.AsObject();
            var db=new Profile(dir.FullName);db.Create(new(){["fields"]=Migration.Normalize(doc)});
            string file=db.Asset("qingyan-notebook/"+J.Id()+".png");
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);File.WriteAllText(file,"image");
            check(Notebook.Resolve(db,new Uri(file).AbsoluteUri)==file&&Notebook.Resolve(db,"https://example.invalid/photo.png")==null&&Notebook.Resolve(db,new Uri(Path.Combine(dir.FullName,Path.GetFileName(file))).AbsoluteUri)==null,"Only local note images are read by rich editor");
            var now=DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            db.Transaction(c=>{
                for(int i=0;i<305;i++)Profile.Exec(c,"INSERT INTO recovery(stamp,body) VALUES($p0,'[]')",now-i);
                Profile.Exec(c,"INSERT INTO recovery(stamp,body) VALUES($p0,'[]')",now-31*86400);
            });
            Recovery.Prune(db,now);
            using(var c=db.Connect(read:true)){
                check(Convert.ToInt32(Profile.One(c,"SELECT COUNT(*) FROM recovery"))<=300&&Convert.ToInt64(Profile.One(c,"SELECT MIN(stamp) FROM recovery"))>=now-304,"30-day and 300-version recovery retention");
            }
            var w=new Work(db);
            JsonObject Note(string id)=>Work.Find(db.Load("notes"),"notes",id)!;
            void Write(string id,string text){
                var prev=Note(id);var next=prev.DeepClone().AsObject();next["text"]=text;w.Write("notes",next,expected:prev);
            }
            bool Rejected(Action action){try{action();return false;}catch(InvalidDataException){return true;}}
            Write("1","alpha1");Write("3","gamma1");Write("1","alpha2");
            check(!db.UndoLog.Undo(db,"notes","a","2026-12-02"),"Reject undo on unrelated day");
            check(db.UndoLog.Undo(db,"notes","a","2026-12-01")&&Note("1").S("text")=="alpha1","First undo by page and day");
            check(db.UndoLog.Undo(db,"notes","a","2026-12-01")&&Note("1").B("future")&&Note("1").S("text")=="alpha"&&Note("3").S("text")=="gamma1","Undo isolated across pages and future fields");
            check(Workspace.Sorted(db.Load(),"notes").First().S("id")=="2","Read legacy journal order by time");
            Workspace.Reorder(db,"notes","1","2");check(Workspace.Sorted(db.Load(),"notes").First().S("id")=="1","Drag order matches v3 position metadata");
            Workspace.Reorder(db,"notes","2",null);check(Workspace.Sorted(db.Load(),"notes").First().S("id")=="2","Pinned rows take priority");
            check(Rejected(()=>Workspace.Reorder(db,"notes","1","3")),"Cross-page drag rejected");
            check(Rejected(()=>Workspace.MovePage(db,"a","b",null)),"Reject accidental cross-space reorder");
            Workspace.MovePage(db,"b",null,"A");Workspace.MovePage(db,"b","a",null);
            check(db.Load().A("pages")[0].S("id")=="b"&&Note("3").S("page")=="b","Move pages between spaces without losing links");
            w.Toggle("7");check(db.Load().A("tasks").Count==2,"Repeat successor included in edit");
            check(db.UndoLog.Undo(db,"tasks","a","")&&db.Load().A("tasks").Count==1&&db.Load().O("task_options").Count==1,"Undo removes only generated successor and options");
            w.Toggle("7");db.Change(["task_options"],x=>x.O("task_options").O("7")["delivered"]="later");
            check(Rejected(()=>db.UndoLog.Undo(db,"tasks","a","")),"Reject stale undo after local reminder edit");
            var sn=new JsonObject{["title"]="Hello",["text"]="Hola\nChile",["group"]="西语",["id"]="test"};
            w.Write("snippets",sn,alias:"/Hi");
            check(Workspace.Expand(db.Load(),"前面 /HI",true)=="Hola\nChile"&&Workspace.Expand(db.Load(),"/hi",false)=="Hola Chile","Slash alias case and multiline handling");
            check(Workspace.Expand(db.Load(),"https://example.com/hi",true)==null,"Do not expand inside URLs");
            sn["id"]="other";
            check(Rejected(()=>w.Write("snippets",sn,alias:"hi"))&&db.Load().A("snippets").Count==1,"Duplicate alias rolls back atomically");
            sn["id"]="test";w.Write("snippets",sn,delete:true,expected:sn);
            check(db.Load().O("snippet_aliases").Count==0,"Deletion clears alias mapping");
            check(Workspace.Order(["new","X","Y"],new JsonArray("Y","missing","Y","X"),true).SequenceEqual(["new","Y","X"]),"Memory order removes stale keys while new favorites stay first");
            var range=Workspace.Query("上周 Chile",new DateTime(2027,1,4));
            check(range.from==new DateTime(2026,12,28)&&range.to==new DateTime(2027,1,3)&&range.terms.Single()=="Chile","Week query includes previous calendar year");
            var asset=db.Asset("clipmini-v3-images/20261228-090011.bmp");J.Replace(asset,"fixture");
            db.Transaction(c=>Profile.Exec(c,"INSERT INTO album_import VALUES($p0),($p1)","[图片] 20261228-090011.bmp","[图片] 20261228-090012.bmp"));
            check(Workspace.MigrateAlbum(db)==(1,1)&&Workspace.MigrateAlbum(db)==(0,1),"Legacy album import is retryable and missing images remain queued");
            File.Delete(asset);check(db.Assets().Count(x=>x.StartsWith("clipmini-memory/"))==1,"Legacy album entry owns a separate copy");
            string pack=Path.Combine(dir.FullName,"data.qybackup");Migration.Backup(db,pack);
            var restored=Migration.Import(pack,Path.Combine(dir.FullName,"restored")).Profile;
            check(JsonNode.DeepEquals(db.Pack(),restored.Pack()),"Workspace changes survive full backup and reimport");
        }finally{dir.Delete(true);}
    }
}
