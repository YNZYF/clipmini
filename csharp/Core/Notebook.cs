using System.Xml;
using System.Xml.Linq;
using System.Text.RegularExpressions;
namespace Qingyan;

public static class Notebook
{
    // Read only structural HTML from Qt. Never execute markup, fetch resources or resolve entities.
    public static XElement Parse(string html){
        using var input=new StringReader(html.Replace("&nbsp;","&#160;"));
        using var xml=XmlReader.Create(input,new XmlReaderSettings{DtdProcessing=DtdProcessing.Ignore,XmlResolver=null,MaxCharactersInDocument=8_000_000,IgnoreComments=true});
        var doc=XDocument.Load(xml,LoadOptions.PreserveWhitespace);
        var body=doc.Descendants("body").FirstOrDefault()??doc.Root??throw new InvalidDataException("缺少笔记正文");
        if(body.Descendants().Any(x=>x.Name.LocalName is "script" or "iframe" or "object"||x.Ancestors().Take(48).Count()==48))throw new InvalidDataException("不支持的笔记结构");
        return body;
    }
    public static (string html,int count) Rewrite(string html,string find,string replace){
        if(find.Length==0||replace.Length>4096)throw new InvalidDataException("请输入查找文字并限制替换内容长度");
        var body=Parse(html);int matches=0;long length=html.Length;
        foreach(var run in body.DescendantNodes().OfType<XText>().ToList()){
            if(run.Ancestors().Any(x=>x.Name.LocalName is "style" or "head" or "title"))continue;
            var value=run.Value;int count=0,pos=0;
            while((pos=value.IndexOf(find,pos,StringComparison.Ordinal))>=0){count++;pos+=find.Length;}
            if(count==0)continue;
            length+=count*(long)(replace.Length-find.Length);
            if(length>8_000_000)throw new InvalidDataException("替换后的笔记过长");
            run.Value=value.Replace(find,replace,StringComparison.Ordinal);matches+=count;
        }
        if(matches==0)return (html,0);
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
