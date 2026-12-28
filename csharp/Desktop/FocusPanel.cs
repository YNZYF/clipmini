using System;
using System.Linq;
using System.Windows.Controls;
using System.Text.Json.Nodes;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Program
{
    internal FocusClock? FocusTimer;
    void RestoreFocus(){
        FocusTimer=null;
        if(Data!=null)try{var f=new FocusClock(Data);f.Load();FocusTimer=f;}catch{Message("专注计时未能恢复，原数据已保留");}
    }
    void TickFocus(){
        if(FocusTimer?.Current is not {} t)return;
        if(t.Left(FocusClock.Now)<=0){
            FocusTimer.Finish(FocusClock.Now);Message(t.Rest?"休息结束":"专注完成");System.Media.SystemSounds.Asterisk.Play();desk?.FocusUpdate(true);
        }else desk?.FocusUpdate(false);
    }
}
internal sealed partial class Studio
{
    TextBlock? focusLabel;
    internal void FocusUpdate(bool rebuild){
        if(focusLabel==null||section!="专注计时")return;
        if(rebuild){Reload();return;}
        if(app.FocusTimer?.Current is {} t){
            int seconds=(int)Math.Ceiling(t.Left(FocusClock.Now));
            focusLabel.Text=$"{seconds/60:00} : {seconds%60:00}    "+(t.Rest?"休息":"专注")+(t.Deadline==0?"  ·  已暂停":"");
        }
    }
    void FocusPage(){
        var p=Page();var f=app.FocusTimer??throw new InvalidOperationException("计时数据无法读取。");
        focusLabel=Label("准备开始",28);p.Children.Add(focusLabel);FocusUpdate(false);
        if(f.Current is {} current){
            p.Children.Add(Label(Work.Find(data,"tasks",current.Task).S("text","自由专注"),16));
            var line=Bar(p);
            line.Children.Add(Button(current.Deadline==0?"继续":"暂停",()=>{f.Toggle(FocusClock.Now);Reload();},true));
            line.Children.Add(Button("结束",()=>{f.Finish(FocusClock.Now);Reload();}));
        }else{
            var tasks=data.A("tasks").Where(x=>x.S("completed")=="").ToArray();
            var task=Choice(p,["自由专注",..tasks.Select(x=>x.S("text"))],"自由专注");
            task.SelectedIndex=Array.FindIndex(tasks,x=>x.S("id")==f.Link)+1;
            var form=Bar(p);
            var fields=new[]{"work","short","long","cycle","goal"};var names=new[]{"专注分钟","短休息","长休息","长休息周期","目标轮次"};
            var values=fields.Select((key,i)=>{var col=new StackPanel{Width=92,Margin=new System.Windows.Thickness(0,0,6,0)};form.Children.Add(col);return Field(col,names[i],f.Plan.S(key));}).ToArray();
            var autoRest=new CheckBox{Content="自动开始休息",IsChecked=f.Plan.B("autoRest")};
            var autoWork=new CheckBox{Content="自动开始下一轮",IsChecked=f.Plan.B("autoWork")};
            p.Children.Add(autoRest);p.Children.Add(autoWork);var bar=Bar(p);
            foreach(var (name,k) in new[]{("开始专注","work"),("短休息","short"),("长休息","long")})
                bar.Children.Add(Button(name,()=>{
                    var opts=f.Plan.DeepClone().AsObject();
                    for(int i=0;i<fields.Length;i++)opts[fields[i]]=int.Parse(values[i].Text);
                    opts["autoRest"]=autoRest.IsChecked==true;opts["autoWork"]=autoWork.IsChecked==true;
                    f.Begin(task.SelectedIndex==0?"":tasks[task.SelectedIndex-1].S("id"),k,opts,FocusClock.Now);Reload();
                },k=="work"));
        }
        p.Children.Add(Label("近七天",18));
        using var db=Db.Connect(read:true);using var q=Profile.Cmd(db,"SELECT day,sum(seconds),sum(rounds) FROM focus_stats WHERE day BETWEEN $p0 AND $p1 GROUP BY day ORDER BY day DESC",J.Day(DateTime.Today.AddDays(-6)),J.Now);using var rd=q.ExecuteReader();
        int rounds=0;
        while(rd.Read()){if(rd.GetString(0)==J.Now)rounds=rd.GetInt32(2);p.Children.Add(Label($"{rd.GetString(0)}        {rd.GetInt32(1)/60} 分钟     {rd.GetInt32(2)} 轮"));}
        status.Text=$"今日目标   {rounds} / {f.Plan.N("goal")} 轮";
    }
}
