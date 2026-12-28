using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Text.Json.Nodes;
using System.Windows;
using System.Threading.Tasks;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    const string ClassicHash="f1cfb166f1a7c049d0ec4cc1ea77fce0f207c9775c9b69af2e47709000472d78";
    async void Classic(){
        if(app.Busy||app.Data==null)return;
        var dlg=new OpenFileDialog{Title="选择此前的 v3.0.42 体验包或程序",Filter="轻延 v3.0.42|*.zip;*.exe"};
        if(dlg.ShowDialog(this)!=true||!Confirm("复制当前已保存的数据到独立目录，以 v3.0.42 打开？\n将校验旧版文件，保留未加密备份，再退出轻延 4.0。旧版的修改只会留在独立目录，下次可在资料库中选择该目录重新导入。"))return;
        string path=dlg.FileName;var source=Db;
        try{
            if(!app.PrepareClassic())return;
            app.Busy=true;IsEnabled=false;status.Text="正在校验旧版程序与资料副本…";
            string root=Path.Combine(Vault.Folder,"ClassicCopies",DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+J.Id()[..8]);
            string exe=Path.Combine(root,"Qingyan-v3.0.42-Windows-x64.exe");
            string dir=Path.Combine(root,"Data");
            await Task.Run(()=>{
                Directory.CreateDirectory(root);
                using(var output=new FileStream(exe,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                    if(path.EndsWith(".zip",StringComparison.OrdinalIgnoreCase)){
                        using var zip=ZipFile.OpenRead(path);
                        var appEntry=zip.GetEntry(Path.GetFileName(exe));
                        if(appEntry?.Length!=78246909)throw new InvalidDataException("请选择原来的 v3.0.42 体验包");
                        using var data=appEntry.Open();data.CopyTo(output);
                    }else{
                        using var data=File.OpenRead(path);if(data.Length!=78246909)throw new InvalidDataException("不是已核对的旧版");data.CopyTo(output);
                    }
                }
                if(J.HashFile(exe)!=ClassicHash){File.Delete(exe);throw new InvalidDataException("旧版程序指纹不符，未启动");}
                string backup=Path.Combine(root,"original.qybackup");Migration.Backup(source,backup);
                Migration.Import(backup,dir);
            });
            app.Busy=false;IsEnabled=true;
            if(!Confirm("已生成独立副本。现在切换到经典版？\n"+dir))return;
            app.LaunchDigest=ClassicHash;app.LaunchAfterExit=new ProcessStartInfo(exe){WorkingDirectory=root,UseShellExecute=false,ArgumentList={"--data-dir",dir}};
            app.Quit();if(!app.Ending){app.LaunchAfterExit=null;app.LaunchDigest=null;}
        }catch(Exception e){Error(e);status.Text="未切换到旧版。";}
        finally{app.Busy=false;IsEnabled=true;}
    }
}
internal sealed partial class Program
{
    internal ProcessStartInfo? LaunchAfterExit;
    internal bool PrepareClassic(){
        if(maintaining||!CloseCards())return false;
        SaveNow();return true;
    }
    private int VerifyMigration(){
        var picker=new OpenFileDialog{Title="只读核验旧数据，不会切换正在使用的资料库",Filter="轻延数据|*.sqlite;*.json;*.json.bak;*.qybackup"};
        if(picker.ShowDialog()!=true)return 3;
        string root=Path.Combine(Vault.Folder,"Audit-"+J.Id());
        Directory.CreateDirectory(root);
        try{
            var a=Migration.Import(picker.FileName,Path.Combine(root,"first"));
            var backup=Path.Combine(root,"test.qybackup");
            Migration.Backup(a.Profile,backup);
            var b=Migration.Import(backup,Path.Combine(root,"second"));
            var d1=a.Profile.Pack();var d2=b.Profile.Pack();
            if(!JsonNode.DeepEquals(d1,d2)||a.Summary!=b.Summary)throw new InvalidDataException("往返核对未通过");
            Recovery.AuditAssets(a.Profile,b.Profile);
            string report=Path.Combine(Vault.Folder,"Audit-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".txt");
            File.WriteAllText(report,"轻延 · 迁移副本往返核验\n数据库字段与 11 类辅助表、二进制附件、笔记正文与排版已回读。笔记内部地址随目录调整。未替换当前资料。\n"+a.Summary);
            MessageBox.Show(a.Summary+"\n\n核验结果保存在\n"+report,"轻延");return 0;
        }catch(Exception ex){Error(ex);return 2;}
        finally{try{Directory.Delete(root,true);}catch{MessageBox.Show("核验临时副本未能自动清理，请妥善保管。\n"+root);}}
    }
}
