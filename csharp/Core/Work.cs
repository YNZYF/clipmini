using System.Globalization;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;
namespace Qingyan;

public sealed record Alert(string Id,string Text,string Stamp);
public sealed class Work(Profile profile)
{
    public static DateTime Day(string s)=>DateTime.ParseExact(s,"yyyy-MM-dd",CultureInfo.InvariantCulture);
    public static JsonArray Tags(string s)=>new(s.Split([',','，'],StringSplitOptions.TrimEntries).Select(x=>x.TrimStart('#')).Where(x=>x!="").Distinct().Select(x=>(JsonNode?)JsonValue.Create(x)).ToArray());
    public static string Text(JsonArray a)=>string.Join("，",a.Select(x=>x?.ToString()));
    public static JsonObject? Find(JsonObject data,string key,string id)=>data.A(key).OfType<JsonObject>().FirstOrDefault(r=>r.S("id")==id);
    public static DateTime Next(DateTime start,DateTime done,string mode,int anchor=0){
        var from=start>done?start:done;
        if(mode=="每周")return start.AddDays(7*((from-start).Days/7+1));
        if(mode=="每月"){
            int day=anchor is >=1 and <=31?anchor:start.Day;
            var d=new DateTime(from.Year,from.Month,1);
            while(true){
                var next=d.AddDays(Math.Min(day,DateTime.DaysInMonth(d.Year,d.Month))-1);
                if(next>from)return next;
                d=d.AddMonths(1);
            }
        }
        if(mode is not ("每天" or "工作日"))throw new InvalidDataException("重复规则不正确");
        var tomorrow=from.AddDays(1);
        if(mode=="工作日")while(tomorrow.DayOfWeek is DayOfWeek.Sunday or DayOfWeek.Saturday)tomorrow=tomorrow.AddDays(1);
        return tomorrow;
    }
    public static string Stamp(JsonObject t,JsonObject opt){
        string clock=opt.S("reminder");
        if(t.S("completed")!=""||clock==""||t.S("due")=="")return "";
        if(opt.S("snooze_until")!="")return opt.S("snooze_until");
        if(!TimeOnly.TryParseExact(clock,["HH:mm","HH:mm:ss"],CultureInfo.InvariantCulture,DateTimeStyles.None,out var time))return "";
        return Day(t.S("due")).Add(time.ToTimeSpan()).AddMinutes(-opt.N("lead_minutes")).ToString(clock.Length==8?"yyyy-MM-ddTHH:mm:ss":"yyyy-MM-ddTHH:mm",CultureInfo.InvariantCulture);
    }
    public static IEnumerable<Alert> Alarms(JsonObject d){
        foreach(var t in d.A("tasks").OfType<JsonObject>()){
            var o=d.O("task_options").O(t.S("id"));
            string stamp;
            try{stamp=Stamp(t,o);}catch(FormatException){continue;}catch(ArgumentOutOfRangeException){continue;}
            if(stamp!=""&&stamp!=o.S("delivered"))yield return new(t.S("id"),t.S("text"),stamp);
        }
    }
    public void Acknowledge(Alert alert,int minutes=0){
        profile.Change(["tasks","task_options"],d=>{
            var t=Find(d,"tasks",alert.Id);var opt=d.O("task_options").O(alert.Id);
            if(t==null||Stamp(t,opt)!=alert.Stamp)throw new InvalidOperationException("此提醒已变化");
            if(minutes==0)opt["delivered"]=alert.Stamp;
            else{opt["delivered"]="";opt["snooze_until"]=DateTime.Now.AddMinutes(minutes).AddSeconds(1).ToString("yyyy-MM-ddTHH:mm:ss",CultureInfo.InvariantCulture);}
        });
    }
    static void Reset(JsonObject o){o.Remove("snooze_until");o["delivered"]="";}
    public static void Toggle(JsonObject d,string id,string date){
        var t=Find(d,"tasks",id)??throw new InvalidDataException("待办已被删除");
        var opts=d.O("task_options");var o=opts.O(id);
        bool done=t.S("completed")=="";
        t["completed"]=done?date:"";Reset(o);
        var rule=o.S("repeat","不重复");string uid=J.Named("lenny-repeat:"+id);
        if(!done||rule=="不重复"||t.S("due")==""||Find(d,"tasks",uid)!=null)return;
        var first=Day(t.S("due"));int anchor=o.N("anchor");if(anchor==0)anchor=first.Day;
        var next=t.DeepClone().AsObject();next.Remove("position");next["id"]=uid;
        next["completed"]="";next["created"]=date;next["due"]=J.Day(Next(first,Day(date),rule,anchor));
        var copy=o.DeepClone().AsObject();
        if(rule=="每月")copy["anchor"]=anchor;
        foreach(var item in copy.A("checklist").OfType<JsonObject>())item["done"]=false;
        opts[uid]=copy;d.A("tasks").Add(next);
    }
    public void Toggle(string id)=>Workspace.Edit(profile,"tasks",id,(d,_)=>Toggle(d,id,J.Now));
    public static JsonObject Options(JsonObject old,string oldDate,string due,string time,string lead,string priority,string repeat,string children){
        if(due!="")Day(due);
        if(time!=""&&!TimeOnly.TryParseExact(time,["HH:mm","HH:mm:ss"],CultureInfo.InvariantCulture,DateTimeStyles.None,out _))throw new InvalidDataException("时间格式为 09:30 或 09:30:05");
        if(!int.TryParse(lead,out int minutes)||minutes is <0 or >43200)throw new InvalidDataException("提前分钟数须为 0 到 43200");
        if((time!=""||repeat!="不重复")&&due=="")throw new InvalidDataException("请选定日期");
        var n=old.DeepClone().AsObject();
        if(oldDate!=due||old.S("reminder")!=time||old.N("lead_minutes")!=minutes)Reset(n);
        n["reminder"]=time;n["priority"]=priority;n["delivered"]??="";n["lead_minutes"]=minutes;
        n["repeat"]=repeat;
        if(repeat!="每月")n.Remove("anchor");
        else if(oldDate!=due||n.N("anchor")==0)n["anchor"]=Day(due).Day;
        var list=new JsonArray();var prev=old.A("checklist").OfType<JsonObject>().ToList();
        foreach(string line in children.Split('\n',StringSplitOptions.TrimEntries|StringSplitOptions.RemoveEmptyEntries)){
            bool done=line.StartsWith("[x]",StringComparison.OrdinalIgnoreCase)||line.StartsWith('✓');
            string text=Regex.Replace(line,@"^(\[[xX ]\]|✓)\s*","").Trim();
            if(text==""||list.Count>=100)throw new InvalidDataException("子任务需要正文，最多 100 项");
            var row=prev.FirstOrDefault(x=>x.S("text")==text);
            if(row!=null)prev.Remove(row);
            var child=row?.DeepClone().AsObject()??new JsonObject{["id"]=J.Id()};
            child["text"]=text;child["done"]=done;list.Add(child);
        }
        n["checklist"]=list;return n;
    }
    public static (DateTime day,string clock)? ParseTime(string text,DateTime now){
        var m=Regex.Match(text,@"(\d{1,5})\s*分钟后");
        if(m.Success){var t=now.AddMinutes(int.Parse(m.Groups[1].Value));return(t.Date,t.ToString("HH:mm:ss"));}
        m=Regex.Match(text,@"(今天|明天|后天)?\s*(早上|上午|中午|下午|晚上)?\s*([零一二两三四五六七八九十\d]{1,3})[点时:：](半|\d{1,2})?");
        int offset=text.Contains("后天")?2:text.Contains("明天")?1:0;
        if(!m.Success)return offset!=0||text.Contains("今天")?(now.Date.AddDays(offset),""):null;
        string h=m.Groups[3].Value.Replace('两','二');
        int hour=int.TryParse(h,out var x)?x:Array.IndexOf(new[]{"零","一","二","三","四","五","六","七","八","九","十","十一","十二"},h);
        if(hour is <0 or >23)return null;
        if(m.Groups[2].Value is "下午" or "晚上" or "中午"&&hour<12)hour+=12;
        string part=m.Groups[4].Value;int minute=part=="半"?30:part==""?0:int.Parse(part);
        return minute<60?(now.Date.AddDays(offset),$"{hour:00}:{minute:00}"):null;
    }
    public void Write(string key,JsonObject row,JsonObject? opt=null,bool delete=false,JsonObject? expected=null,string? alias=null){
        if(key is not ("notes" or "pages" or "tasks" or "snippets"))throw new ArgumentException();
        var id=row.S("id");
        if(id==""||(!delete&&string.IsNullOrWhiteSpace(row.S(key=="pages"?"title":"text"))))throw new InvalidDataException("请填写内容");
        JsonObject? before=null,after=null;
        profile.Transaction(c=>{
            var d=new JsonObject();
            foreach(var k in new[]{key,"task_options","row_pins","snippet_aliases"})if(Profile.One(c,"SELECT body FROM fields WHERE name=$p0",k) is string raw)d[k]=JsonNode.Parse(raw);
            if(key is "notes" or "tasks")before=PageHistory.Snapshot(d,key);
           var list=d.A(key);var old=Find(d,key,id);
            if(!JsonNode.DeepEquals(old,expected))throw new InvalidDataException("内容已变化，请重新打开");
            if(old!=null&&key is "notes" or "tasks"){
                bool task=key=="tasks";var copy=task?new JsonArray(old.DeepClone(),d.O("task_options").O(id).DeepClone()):
                    new JsonArray(list.Where(x=>x.S("page")==old.S("page")&&x.S("date")==old.S("date")).Select(x=>x!.DeepClone()).ToArray());
                Profile.Exec(c,"INSERT INTO recovery(stamp,page,day,kind,body) VALUES($p0,$p1,$p2,$p3,$p4)",DateTimeOffset.UtcNow.ToUnixTimeSeconds(),old.S("page"),old.S(task?"due":"date"),task?(delete?"已删除待办":"待办版本"):"记录版本",copy.ToJsonString());
            }
            if(delete){if(old==null)throw new InvalidOperationException();list.Remove(old);}
            else if(old==null)list.Add(row.DeepClone());else list[list.IndexOf(old)]=row.DeepClone();
            if(key=="tasks"){
                if(delete)d.O("task_options").Remove(id);else if(opt!=null)d.O("task_options")[id]=opt.DeepClone();
                Profile.Set(c,"task_options",d["task_options"]);
            }
            if(key=="snippets"&&(alias!=null||delete)){
                var aliases=d.O("snippet_aliases");
                string value=Workspace.ValidateAlias(aliases,id,alias??"");
                if(delete||value=="")aliases.Remove(id);else aliases[id]=value;
                Profile.Set(c,"snippet_aliases",aliases);
            }
            if(before!=null){
                if(delete&&d["row_pins"] is JsonArray pins){
                    for(int j=pins.Count-1;j>=0;j--)if(pins[j]?.ToString()==id)pins.RemoveAt(j);
                    Profile.Set(c,"row_pins",pins);
                }
                after=PageHistory.Snapshot(d,key);
            }
            Profile.Set(c,key,list);
        });
        if(before!=null)profile.UndoLog.Push(key,row,before,after!);
    }
    public void Collect(string value){
        bool pic=value.StartsWith("[图片] ");string uid=J.Id();
        string? target=null;string fingerprint;
        if(pic){
            string source=profile.Image(value)??throw new IOException("未找到源图");
            var stat=new FileInfo(source);
            fingerprint=$"image:{stat.Name}:{stat.Length}:{(stat.LastWriteTimeUtc.Ticks-DateTime.UnixEpoch.Ticks)*100}";
            target=profile.Asset("clipmini-memory/"+uid+".bmp");Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            File.Copy(source,target);
            try{
                if(J.HashFile(source)!=J.HashFile(target))throw new IOException("图片副本与原图不一致");
            }catch{File.Delete(target);throw;}
        }else fingerprint="text:"+J.Hash(value);
        try{
            profile.Transaction(c=>{
                Profile.Exec(c,"INSERT OR IGNORE INTO memory_entries VALUES($p0,$p1,$p2,$p3,$p4)",uid,value,pic?1:0,DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"),fingerprint);
                if(pic)Profile.Exec(c,"DELETE FROM album_import WHERE source=$p0",value);
                if(Profile.One(c,"SELECT uid FROM memory_entries WHERE fingerprint=$p0",fingerprint)?.ToString()!=uid&&target!=null)File.Delete(target);
            });
        }catch{if(target!=null)File.Delete(target);throw;}
    }
    public static string Report(JsonObject d,string from,string to,string filter="全部"){
        var lines=new List<string>();var seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        bool In(string day)=>string.CompareOrdinal(day,from)>=0&&string.CompareOrdinal(day,to)<=0;
        if(filter is "全部" or "记录")foreach(var r in d.A("notes").Where(x=>In(x.S("date"))).OrderBy(x=>x.S("date")+x.S("time"))){
            lines.Add($"{r.S("date")}  {r.S("time")}   {r.S("text")}");seen.Add(Regex.Replace(r.S("text"),@"\s+"," ").Trim());
        }
        if(filter is "全部" or "已完成")foreach(var r in d.A("tasks").Where(x=>In(x.S("completed"))).OrderBy(x=>x.S("completed")))
            if(seen.Add(Regex.Replace(r.S("text"),@"\s+"," ").Trim()))lines.Add($"{r.S("completed")}  已完成   {r.S("text")}");
        if(filter is "全部" or "到期待办")foreach(var r in d.A("tasks").Where(x=>x.S("completed")==""&&In(x.S("due"))).OrderBy(x=>x.S("due")))
            lines.Add($"{r.S("due")}  待处理   {r.S("text")}");
        return string.Join(Environment.NewLine,lines.OrderBy(line=>line[..10],StringComparer.Ordinal));
    }
}
