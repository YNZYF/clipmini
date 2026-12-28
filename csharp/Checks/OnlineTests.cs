using Qingyan;
using System.Text;
internal static class OnlineTests
{
    public static async Task Run(Action<bool,string> test){
        test(new Model("https://example.org","demo","key").Url.AbsolutePath=="/v1/chat/completions","Compatible endpoint normalization");
        bool blocked=false;try{new Model("http://example.org","m","k");}catch(InvalidDataException){blocked=true;}
        test(blocked,"No plain HTTP model");
        static MemoryStream Body(string s)=>new(Encoding.UTF8.GetBytes(s));
        string answer="";
        var reply=await Model.Parse(Body("data: {\"choices\":[{\"delta\":{\"content\":\"中\"}}]}\n\ndata: {\"choices\":[{\"delta\":{\"content\":\"文\"},\"finish_reason\":\"stop\"}]}\n\ndata: {\"choices\":[],\"usage\":{\"total_tokens\":8}}\n\ndata: [DONE]\n\n"),piece=>answer+=piece,default);
        test(answer=="中文"&&reply==("中文",8),"SSE Chinese text and metering");
        test(await Model.Parse(Body("""{"choices":[{"message":{"content":"ok"}}]}"""),_=>{},default)==("ok",-1),"Non-stream response fallback");
        bool failed=false;
        try{await Model.Parse(Body("data: {\"choices\":[{\"delta\":{\"content\":\"partial\"}}]}\n\n"),_=>{},default);}catch(InvalidDataException){failed=true;}
        test(failed,"Incomplete streaming response rejected");
    }
}
