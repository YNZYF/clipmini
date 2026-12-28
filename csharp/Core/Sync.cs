using System.IO.Compression;
using System.Text.Json.Nodes;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Net.Http.Headers;
using System.Text;

namespace Qingyan;
public static class Sync
{
    static readonly string[] Kinds=["notes","tasks","pages"];
    const int Maximum=32*1024*1024;
    static ReadOnlySpan<byte> Aad=>"clipmini/journal/v1"u8;
    public static JsonObject Pair(JsonObject source){
        if(!Regex.IsMatch(source.S("url"),@"\Ahttps://[a-z0-9.-]+\.workers\.dev/v1/notes\z")||
            !new[]{"token","encryption"}.All(k=>Regex.IsMatch(source.S(k),@"\A[a-f0-9]{64}\z")))throw new InvalidDataException("配对文件格式不正确");
        return new(){["url"]=source.S("url"),["token"]=source.S("token"),["encryption"]=source.S("encryption")};
    }
    public static JsonObject Journal(JsonObject input){
        var result=new JsonObject();
        foreach(var kind in Kinds){
            var list=input[kind]?.AsArray()??(kind=="pages"?new():throw new InvalidDataException("缺少同步数据"));
            if(kind=="pages"&&list.Count==0)continue;
            var ids=new HashSet<string>();var rows=result.A(kind);
            string[] keys=kind switch{"notes"=>["id","date","time","text"],"tasks"=>["id","text","created","completed","due"],_=>["id","kind","title"]};
            foreach(var n in list){
                if(n is not JsonObject row||row.S("id")==""||!ids.Add(row.S("id")))throw new InvalidDataException("记录编号重复或缺失");
                var copy=new JsonObject();
                foreach(string k in keys){
                    if(row[k] is not JsonValue v||!v.TryGetValue<string>(out var str))throw new InvalidDataException("同步字段类型有误");
                    if(kind=="tasks"&&(k is "due" or "completed" or "created")&&str!="")Work.Day(str);
                    copy[k]=str;
                }
                if(kind=="pages"&&row.S("kind") is not ("notes" or "tasks"))throw new InvalidDataException("未知的页面类型");
                if(kind=="notes"){
                    if(row["tags"] is not JsonArray tags||tags.Any(x=>x is not JsonValue val||!val.TryGetValue<string>(out _)))throw new InvalidDataException("标签格式不完整");
                    copy["tags"]=tags.DeepClone();
                }
                if(kind!="pages"){
                    if(row["page"] is JsonValue page&&page.TryGetValue<string>(out var p)&&p!="")copy["page"]=p;
                    if(row["position"] is JsonValue pos&&pos.TryGetValue<int>(out var i))copy["position"]=i;
                }
                rows.Add(copy);
            }
        }
        return result;
    }
    public static string Seal(JsonObject data,JsonObject pair){
        byte[] bytes=Encoding.UTF8.GetBytes(Migration.Canonical(Journal(data)));
        if(bytes.Length>Maximum)throw new InvalidDataException("同步内容过大");
        using var m=new MemoryStream();using(var gz=new GZipStream(m,CompressionLevel.Fastest,true))gz.Write(bytes);
        var clear=m.ToArray();byte[] blob=new byte[clear.Length+28];RandomNumberGenerator.Fill(blob.AsSpan(0,12));
        using var gcm=new AesGcm(Convert.FromHexString(Pair(pair).S("encryption")),16);
        gcm.Encrypt(blob.AsSpan(0,12),clear,blob.AsSpan(12,clear.Length),blob.AsSpan(12+clear.Length),Aad);
        string payload=Convert.ToBase64String(blob);
        if(payload.Length>1800000)throw new InvalidDataException("压缩快照超过云端上限");
        return payload;
    }
    public static JsonObject Open(string encoded,JsonObject pair){
        if(encoded.Length>1800000)throw new InvalidDataException("同步数据过大");
        byte[] raw=Convert.FromBase64String(encoded);
        if(raw.Length<=28)throw new InvalidDataException("无效快照");
        using var gcm=new AesGcm(Convert.FromHexString(Pair(pair).S("encryption")),16);
        byte[] clear=new byte[raw.Length-28];gcm.Decrypt(raw.AsSpan(0,12),raw.AsSpan(12,clear.Length),raw.AsSpan(raw.Length-16),clear,Aad);
        using var gz=new GZipStream(new MemoryStream(clear),CompressionMode.Decompress);using var doc=new MemoryStream();
        byte[] buf=new byte[81920];int n;
        while((n=gz.Read(buf))!=0){if(doc.Length+n>Maximum)throw new InvalidDataException("快照解压超限");doc.Write(buf,0,n);}
        doc.Position=0;return Journal(JsonNode.Parse(doc)!.AsObject());
    }
    static string? Digest(JsonObject? row)=>row==null?null:J.Hash(Migration.Canonical(row));
    static Dictionary<string,JsonObject> Map(JsonObject doc,string key)=>(doc[key]?.AsArray()??new()).OfType<JsonObject>().ToDictionary(r=>r.S("id"));
    public static JsonObject Base(JsonObject doc){
        var state=new JsonObject();
        foreach(string k in Kinds)if(doc.ContainsKey(k)){
            var m=state.O(k);foreach(var (id,item) in Map(doc,k))m[id]=Digest(item);
        }
        return state;
    }
    public static (JsonObject data,int conflicts) Merge(JsonObject baseline,JsonObject left,JsonObject right,Func<string,JsonObject?,JsonObject?,string>? choose=null){
        var merged=new JsonObject();int conflicts=0;
        foreach(string k in Kinds){
            var local=Map(left,k);var remote=Map(right,k);var rows=merged.A(k);
            var old=baseline[k] as JsonObject;
            foreach(var key in remote.Keys.Concat(local.Keys).Distinct()){
                var a=local.GetValueOrDefault(key);var b=remote.GetValueOrDefault(key);string? hash=old?[key]?.ToString();
                JsonObject? chosen;
                if(JsonNode.DeepEquals(a,b)||hash==Digest(a))chosen=b;
                else if(hash==Digest(b))chosen=a;
                else{
                    conflicts++;
                    var decision=choose?.Invoke(k,a,b)??"both";
                    chosen=decision switch{"local"=>a,"cloud"=>b,"both"=>b??a,_=>throw new OperationCanceledException()};
                    if(decision=="both"&&a!=null&&b!=null){
                        var id=J.Named(key+Digest(a));
                        if(!local.ContainsKey(id)&&!remote.ContainsKey(id)){
                            var alt=a.DeepClone().AsObject();alt["id"]=id;rows.Add(alt);
                        }
                    }
                }
                if(chosen!=null)rows.Add(chosen.DeepClone());
            }
            if(k=="pages"&&rows.Count==0)merged.Remove(k);
        }
        return (merged,conflicts);
    }
    public static bool SafeForAutomaticApply(JsonObject local,JsonObject cloud,JsonObject merged){
        foreach(var kind in Kinds){
            var kept=Map(merged,kind);
            if(Map(local,kind).Keys.Concat(Map(cloud,kind).Keys).Any(id=>!kept.ContainsKey(id)))return false;
        }
        return true;
    }
    public static async Task<JsonObject> Exchange(JsonObject config,JsonObject? body,CancellationToken cancel){
        var pair=Pair(config);
        using var http=new HttpClient(new HttpClientHandler{AllowAutoRedirect=false,UseCookies=false}){Timeout=TimeSpan.FromSeconds(15),MaxResponseContentBufferSize=2100000};
        using var req=new HttpRequestMessage(body==null?HttpMethod.Get:HttpMethod.Put,pair.S("url"));
        req.Headers.Authorization=new AuthenticationHeaderValue("Bearer",pair.S("token"));
        if(body!=null)req.Content=new StringContent(body.ToJsonString(),Encoding.UTF8,"application/json");
        using var res=await http.SendAsync(req,cancel);res.EnsureSuccessStatusCode();
        return JsonNode.Parse(await res.Content.ReadAsByteArrayAsync(cancel))!.AsObject();
    }
    public static void Apply(Profile p,JsonObject expected,JsonObject update,string service,int rev){
        p.Change(["tasks","notes","pages","preview_sync","task_options"],d=>{
            if(!JsonNode.DeepEquals(expected,Journal(d)))throw new InvalidOperationException("本机数据已变化，请重新核对同步");
            foreach(string k in Kinds){
                var rows=update[k]?.AsArray().DeepClone().AsArray()??new JsonArray();
                var before=Map(d,k);var previous=Map(expected,k);
                foreach(var row in rows.OfType<JsonObject>()){
                    var id=row.S("id");
                    if(before.TryGetValue(id,out var original)){
                        foreach(var (key,value) in original)if(!previous[id].ContainsKey(key)&&!row.ContainsKey(key))row[key]=value?.DeepClone();
                        if(k=="tasks"&&original.S("due")!=row.S("due")){
                            var opt=d.O("task_options").O(id);opt.Remove("snooze_until");opt["delivered"]="";
                        }
                    }
                }
                d[k]=rows;
            }
            d["preview_sync"]=new JsonObject{["service"]=service,["rev"]=rev,["base"]=Base(update)};
        });
    }
}
