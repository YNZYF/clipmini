using System.Text.Json.Nodes;
namespace Qingyan;
public sealed class TaskBatch(Profile profile)
{
    static readonly string[] Keys=["tasks","task_options","notes"];
    JsonObject? before,after;
    public void Apply(JsonObject expected,string[] ids,string action,string date){
        if(ids.Length==0||ids.Distinct().Count()!=ids.Length)throw new InvalidDataException("请选取不同的待办");
        if(action=="改期"&&J.Day(Work.Day(date))!=date)throw new InvalidDataException("请核对日期");
        if(action is not ("完成" or "重开" or "改期" or "记入今天" or "删除"))throw new InvalidDataException("未知操作");
        JsonObject? first=null,last=null;
        profile.Transaction(c=>{
            var data=new JsonObject();
            foreach(var key in Keys)if(Profile.One(c,"SELECT body FROM fields WHERE name=$p0",key) is string raw)data[key]=JsonNode.Parse(raw);
            first=data.DeepClone().AsObject();
            foreach(var id in ids){
                var row=Work.Find(data,"tasks",id)??throw new InvalidDataException("待办已移除");
                var options=data.O("task_options");
                if(!JsonNode.DeepEquals(row,Work.Find(expected,"tasks",id))||!JsonNode.DeepEquals(options[id]??new JsonObject(),expected.O("task_options")[id]??new JsonObject()))throw new InvalidDataException("待办或提醒已变化，请重新选择");
                switch(action){
                    case "完成":case "重开":
                        if((action=="完成")== (row.S("completed")==""))Work.Toggle(data,id,J.Now);
                        break;
                    case "改期":
                        if(row.S("due")==date)break;
                        row["due"]=date;var opt=options.O(id);opt.Remove("snooze_until");opt["delivered"]="";
                        if(opt.S("repeat")=="每月")opt["anchor"]=Work.Day(date).Day;
                        break;
                    case "记入今天":
                        if(!data.A("notes").Any(x=>x.S("date")==J.Now&&x.S("text")==row.S("text")))
                            data.A("notes").Add(new JsonObject{["id"]=J.Id(),["date"]=J.Now,["time"]=DateTime.Now.ToString("HH:mm:ss"),["text"]=row.S("text"),["tags"]=new JsonArray()});
                        break;
                    case "删除":
                        var backup=new JsonArray(row.DeepClone(),options[id]?.DeepClone()??new JsonObject());
                        Profile.Exec(c,"INSERT INTO recovery(stamp,page,day,kind,body) VALUES($p0,$p1,$p2,$p3,$p4)",DateTimeOffset.UtcNow.ToUnixTimeSeconds(),row.S("page"),row.S("due"),"已删除待办",backup.ToJsonString());
                        data.A("tasks").Remove(row);options.Remove(id);break;
                }
            }
            foreach(var key in Keys)if(!JsonNode.DeepEquals(first[key],data[key]))Profile.Set(c,key,data[key]);
            last=data;
        });
        before=first;after=last;
    }
    public void Undo(){
        if(before==null||after==null)throw new InvalidOperationException("没有可撤销的操作");
        profile.Change(Keys,d=>{
            foreach(var key in Keys){
                if(JsonNode.DeepEquals(before[key],after[key]))continue;
                if(!JsonNode.DeepEquals(d[key],after[key]))throw new InvalidDataException("内容已变化，未覆盖后续修改");
                if(before[key]!=null)d[key]=before[key]!.DeepClone();
                else if(key=="task_options")d[key]=new JsonObject();
            }
        });
        before=after=null;
    }
}
public static class Prompts
{
    public static void Save(Profile profile,string name,string body,IEnumerable<Model> models){
        name=name.Trim();body=body.Trim();
        if(name.Length is 0 or >36||body.Length is 0 or >600)throw new InvalidDataException("名称限 36 字，内容限 600 字");
        if(!History.Accept(name)||!History.Accept(body)||models.Any(m=>m.ContainsKey(name)||m.ContainsKey(body)))throw new InvalidDataException("请移除疑似密钥或敏感信息");
        profile.Change(["ai_prompts"],d=>{
            var rows=d.A("ai_prompts");
            var old=rows.OfType<JsonObject>().FirstOrDefault(x=>x.S("name")==name);
            if(old!=null)old["body"]=body;
            else{
                if(rows.Count>=50)throw new InvalidDataException("最多 50 条提示词");
                rows.Add(new JsonObject{["name"]=name,["body"]=body});
            }
        });
    }
    public static void Remove(Profile profile,JsonObject original){
        profile.Change(["ai_prompts"],d=>{
            var rows=d.A("ai_prompts");var row=rows.FirstOrDefault(x=>JsonNode.DeepEquals(x,original));
            if(row==null)throw new InvalidDataException("提示词已更改，请重新打开");
            rows.Remove(row);
        });
    }
}
