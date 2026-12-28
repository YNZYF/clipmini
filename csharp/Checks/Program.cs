using System.Text.Json;
using Qingyan;
if(args.SequenceEqual(new[]{"--release-audit"})){await ReleaseAudit.Run(Console.WriteLine,CancellationToken.None);return;}
if(args.Length==1){
    var data=System.Text.Json.Nodes.JsonNode.Parse("""
    {"tasks":[{"id":"mytask","text":"月报","due":"2026-01-31","created":"2026-01-11","completed":""}],"notes":[],"pages":[]}
    """)!.AsObject();
    data.O("task_options")["mytask"]=Work.Options(new(),"","2026-01-31","18:01:12","15","高","每月","[x] 素材");
    Work.Toggle(data,"mytask","2026-01-31");
    File.WriteAllText(args[0],LocalArchive.Journal(data).ToJsonString());return;
}
if(args.Length==2){SyncTests.ExchangeTest(args[0],args[1]);return;}
if(args.Length==3){var result=Migration.Import(args[0],args[1],audit:true);Migration.Backup(result.Profile,args[2]);return;}
int count=0;
void Test(bool yes,string label){if(!yes)throw new Exception(label);Console.WriteLine($"PASS {++count:00} {label}");}
var h=new History();
DateTime now=new(2026,12,27,10,0,0,DateTimeKind.Utc);
foreach(string t in new[]{"  ","验证码 123456","OTP: 654321","PASSWORD=hidden","sk-abcdefghijklmn","api_key: test","Bearer abcdefghijklmnop","{\"encryption\":\"xxxx\"}",new string('e',64),new string('x',History.TextLimit+1)})
    Test(!h.Capture(t,now),"Filter "+count);
Test(h.Capture("主图 29 × 13\r\nChile",now),"Unicode multiline");
Test(!h.Capture(h.Rows[0].Text,now),"Dedupe");
Test(h.Capture("https://example.net/Chile",now),"URL");
Test(h.Search("主图 CHILE",0).Length==1,"AND search");
Test(h.Search("",2).Single().Link,"Links");
var item=h.Rows[1];
Test(h.Pin(item)&&h.Rows[0].Pinned,"Pin");
Test(!h.Capture(item.Text,now),"Do not duplicate pinned");
for(int i=0;i<230;i++) h.Capture("clip-"+i,now);
Test(h.Rows.Count==201&&h.Rows[0].Pinned&&h.Rows[1].Text=="clip-229","Limit excludes pinned");
Test(h.Pin(h.Rows[0])&&h.Rows.Count==200,"Unpin and cap");
Test(h.Remove(h.Rows[1],now)&&h.Undo(now.AddSeconds(7)),"Undo");
Test(!h.Undo(now),"Single use undo");
h.Remove(h.Rows[1],now);Test(!h.Undo(now.AddSeconds(9)),"Expired undo");
h.Remove(h.Rows[0],now);h.Capture(item.Text,now);
Test(!h.Undo(now)&&h.Rows.Count(x=>x.Text==item.Text)==1,"No duplicate on undo");
var mixed=new History([new("one",now,true),new("two",now,true),new("three",now),new("four",now),new("five",now)]);
mixed.SetSlots([1,3]);var before=mixed.Rows.ToArray();
Test(mixed.RemoveMany([before[0],before[1],before[4]],now)==3&&mixed.Rows.SequenceEqual(before[2..4]),"Batch deletion keeps custom slots");
Test(mixed.Undo(now)&&mixed.Rows.SequenceEqual(before)&&mixed.Restored==3,"Batch undo restores pinned and regular display order");
mixed.RemoveMany([before[0],before[2]],now);mixed.Capture("new",now);mixed.Capture(before[0].Text,now.AddSeconds(1));
Test(mixed.Undo(now)&&mixed.Restored==1&&mixed.Rows.Any(x=>x.Text=="new")&&mixed.Rows.Count(x=>x.Text==before[0].Text)==1,"Undo keeps new captures and skips duplicates");
mixed.RemoveMany(mixed.Rows.ToArray(),now);
Test(!mixed.Undo(now.AddSeconds(9))&&mixed.Rows.Count==0,"Expired batch is not restored");
var previous=new History(Enumerable.Range(0,200).Select(i=>new Entry("row"+i,now)));
previous.RemoveMany(previous.Rows.Take(2),now);previous.Capture("incoming",now);
Test(previous.Undo(now)&&previous.Restored==1&&previous.Rows.Count==200&&previous.Rows.First().Text=="incoming","Capacity does not evict fresh content on undo");
var s=new Snapshot(h.Rows.ToArray(),"待办\n准备素材",true,true,true);
var restored=JsonSerializer.Deserialize<Snapshot>(JsonSerializer.Serialize(s))!;
Test(restored.Draft==s.Draft&&restored.Items.SequenceEqual(s.Items)&&restored.Grid&&restored.Dark&&restored.Paused,"Round-trip");
Test(Delivery.Allowed(10,10,3,3,9,17,17,true),"Stable destination");
Test(!Delivery.Allowed(10,11,3,3,9,17,17,true),"Changed foreground");
Test(!Delivery.Allowed(10,10,3,4,9,17,17,true),"Changed process");
Test(!Delivery.Allowed(10,10,3,3,3,17,17,true),"Reject self");
Test(!Delivery.Allowed(0,0,3,3,9,17,17,true),"Missing window");
Test(!Delivery.Allowed(10,10,3,3,9,17,18,true),"Clipboard overwritten");
Test(!Delivery.Allowed(10,10,3,3,9,17,17,false),"Modifier down");
Test(Delivery.Chord(false)==(0x1d,0x2f,false)&&Delivery.Chord(true)==(0x2a,0x52,true),"Scan codes");
MigrationTests.Run(Test);
WorkTests.Run(Test);
WorkspaceTests.Run(Test);
ArchiveTests.Run(Test);
SyncTests.Run(Test);
await OnlineTests.Run(Test);
await InstallTests.Run(Test);
await UpdateTests.Run(Test);
Console.WriteLine($"ALL {count} PASSED");
