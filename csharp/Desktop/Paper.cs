using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Xml.Linq;
using static Qingyan.UI;

namespace Qingyan;
internal sealed partial class Studio
{
    Image PhotoElement(string url,double width){
        var file=Notebook.Resolve(Db,url)??throw new InvalidDataException("图片已移走或不在当前笔记目录，保留原始版本");
        return new Image{Source=Program.Bitmap(file,800),Stretch=Stretch.Uniform,Width=Math.Clamp(width,40,760),Tag=url};
    }
    FlowDocument ReadPaper(string html,string plain,List<(Run run,XText source)>? bindings=null){
        var flow=new FlowDocument{FontFamily=new FontFamily("Microsoft YaHei UI"),FontSize=16,PagePadding=new Thickness(9)};
        if(html==""){
            foreach(string line in plain.ReplaceLineEndings("\n").Split('\n'))flow.Blocks.Add(new Paragraph(new Run(line)));
            return flow;
        }
        var body=Notebook.Parse(html);
        void Read(XNode node,InlineCollection inlines){
            if(node is XText raw){var run=new Run(raw.Value);inlines.Add(run);bindings?.Add((run,raw));return;}
            if(node is not XElement el)return;
            string name=el.Name.LocalName;
            if(name=="br"){inlines.Add(new LineBreak());return;}
            if(name=="img"){
                int.TryParse((string?)el.Attribute("width"),out int size);
                inlines.Add(new InlineUIContainer(PhotoElement((string?)el.Attribute("src")??"",size>0?size:265)));return;
            }
            var span=new Span();string style=((string?)el.Attribute("style")??"").Replace(" ","").ToLowerInvariant();
            if(name is "b" or "strong"||new[]{"600","700","800","900","bold"}.Any(n=>style.Contains("font-weight:"+n)))span.FontWeight=FontWeights.Bold;
            if(name is "i" or "em"||style.Contains("font-style:italic"))span.FontStyle=FontStyles.Italic;
            if(name=="u"||style.Contains("underline"))span.TextDecorations=TextDecorations.Underline;
            PaintText(span,el);foreach(var child in el.Nodes())Read(child,span.Inlines);
            inlines.Add(span);
        }
        void Build(XElement parent,BlockCollection blocks){
            Paragraph? inline=null;
            foreach(var node in parent.Nodes()){
                if(node is XText t&&string.IsNullOrWhiteSpace(t.Value)&&inline==null)continue;
                var el=node as XElement;
                switch(el?.Name.LocalName){
                    case "ol":case "ul":{
                        var list=new System.Windows.Documents.List{MarkerStyle=el.Name=="ol"?TextMarkerStyle.Decimal:TextMarkerStyle.Disc};
                        if(el.Name=="ol"&&int.TryParse((string?)el.Attribute("start"),out var start)&&start>0&&start<1000000)list.StartIndex=start;
                        foreach(var item in el.Elements("li")){
                            var li=new ListItem();Build(item,li.Blocks);if(li.Blocks.Count==0)li.Blocks.Add(new Paragraph());list.ListItems.Add(li);
                        }
                        if(list.ListItems.Count>0)blocks.Add(list);break;
                    }
                    case "table":{
                        var table=new Table{CellSpacing=0};var group=new TableRowGroup();
                        foreach(var tr in el.Descendants("tr").Where(x=>x.Ancestors("table").First()==el)){
                            var row=new TableRow();
                            foreach(var td in tr.Elements().Where(x=>x.Name.LocalName is "td" or "th")){
                                var cell=NewCell();Build(td,cell.Blocks);if(cell.Blocks.Count==0)cell.Blocks.Add(new Paragraph());
                                if(int.TryParse((string?)td.Attribute("colspan"),out var span))cell.ColumnSpan=Math.Clamp(span,1,64);
                                if(int.TryParse((string?)td.Attribute("rowspan"),out var height))cell.RowSpan=Math.Clamp(height,1,256);
                                row.Cells.Add(cell);
                            }
                            if(row.Cells.Count>0)group.Rows.Add(row);
                        }
                        if(group.Rows.Count>0){table.RowGroups.Add(group);blocks.Add(table);}break;
                    }
                    case "div":case "section":case "blockquote":Build(el,blocks);break;
                    case "p":case "h1":case "h2":case "h3":case "h4":case "h5":case "h6":case "pre":{
                        var para=new Paragraph();
                        if(el.Name.LocalName.StartsWith("h")){para.FontWeight=FontWeights.Bold;para.FontSize=21;}
                        PaintText(para,el);foreach(var child in el.Nodes())Read(child,para.Inlines);
                        blocks.Add(para);break;
                    }
                    default:
                        if(inline==null){inline=new Paragraph();blocks.Add(inline);}
                        Read(node,inline.Inlines);continue;
                }
                inline=null;
            }
        }
        Build(body,flow.Blocks);
        if(flow.Blocks.Count==0)throw new InvalidDataException("无法还原旧排版");
        return flow;
    }
    static (string html,string text) WritePaper(FlowDocument doc){
        var root=new XElement("body");var output=new StringBuilder();
        void InlineText(Inline el,XElement parent){
            switch(el){
                case LineBreak:parent.Add(new XElement("br"));output.AppendLine();break;
                case InlineUIContainer ui when ui.Child is Image image&&image.Tag is string path:
                    parent.Add(new XElement("img",new XAttribute("src",path),new XAttribute("width",(int)image.Width)));break;
                case Run r:
                    var x=new XElement("span",r.Text);output.Append(r.Text);
                    string style=RunStyle(r)+(r.FontWeight.ToOpenTypeWeight()>=600?"font-weight:700;":"")+(r.FontStyle==FontStyles.Italic?"font-style:italic;":"");
                    if(r.TextDecorations?.Any(t=>t.Location==TextDecorationLocation.Strikethrough)==true)style+="text-decoration:line-through;";
                    else if(r.TextDecorations?.Count>0||r.Parent is Underline)style+="text-decoration:underline;";
                    x.SetAttributeValue("style",style+"white-space:pre-wrap;");parent.Add(x);break;
                case Span span:
                    var target=new XElement("span");parent.Add(target);
                    if(span.TextDecorations?.Count>0)target.SetAttributeValue("style",span.TextDecorations.Any(t=>t.Location==TextDecorationLocation.Strikethrough)?"text-decoration:line-through;":"text-decoration:underline;");
                    foreach(var child in span.Inlines)InlineText(child,target);break;
                default:throw new InvalidDataException("有不支持的内嵌内容，请先复制为普通文字");
            }
        }
        void Blocks(BlockCollection source,XElement destination){
            foreach(var block in source){
                if(destination.HasElements)output.AppendLine();
                if(block is Paragraph para){
                    var p=new XElement("p",new XAttribute("align",para.TextAlignment.ToString().ToLowerInvariant()));destination.Add(p);
                    foreach(var el in para.Inlines)InlineText(el,p);
                }else if(block is System.Windows.Documents.List list){
                    var ul=new XElement(list.MarkerStyle==TextMarkerStyle.Decimal?"ol":"ul");destination.Add(ul);
                    if(ul.Name=="ol"&&list.StartIndex!=1)ul.SetAttributeValue("start",list.StartIndex);
                    foreach(var item in list.ListItems){
                        if(ul.HasElements)output.AppendLine();
                        var li=new XElement("li");ul.Add(li);Blocks(item.Blocks,li);
                    }
                }else if(block is Table table){
                    var grid=new XElement("table",new XAttribute("border",1),new XAttribute("cellpadding",6));destination.Add(grid);
                    foreach(var group in table.RowGroups)foreach(var row in group.Rows){
                        if(grid.HasElements)output.AppendLine();
                        var tr=new XElement("tr");grid.Add(tr);
                        foreach(var cell in row.Cells){
                            if(tr.HasElements)output.Append('\t');
                            var td=new XElement("td");tr.Add(td);
                            if(cell.ColumnSpan>1)td.SetAttributeValue("colspan",cell.ColumnSpan);
                            if(cell.RowSpan>1)td.SetAttributeValue("rowspan",cell.RowSpan);
                            Blocks(cell.Blocks,td);
                        }
                    }
                }else if(block is Section section)Blocks(section.Blocks,destination);
                else throw new InvalidDataException("不支持的段落，已保留原文");
            }
        }
        Blocks(doc.Blocks,root);
        return(new XElement("html",root).ToString(SaveOptions.DisableFormatting),output.ToString());
    }
    static TableCell NewCell()=>new(){BorderThickness=new Thickness(.6),BorderBrush=Brushes.SlateGray,Padding=new Thickness(6)};
    // Patch text in the original Qt tree. A second rendering must reproduce the
    // complete edited WPF projection, including non-text changes and whitespace.
    string? PatchPaper(List<(Run run,XText source)> bindings,string projection,string original){
        if(bindings.Count==0)return null;
        var doc=bindings[0].source.Document!;
        var changed=bindings.Where(x=>x.run.Text!=x.source.Value).ToArray();
        var undo=changed.Select(x=>x.source.Value).ToArray();
        try{
            foreach(var (run,source) in changed)source.Value=run.Text;
            var candidate=changed.Length==0?original:doc.ToString(SaveOptions.DisableFormatting);
            var rebuilt=ReadPaper(candidate,"");
            return WritePaper(rebuilt).html==projection?candidate:null;
        }finally{
            for(int i=0;i<undo.Length;i++)changed[i].source.Value=undo[i];
        }
    }
    internal void VerifyRich(){
        const string qt="""<html><head><style>p { white-space: pre-wrap }</style></head><body><table width="88%"><tr><td colspan="2"><p style="-qt-block-indent:2"><a href="https://example.invalid"><span style="color:#335588">保留</span></a>文字</p></td></tr></table></body></html>""";
        var map=new List<(Run run,XText source)>();
        var rich=ReadPaper(qt,"",map);
        if(PatchPaper(map,WritePaper(rich).html,qt)!=qt)throw new InvalidDataException("未修改笔记发生变化");
        map[0].run.Text="修改 & <内容>";
        var changed=PatchPaper(map,WritePaper(rich).html,qt)??throw new InvalidDataException("未保留原排版");
        var expected=Notebook.Parse(qt);
        expected.Descendants("span").Single().Value=map[0].run.Text;
        if(!XNode.DeepEquals(expected.Document,Notebook.Parse(changed).Document))throw new InvalidDataException("样式或链接丢失");
        rich.Blocks.Add(new Paragraph(new Run("新段落")));
        if(PatchPaper(map,WritePaper(rich).html,qt)!=null)throw new InvalidDataException("未识别结构变化");
        var value=ReadPaper("<html><body><ol start='4'><li>任务<ul><li>子项 &amp; 备注</li></ul></li></ol><table><tr><td colspan='2'><p>单元格</p></td></tr></table></body></html>","");
        var saved=WritePaper(value);
        var second=WritePaper(ReadPaper(saved.html,saved.text));
        var test=Notebook.Parse(second.html);
        if(test.Descendants("li").Count()!=2||test.Descendants("ol").Single().Attribute("start")?.Value!="4"||!second.text.Contains("子项 & 备注")||test.Descendants("td").Single().Attribute("colspan")?.Value!="2"||!saved.text.Contains("单元格"))throw new InvalidDataException("图文回读检查失败");
    }
    void Paper(Window owner,JsonObject row,TextBox body){
        var w=Dialog("专注编辑",810,710);w.Owner=owner;
        var layout=new DockPanel{Margin=new Thickness(18)};w.Content=layout;
        var tools=new WrapPanel();DockPanel.SetDock(tools,Dock.Top);layout.Children.Add(tools);
        var footer=new WrapPanel();DockPanel.SetDock(footer,Dock.Bottom);layout.Children.Add(footer);
        var bindings=new List<(Run run,XText source)>();
        var note=ReadPaper(row.S("rich"),body.Text,bindings);
        var editor=new RichTextBox(note){AcceptsReturn=true,VerticalScrollBarVisibility=ScrollBarVisibility.Auto,AllowDrop=false};
        layout.Children.Add(editor);
        DataObject.AddPastingHandler(editor,(_,e)=>{
            if(e.DataObject.GetDataPresent(DataFormats.UnicodeText))e.FormatToApply=DataFormats.UnicodeText;else e.CancelCommand();
        });
        bool dirty=false,accepted=false;editor.TextChanged+=(_,_)=>dirty=true;
        foreach(var (title,cmd) in new[]{("粗体",EditingCommands.ToggleBold),("斜体",EditingCommands.ToggleItalic),("下划线",EditingCommands.ToggleUnderline),("项目符号",EditingCommands.ToggleBullets),("编号",EditingCommands.ToggleNumbering),("左对齐",EditingCommands.AlignLeft),("居中",EditingCommands.AlignCenter),("右对齐",EditingCommands.AlignRight),("撤回",ApplicationCommands.Undo),("重做",ApplicationCommands.Redo)})
            tools.Children.Add(Button(title,()=>{editor.Focus();if(cmd.CanExecute(null,editor))cmd.Execute(null,editor);}));
        TextRange Range(){
            if(!editor.Selection.IsEmpty)return editor.Selection;
            var para=editor.CaretPosition.Paragraph??throw new InvalidDataException("请先定位到段落");
            return new TextRange(para.ContentStart,para.ContentEnd);
        }
        foreach(var name in new[]{"标题","正文","划线"})tools.Children.Add(Button(name,()=>{
            var range=Range();
            if(name=="划线"){
                var active=range.GetPropertyValue(Inline.TextDecorationsProperty) is TextDecorationCollection ds&&ds.Any(x=>x.Location==TextDecorationLocation.Strikethrough);
                range.ApplyPropertyValue(Inline.TextDecorationsProperty,active?new TextDecorationCollection():TextDecorations.Strikethrough);
            }else{
                range.ApplyPropertyValue(TextElement.FontSizeProperty,name=="标题"?25.33:16d);
                range.ApplyPropertyValue(TextElement.FontWeightProperty,name=="标题"?FontWeights.Bold:FontWeights.Normal);
            }
            editor.Focus();
        }));
        tools.Children.Add(Button("清单",()=>{
            var p=editor.CaretPosition.Paragraph??throw new InvalidDataException("请先选择一个段落");
            if(p.Inlines.FirstInline is Run first&&(first.Text.StartsWith("☐ ")||first.Text.StartsWith("☑ ")))
                first.Text=(first.Text.StartsWith("☐ ")?"☑ ":"☐ ")+first.Text[2..];
            else if(p.Inlines.FirstInline is Inline start)p.Inlines.InsertBefore(start,new Run("☐ "));
            else p.Inlines.Add(new Run("☐ "));
            editor.Focus();
        }));
        tools.Children.Add(Button("表格",()=>{
            var table=new Table();var group=new TableRowGroup();table.RowGroups.Add(group);
            for(int y=0;y<3;y++){
                var tr=new TableRow();group.Rows.Add(tr);
                for(int x=0;x<2;x++){var cell=NewCell();cell.Blocks.Add(new Paragraph());tr.Cells.Add(cell);}
            }
            if(editor.CaretPosition.Paragraph is Paragraph p&&p.Parent==note)note.Blocks.InsertAfter(p,table);
            else note.Blocks.Add(table);
            editor.CaretPosition=group.Rows[0].Cells[0].ContentStart.GetInsertionPosition(LogicalDirection.Forward);editor.Focus();
        }));
        tools.Children.Add(Button("插入图片",()=>{
            var pick=new Microsoft.Win32.OpenFileDialog{Filter="本机图片|*.jpg;*.jpeg;*.png"};if(pick.ShowDialog(w)!=true)return;
            var bmp=Backdrop.ReadPicture(pick.FileName,2560);string path=Db.Asset("qingyan-notebook/"+J.Id()+".png");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bmp));
            using(var file=new FileStream(path,FileMode.CreateNew))png.Save(file);
            _=new InlineUIContainer(PhotoElement(new Uri(path).AbsoluteUri,Math.Min(365,bmp.PixelWidth)),editor.CaretPosition);
            dirty=true;editor.Focus();
        }));
        footer.Children.Add(Button("应用到笔记",()=>{
            if(dirty){
                var result=WritePaper(note);
                if(row.S("rich")!=""&&row.S("rich")!=result.html){
                    var original=row.S("rich");
                    var kept=PatchPaper(bindings,result.html,original);
                    if(kept==original){accepted=true;w.Close();return;}
                    if(kept!=null)result.html=kept;
                    else if(original.Contains("-qt-",StringComparison.OrdinalIgnoreCase)||
                            original.Contains("<head",StringComparison.OrdinalIgnoreCase)||
                            original.Contains("<a ",StringComparison.OrdinalIgnoreCase)){
                        if(!Confirm("此次修改涉及结构或样式。为保留旧版原稿，将编辑结果另存为新笔记，原稿保持不变。继续？"))return;
                        var copy=row.DeepClone().AsObject();
                        copy["uid"]=J.Id();copy["title"]=row.S("title")+" · 编辑副本";
                        copy["rich"]=result.html;copy["body"]=result.text;copy["book"]=true;
                        SaveBook(copy);accepted=true;w.Close();return;
                    }else if(!Confirm("此次修改涉及结构或样式。保留原始图文供恢复并应用新排版？"))return;
                    if(row["p4_original"]==null)row["p4_original"]=new JsonObject{["rich"]=row.S("rich"),["body"]=row.S("body"),["floats"]=row["floats"]?.DeepClone()};
                }
                row["rich"]=result.html;row["body"]=result.text;row["book"]=true;
                body.Text=result.text;body.IsReadOnly=true;
            }
            accepted=true;w.Close();
        },true));footer.Children.Add(Label("应用后还需保存笔记。图片仅从当前资料库读取。"));
        w.Closing+=(_,e)=>{if(dirty&&!accepted&&!Confirm("放弃尚未应用的图文修改？"))e.Cancel=true;};
        w.Loaded+=(_,_)=>editor.Focus();w.ShowDialog();
    }
    void PhotoBoard(Window owner,JsonObject row){
        var w=Dialog("浮动图片位置",780,610);w.Owner=owner;
        var list=row.A("floats").DeepClone().AsArray();var root=new DockPanel{Margin=new Thickness(10)};w.Content=root;
        var tools=new WrapPanel();DockPanel.SetDock(tools,Dock.Top);root.Children.Add(tools);
        var canvas=new Canvas{Background=Brushes.White,Width=710,Height=1200};
        root.Children.Add(new ScrollViewer{Content=canvas,HorizontalScrollBarVisibility=ScrollBarVisibility.Auto});
        foreach(var f in list.OfType<JsonObject>()){
            var image=PhotoElement(f.S("url"),f.N("w",260));image.Cursor=Cursors.SizeAll;
            double x=f.N("x"),y=f.N("y");Canvas.SetLeft(image,x);Canvas.SetTop(image,y);canvas.Height=Math.Max(canvas.Height,y+f.N("h",400)+60);
            canvas.Children.Add(image);Point start=default;
            image.MouseLeftButtonDown+=(_,e)=>{start=e.GetPosition(image);image.CaptureMouse();};
            image.MouseMove+=(_,e)=>{
                if(!image.IsMouseCaptured)return;
                var pt=e.GetPosition(canvas);x=Math.Clamp(pt.X-start.X,0,Math.Max(0,canvas.Width-image.Width));y=Math.Clamp(pt.Y-start.Y,0,canvas.Height-40);
                Canvas.SetLeft(image,x);Canvas.SetTop(image,y);f["x"]=(int)x;f["y"]=(int)y;
            };
            image.MouseLeftButtonUp+=(_,_)=>image.ReleaseMouseCapture();
            image.MouseWheel+=(_,e)=>{
                if(Keyboard.Modifiers!=ModifierKeys.Control)return;
                double width=Math.Clamp(image.Width+Math.Sign(e.Delta)*16,48,680);
                f["w"]=(int)width;f["h"]=(int)Math.Round(width*image.Source.Height/image.Source.Width);image.Width=width;e.Handled=true;
            };
        }
        tools.Children.Add(Button("应用位置",()=>{row["floats"]=list;w.Close();},true));tools.Children.Add(Label("拖动图片调整位置，Ctrl + 滚轮调整大小。关闭后保存笔记生效。"));
        w.ShowDialog();
    }
}
