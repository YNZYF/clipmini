using System.Text.Json.Nodes;
using Qingyan;
internal static class WorkTests
{
    internal static void Run(Action<bool,string> test){
        var root=Directory.CreateTempSubdirectory();
        try{
            var p=new Profile(root.FullName);
            p.Create(new JsonObject{["fields"]=Migration.Normalize(new JsonObject{["tasks"]=new JsonArray()})});var w=new Work(p);
            var note=new JsonObject{["id"]="r",["date"]="2026-01-31",["time"]="11:20",["text"]="回顾",["tags"]=Work.Tags("#美术，工作,美术")};
            w.Write("notes",note);
            test(p.Load().A("notes")[0]!["tags"]!.AsArray().Count==2,"Tag normalization");
            var newer=note.DeepClone().AsObject();newer["text"]="今日回顾";w.Write("notes",newer,expected:note);
            test(p.Pack().O("tables").A("recovery").Count==1,"Record version written transactionally");
            bool blocked=false;
            try{w.Write("notes",note,expected:note);}catch(InvalidDataException){blocked=true;}
            test(blocked&&p.Load().A("notes")[0].S("text")=="今日回顾","Stale editor rejected");
            var item=new JsonObject{["id"]="task",["due"]="2026-01-31",["created"]="2026-01-10",["completed"]="",["text"]="今日回顾"};
            var opt=Work.Options(new(),"","2026-01-31","00:02:17","5","高","每月","[x] 第一项\n第二项");
            w.Write("tasks",item,opt);
            var batch=new TaskBatch(p);
            var fields=p.Load("tasks","task_options");
            test(fields.Count==2&&fields["notes"]==null&&fields["tasks"]!=null,"Targeted load skips large clipboard and unrelated fields");
            batch.Apply(fields,["task"],"改期","2026-02-28");
            test(p.Load().O("task_options").O("task").N("anchor")==28,"Bulk reschedule updates month anchor");
            batch.Undo();
            test(p.Load().A("tasks")[0].S("due")=="2026-01-31","Bulk undo restores original due date");
            bool rejected=false;
            try{batch.Apply(fields,["task","missing"],"删除","");}catch(InvalidDataException){rejected=true;}
            test(rejected&&p.Load().A("tasks").Count==1&&p.Pack().O("tables").A("recovery").Count==1,"Failed batch rolls back deletion and recovery inserts");
            batch.Apply(fields,["task"],"完成","");
            test(p.Load().A("tasks").Count==2,"Batch complete creates recurring successor");batch.Undo();
            batch.Apply(fields,["task"],"删除","");
            test(p.Load().A("tasks").Count==0&&p.Pack().O("tables").A("recovery").Count==2,"Bulk delete writes recovery snapshot");batch.Undo();
            batch.Apply(fields,["task"],"记入今天","");
            var saved=p.Load().A("notes").Count;
            p.Change(["notes"],state=>state.A("notes").Add(new JsonObject{["text"]="后续更新"}));
            rejected=false;try{batch.Undo();}catch(InvalidDataException){rejected=true;}
            test(rejected&&p.Load().A("notes").Count==saved+1,"Batch undo refuses stale journal");
            p.Change(["notes"],state=>{while(state.A("notes").Count>1)state.A("notes").RemoveAt(1);});
            Prompts.Save(p,"周报","每行一条",[]);Prompts.Save(p,"周报","先列日期",[]);
            var savedPrompt=p.Load("ai_prompts").A("ai_prompts").Single()!.AsObject();
            test(savedPrompt.S("body")=="先列日期","Prompt edit preserves legacy name and body schema");
            rejected=false;try{Prompts.Save(p,"私密","示例 Abc123test",[new Model("https://example.org","demo","Abc123test")]);}catch(InvalidDataException){rejected=true;}
            test(rejected&&p.Load().A("ai_prompts").Count==1,"Exclude configured key from prompt library");
            Prompts.Remove(p,savedPrompt);test(p.Load().A("ai_prompts").Count==0,"Remove exact prompt");
            var rec=p.Pack().O("tables").A("recovery").Last()!.AsArray();
            long vid=long.Parse(rec[0]!.ToString());string digest=J.Hash(rec[5]!.ToString());
            rejected=false;try{Recovery.ForgetVersion(p,vid,"stale");}catch(InvalidDataException){rejected=true;}
            test(rejected&&p.Pack().O("tables").A("recovery").Count==2,"Refuse deletion if selected version no longer matches");
            Recovery.ForgetVersion(p,vid,digest);
            test(p.Pack().O("tables").A("recovery").Count==1&&p.Load().A("tasks").Count==1,"Remove one snapshot without modifying restored tasks");
            var alert=Work.Alarms(p.Load()).Single();
            test(alert.Stamp=="2026-01-30T23:57:17","Midnight reminder with second precision");
            w.Acknowledge(alert,5);var postponed=Work.Alarms(p.Load()).Single();test(postponed.Stamp!=alert.Stamp,"Snooze persists");
            w.Acknowledge(postponed);test(!Work.Alarms(p.Load()).Any(),"Read alarm excluded");
            var d=p.Load();Work.Toggle(d,"task","2026-01-31");
            var next=d.A("tasks")[1]!.AsObject();
            test(next.S("due")=="2026-02-28"&&!d.O("task_options").O(next.S("id")).A("checklist")[0].B("done"),"Month end and checklist reset");
            Work.Toggle(d,next.S("id"),"2026-02-28");
            test(d.A("tasks")[2].S("due")=="2026-03-31","Anchor carried forward");
            Work.Toggle(d,"task","2026-01-31");Work.Toggle(d,"task","2026-01-31");test(d.A("tasks").Count==3,"Recurring task retry idempotent");
            test(Work.Report(d,"2026-01-31","2026-01-31").Split("今日回顾").Length==2,"Report deduplication");
            test(Work.Next(new(2026,12,25),new(2026,12,25),"工作日").Day==28,"Skip weekend");
            test(Work.ParseTime("明天下午三点提醒我开会",new DateTime(2026,12,31))==(new DateTime(2027,1,1),"15:00"),"Chinese times across year boundary");
            w.Collect("工作");w.Collect("工作");test(p.Pack().O("tables").A("memory_entries").Count==1,"Independent text duplicate protection");
            var f=new FocusClock(p);f.Load();f.Begin("","work",f.Plan,1000);f.Toggle(1010);
            var restored=new FocusClock(p);restored.Load();test(restored.Current!.Left(1200)==1490,"Restore paused focus");
            restored.Toggle(1200);restored.Finish(2691);test(restored.Current?.Rest==true,"Automatic short break");
            restored.Finish(4000);test(restored.Current==null&&p.Pack().O("tables").A("focus_stats").Single()![2]!.ToString()=="1500","Sleep recovery and no duplicate time");
            test(new Entry("abc@example.org",default).Kind=="邮箱"&&new Entry("2026-12-27",default).Kind=="文字"&&new Entry("#12ab45",default).Kind=="色值","Clipboard content kinds");
            var order=new History([new Entry("A",default,true),new Entry("B",default),new Entry("C",default)],true);
            order.SetSlots([1]);test(string.Join("",order.Rows.Select(x=>x.Text))=="BAC","Legacy slots preserved");
            test(order.Reorder(order.Rows[2],-1)&&order.Search("",0)[2].Pinned,"Reorder does not change pin state");
            order.SetSlots([99]);test(order.Rows[0].Pinned,"Invalid clip positions gracefully reset");
            var large=new History(Enumerable.Range(0,280).Select(x=>new Entry(x.ToString(),default)),true);
            test(large.Rows.Count==280,"No truncation on migration");
        }finally{root.Delete(true);}
    }
}
