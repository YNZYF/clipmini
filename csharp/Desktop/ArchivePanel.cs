using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    void ArchivePanel(StackPanel p){
        if(app.Data==null)return;
        var d=Db.Load("image_cleanup","auto_archive");
        p.Children.Add(Button(app.Prefs.B("p4_clean_history")?"关闭恢复版本自动清理":"按旧版规则清理恢复版本",()=>{
            if(!app.Prefs.B("p4_clean_history")&&!Confirm("自动永久移除超过 30 天或最近 300 个版本之外的恢复记录？不影响当前正文。建议先生成完整备份。"))return;
            app.Preferences(x=>x["p4_clean_history"]=!x.B("p4_clean_history"));app.ScheduleMaintenance();Reload();
        }));
        var line=Bar(p);
        line.Children.Add(Button("导出记录 JSON",()=>{
            var file=new SaveFileDialog{Filter="记录备份|*.json",FileName="lenny-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".json"};
            if(file.ShowDialog(this)==true){LocalArchive.Export(Db,file.FileName);status.Text="记录备份已保存。";}
        }));
        line.Children.Add(Button("合并记录备份",()=>{
            var file=new OpenFileDialog{Filter="记录备份|*.json"};if(file.ShowDialog(this)!=true)return;
            var doc=JsonNode.Parse(File.ReadAllBytes(file.FileName))!.AsObject();
            if(!Confirm("仅追加当前资料库没有的记录、待办、页面和常用语。保留现有同编号条目。继续？"))return;
            int count=LocalArchive.Append(Db,doc);app.RefreshAlarms();status.Text="已追加 "+count+" 项。";
        }));
        line.Children.Add(Button(d.B("auto_archive")?"每日备份已开启":"开启每日备份",()=>{
            if(!d.B("auto_archive")&&!Confirm("每天在此副本的 lenny-backups 文件夹保存一份未加密完整备份，含历史和截图。仅保留最近七份自动备份。"))return;
            Db.Change(["auto_archive"],x=>x["auto_archive"]=!d.B("auto_archive"));app.ScheduleMaintenance();Reload();
        }));
        p.Children.Add(Label("普通图片保留时间   ·   只处理副本中可验证的 BMP，置顶、贴签和收藏独立保留。"));
        var opts=Bar(p);int[] values=[1,3,7,15,30,60,90,0];
        var labels=values.Select(n=>n==0?"不清理":n+" 天").ToArray();
        int current=d.O("image_cleanup").N("days",7);
        var days=Choice(opts,labels,current==0?"不清理":current+" 天");
        opts.Children.Add(Button("应用保留时间",()=>{
            int n=values[days.SelectedIndex];
            if(n!=0&&!Confirm("清理到期历史时，图片先移到本机副本的 expired 文件夹，不影响原有程序。继续？"))return;
            Db.Change(["image_cleanup"],x=>{x.O("image_cleanup")["days"]=n;x.O("image_cleanup")["preview_enabled"]=n!=0;});
            app.ScheduleMaintenance();Reload();
        }));
        opts.Children.Add(Label(d.O("image_cleanup").B("preview_enabled")?"已启用":"预览版需手动启用"));
    }
}
internal sealed partial class Program
{
    string lastRun="";
    bool maintaining;
    internal void ScheduleMaintenance()=>lastRun="";
    internal async void Maintain(){
        if(Data is not Profile db||maintaining||Busy||lastRun==db.Root+J.Now)return;
        maintaining=true;lastRun=db.Root+J.Now;
        try{
            var f=db.Load();var cleanup=f.O("image_cleanup");
            if(f.B("auto_archive")){
                var root=Path.Combine(db.Root,"lenny-backups");Migration.Plain(root);Directory.CreateDirectory(root);
                string path=Path.Combine(root,"Preview-auto-"+J.Now+".qybackup");
                if(!File.Exists(path)){
                    SaveNow();await Task.Run(()=>Migration.Backup(db,path));
                    foreach(var old in Directory.GetFiles(root,"Preview-auto-????-??-??.qybackup").OrderDescending().Skip(7)){
                        Migration.Plain(old);File.Delete(old);
                    }
                }
            }
            if(Data==db&&Prefs.B("p4_clean_history"))Recovery.Prune(db,DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            if(!cleanup.B("preview_enabled")||Data!=db)return;
            var assets=await Task.Run(()=>LocalArchive.Expired(db,f,cleanup.N("days",7),DateTime.Now));
            if(ending||Data!=db||Busy||assets.Count==0)return;
            var dir=Path.Combine(db.Root,"expired");Migration.Plain(dir);Directory.CreateDirectory(dir);
            int moved=0;
            try{foreach(var text in assets){
                if(History.Rows.Any(x=>x.Pinned&&x.Text==text)||db.Image(text) is not string path)continue;
                string dest=Path.Combine(dir,Path.GetFileName(path));if(File.Exists(dest))continue;
                File.Move(path,dest);moved++;
                History.Prune(text);store.Tags.Remove(text);
            }
            }finally{if(moved>0){Update();Message($"已移出 {moved} 张过期图片");}}
        }catch{Message("本机自动备份或图片整理未完成，请检查资料目录");}
        finally{maintaining=false;}
    }
}
