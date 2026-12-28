using Qingyan;
using System.Text.Json.Nodes;
using System.Security.Cryptography;
internal static class SyncTests
{
    public static void Run(Action<bool,string> test){
        var pair=new JsonObject{["url"]="https://demo.example.workers.dev/v1/notes",["token"]=new string('b',64),["encryption"]=new string('a',64)};
        var f=JsonNode.Parse("""{"notes":[{"id":"w","text":"草稿","tags":["中文"],"date":"2026-12-27","time":"12:12","private":1}],"history":["secret"],"tasks":[],"task_options":{"local":1}}""")!.AsObject();
        var payload=Sync.Seal(f,pair);var doc=Sync.Open(payload,pair);
        test(doc.Count==2&&doc.A("notes")[0]!["private"]==null,"Sync whitelist");
        test(payload!=Sync.Seal(f,pair),"Randomized authenticated envelope");
        var raw=Convert.FromBase64String(payload);raw[15]^=1;bool failed=false;
        try{Sync.Open(Convert.ToBase64String(raw),pair);}catch(CryptographicException){failed=true;}
        test(failed,"Damaged snapshot rejected");
        var state=Sync.Base(doc);var remote=doc.DeepClone().AsObject();remote.A("notes")[0]!["text"]="云端";
        var t=Sync.Merge(state,doc,remote);test(t.conflicts==0&&JsonNode.DeepEquals(t.data,remote),"Remote edit");
        doc.A("notes")[0]!["text"]="本地";
        t=Sync.Merge(state,doc,remote);test(t.conflicts==1&&t.data.A("notes").Count==2,"Preserve both concurrent edits");
        test(Sync.Merge(state,doc,t.data).data.A("notes").Count==2,"Retry conflict cannot duplicate");
        test(JsonNode.DeepEquals(Sync.Merge(state,doc,remote,(_,_,_)=>"local").data,doc),"Conflict choose this device");
        test(JsonNode.DeepEquals(Sync.Merge(state,doc,remote,(_,_,_)=>"cloud").data,remote),"Conflict choose cloud");
        var deleted=remote.DeepClone().AsObject();deleted.A("notes").Clear();
        test(Sync.Merge(state,doc,deleted,(_,_,_)=>"cloud").data.A("notes").Count==0&&Sync.Merge(state,doc,deleted).data.A("notes").Count==1,"Deletion versus edit needs explicit decision");
        test(Sync.SafeForAutomaticApply(doc,remote,remote)&&!Sync.SafeForAutomaticApply(doc,deleted,deleted),"Automatic sync cannot propagate deletion");
        bool stopped=false;try{Sync.Merge(state,doc,remote,(_,_,_)=>"cancel");}catch(OperationCanceledException){stopped=true;}
        test(stopped&&doc.A("notes")[0].S("text")=="本地","Cancel conflict without mutating input");
        pair["url"]="https://example.com/v1/notes";bool rejected=false;
        try{Sync.Pair(pair);}catch(InvalidDataException){rejected=true;}test(rejected,"Invalid pairing host refused");
    }
    public static void ExchangeTest(string src,string dest){
        var test=JsonNode.Parse(File.ReadAllText(src))!.AsObject();
        var pair=test.O("pair");var d=Sync.Open(test.S("payload"),pair);
        var merge=Sync.Merge(test.O("base"),test.O("local"),d);
        File.WriteAllText(dest,new JsonObject{["payload"]=Sync.Seal(merge.data,pair),["base"]=Sync.Base(merge.data),["conflicts"]=merge.conflicts}.ToJsonString());
    }
}
