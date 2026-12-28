using System.Net.Http.Headers;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace Qingyan;
public sealed class Model
{
    public Uri Url{get;}
    public string Name{get;}
    readonly string key;
    internal bool ContainsKey(string text)=>text.Contains(key,StringComparison.Ordinal);
    public Model(string endpoint,string model,string key){
        var u=new Uri(endpoint.Trim().TrimEnd('/'),UriKind.Absolute);
        if(u.Scheme!="https"||u.UserInfo!=""||u.Query!=""||u.Fragment!=""||endpoint.Length>500||u.Host=="")throw new InvalidDataException("需要无参数的 HTTPS 接口");
        string path=u.AbsolutePath=="/"?"/v1":u.AbsolutePath;
        Url=new UriBuilder(u){Path=path.EndsWith("/chat/completions")?path:path+"/chat/completions"}.Uri;
        Name=model.Trim();this.key=key.Trim();
        if(!Regex.IsMatch(this.key,@"\A[!-~]{1,512}\z")||Name.Length is 0 or >100)throw new InvalidDataException("请核对模型和密钥");
    }
    public JsonArray Config()=>new(Url.AbsoluteUri,Name,key);
    public override string ToString()=>Name+"   ·   "+Url.Host;
    public static JsonObject Message(string role,string content)=>new(){["role"]=role,["content"]=content};
    public async Task<(string text,int tokens)> Ask(JsonArray turns,string text,string? image,Action<string> update,CancellationToken cancel){
        var messages=new JsonArray(turns.TakeLast(12).Select(x=>x!.DeepClone()).ToArray());
        var msg=Message("user",text);
        if(image!=null)msg["content"]=new JsonArray(new JsonObject{["type"]="text",["text"]=text},new JsonObject{["type"]="image_url",["image_url"]=new JsonObject{["url"]="data:image/png;base64,"+image}});
        messages.Add(msg);
        var payload=new JsonObject{["model"]=Name,["messages"]=messages,["stream"]=true};
        using var http=new HttpClient(new HttpClientHandler{AllowAutoRedirect=false,UseCookies=false});
        using var req=new HttpRequestMessage(HttpMethod.Post,Url){Content=new StringContent(payload.ToJsonString(),Encoding.UTF8,"application/json")};
        req.Headers.Authorization=new AuthenticationHeaderValue("Bearer",key);
        using var res=await http.SendAsync(req,HttpCompletionOption.ResponseHeadersRead,cancel);
        res.EnsureSuccessStatusCode();
        using var stream=await res.Content.ReadAsStreamAsync(cancel);
        return await Parse(stream,update,cancel);
    }
    public static async Task<(string text,int tokens)> Parse(Stream stream,Action<string> update,CancellationToken ct){
        using var reader=new StreamReader(stream,new UTF8Encoding(false,true));
        var answer=new StringBuilder();var pending=new StringBuilder();bool ended=false;int tokens=-1,total=0;
        void Block(string raw){
            if(raw.Trim()=="[DONE]"){ended=true;return;}
            var obj=JsonNode.Parse(raw)!.AsObject();
            if(obj.ContainsKey("error"))throw new InvalidDataException("模型拒绝请求");
            if(obj["usage"] is JsonObject usage)tokens=usage.N("total_tokens",-1);
            if(obj["choices"] is not JsonArray list||list.Count==0)return;
            var item=list[0]!;
            string reason=item.S("finish_reason");
            if(reason!=""&&reason!="stop")throw new InvalidDataException("回复已被截断，请缩小问题范围");
            if(reason=="stop"||item["message"]!=null)ended=true;
            var text=(item["delta"]??item["message"]).S("content");
            if(text.Length+answer.Length>16000)throw new InvalidDataException("回复过长");
            if(text!=""){answer.Append(text);update(text);}
        }
        char[] buf=new char[4096];var line=new StringBuilder();bool plain=false;
        void Line(){
            string s=line.ToString().TrimEnd('\r');line.Clear();
            if(s.TrimStart().StartsWith('{')&&pending.Length==0)plain=true;
            if(plain)pending.AppendLine(s);
            else if(s.StartsWith("data:"))pending.AppendLine(s[5..].TrimStart());
            else if(s==""&&pending.Length>0){Block(pending.ToString());pending.Clear();}
        }
        while(true){
            int n=await reader.ReadAsync(buf.AsMemory(),ct);
            if(n==0)break;
            if((total+=n)>2097152)throw new InvalidDataException("响应过长");
            for(int i=0;i<n;i++)if(buf[i]=='\n')Line();else line.Append(buf[i]);
            if(!plain&&ended&&pending.Length==0&&line.Length==0)break;
        }
        if(line.Length>0)Line();
        if(pending.Length>0)Block(pending.ToString());
        if(!ended||answer.ToString().Trim()=="")throw new InvalidDataException("回复不完整，未写入历史");
        return (answer.ToString(),tokens);
    }
}
