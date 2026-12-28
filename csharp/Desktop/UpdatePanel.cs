using System;
using System.IO;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    async void CheckRelease(){
        if(app.Busy)return;
        if(app.Privacy is not ("local" or "sync")){status.Text="离线模式不连接更新服务。";return;}
        using var stop=new CancellationTokenSource();
        var dialog=Dialog("检查正式版",520,285);dialog.Owner=this;var panel=Column(dialog);
        var msg=Label("检查更新源…",16);panel.Children.Add(msg);
        void Log(string state){
            try{
                var root=Path.Combine(Vault.Folder,"Diagnostics");Migration.Plain(root);Directory.CreateDirectory(root);
                string path=Path.Combine(root,"update.log");Migration.Plain(path);
                if(File.Exists(path)&&new FileInfo(path).Length>262144)File.Delete(path);
                File.AppendAllText(path,DateTime.Now.ToString("s")+" "+state+Environment.NewLine);
            }catch(IOException){}catch(UnauthorizedAccessException){}catch(InvalidDataException){}
        }
        var bar=new ProgressBar{Height=9,Maximum=100};panel.Children.Add(bar);
        panel.Children.Add(Button("取消",()=>stop.Cancel()));dialog.Closing+=(_,_)=>stop.Cancel();
        try{
            app.Busy=true;dialog.Show();Log("check");
            using var client=Download.Client();var agent=new Download(client,TimeSpan.FromSeconds(20));
            var release=await agent.Check(new Version(4,1,0),stop.Token);
            if(release==null){status.Text="未发现高于 4.1.0 的正式版本。";return;}
            stop.Token.ThrowIfCancellationRequested();
            if(!Confirm($"找到 {release.Tag}  ·  {release.Size/1048576.0:F1} MiB\n下载并校验？安装前会向 GitHub 核对正式版本并再次询问。"))return;
            var cache=Path.Combine(Vault.Folder,"Downloads");Migration.Plain(cache);
            var folder=Path.Combine(cache,release.Tag);Migration.Plain(folder);Directory.CreateDirectory(folder);
            var path=Path.Combine(folder,release.Hash+".bin");Migration.Plain(path);
            var ticks=Stopwatch.StartNew();
            var progress=new Progress<Transfer>(t=>{
                if(!dialog.IsVisible)return;
                if(t.State!="下载中")Log($"{release.Tag} {t.State} segment={t.Index} verified={t.Verified} attempt={t.Attempt}");
                bar.Value=100.0*t.Received/release.Size;
                string via=t.Attempt==0?"本机":t.Attempt==2?"GitHub":"Cloudflare";
                msg.Text=$"{t.State}    {bar.Value:F1}%   ·   第 {t.Index} 段   ·   {via}\n已校验 {100.0*t.Verified/release.Size:F1}%   ·   尝试 {t.Attempt}   ·   已用 {ticks.Elapsed.TotalSeconds:F0} 秒";
            });
            if(File.Exists(path)&&await Task.Run(()=>J.HashFile(path),stop.Token)!=release.Hash)
                File.Move(path,path+"."+J.Id()+".corrupt");
            if(!File.Exists(path))await Task.Run(()=>agent.Fetch(release,path,((IProgress<Transfer>)progress).Report,stop.Token));
            stop.Token.ThrowIfCancellationRequested();msg.Text="正在对照 GitHub 正式版摘要…";
            if(!await agent.Verified(release,new Version(4,1,0),stop.Token)){
                Log("metadata conflict");status.Text="两个来源的版本、大小或摘要不一致，已停止安装。";return;
            }
            stop.Token.ThrowIfCancellationRequested();
            if(!Confirm($"已核对 {release.Tag}，现在退出轻延并打开升级向导？\n向导将在替换前备份和试启动。选择否可稍后再检查。")){
                status.Text="已校验并保留下载，尚未安装。";return;
            }
            var installer=Path.Combine(folder,"Qingyan-Setup-"+release.Tag+"-x64.exe");
            Migration.Plain(installer);
            if(!File.Exists(installer))File.Copy(path,installer);
            if(await Task.Run(()=>J.HashFile(installer),stop.Token)!=release.Hash)throw new InvalidDataException("安装载荷发生变化");
            stop.Token.ThrowIfCancellationRequested();app.SaveNow();
            app.LaunchDigest=release.Hash;
            app.LaunchAfterExit=new ProcessStartInfo(installer){UseShellExecute=false,WorkingDirectory=folder,ArgumentList={"--install"}};
            app.Busy=false;dialog.Close();app.Quit();
            if(!app.Ending){app.LaunchAfterExit=null;app.LaunchDigest=null;}
        }catch(OperationCanceledException){Log(stop.IsCancellationRequested?"cancel":"timeout");status.Text=stop.IsCancellationRequested?"下载已停止，已验证分段保留。":"网络超时。请再次检查更新，将复用已验证的分段。";}
        catch(Exception ex){Log(ex.GetType().Name);status.Text="检查或下载失败。可重新尝试。"+ex.GetType().Name;}
        finally{app.Busy=false;if(dialog.IsVisible)dialog.Close();}
    }
}
internal sealed partial class Program
{
    internal string? LaunchDigest;
    void Acknowledge(string[] args){
        if(!TrayOk||args.Length is not (2 or 3)||args[0]!="--clipmini-started"||!Regex.IsMatch(args[1],@"\A\.clipmini-update-[a-z0-9_]{8,32}\z"))return;
        try{
            var folder=Path.Combine(AppContext.BaseDirectory,args[1]);Migration.Plain(folder);
            var helper=Path.Combine(folder,Path.GetFileName(Environment.ProcessPath!));Migration.Plain(helper);
            if(!File.Exists(helper))return;
            SaveNow();
            using var stream=new FileStream(Path.Combine(folder,"ready"),FileMode.CreateNew,FileAccess.Write,FileShare.Read);
            if(args.Length==3)Message("已恢复到先前版本");
        }catch{Message("启动回执未写入，保留备份");}
    }
}
