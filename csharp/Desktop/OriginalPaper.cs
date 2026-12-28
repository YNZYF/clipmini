using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Documents;
using System.Globalization;
using System.Xml.Linq;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    static void PaintText(TextElement element,XElement source){
        foreach(string token in ((string?)source.Attribute("style")??"").Split(';',StringSplitOptions.RemoveEmptyEntries)){
            var pair=token.Split(':',2,StringSplitOptions.TrimEntries);if(pair.Length!=2)continue;
            string value=pair[1];
            switch(pair[0].ToLowerInvariant()){
                case "background-color":case "color":
                    if(Regex.IsMatch(value,@"\A#[a-fA-F0-9]{6}\z")){
                        if(pair[0]=="color")element.Foreground=Color(value);else element.Background=Color(value);
                    }
                    break;
                case "font-size":
                    if((value.EndsWith("pt")||value.EndsWith("px"))&&double.TryParse(value[..^2],NumberStyles.AllowDecimalPoint,CultureInfo.InvariantCulture,out double size))
                        element.FontSize=Math.Clamp(size*(value.EndsWith("pt")?4d/3d:1d),6,150);
                    break;
                case "font-family":
                    string name=value.Split(',')[0].Trim(' ','\'','"');
                    if(Regex.IsMatch(name,@"\A[\p{L}0-9 _-]{1,64}\z"))element.FontFamily=new FontFamily(name);
                    break;
                case "text-align":if(element is Paragraph p)p.TextAlignment=Align(value);break;
                case "text-decoration":if(value.Contains("line-through")&&element is Inline i)i.TextDecorations=TextDecorations.Strikethrough;break;
            }
        }
        if(element is Paragraph block&&source.Attribute("align") is XAttribute alignment)block.TextAlignment=Align(alignment.Value);
    }
    static TextAlignment Align(string value)=>value.ToLowerInvariant() switch{"right"=>TextAlignment.Right,"center"=>TextAlignment.Center,"justify"=>TextAlignment.Justify,_=>TextAlignment.Left};
    static string RunStyle(Run r){
        string css="font-size:"+r.FontSize.ToString("0.##",CultureInfo.InvariantCulture)+"px;";
        if(Regex.IsMatch(r.FontFamily.Source,@"\A[\p{L}0-9 _-]{1,64}\z"))css+="font-family:'"+r.FontFamily.Source+"';";
        if(r.Foreground is SolidColorBrush fg)css+="color:"+fg.Color.ToString()[3..].Insert(0,"#")+";";
        if(r.Background is SolidColorBrush bg&&bg.Color.A==255)css+="background-color:"+bg.Color.ToString()[3..].Insert(0,"#")+";";
        return css;
    }
    static void KeepLayout(Window owner,JsonObject row,TextBox body){
        var dialog=Dialog("保留原排版替换文字",570,490);dialog.Owner=owner;
        var panel=Column(dialog);
        panel.Children.Add(Label("仅在原文的单个文字片段内匹配。保留原表格、样式、链接和图片。跨样式的内容请分开替换。"));
        var before=Field(panel,"查找");var after=Field(panel,"替换为");
        var sample=Field(panel,"当前正文",row.S("body"),126);sample.IsReadOnly=true;
        panel.Children.Add(Button("预览并替换",()=>{
            var result=Notebook.Rewrite(row.S("rich"),before.Text,after.Text);
            if(result.count==0)throw new System.IO.InvalidDataException("原排版中没有找到完整匹配的文字");
            var plain=row.S("body");
            if(before.Text==""||plain.Split(before.Text,StringSplitOptions.None).Length-1!=result.count)throw new System.IO.InvalidDataException("正文和排版命中次数不一致。为保护原文，请缩短查找内容。");
            if(!Confirm($"将 {result.count} 处「{before.Text}」替换成「{after.Text}」？需在上一级保存后才生效。"))return;
            row["p4_original"]??=new JsonObject{["rich"]=row.S("rich"),["body"]=plain,["floats"]=row["floats"]?.DeepClone()};
            row["rich"]=result.html;body.Text=plain.Replace(before.Text,after.Text,StringComparison.Ordinal);row["body"]=body.Text;dialog.Close();
        },true));dialog.ShowDialog();
    }
}
