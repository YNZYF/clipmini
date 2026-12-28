using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Qingyan;

// Each undo frame stores only affected rows. A separate edit of an unrelated row
// or another page can survive. Changes to the same content invalidate the frame.
public sealed class PageHistory
{
    sealed record Revision(string Kind,string Page,string Day,JsonObject Before,JsonObject After,long Bytes);
    readonly List<Revision> frames=[];
    public static JsonObject Snapshot(JsonObject d,string kind){
        var result=new JsonObject();
        var pins=d["row_pins"] as JsonArray;
        var options=d["task_options"] as JsonObject;
        int index=0;
        foreach(var item in d.A(kind).OfType<JsonObject>()){
            string id=item.S("id");
            var state=new JsonObject{["item"]=item.DeepClone(),["pin"]=pins?.Any(x=>x?.ToString()==id)??false,["index"]=index++};
            if(kind=="tasks"&&options?[id]!=null)state["options"]=options[id]!.DeepClone();
            result[id]=state;
        }
        return result;
    }
    static bool Same(JsonNode? x,JsonNode? y)=>JsonNode.DeepEquals(x?["item"],y?["item"])&&JsonNode.DeepEquals(x?["options"],y?["options"])&&JsonNode.DeepEquals(x?["pin"],y?["pin"]);
    public void Push(string kind,JsonObject source,JsonObject before,JsonObject after){
        foreach(var id in before.Select(p=>p.Key).ToArray())
            if(Same(before[id],after[id])){before.Remove(id);after.Remove(id);}
        if(before.Count+after.Count==0)return;
        long size=2L*(before.ToJsonString().Length+after.ToJsonString().Length);
        frames.Add(new(kind,source.S("page"),source.S("date"),before,after,size));
        while(frames.Count>1&&(frames.Count>50||frames.Sum(x=>x.Bytes)>12*1024*1024))frames.RemoveAt(0);
    }
    public bool Undo(Profile p,string kind,string? page,string day){
        int k=frames.FindLastIndex(f=>f.Kind==kind&&(page==null||page==f.Page)&&(kind!="notes"||f.Day==day));
        if(k<0)return false;
        var f=frames[k];
        p.Change([kind,"task_options","row_pins"],d=>{
            var current=Snapshot(d,kind);
            var ids=f.Before.Select(x=>x.Key).Union(f.After.Select(x=>x.Key)).ToHashSet();
            if(ids.Any(id=>!Same(current[id],f.After[id])))throw new InvalidDataException("此前内容已被改动，未覆盖后续编辑。可从恢复中心取回副本。");
            var list=d.A(kind);var pins=d.A("row_pins");
            for(int i=list.Count-1;i>=0;i--)if(ids.Contains(list[i].S("id")))list.RemoveAt(i);
            for(int i=pins.Count-1;i>=0;i--)if(ids.Contains(pins[i]!.ToString()))pins.RemoveAt(i);
            if(kind=="tasks")foreach(string id in ids)d.O("task_options").Remove(id);
            foreach(var (id,value) in f.Before.OrderBy(kv=>kv.Value.N("index"))){
                list.Insert(Math.Min(value.N("index"),list.Count),value!["item"]!.DeepClone());
                if(value.B("pin"))pins.Add(id);
                if(kind=="tasks"&&value["options"]!=null)d.O("task_options")[id]=value["options"]!.DeepClone();
            }
        });
        frames.RemoveAt(k);return true;
    }
}
public static class Workspace
{
    public static IEnumerable<JsonObject> Sorted(JsonObject d,string kind){
        var pins=d.A("row_pins").Select(x=>x!.ToString()).ToHashSet();
        return d.A(kind).OfType<JsonObject>().OrderByDescending(x=>pins.Contains(x.S("id"))).ThenBy(x=>x.N("position",int.MaxValue))
            .ThenBy(x=>kind=="tasks"&&x.S("completed")!="").ThenBy(x=>kind=="tasks"?x.S("due")==""?"9999":x.S("due"):x.S("time"));
    }
    public static void Edit(Profile p,string kind,string id,Action<JsonObject,JsonObject> edit){
        if(kind is not ("notes" or "tasks"))throw new InvalidDataException();
        JsonObject? before=null,after=null,source=null;
        p.Change([kind,"task_options","row_pins"],d=>{
            source=Work.Find(d,kind,id)??throw new InvalidDataException("条目已移除");
            before=PageHistory.Snapshot(d,kind);edit(d,source);after=PageHistory.Snapshot(d,kind);
        });
        p.UndoLog.Push(kind,source!,before!,after!);
    }
    public static void Reorder(Profile p,string kind,string id,string? to){
        Edit(p,kind,id,(d,r)=>{
            var pins=d.A("row_pins");
            var pinned=pins.FirstOrDefault(x=>x!.ToString()==id);
            if(to==null){if(pinned!=null)pins.Remove(pinned);else pins.Add(id);return;}
            var page=Sorted(d,kind).Where(x=>x.S("page")==r.S("page")&&(kind=="tasks"||x.S("date")==r.S("date"))).ToList();
            var target=page.FindIndex(x=>x.S("id")==to);
            if(target<0)throw new InvalidDataException("只能在同一页面和日期内排序");
            if((pinned!=null)!=pins.Any(x=>x!.ToString()==to))throw new InvalidDataException("请在同一置顶分组内拖动");
            page.Remove(r);page.Insert(target,r);
            for(int i=0;i<page.Count;i++)page[i]["position"]=i;
        });
    }
    public static void MovePage(Profile profile,string id,string? target,string? space){
        profile.Change(["pages","page_spaces"],d=>{
            var pages=d.A("pages");var map=d.O("page_spaces");
            var r=Work.Find(d,"pages",id)??throw new InvalidDataException("页面已移除");
            if(target==null){
                if(string.IsNullOrWhiteSpace(space))map.Remove(id);
                else if(space.Length<=24&&space!="默认空间")map[id]=space;else throw new InvalidDataException("空间名称过长");
                return;
            }
            var dest=Work.Find(d,"pages",target)??throw new InvalidDataException("目标已移除");
            if(map.S(target)!=map.S(id))throw new InvalidDataException("请先调整页面所属的空间");
            int at=pages.IndexOf(dest);pages.Remove(r);pages.Insert(at,r);
        });
    }
    public static string ValidateAlias(JsonObject map,string id,string alias){
        alias=alias.Trim().TrimStart('/').ToLowerInvariant();
        if(alias!=""&&(!Regex.IsMatch(alias,@"\A[a-z][a-z0-9_-]{0,23}\z")||map.Any(x=>x.Key!=id&&string.Equals(x.Value?.ToString(),alias,StringComparison.OrdinalIgnoreCase))))
            throw new InvalidDataException("缩写已占用或格式不符。请以字母开头，最多 24 个字母、数字、下划线或短横线。");
        return alias;
    }
    public static string? Expand(JsonObject d,string prefix,bool multiline){
        var m=Regex.Match(prefix,@"(?:^|\s)/([a-zA-Z][a-zA-Z0-9_-]{0,23})\z");
        if(!m.Success)return null;
        string? key=d.O("snippet_aliases").FirstOrDefault(k=>string.Equals(k.Value?.ToString(),m.Groups[1].Value,StringComparison.OrdinalIgnoreCase)).Key;
        if(string.IsNullOrEmpty(key))return null;
        string value=Work.Find(d,"snippets",key).S("text");
        return value==""?null:multiline?value:value.ReplaceLineEndings(" ");
    }
    public static string[] Order(IEnumerable<string> all,JsonNode? saved,bool newFirst=false){
        var ids=all.Distinct().ToArray();
        var known=(saved as JsonArray??new()).Select(x=>x?.ToString()??"").Distinct().Intersect(ids).ToArray();
        return (newFirst?ids.Except(known).Concat(known):known.Concat(ids.Except(known))).ToArray();
    }
    public static (int imported,int missing) MigrateAlbum(Profile profile){
        var pending=new List<string>();int done=0;
        using(var c=profile.Connect(read:true))using(var cmd=Profile.Cmd(c,"SELECT source FROM album_import ORDER BY rowid DESC"))using(var rd=cmd.ExecuteReader())while(rd.Read())pending.Add(rd.GetString(0));
        foreach(var text in pending){
            if(profile.Image(text)==null)continue;
            new Work(profile).Collect(text);done++;
        }
        return(done,pending.Count-done);
    }
    public static (DateTime from,DateTime to,string[] terms) Query(string text,DateTime today){
        var a=DateTime.MinValue;var b=DateTime.MaxValue;
        var list=new List<string>();
        foreach(string word in text.Split((char[]?)null,StringSplitOptions.RemoveEmptyEntries)){
            switch(word){
                case "今天":a=b=today.Date;break;
                case "昨天":a=b=today.Date.AddDays(-1);break;
                case "明天":a=b=today.Date.AddDays(1);break;
                case "本周":case "上周":a=today.Date.AddDays(-((int)today.DayOfWeek+6)%7-(word=="上周"?7:0));b=a.AddDays(6);break;
                case "本月":a=new DateTime(today.Year,today.Month,1);b=a.AddMonths(1).AddDays(-1);break;
                default:list.Add(word);break;
            }
        }
        return(a,b,list.ToArray());
    }
}
