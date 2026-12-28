using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace Qingyan;
public sealed record Release(string Tag,int Size,string Hash,string[] Parts)
{
    public const int Chunk=4194304,Limit=128*1024*1024;
    public const string Mirror="https://clipmini-updates.amberlynnlester058.workers.dev";
    public const string Github="https://github.com/YNZYF/clipmini/releases/download/";
    public string Cache=>".clipmini-parts-"+J.Hash($"{Tag}/{Size}/{Hash}");
    public static Release? Parse(JsonObject doc,Version current){
        if(doc.B("draft")||doc.B("prerelease"))return null;
        string tag=doc.S("tag_name");
        if(!Regex.IsMatch(tag,@"\Av\d{1,6}\.\d{1,6}\.\d{1,6}\z"))throw new InvalidDataException("版本号不正确");
        if(Version.Parse(tag[1..])<=current)return null;
        var exe=doc.A("assets").FirstOrDefault(x=>x.S("name")=="clipmini.exe"&&x.S("state")=="uploaded") as JsonObject??throw new InvalidDataException("正式版资源缺失");
        int size=exe["size"]!.GetValue<int>();string hash=exe.S("digest");
        var parts=exe.A("chunks").Select(x=>x!.GetValue<string>()).ToArray();
        if(exe.S("browser_download_url")!=Github+tag+"/clipmini.exe"||size is <=0 or >Limit||!Regex.IsMatch(hash,@"\Asha256:[a-f0-9]{64}\z")||
            parts.Length>0&&(parts.Length!=(size+Chunk-1)/Chunk||parts.Any(x=>!Regex.IsMatch(x,@"\A[a-f0-9]{64}\z"))))throw new InvalidDataException("更新清单未通过验证");
        return new(tag,size,hash[7..],parts);
    }
}
public sealed record Transfer(int Index,int Received,int Verified,int Attempt,string State);
public sealed class Download(HttpClient http,TimeSpan idle)
{
    public static HttpClient Client(){
        var c=new HttpClient(new HttpClientHandler{AllowAutoRedirect=false,UseCookies=false}){Timeout=TimeSpan.FromSeconds(25),MaxResponseContentBufferSize=1048576};
        c.DefaultRequestHeaders.UserAgent.ParseAdd("Clipmini-Windows-Updater");return c;
    }
    const string Official="https://api.github.com/repos/YNZYF/clipmini/releases/latest";
    async Task<Release?> ReadManifest(string url,Version current,CancellationToken token){
        var json=JsonNode.Parse(await http.GetByteArrayAsync(url,token))!.AsObject();
        return Release.Parse(json,current);
    }
    public async Task<Release?> Check(Version version,CancellationToken token){
        try{
            var mirror=await ReadManifest(Release.Mirror+"/latest",version,token);
            if(mirror!=null)return mirror;
        }catch(Exception)when(!token.IsCancellationRequested){}
        return await ReadManifest(Official,version,token);
    }
    public async Task<bool> Verified(Release release,Version version,CancellationToken token){
        var official=await ReadManifest(Official,version,token);
        return official!=null&&official.Tag==release.Tag&&official.Size==release.Size&&official.Hash==release.Hash;
    }
    async Task<HttpResponseMessage> Request(string url,int first,int last,CancellationToken token){
        for(int hop=0;hop<4;hop++){
            using var req=new HttpRequestMessage(HttpMethod.Get,url);req.Headers.Range=new RangeHeaderValue(first,last);
            req.Headers.AcceptEncoding.ParseAdd("identity");
            using var header=CancellationTokenSource.CreateLinkedTokenSource(token);header.CancelAfter(idle);
            var res=await http.SendAsync(req,HttpCompletionOption.ResponseHeadersRead,header.Token);
            if((int)res.StatusCode is <300 or >=400)return res;
            var to=res.Headers.Location;res.Dispose();
            if(url.StartsWith(Release.Mirror)||to==null||!to.IsAbsoluteUri||to.Scheme!="https"||!to.IsDefaultPort||to.UserInfo!=""||
                to.Host is not ("release-assets.githubusercontent.com" or "objects.githubusercontent.com" or "github.com" or "api.github.com"))
                throw new InvalidDataException("更新重定向无效");
            url=to.AbsoluteUri;
        }
        throw new InvalidDataException("重定向过多");
    }
    public async Task Fetch(Release rel,string destination,Action<Transfer> progress,CancellationToken cancel){
        using var overall=CancellationTokenSource.CreateLinkedTokenSource(cancel);
        overall.CancelAfter(TimeSpan.FromMinutes(12));
        try{await FetchOnce(rel,destination,progress,overall.Token);}
        catch(BadAssemblyException){
            progress(new(0,0,0,0,"整包摘要异常，清空分段后重试"));
            await FetchOnce(rel,destination,progress,overall.Token);
        }
    }
    sealed class BadAssemblyException():IOException("整包校验失败");
    async Task FetchOnce(Release rel,string destination,Action<Transfer> progress,CancellationToken cancel){
        string root=Path.GetDirectoryName(Path.GetFullPath(destination))!;Directory.CreateDirectory(root);
        if(File.Exists(destination))throw new IOException("目标文件已存在");
        using var total=CancellationTokenSource.CreateLinkedTokenSource(cancel);total.CancelAfter(TimeSpan.FromMinutes(12));var token=total.Token;
        Migration.Plain(root);var folder=Path.Combine(root,rel.Cache);Migration.Plain(folder);Directory.CreateDirectory(folder);
        string Part(int i)=>Path.Combine(folder,$"{i:000}.part");
        int Size(int index)=>Math.Min(Release.Chunk,rel.Size-index*Release.Chunk);
        bool Valid(byte[] bytes,int i){
            var sha=SHA256.HashData(bytes.AsSpan(32));
            return bytes.AsSpan(0,32).SequenceEqual(sha)&&(rel.Parts.Length==0||rel.Parts[i]==J.Hex(sha));
        }
        byte[]? Cached(int index){
            var file=Part(index);Migration.Plain(file);
            if(!File.Exists(file)||new FileInfo(file).Length!=32+Size(index))return null;
            var bytes=File.ReadAllBytes(file);return Valid(bytes,index)?bytes:null;
        }
        int count=(rel.Size+Release.Chunk-1)/Release.Chunk,verified=0;
        var missing=new List<int>();
        for(int i=0;i<count;i++){if(Cached(i)==null)missing.Add(i);else verified+=Size(i);}
        progress(new(0,verified,verified,0,"已校验缓存"));
        string tmp=destination+"."+J.Id()+".tmp";
        async Task Read(Stream input,Stream output,int size,int offset,int i,int attempt){
            byte[] buf=new byte[65536];int read=0;
            while(true){
                using var timeout=CancellationTokenSource.CreateLinkedTokenSource(token);timeout.CancelAfter(idle);
                int got=await input.ReadAsync(buf,timeout.Token).AsTask().WaitAsync(timeout.Token);
                if(got==0)break;
                if(read+got>size)throw new InvalidDataException("响应超长");
                await output.WriteAsync(buf.AsMemory(0,got),token);read+=got;
                progress(new(i+1,offset+read,verified,attempt,"下载中"));
            }
            if(read!=size)throw new EndOfStreamException();
        }
        void Complete(){
            if(new FileInfo(tmp).Length!=rel.Size||J.HashFile(tmp)!=rel.Hash)throw new InvalidDataException("整包校验失败");
            token.ThrowIfCancellationRequested();File.Move(tmp,destination);
            progress(new(count,rel.Size,rel.Size,0,"整包已核验"));
            for(int i=0;i<count;i++)try{File.Delete(Part(i));}catch(IOException){}
        }
        try{
            foreach(int i in missing){
                int first=i*Release.Chunk,n=Size(i),last=first+n-1;
                for(int a=1;a<=3;a++){
                    try{
                        string url=(a==2?Release.Github:Release.Mirror+"/")+rel.Tag+"/clipmini.exe";
                        using var res=await Request(url,first,last,token);
                        res.EnsureSuccessStatusCode();
                        var headers=res.Content.Headers;
                        if(headers.ContentEncoding.Any(x=>x!="identity"))throw new InvalidDataException("不支持的响应编码");
                        using var src=await res.Content.ReadAsStreamAsync(token);
                        if((int)res.StatusCode==200){
                            if(headers.ContentLength is long len&&len!=rel.Size)throw new InvalidDataException("整包长度有误");
                            using(var file=new FileStream(tmp,FileMode.Create,FileAccess.Write,FileShare.None)){
                                await Read(src,file,rel.Size,0,i,a);file.Flush(true);
                            }
                            Complete();return;
                        }
                        if((int)res.StatusCode!=206||headers.ContentRange?.ToString()!=$"bytes {first}-{last}/{rel.Size}"||headers.ContentLength is long length&&length!=n)throw new InvalidDataException("分段区间有误");
                        using var bytes=new MemoryStream(n+32);bytes.Position=32;
                        await Read(src,bytes,n,verified,i,a);
                        var piece=bytes.ToArray();SHA256.HashData(piece.AsSpan(32),piece.AsSpan(0,32));
                        if(!Valid(piece,i))throw new InvalidDataException("分段摘要不一致");
                        string staging=Part(i)+"."+J.Id()+".tmp";
                        try{await File.WriteAllBytesAsync(staging,piece,token);File.Move(staging,Part(i),true);}
                        finally{if(File.Exists(staging))File.Delete(staging);}
                        verified+=n;progress(new(i+1,verified,verified,a,"分段已核验"));break;
                    }catch(Exception e)when(a<3&&!token.IsCancellationRequested&&e is HttpRequestException or IOException or InvalidDataException or OperationCanceledException){
                        progress(new(i+1,verified,verified,a,"换源重试"));await Task.Delay(250*a,token);
                    }
                }
            }
            using(var output=new FileStream(tmp,FileMode.Create,FileAccess.Write,FileShare.None)){
                for(int i=0;i<count;i++){
                    var piece=Cached(i)??throw new InvalidDataException("缓存已变化");await output.WriteAsync(piece.AsMemory(32),token);
                }
                output.Flush(true);
            }
            if(J.HashFile(tmp)!=rel.Hash&&rel.Parts.Length==0){
                for(int i=0;i<count;i++)File.Delete(Part(i));
                throw new BadAssemblyException();
            }
            Complete();
        }finally{if(File.Exists(tmp))File.Delete(tmp);}
    }
}
