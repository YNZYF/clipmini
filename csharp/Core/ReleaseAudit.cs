namespace Qingyan;
public static class ReleaseAudit
{
    // Download only, never execute. Owned scratch directory, no state in the installation.
    public static async Task Run(Action<string> log,CancellationToken token){
        using var http=Download.Client();var source=new Download(http,TimeSpan.FromSeconds(25));
        var ver=new Version(0,0,0);
        var release=await source.Check(ver,token)??throw new InvalidDataException("未找到正式清单");
        if(!await source.Verified(release,ver,token))throw new InvalidDataException("清单不一致");
        log($"Verified GitHub release {release.Tag} bytes={release.Size} chunks={release.Parts.Length}");
        var dir=Directory.CreateTempSubdirectory("Qingyan-audit-");
        try{
            var path=Path.Combine(dir.FullName,"payload.bin");
            using var cut=CancellationTokenSource.CreateLinkedTokenSource(token);
            try{
                await source.Fetch(release,path,p=>{
                    if(p.State=="分段已核验")log($"Verified part {p.Index}, attempt {p.Attempt}");
                    if(p.Index==4&&p.State=="分段已核验"&&p.Verified<release.Size)cut.Cancel();
                },cut.Token);
            }catch(OperationCanceledException)when(cut.IsCancellationRequested&&!token.IsCancellationRequested){
                if(File.Exists(path))throw new InvalidDataException("取消后不应出现最终文件");
                log("Cancelled after four verified parts, resuming");
                await source.Fetch(release,path,p=>{
                    if(p.State=="分段已核验"||p.State=="换源重试")log($"{p.State} {p.Index} attempt {p.Attempt}");
                },token);
            }
            if(J.HashFile(path)!=release.Hash)throw new InvalidDataException("验收摘要不符");
            log("PASS SHA256 "+release.Hash);
        }finally{dir.Delete(true);}
    }
}
