using System.Text.Json.Nodes;
namespace Qingyan;

// Installation only owns a single program file and the receipts it creates.
// A trial process must finish its read-only checks before the replacement is allowed.
public static class Deployment
{
    public const string Exe="Qingyan-Preview.exe", Receipt="qingyan-install.json";
    public static void Inspect(string folder){
        if(!Path.IsPathFullyQualified(folder)||Path.GetPathRoot(folder)==folder||folder.StartsWith(@"\\"))throw new InvalidDataException("请选择本机独立的程序目录");
        for(var d=new DirectoryInfo(folder);d!=null;d=d.Parent)Migration.Plain(d.FullName);
        if(!Directory.Exists(folder))return;
        if(new[]{"clipmini-v3.sqlite","clipmini.json","clipmini.exe","unins000.exe","clipmini-v3.lock"}.Any(s=>File.Exists(Path.Combine(folder,s))))
            throw new InvalidDataException("请选择独立的轻延安装目录，避开原程序和数据目录");
        if(!Directory.EnumerateFileSystemEntries(folder).Any())return;
        var path=Path.Combine(folder,Receipt);var exe=Path.Combine(folder,Exe);
        Migration.Plain(path);Migration.Plain(exe);
        if(!File.Exists(path)||!File.Exists(exe))throw new InvalidDataException("请选择空目录或由本安装向导创建的目录");
        var old=JsonNode.Parse(File.ReadAllBytes(path))!.AsObject();
        if(old.S("product")!="QingyanPreview4"||old.S("hash")!=J.HashFile(exe))throw new InvalidDataException("已安装程序已变化，取消覆盖");
    }
    public static async Task<string> Install(string source,string digest,string folder,Func<string,CancellationToken,Task> validate,Action<string> activate,CancellationToken token){
        folder=Path.TrimEndingDirectorySeparator(Path.GetFullPath(folder));Inspect(folder);
        string exe=Path.Combine(folder,Exe),receipt=Path.Combine(folder,Receipt);
        if(exe.Equals(Path.GetFullPath(source),StringComparison.OrdinalIgnoreCase))throw new InvalidDataException("请从独立安装包启动");
        Directory.CreateDirectory(folder);
        string? prior=File.Exists(receipt)?File.ReadAllText(receipt):null;
        string slot=J.Id(),tmp=Path.Combine(folder,".trial-"+slot+".exe"),backup=Path.Combine(folder,"previous-"+slot+".exe");
        bool swapped=false;
        try{
            token.ThrowIfCancellationRequested();
            using(var reader=File.OpenRead(source))using(var dest=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                await reader.CopyToAsync(dest,token);dest.Flush(true);
            }
            if(J.HashFile(tmp)!=digest)throw new InvalidDataException("复制后的程序与来源文件不一致");
            await validate(tmp,token);
            token.ThrowIfCancellationRequested();
            if(J.HashFile(tmp)!=digest)throw new InvalidDataException("核验期间程序发生变化");
            if(prior!=null){
                if(File.ReadAllText(receipt)!=prior)throw new IOException("安装状态已变化");
                Inspect(folder);
                File.Replace(tmp,exe,backup);
            }else{
                if(Directory.EnumerateFileSystemEntries(folder).Any(path=>path!=tmp))throw new IOException("目录已被其他安装程序占用");
                File.Move(tmp,exe);
            }
            swapped=true;
            if(J.HashFile(exe)!=digest)throw new InvalidDataException("目标程序校验失败");
            var history=prior==null?new JsonArray():JsonNode.Parse(prior)!.AsObject().A("previous").DeepClone().AsArray();
            if(prior!=null)history.Add(new JsonObject{["file"]=Path.GetFileName(backup),["hash"]=J.HashFile(backup)});
            J.Replace(receipt,new JsonObject{["product"]="QingyanPreview4",["hash"]=digest,["previous"]=history}.ToJsonString());
            activate(exe);
            return exe;
        }catch{
            if(swapped){
                if(!File.Exists(exe)||J.HashFile(exe)!=digest)throw new IOException("程序目录已被外部改动。未继续替换，已保留备份。");
                if(prior!=null){File.Replace(backup,exe,null);J.Replace(receipt,prior);}
                else{File.Delete(exe);File.Delete(receipt);}
            }
            throw;
        }finally{try{if(File.Exists(tmp))File.Delete(tmp);}catch(IOException){}}
    }
    public static string[] Owned(string folder){
        Inspect(folder);string receipt=Path.Combine(folder,Receipt);
        var d=JsonNode.Parse(File.ReadAllBytes(receipt))!.AsObject();
        var paths=new List<string>();
        foreach(var row in d.A("previous")){
            string file=row.S("file");
            if(!System.Text.RegularExpressions.Regex.IsMatch(file,@"\Aprevious-[a-f0-9]{32}\.exe\z"))throw new InvalidDataException("安装记录异常");
            var path=Path.Combine(folder,file);Migration.Plain(path);
            if(File.Exists(path)&&J.HashFile(path)==row.S("hash"))paths.Add(path);
        }
        paths.Add(Path.Combine(folder,Exe));paths.Add(receipt);
        return paths.ToArray();
    }
}
