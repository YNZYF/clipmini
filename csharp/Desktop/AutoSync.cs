using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Text.Json.Nodes;
using System.Windows;
namespace Qingyan;
internal sealed partial class Program
{
    CancellationTokenSource? syncRequest;
    DateTime nextSync;
    internal string SyncInfo="尚无本次运行记录";
    internal void CancelSync(){
        syncRequest?.Cancel();nextSync=DateTime.Now.AddSeconds(30);
        SyncInfo="等待下一次检查";
    }
    internal bool Syncing=>syncRequest!=null;
    void ManualRequired(string why){
        nextSync=DateTime.MaxValue;SyncInfo=why+"，请手动核对";Message(SyncInfo);
    }
    async void AutoSync(){
        if(diagnostic||Testing||ending||EditingSecret||Data is not Profile db||Busy||maintaining||Syncing||Privacy!="sync"||
           Prefs.B("p4_pause_sync")||Prefs.S("p4_auto_sync")==""||DateTime.Now<nextSync)return;
        nextSync=DateTime.Now.AddMinutes(5);
        try{
            syncRequest=new CancellationTokenSource(TimeSpan.FromSeconds(95));
            var ct=syncRequest.Token;
            var pairFile=Path.Combine(db.Root,"pair.bin");Migration.Plain(pairFile);var pair=Sync.Pair(Studio.Unwrap(File.ReadAllBytes(pairFile)).AsObject());
            string service=J.Hash(pair.S("url")+pair.S("encryption"));
            var d=db.Load("notes","tasks","pages","preview_sync");var prior=d.O("preview_sync");
            if(service!=Prefs.S("p4_auto_sync")||service!=prior.S("service")){ManualRequired("配对已改变");return;}
            bool Active()=>!ct.IsCancellationRequested&&!ending&&Data==db&&Privacy=="sync"&&!Busy&&!maintaining&&!Prefs.B("p4_pause_sync")&&service==Prefs.S("p4_auto_sync");
            var local=Sync.Journal(d);
            SyncInfo="正在检查配对版本";
            var remote=await Sync.Exchange(pair,null,ct);
            if(!Active())return;
            int rev=remote.N("rev",-1);
            if(rev<0||rev<prior.N("rev")){ManualRequired("云端版本回退");return;}
            var cloud=rev==0?new JsonObject{["notes"]=new JsonArray(),["tasks"]=new JsonArray()}:Sync.Open(remote.S("payload"),pair);
            var (merged,conflicts)=Sync.Merge(prior.O("base"),local,cloud);
            if(conflicts!=0||!Sync.SafeForAutomaticApply(local,cloud,merged)){ManualRequired("存在冲突或删除");return;}
            bool push=!JsonNode.DeepEquals(merged,cloud);
            if(push||!JsonNode.DeepEquals(merged,local)){
                SaveNow();
                var folder=Path.Combine(db.Root,"lenny-backups");Migration.Plain(folder);Directory.CreateDirectory(folder);
                string name=Path.Combine(folder,"before-auto-sync-"+J.Id()+".qybackup");
                await Task.Run(()=>Migration.Backup(db,name),ct);
                if(!Active()||!JsonNode.DeepEquals(local,Sync.Journal(db.Load("notes","tasks","pages"))))return;
                if(push){
                    var receipt=await Sync.Exchange(pair,new JsonObject{["rev"]=rev,["payload"]=Sync.Seal(merged,pair)},ct);
                    if(!Active())return;
                    if(receipt.N("rev",-1)!=rev+1){ManualRequired("未收到版本确认");return;}
                    rev++;
                }
                Sync.Apply(db,local,merged,service,rev);RefreshAlarms();
                if(desk?.IsVisible==true&&desk.IsEnabled)desk.Reload();
                foreach(string path in Directory.EnumerateFiles(folder,"before-auto-sync-*.qybackup")
                    .Where(f=>Guid.TryParseExact(Path.GetFileNameWithoutExtension(f)["before-auto-sync-".Length..],"N",out _))
                    .OrderByDescending(File.GetLastWriteTimeUtc).Skip(7)){
                    if(path!=name){Migration.Plain(path);File.Delete(path);}
                }
            }else if(prior.N("rev")!=rev)Sync.Apply(db,local,merged,service,rev);
            SyncInfo=$"上次确认 {DateTime.Now:HH:mm:ss} · 版本 {rev}";
        }catch(OperationCanceledException){SyncInfo="已停止或超时，请核对版本";}
        catch{SyncInfo="自动同步未确认，五分钟后重试";}
        finally{syncRequest?.Dispose();syncRequest=null;}
    }
}
