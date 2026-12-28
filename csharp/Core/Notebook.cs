using System.Xml;
using System.Xml.Linq;
using System.Text.RegularExpressions;
namespace Qingyan;

public static class Notebook
{
    // Read only structural HTML from Qt. Never execute markup, fetch resources or resolve entities.
    public static XElement Parse(string html){
        using var input=new StringReader(html.Replace("&nbsp;","&#160;"));
        using var xml=XmlReader.Create(input,new XmlReaderSettings{DtdProcessing=DtdProcessing.Ignore,XmlResolver=null,MaxCharactersInDocument=8_000_000,IgnoreComments=false});
        var doc=XDocument.Load(xml,LoadOptions.PreserveWhitespace);
        var body=doc.Descendants("body").FirstOrDefault()??doc.Root??throw new InvalidDataException("缺少笔记正文");
        if(body.Descendants().Any(x=>x.Name.LocalName is "script" or "iframe" or "object"||x.Ancestors().Take(48).Count()==48))throw new InvalidDataException("不支持的笔记结构");
        return body;
    }
    public static (string html,int count) Rewrite(string html,string find,string replace){
        if(find.Length==0||replace.Length>4096)throw new InvalidDataException("请输入查找文字并限制替换内容长度");
        if(find==replace)return(html,0);
        var body=Parse(html);int matches=0;long length=html.Length;
        var runs=new List<XText>();
        void Flush(){
            if(runs.Count==0)return;
            string content=string.Concat(runs.Select(t=>t.Value));
            int offset=0,index=0,begin=0;
            var parts=new System.Text.StringBuilder[runs.Count];
            // Distribute replacement over the original runs without crossing links or cells.
            void Emit(int end,bool copy,string value){
                int used=0;
                while(offset<end){
                    var run=runs[index];int stop=Math.Min(end,begin+run.Value.Length);
                    int take=stop-offset;
                    var output=parts[index]??=new();
                    if(copy)output.Append(content,offset,take);
                    else{
                        int size=stop==end?value.Length-used:Math.Min(value.Length-used,take);
                        if(size>0 && used+size<value.Length && char.IsHighSurrogate(value[used+size-1]))size++;
                        output.Append(value,used,size);used+=size;
                    }
                    offset=stop;
                    if(offset==begin+run.Value.Length){begin=offset;index++;}
                }
            }
            int at=content.IndexOf(find,StringComparison.Ordinal);
            if(at>=0){
                while(at>=0){
                    length+=replace.Length-find.Length;
                    if(length>8_000_000)throw new InvalidDataException("替换后的笔记过长");
                    Emit(at,true,"");Emit(at+find.Length,false,replace);matches++;
                    at=content.IndexOf(find,offset,StringComparison.Ordinal);
                }
                Emit(content.Length,true,"");
                for(int i=0;i<runs.Count;i++)if(parts[i]!=null)runs[i].Value=parts[i].ToString();
            }
            runs.Clear();
        }
        void Visit(XElement element){
            foreach(var node in element.Nodes()){
                if(node is XText txt){if(txt.Value.Length>0)runs.Add(txt);continue;}
                if(node is not XElement el)continue;
                string tag=el.Name.LocalName;
                if(tag is "span" or "b" or "i" or "u" or "font" or "em" or "strong" or "s" or "strike"){Visit(el);continue;}
                Flush();
                if(tag is not ("style" or "head" or "title" or "img" or "br"))Visit(el);
                Flush();
            }
        }
        Visit(body);Flush();
        if(matches==0)return(html,0);
        var result=body.Document!.ToString(SaveOptions.DisableFormatting);
        _=Parse(result);return(result,matches);
    }
    public static string? Resolve(Profile db,string url){
        if(!Uri.TryCreate(url,UriKind.Absolute,out var uri)||!uri.IsFile||uri.IsUnc)return null;
        var file=Path.GetFileName(uri.LocalPath);
        if(!Regex.IsMatch(file,@"\A[0-9a-f]{32}\.png\z"))return null;
        string expected=db.Asset("qingyan-notebook/"+file);
        if(!Path.GetFullPath(uri.LocalPath).Equals(expected,StringComparison.OrdinalIgnoreCase)||!File.Exists(expected))return null;
        return expected;
    }
}
