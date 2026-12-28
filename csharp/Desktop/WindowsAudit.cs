using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Text.Json.Nodes;
using System.Linq;
namespace Qingyan;
internal sealed partial class Program
{
    // This entry point is outside the application mutex. Each probe child must acquire it normally.
    static int RunAudit(){
        using var single=new Mutex(true,Instance+"Setup",out bool first);
        if(!first)return 3;
        try{return AuditSteps().GetAwaiter().GetResult();}finally{single.ReleaseMutex();}
    }
    static async Task<int> AuditSteps(){
        string folder=Path.Combine(Vault.Folder,"Reports");
        Directory.CreateDirectory(folder);
        string file=Path.Combine(folder,"Windows-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+J.Id()[..6]+".json");
        var result=new JsonObject{["platform"]=Environment.OSVersion.VersionString,["utc"]=DateTime.UtcNow.ToString("O"),["passed"]=false};
        string stage="初始化";var temp=Directory.CreateTempSubdirectory("Qingyan-test-");
        try{
            string src=Environment.ProcessPath!,digest=J.HashFile(src);
            result["sha256"]=digest;result["bytes"]=new FileInfo(src).Length;
            string target=Path.Combine(temp.FullName,"本机验收","安装升级");
            using var timeout=new CancellationTokenSource(TimeSpan.FromMinutes(4));
            stage="全新安装与试启动";
            var watch=Stopwatch.StartNew();
            var exe=await Deployment.Install(src,digest,target,TrialProgram,_=>{},timeout.Token);
            result["installAndProbeMs"]=watch.ElapsedMilliseconds;
            var receipt=Path.Combine(target,Deployment.Receipt);
            var prior=J.HashFile(receipt);
            string sample=Path.Combine(target,"保留文件.txt");File.WriteAllText(sample,"sample");
            stage="升级激活失败回滚";
            bool injected=false;
            try{
                await Deployment.Install(src,digest,target,TrialProgram,_=>{injected=true;throw new IOException("test");},timeout.Token);
            }catch(IOException)when(injected){}
            if(!injected||J.HashFile(exe)!=digest||J.HashFile(receipt)!=prior||File.ReadAllText(sample)!="sample")throw new InvalidDataException();
            result["rollbackVerified"]=true;
            stage="启动及窗口测试";
            var start=new ProcessStartInfo(exe){WorkingDirectory=target,UseShellExecute=false,ArgumentList={"--ui-check"}};
            using(var proc=Process.Start(start)??throw new IOException()){
                watch.Restart();
                try{await proc.WaitForExitAsync(timeout.Token);}
                catch(OperationCanceledException){if(!proc.HasExited)proc.Kill();await proc.WaitForExitAsync();throw;}
                result["uiSuiteMs"]=watch.ElapsedMilliseconds;result["uiExitCode"]=proc.ExitCode;
                if(proc.ExitCode!=0)throw new InvalidDataException();
            }
            stage="卸载清单";
            if(Deployment.Owned(target).Contains(sample))throw new InvalidDataException();
            result["unownedPreserved"]=true;result["passed"]=true;return 0;
        }catch(Exception e){result["stage"]=stage;result["errorType"]=e.GetType().Name;return 2;}
        finally{
            try{temp.Delete(true);}catch{result["cleanupFailed"]=true;}
            J.Replace(file,result.ToJsonString(new System.Text.Json.JsonSerializerOptions{WriteIndented=true}));
        }
    }
}
