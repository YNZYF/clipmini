using Qingyan;
internal static class InstallTests
{
    public static async Task Run(Action<bool,string> test){
        var dir=Directory.CreateTempSubdirectory();
        try{
            var root=dir.FullName;string folder=Path.Combine(root,"安装 目录"),source=Path.Combine(root,"payload");
            File.WriteAllText(source,"v1");
            Task<string> Apply(Func<string,CancellationToken,Task>? trial=null,Action<string>? activate=null,CancellationToken token=default,string? hash=null)=>
                Deployment.Install(source,hash??J.HashFile(source),folder,trial??((_,_)=>Task.CompletedTask),activate??(_=>{}),token);
            async Task<bool> Reject(Task<string> job){try{await job;return false;}catch{return true;}}
            Directory.CreateDirectory(folder);var db=Path.Combine(folder,"clipmini-v3.sqlite");File.WriteAllText(db,"old");
            test(await Reject(Apply())&&File.ReadAllText(db)=="old","Refuse install into live profile directory");
            File.Delete(db);
            test(await Reject(Apply(hash:"wrong"))&&!Directory.EnumerateFileSystemEntries(folder).Any(),"Reject damaged payload before activation");
            test(await Reject(Apply((_,_)=>{File.WriteAllText(db,"created during probe");return Task.CompletedTask;}))&&File.ReadAllText(db)=="created during probe","Do not activate if profile appears in target during trial");File.Delete(db);
            var exe=await Apply();test(File.ReadAllText(exe)=="v1","Install into empty Unicode path");
            File.WriteAllText(source,"v2");var note=Path.Combine(folder,"用户的文档.txt");File.WriteAllText(note,"untouched");
            test(await Reject(Apply((_,_)=>throw new TimeoutException()))&&File.ReadAllText(exe)=="v1","Timeout before swap leaves current version usable");
            test(await Reject(Apply((path,_)=>{File.WriteAllText(path,"bad");return Task.CompletedTask;}))&&File.ReadAllText(exe)=="v1","Revalidate after trial");
            test(await Reject(Apply(activate:_=>throw new IOException()))&&File.ReadAllText(exe)=="v1","Failed activation rolls back program and receipt");
            test(await Reject(Apply(token:new CancellationToken(true)))&&File.ReadAllText(exe)=="v1","Cancelled installation preserves prior release");
            await Apply();var owned=Deployment.Owned(folder);
            test(File.ReadAllText(exe)=="v2"&&owned.Length==3&&File.ReadAllText(owned[0])=="v1","Upgrade retained old program for rollback");
            test(!owned.Contains(note)&&File.ReadAllText(note)=="untouched","Uninstall allowlist leaves unrelated files alone");
            File.WriteAllText(exe,"user change");test(await Reject(Apply())&&File.ReadAllText(exe)=="user change","Unexpected replacement blocks overwrite");
        }finally{dir.Delete(true);}
    }
}
