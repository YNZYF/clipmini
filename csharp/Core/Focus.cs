using System.Text.Json.Nodes;
namespace Qingyan;
public sealed record TimerRow(string Task,int Duration,double Remaining,double Deadline,bool Rest){
    public double Left(double time)=>Math.Clamp(Deadline>0?Deadline-time:Remaining,0,Duration);
}
public sealed class FocusClock(Profile profile)
{
    public TimerRow? Current{get;private set;}
    public JsonObject Plan{get;private set;}=JsonNode.Parse("""{"work":25,"short":5,"long":20,"cycle":4,"goal":8,"autoRest":true,"autoWork":false}""")!.AsObject();
    public int Sequence{get;private set;}
    public string Phase{get;private set;}="idle";
    public string Link{get;private set;}="";
    public static double Now=>DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000.0;
    public void Load(){
        using var c=profile.Connect(read:true);
        using(var q=Profile.Cmd(c,"SELECT * FROM focus_plan WHERE id=1"))using(var r=q.ExecuteReader())if(r.Read()){
            foreach(var kv in JsonNode.Parse(r.GetString(1))!.AsObject())Plan[kv.Key]=kv.Value?.DeepClone();
            Sequence=r.GetInt32(2);Link=r.GetString(3);Phase=r.GetString(4);
        }
        using(var q=Profile.Cmd(c,"SELECT * FROM focus_clock WHERE id=1"))using(var r=q.ExecuteReader())
            Current=r.Read()?new(r.GetString(1),r.GetInt32(2),r.GetDouble(3),r.GetDouble(4),r.GetBoolean(5)):null;
        if(Current?.Duration is <1 or >86400)throw new InvalidDataException("专注计时异常");
    }
    void Save(TimerRow? next,string phase,int seq,string task,JsonObject settings,double now,int elapsed=0,bool complete=false){
        profile.Transaction(c=>{
            Profile.Exec(c,"DELETE FROM focus_clock WHERE id=1");
            if(next!=null)Profile.Exec(c,"INSERT INTO focus_clock VALUES(1,$p0,$p1,$p2,$p3,$p4)",next.Task,next.Duration,next.Remaining,next.Deadline,next.Rest?1:0);
            Profile.Exec(c,"INSERT OR REPLACE INTO focus_plan VALUES(1,$p0,$p1,$p2,$p3)",settings.ToJsonString(),seq,task,phase);
            if(elapsed>0)Profile.Exec(c,"INSERT INTO focus_stats VALUES($p0,$p1,$p2,$p3) ON CONFLICT(day,task) DO UPDATE SET seconds=seconds+excluded.seconds,rounds=rounds+excluded.rounds",
                J.Day(DateTimeOffset.FromUnixTimeSeconds((long)now).LocalDateTime),task,elapsed,complete?1:0);
        });
        Current=next;Phase=phase;Sequence=seq;Link=task;Plan=settings;
    }
    public void Begin(string task,string phase,JsonObject settings,double now){
        if(Current!=null||phase is not ("work" or "short" or "long"))throw new InvalidOperationException();
        if(new[]{"work","short","long","cycle","goal"}.Any(k=>settings.N(k) is <1 or >120))throw new InvalidDataException("分钟、周期和目标须为 1 至 120");
        int length=settings.N(phase)*60;
        Save(new(task,length,length,now+length,phase!="work"),phase,task==Link?Sequence:0,task,settings,now);
    }
    public void Toggle(double now){
        if(Current is not {} t)return;
        if(t.Left(now)<=0){Finish(now);return;}
        Save(t with{Remaining=t.Left(now),Deadline=t.Deadline>0?0:now+t.Left(now)},Phase,Sequence,t.Task,Plan,now);
    }
    public void Finish(double now){
        if(Current is not {} t)return;
        bool done=t.Left(now)<=0;
        int elapsed=t.Rest?0:t.Duration-(int)Math.Ceiling(t.Left(now));int seq=Sequence;string phase="idle";TimerRow? next=null;
        if(Phase is "work" or "short" or "long"){
            if(done&&!t.Rest)seq++;
            if(t.Rest&&Phase=="long")seq=0;
            bool valid=t.Task==""||Work.Find(profile.Load(),"tasks",t.Task) is {} task&&task.S("completed")=="";
            if(done&&valid){
                phase=t.Rest?"work":seq>=Plan.N("cycle")?"long":"short";
                if(Plan.B(t.Rest?"autoWork":"autoRest")&&t.Deadline>0&&now-t.Deadline is >=0 and <60&&Plan.N(phase) is >=1 and <=120){
                    int length=Plan.N(phase)*60;next=new(t.Task,length,length,now+length,!t.Rest);
                }else phase="ready_"+phase;
            }else if(t.Rest&&valid)phase="ready_work";
        }
        Save(next,phase,seq,t.Task,Plan,done&&t.Deadline>0?t.Deadline:now,elapsed,done);
    }
}
