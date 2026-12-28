using Qingyan;
using System.Net;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using System.Net.Http.Headers;
internal static class UpdateTests
{
    sealed class Silent:MemoryStream
    {
        public override ValueTask<int> ReadAsync(Memory<byte> target,CancellationToken token=default)=>
            new(new TaskCompletionSource<int>().Task);
    }
    sealed class Sim(byte[] data):HttpMessageHandler
    {
        public List<int> Requests=new();
        public string Mode="bad";
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage req,CancellationToken cancel){
            if(req.Headers.Range==null){
                bool mirror=req.RequestUri!.Host.Contains("workers.dev");
                string tag=mirror?"v3.0.38":"v4.0.1";
                string json=new JsonObject{["tag_name"]=tag,["assets"]=new JsonArray(new JsonObject{
                    ["name"]="clipmini.exe",["size"]=123,["state"]="uploaded",["digest"]="sha256:"+new string('a',64),
                    ["browser_download_url"]=Release.Github+tag+"/clipmini.exe"})}.ToJsonString();
                return new(HttpStatusCode.OK){Content=new StringContent(json)};
            }
            var span=req.Headers.Range!.Ranges.Single();int start=(int)span.From!,end=(int)span.To!;
            int index=start/Release.Chunk;Requests.Add(index);
            if(Mode=="full")return new(HttpStatusCode.OK){Content=new ByteArrayContent(data)};
            if(index==4&&Mode=="timeout")await Task.Delay(Timeout.Infinite,cancel);
            if(Mode=="429")return new(HttpStatusCode.TooManyRequests);
            if(Mode=="silent"&&index==4){
                var stream=new StreamContent(new Silent());
                stream.Headers.ContentRange=new ContentRangeHeaderValue(start,end,data.Length);stream.Headers.ContentLength=end-start+1;
                return new(HttpStatusCode.PartialContent){Content=stream};
            }
            var bytes=new ByteArrayContent(Mode=="corruptOnce"&&Requests.Count==1?new byte[data.Length]:data,start,end+1-start);
            if(index==4&&Mode=="bad")end++;
            bytes.Headers.ContentRange=new ContentRangeHeaderValue(start,end,data.Length);
            return new(HttpStatusCode.PartialContent){Content=bytes};
        }
    }
    internal static async Task Run(Action<bool,string> test){
        var path=Directory.CreateTempSubdirectory();
        try{
            byte[] data=new byte[78200817];new Random(12).NextBytes(data);
            string hash=J.Hex(SHA256.HashData(data));
            var parts=Enumerable.Range(0,(data.Length+Release.Chunk-1)/Release.Chunk).Select(i=>J.Hex(SHA256.HashData(data.AsSpan(i*Release.Chunk,Math.Min(Release.Chunk,data.Length-i*Release.Chunk))))).ToArray();
            var release=new Release("v3.0.38",data.Length,hash,parts);
            var sim=new Sim(data);using var client=new HttpClient(sim);var agent=new Download(client,TimeSpan.FromSeconds(2));
            var ver=new Version(4,0,0);
            var official=await agent.Check(ver,default)??throw new Exception();
            test(official.Tag=="v4.0.1"&&await agent.Verified(official,ver,default),"Stale mirror falls through to official metadata");
            test(!await agent.Verified(official with{Hash=new string('b',64)},ver,default)&&!await agent.Verified(official with{Size=456},ver,default),"Reject conflicting official size or hash");
            string target=Path.Combine(path.FullName,"payload");
            var steps=new List<Transfer>();
            async Task Attempt(){try{await agent.Fetch(release,target,steps.Add,default);}catch(Exception e)when(e is HttpRequestException or IOException or InvalidDataException or OperationCanceledException){}}
            await Attempt();
            test(!File.Exists(target)&&steps.Last().Verified*100/data.Length==21&&sim.Requests.Count(x=>x==4)==3,"Fifth segment wrong Content-Range, 21% verified, bounded retries");
            test(steps.Any(x=>x.Received>x.Verified&&x.Received<Release.Chunk),"Progress visible before segment completion");
            sim.Mode="timeout";sim.Requests.Clear();agent=new Download(client,TimeSpan.FromMilliseconds(65));await Attempt();
            test(!File.Exists(target)&&sim.Requests.SequenceEqual(new[]{4,4,4}),"Timed out header at 21% and validated resume");
            sim.Mode="silent";sim.Requests.Clear();
            await Attempt().WaitAsync(TimeSpan.FromSeconds(6));
            test(!File.Exists(target)&&sim.Requests.SequenceEqual(new[]{4,4,4}),"Bound stalled response body even if stream ignores cancellation");
            var cache=Path.Combine(path.FullName,release.Cache,"001.part");
            using(var f=File.OpenWrite(cache)){f.Write(new byte[32]);}
            sim.Mode="206";sim.Requests.Clear();agent=new Download(client,TimeSpan.FromSeconds(3));await Attempt();
            test(sim.Requests[0]==1&&sim.Requests[1]==4&&J.HashFile(target)==hash,"Corrupt cache repaired, exact resume and final digest");
            File.Delete(target);sim.Mode="full";await Attempt();
            test(J.HashFile(target)==hash&&sim.Requests.Last()==0,"200 response to range request");
            File.Delete(target);sim.Mode="429";sim.Requests.Clear();await Attempt();
            test(sim.Requests.Count==3&&!File.Exists(target),"429 limited retries and no incomplete target");
            var sample=data[..256];
            var corrupt=new Sim(sample){Mode="corruptOnce"};using var retryClient=new HttpClient(corrupt);
            await new Download(retryClient,TimeSpan.FromSeconds(2)).Fetch(new Release("v4.1.0",256,J.Hex(SHA256.HashData(sample)),[]),target,steps.Add,default);
            test(corrupt.Requests.Count==2&&File.ReadAllBytes(target).SequenceEqual(sample),"Bad assembled digest triggers one clean restart");
            File.Delete(target);
            sim.Mode="206";using var cts=new CancellationTokenSource();
            try{await agent.Fetch(release,target,x=>{if(x.Received>0)cts.Cancel();},cts.Token);}catch(OperationCanceledException){}
            test(!File.Exists(target)&&!Directory.GetFiles(path.FullName,"*.tmp").Any(),"Cancel leaves no unverified payload");
        }finally{path.Delete(true);}
    }
}
