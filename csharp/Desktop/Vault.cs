using System;
using System.Linq;
using System.Text.Json.Nodes;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading.Tasks;
namespace Qingyan;

internal sealed class Vault
{
    internal static readonly string Folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Qingyan","Preview4-P1");
    private readonly string path=Path.Combine(Folder,"preview.dpapi");
    private readonly object gate=new();
    private (Snapshot snap,JsonObject tags,long resume)? pending;
    private Task? writer;
    private Entry[]? savedRows;
    private JsonObject? savedTags;
    public Action<bool>? Report;
    public volatile bool LastWriteOk=true;
    public static string Homes=>Path.Combine(Folder,"Workspaces");
    public static string Marker=>Path.Combine(Folder,"active.id");
    public Profile? Active{get;private set;}
    public JsonObject Tags=new();
    public JsonArray Rules=new();
    public long Resume;
    public int[] Slots=[];
    private FileStream? lease;
    public void Release(){Wait();lease?.Dispose();lease=null;}
    public static Profile At(string id){
        if(!Guid.TryParseExact(id,"N",out _))throw new InvalidDataException();
        Migration.Plain(Homes);
        var p=new Profile(Path.Combine(Homes,id));Migration.Plain(p.Root);Migration.Plain(p.DbFile);return p;
    }
    public Snapshot Open(string id,bool remember){
        Wait();
        if(Active!=null&&id==Path.GetFileName(Active.Root))throw new InvalidOperationException("资料库正在使用");
        Profile? next=null;FileStream? pendingLock=null;
        try{
            Snapshot snap;JsonObject data=new();
            if(id=="")snap=Private();
            else{
                next=At(id);
                string lockFile=Path.Combine(next.Root,"clipmini-v3.lock");Migration.Plain(lockFile);
                pendingLock=new FileStream(lockFile,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None,1,FileOptions.DeleteOnClose);
                data=next.Load();
                if(data["history"] is not JsonArray||data["pinned"] is not JsonArray||data["notes"] is not JsonArray||data["tasks"] is not JsonArray)throw new InvalidDataException();
                var p=data.O("preview4");
                var dates=p.O("dates");
                Entry Item(JsonNode? n,bool pin){
                    string text=n!.GetValue<string>();
                    DateTime.TryParse(dates.S(J.Hash(text)),null,System.Globalization.DateTimeStyles.RoundtripKind,out var dt);
                    return new(text,dt,pin);
                }
                snap=new(data.A("pinned").Select(x=>Item(x,true)).Concat(data.A("history").Select(x=>Item(x,false))).ToArray(),
                    p.S("draft"),p.B("dark")||p["dark"]==null&&data["floating"].S("appearance")=="深色",p.B("grid")||p["grid"]==null&&data["floating"].B("clip_grid"),data.B("capture_paused"));
            }
            var tags=data.O("clip_tags");var rules=data.A("clip_rules");
            var slots=(data["clip_slots"] as JsonArray??new JsonArray()).Select(x=>int.TryParse(x?.ToString(),out int n)?n:-1).ToArray();
            if(remember)J.Replace(Marker,id);
            Slots=slots;
            lease?.Dispose();lease=pendingLock;pendingLock=null;Active=next;
            data.Remove("clip_tags");data.Remove("clip_rules");
            savedRows=snap.Items;savedTags=tags.DeepClone().AsObject();
            Tags=tags;Rules=rules;long.TryParse(data.S("capture_resume"),out Resume);
            return snap;
        }finally{pendingLock?.Dispose();}
    }
    public Snapshot Read()=>Open(File.Exists(Marker)?File.ReadAllText(Marker).Trim():"",false);
    public string Labels(string text)=>Tags[text] is JsonArray a?Work.Text(a):"";
    public bool Allowed(string text){
        var tags=new List<string>();
        foreach(var r in Rules.OfType<JsonObject>())if(r.S("keyword")!=""&&text.Contains(r.S("keyword"),StringComparison.OrdinalIgnoreCase)){
            if(r.S("action")=="忽略")return false;
            tags.Add(r.S("tag"));
        }
        if(tags.Count>0&&Tags[text]==null)Tags[text]=Work.Tags(string.Join(",",tags));
        return true;
    }
    private Snapshot Private(){
        Directory.CreateDirectory(Folder);
        if(!File.Exists(path))return new([]);
        var plain=ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser);
        try{return JsonSerializer.Deserialize<Snapshot>(plain)??throw new InvalidDataException();}
        finally{CryptographicOperations.ZeroMemory(plain);}
    }
    public void Save(Snapshot data){
        lock(gate){
            pending=(data,Tags.DeepClone().AsObject(),Resume);
            if(writer==null)writer=Task.Run(Drain);
        }
    }
    private void Drain(){
        while(true){
            Snapshot current;JsonObject tags;long resume;
            lock(gate){
                if(pending==null){writer=null;return;}
                (current,tags,resume)=pending.Value;pending=null;
            }
            bool ok=false;
            try{
                if(Active is Profile active){
                    bool same=savedRows!=null&&current.Items.SequenceEqual(savedRows);
                    var valid=current.Items.Select(x=>x.Text).ToHashSet();
                    if(savedRows!=null)foreach(var old in savedRows)if(!valid.Contains(old.Text))tags.Remove(old.Text);
                    bool sameTags=JsonNode.DeepEquals(tags,savedTags);
                    active.Change(["preview4"],d=>{
                        var p=d.O("preview4");
                        p["draft"]=current.Draft;p["dark"]=current.Dark;p["grid"]=current.Grid;
                        if(!sameTags)d["clip_tags"]=tags.DeepClone();
                        d["capture_paused"]=current.Paused;d["capture_resume"]=resume;
                        if(same)return;
                        var dates=new JsonObject();p["dates"]=dates;
                        d["history"]=new JsonArray();d["pinned"]=new JsonArray();
                        foreach(var row in current.Items){
                            d.A(row.Pinned?"pinned":"history").Add(row.Text);
                            if(row.Created!=default)dates[J.Hash(row.Text)]=row.Created.ToString("O");
                        }
                        d["clip_slots"]=new JsonArray(current.Items.Select((x,i)=>x.Pinned?(JsonNode?)JsonValue.Create(i):null).Where(n=>n!=null).ToArray());
                    });
                    savedRows=current.Items;savedTags=tags;
                    ok=true;
                }else{
                byte[] raw=JsonSerializer.SerializeToUtf8Bytes(current);
                try{
                    var bytes=ProtectedData.Protect(raw,null,DataProtectionScope.CurrentUser);
                    string tmp=path+".tmp";
                    using(var stream=new FileStream(tmp,FileMode.Create,FileAccess.Write,FileShare.None)){
                        stream.Write(bytes);stream.Flush(true);
                    }
                    File.Move(tmp,path,true);ok=true;
                } finally{CryptographicOperations.ZeroMemory(raw);}
                }
            }catch(Exception){ /* Only signal status. Never log clipboard text. */ }
            LastWriteOk=ok;Report?.Invoke(ok);
        }
    }
    public void Wait(){Task? w;lock(gate)w=writer;w?.GetAwaiter().GetResult();}
}
