using System.Text.Json.Nodes;
using System.Globalization;
using System.Text.RegularExpressions;
namespace Qingyan;
public static class LocalArchive
{
    public static JsonObject Journal(JsonObject data){
        var journal=Sync.Journal(data);
        foreach(var n in journal.A("notes"))Work.Day(n.S("date"));
        var options=new JsonObject();
        foreach(var (key,value) in data.O("task_options")){
            if(value is not JsonObject v)continue;
            var opt=new JsonObject{["priority"]=v.S("priority","普通"),["reminder"]=v.S("reminder"),["delivered"]=v.S("delivered")};
            if(v.N("lead_minutes")!=0)opt["lead_minutes"]=v.N("lead_minutes");
            if(v.S("snooze_until")!="")opt["snooze_until"]=v.S("snooze_until");
            if(v.S("repeat","不重复")!="不重复")opt["repeat"]=v.S("repeat");
            if(v.S("repeat")=="每月"&&v.N("anchor")>0)opt["anchor"]=v.N("anchor");
            if(v["checklist"] is JsonArray a&&a.Count>0)opt["checklist"]=a.DeepClone();
            options[key]=opt;
        }
        var snippets=new JsonArray();
        foreach(var s in data.A("snippets").OfType<JsonObject>()){
            snippets.Add(new JsonObject{["id"]=s.S("id"),["title"]=s.S("title"),["text"]=s.S("text"),["group"]=s.S("group")});
        }
        return new JsonObject{["format"]="lenny-backup-1",["journal"]=journal,["snippets"]=snippets,["task_options"]=options};
    }
    public static void Export(Profile profile,string file){
        string tmp=file+"."+J.Id()+".tmp";
        try{
            var doc=Journal(profile.Load());J.Replace(tmp,doc.ToJsonString());
            if(!JsonNode.DeepEquals(doc,JsonNode.Parse(File.ReadAllBytes(tmp))))throw new InvalidDataException("校验失败");
            File.Move(tmp,file);
        }finally{if(File.Exists(tmp))File.Delete(tmp);}
    }
    public static int Append(Profile profile,JsonObject doc){
        if(doc.S("format")!="lenny-backup-1")throw new InvalidDataException("仅支持记录备份 JSON");
        var incoming=Migration.Normalize(doc);
        if(!JsonNode.DeepEquals(doc,Journal(incoming)))throw new InvalidDataException("格式不完整，建议另建资料库导入");
        int count=0;
        profile.Change(["notes","tasks","pages","snippets","task_options"],d=>{
            foreach(string key in new[]{"pages","notes","tasks","snippets"}){
                var target=d.A(key);
                var ids=target.Select(x=>x.S("id")).ToHashSet();
                foreach(var r in incoming.A(key)){
                    string id=r.S("id");
                    if(id=="")throw new InvalidDataException("缺少编号");
                    if(!ids.Add(id))continue;
                    target.Add(r!.DeepClone());count++;
                    if(key=="tasks"&&incoming.O("task_options")[id] is {} option)d.O("task_options")[id]=option.DeepClone();
                }
            }
        });
        return count;
    }
    public static List<string> Expired(Profile profile,JsonObject fields,int days,DateTime now){
        var list=new List<string>();if(days is not (1 or 3 or 7 or 15 or 30 or 60 or 90))return list;
        var cutoff=now.AddDays(-days);
        var pins=fields.A("pinned").Select(x=>x!.ToString()).ToHashSet();
        using(var c=profile.Connect(read:true)){
            using var cmd=Profile.Cmd(c,"SELECT source FROM album_import");using var rd=cmd.ExecuteReader();while(rd.Read())pins.Add(rd.GetString(0));
        }
        foreach(var relative in profile.Assets().Where(s=>s.StartsWith("clipmini-v3-images/"))){
            var name=Path.GetFileName(relative);string text="[图片] "+name;
            if(pins.Contains(text)||!DateTime.TryParseExact(name[..15],"yyyyMMdd-HHmmss",CultureInfo.InvariantCulture,DateTimeStyles.None,out DateTime dt)||dt>cutoff)continue;
            var file=profile.Asset(relative);var info=new FileInfo(file);
            if(info.LastWriteTime>cutoff||info.Length<54||info.Length>uint.MaxValue)continue;
            using var f=File.OpenRead(file);using var rd=new BinaryReader(f);
            if(rd.ReadUInt16()!=0x4d42||rd.ReadUInt32()!=info.Length||rd.ReadUInt32()!=0||rd.ReadUInt32()!=54||rd.ReadUInt32()!=40)continue;
            int width=rd.ReadInt32(),height=rd.ReadInt32();int planes=rd.ReadUInt16(),bpp=rd.ReadUInt16();
            if(width<=0||width>100000||height==0||height is <-100000 or >100000||planes!=1||bpp is not (24 or 32)||rd.ReadInt32()!=0)continue;
            long expected=((long)width*bpp+31)/32*4*Math.Abs(height);
            if(expected==info.Length-54)list.Add(text);
        }
        return list;
    }
}
