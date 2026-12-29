using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;

internal sealed partial class Program
{
    // Only the copied, locally staged application enters this non-interactive probe.
    int Trial(){
        diagnostic=true;
        Startup+=(_,_)=>{
            int result=2;
            try{
                CheckReader.VerifyVault();
                var snap=store.Read();
                if(Data!=null){using var c=Data.Connect(read:true);Profile.CheckDb(c);}
                History=new(snap.Items,Data!=null);History.SetSlots(store.Slots);Draft=snap.Draft;Dark=snap.Dark;Grid=snap.Grid;
                ResetPrefs();
                // A WPF Window starts collapsed. Realize the HWND without taking focus or showing content.
                var window=new WindowView(this,false){ShowActivated=false,ShowInTaskbar=false,Opacity=0};
                window.Show();window.UpdateLayout();
                if(window.ActualWidth<300||window.ActualHeight<250)throw new InvalidDataException();
                window.Close();result=0;
            }catch{result=2;}
            finally{store.Release();Shutdown(result);}
        };
        return Run();
    }
    private static string SetupState=>Path.Combine(Vault.Folder,"installed.path");
    static string InstalledRoot(){
        if(File.Exists(SetupState))return File.ReadAllText(SetupState).Trim();
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","QingyanPreview");
    }
    static string Shortcut(bool desktop){
        var folder=Environment.GetFolderPath(desktop?Environment.SpecialFolder.DesktopDirectory:Environment.SpecialFolder.Programs);
        var legacy=Path.Combine(folder,"轻延 4 预览版.lnk");
        var current=Path.Combine(folder,"轻延 4.1.lnk");
        return File.Exists(legacy)&&!File.Exists(current)?legacy:current;
    }
    static void Link(string exe,bool desktop,bool remove=false){
        string path=Shortcut(desktop);
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell",true)!)!;
        if(File.Exists(path)){
            Migration.Plain(path);dynamic old=shell.CreateShortcut(path);
            if(!string.Equals((string)old.TargetPath,exe,StringComparison.OrdinalIgnoreCase)){
                if(remove)return;
                throw new InvalidDataException("同名快捷方式已指向其他程序，未覆盖");
            }
            if(remove)File.Delete(path);
            return;
        }
        if(remove)return;
        dynamic link=shell.CreateShortcut(path);
        link.TargetPath=exe;link.WorkingDirectory=Path.GetDirectoryName(exe);link.Description="轻延 4.1";
        link.Save();
    }
    static async Task TrialProgram(string file,CancellationToken ct){
        using var limit=CancellationTokenSource.CreateLinkedTokenSource(ct);
        limit.CancelAfter(TimeSpan.FromSeconds(60));
        using var child=Process.Start(new ProcessStartInfo(file){UseShellExecute=false,WorkingDirectory=Path.GetDirectoryName(file)!,ArgumentList={"--preview-health"}})??throw new IOException();
        try{await child.WaitForExitAsync(limit.Token);}
        catch(OperationCanceledException){
            if(!child.HasExited)child.Kill();
            await child.WaitForExitAsync();throw;
        }
        if(child.ExitCode!=0)throw new InvalidDataException("启动检查未通过，请确认轻延 4.1已退出且资料库可读。");
    }
    static void BackupBeforeInstall(){
        string folder=Path.Combine(Vault.Folder,"UpgradeBackups",DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+J.Id()[..6]);
        string encrypted=Path.Combine(Vault.Folder,"preview.dpapi");
        if(File.Exists(encrypted)){
            Directory.CreateDirectory(folder);
            var dest=Path.Combine(folder,"preview.dpapi");File.Copy(encrypted,dest);
            if(J.HashFile(encrypted)!=J.HashFile(dest))throw new IOException("文字快照校验失败");
        }
        string active=File.Exists(Vault.Marker)?File.ReadAllText(Vault.Marker).Trim():"";
        if(active=="")return;
        var p=Vault.At(active);Directory.CreateDirectory(folder);
        if(File.Exists(Path.Combine(p.Root,"clipmini-v3.lock")))throw new InvalidDataException("轻延资料库正在使用");
        Migration.Backup(p,Path.Combine(folder,"before-upgrade.qybackup"));
    }
    bool InUse(){
        if(!Mutex.TryOpenExisting(Instance+"Mutex",out var mutex))return false;
        mutex.Dispose();return true;
    }
    int InstallWizard(){
        using var gate=new Mutex(true,Instance+"Setup",out bool first);
        if(!first)return 3;
        diagnostic=true;
        try{
            Directory.CreateDirectory(Vault.Folder);
            var w=Dialog("安装与维护   ·   4.1.0",626,548);
            var p=Column(w);p.Children.Add(Label("轻延     /     4.1.0",23));
            p.Children.Add(Label("仅为当前 Windows 用户安装。不覆盖 3.x 程序，不需要预装 .NET。请先从托盘退出正在使用的轻延 4.1。"));
            var folder=Field(p,"安装目录",InstalledRoot());
            var actions=Bar(p);actions.Children.Add(Button("选择文件夹",()=>{
                var picker=new OpenFolderDialog{Title="选择一个空目录或已有的轻延 4 安装目录"};
                if(picker.ShowDialog(w)==true)folder.Text=picker.FolderName;
            }));
            var desktop=new CheckBox{Content="同时创建桌面快捷方式",VerticalAlignment=VerticalAlignment.Center,IsChecked=false};
            actions.Children.Add(desktop);
            p.Children.Add(Label("安装前将备份当前轻延 4.1的加密文字文件和所选资料库，完整备份包含未加密的记录与截图。程序复制后进行摘要、启动及数据库检查，通过后再切换版本。"));
            p.Children.Add(Label("首次迁移请在工作台选择旧数据库或备份。卸载程序会保留全部资料库和备份。"));
            var msg=Label("已准备就绪");p.Children.Add(msg);
            var indicator=new ProgressBar{Height=6,IsIndeterminate=false};p.Children.Add(indicator);
            var bar=Bar(p);CancellationTokenSource? source=null;
            async void RunSetup(){
                if(source!=null)return;
                if(InUse()){msg.Text="请先从托盘退出轻延 4.1，再点安装。";return;}
                string where=folder.Text.Trim();bool wantLink=desktop.IsChecked==true;
                source=new CancellationTokenSource();
                var ct=source.Token;
                try{
                    if(!Path.IsPathFullyQualified(where)||where.StartsWith(@"\\"))throw new InvalidDataException("请选择本机绝对路径");
                    where=Path.TrimEndingDirectorySeparator(Path.GetFullPath(where));
                    if(where.StartsWith(Vault.Folder+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new InvalidDataException("不能把程序装进用户资料库");
                    Deployment.Inspect(where);
                    if(File.Exists(SetupState)&&!string.Equals(InstalledRoot(),where,StringComparison.OrdinalIgnoreCase)&&File.Exists(Path.Combine(InstalledRoot(),Deployment.Exe)))throw new InvalidDataException("更换目录前请先卸载原轻延 4.1，用户资料将保留。");
                    folder.IsEnabled=actions.IsEnabled=bar.IsEnabled=false;indicator.IsIndeterminate=true;
                    msg.Text="正在核对升级备份…";
                    await Task.Run(BackupBeforeInstall,ct);
                    string sourcePath=Environment.ProcessPath!;
                    string digest=await Task.Run(()=>J.HashFile(sourcePath),ct);
                    msg.Text="复制程序并试启动，最长等待 60 秒…";
                    var exe=await Deployment.Install(sourcePath,digest,where,TrialProgram,path=>{
                        bool oldMenu=File.Exists(Shortcut(false)),oldDesk=File.Exists(Shortcut(true));
                        try{
                            Link(path,false);if(wantLink)Link(path,true);
                            J.Replace(SetupState,where);
                        }catch{
                            if(!oldMenu)Link(path,false,true);
                            if(!oldDesk&&wantLink)Link(path,true,true);
                            throw;
                        }
                    },ct);
                    msg.Text="安装完成。可从开始菜单打开轻延。";
                    if(Confirm("安装及启动检查通过，立即打开轻延？")){
                        Process.Start(new ProcessStartInfo(exe){WorkingDirectory=where,UseShellExecute=false,ArgumentList={"--welcome"}});
                        source.Dispose();source=null;w.Close();
                    }
                }catch(OperationCanceledException){msg.Text="已取消或试启动超时，原程序未替换。";}
                catch(Exception ex){msg.Text="未能完成全部步骤，请核对安装目录与启动状态。";Error(ex);}
                finally{indicator.IsIndeterminate=false;folder.IsEnabled=actions.IsEnabled=bar.IsEnabled=true;source?.Dispose();source=null;}
            }
            bar.Children.Add(Button("安装或升级",RunSetup,true));
            bar.Children.Add(Button("卸载此轻延 4.1",()=>{
                if(InUse())throw new InvalidDataException("请先退出轻延 4.1");
                string where=InstalledRoot(),exe=Path.Combine(where,Deployment.Exe);
                if(!File.Exists(SetupState)||!File.Exists(exe))throw new InvalidDataException("未找到由此向导安装的程序");
                var files=Deployment.Owned(where);
                if(!Confirm("卸载以下目录中已核对的程序和快捷方式？\n"+where+"\n记录、备份及其他文件将保留。"))return;
                Link(exe,false,true);Link(exe,true,true);
                using var run=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true);
                if((run?.GetValue("QingyanPrivatePreview4") as string)==("\""+exe+"\" --tray"))run?.DeleteValue("QingyanPrivatePreview4",false);
                foreach(string file in files)File.Delete(file);
                File.Delete(SetupState);
                if(!Directory.EnumerateFileSystemEntries(where).Any())Directory.Delete(where);
                msg.Text="程序已卸载，本机资料与备份均已保留。";
            }));
            p.Children.Add(Button("取消或关闭",()=>{if(source!=null)source.Cancel();else w.Close();}));
            w.Closing+=(_,e)=>{if(source!=null){source.Cancel();e.Cancel=true;}};
            w.ShowDialog();return 0;
        }finally{gate.ReleaseMutex();}
    }
}
