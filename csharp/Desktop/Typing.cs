using System;
using System.Globalization;
using System.Linq;
using System.Windows;
using System.Windows.Documents;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Text.Json.Nodes;
using static Qingyan.UI;
namespace Qingyan;

internal sealed class Guides:Adorner
{
    readonly TextBox box;
    bool numbers,rules;
    public Guides(TextBox b):base(b){
        box=b;IsHitTestVisible=false;ClipToBounds=true;
        b.TextChanged+=(_,_)=>InvalidateVisual();
        b.AddHandler(ScrollViewer.ScrollChangedEvent,new ScrollChangedEventHandler((_,_)=>InvalidateVisual()));
    }
    public void Apply(JsonObject p,bool compact){
        string group=compact?"mini_":"journal_";
        numbers=p[group+"numbers"]==null||p.B(group+"numbers");rules=p[group+"rules"]==null||p.B(group+"rules");
        box.FontSize=Math.Clamp(p.N(group+"size",compact?15:17),12,28);
        box.Padding=new Thickness(numbers?40:8,5,8,5);
        TextBlock.SetLineHeight(box,box.FontSize*Math.Clamp(p.N(group+"gap",150),110,220)/100d);
        InvalidateVisual();
    }
    protected override void OnRender(DrawingContext dc){
        if((!rules&&!numbers)||!box.IsVisible||box.LineCount==0||box.ActualWidth<50)return;
        var pen=new Pen(Color("#26367EB2"),.8);
        int first=box.GetFirstVisibleLineIndex(),end=Math.Min(box.GetLastVisibleLineIndex(),box.LineCount-1);
        if(first<0)return;
        for(int i=first;i<=end;i++){
            int start=box.GetCharacterIndexFromLineIndex(i);if(start<0)continue;
            var line=box.GetRectFromCharacterIndex(start);if(line.IsEmpty)continue;
            if(rules)dc.DrawLine(pen,new Point(numbers?38:6,line.Bottom+1),new Point(box.ActualWidth-14,line.Bottom+1));
            if(numbers){
                var label=new FormattedText((i+1).ToString(),CultureInfo.CurrentCulture,FlowDirection.LeftToRight,new Typeface("Segoe UI"),11,Color("#8097AB"),VisualTreeHelper.GetDpi(box).PixelsPerDip);
                dc.DrawText(label,new Point(Math.Max(1,30-label.Width),line.Top+Math.Max(0,(line.Height-label.Height)/2)));
            }
        }
    }
}
internal sealed partial class Program
{
    internal void Enhance(TextBox box,bool compact,bool guides=true){
        if(guides){
            var decor=new Guides(box);
            void Style()=>decor.Apply(Prefs,compact);
            Style();
            box.Loaded+=(_,_)=>{var layer=AdornerLayer.GetAdornerLayer(box);if(layer!=null&&VisualTreeHelper.GetParent(decor)==null)layer.Add(decor);};
            box.Unloaded+=(_,_)=>{if(VisualTreeHelper.GetParent(decor) is AdornerLayer layer)layer.Remove(decor);};
            box.IsVisibleChanged+=(_,_)=>{if(box.IsVisible)Style();};
        }
        bool composing=false;
        TextCompositionManager.AddPreviewTextInputStartHandler(box,(_,e)=>composing=true);
        TextCompositionManager.AddPreviewTextInputHandler(box,(_,e)=>composing=false);
        box.LostKeyboardFocus+=(_,_)=>composing=false;
        box.PreviewKeyDown+=(_,e)=>{
            if(e.Key!=Key.Space||composing||Keyboard.Modifiers!=ModifierKeys.None||box.IsReadOnly||box.SelectionLength!=0||Data==null)return;
            int at=box.CaretIndex;
            if(at<2)return;
            string prefix=box.Text[Math.Max(0,at-26)..at];
            int start=prefix.LastIndexOf('/');if(start<0)return;
            Safe(()=>{
                string? text=Workspace.Expand(Data.Load("snippets","snippet_aliases"),prefix,box.AcceptsReturn);
                if(text==null)return;
                int index=at-prefix.Length+start;
                if(box.MaxLength>0&&box.Text.Length-(at-index)+text.Length>box.MaxLength)return;
                box.BeginChange();try{box.Select(index,at-index);box.SelectedText=text;box.CaretIndex=index+text.Length;}finally{box.EndChange();}
                e.Handled=true;
            });
        };
    }
    DateTime nextReport;
    void ScheduledReport(){
        if(Data==null||DateTime.Now<nextReport||Prefs.S("report_time")==""||EditingSecret||Busy||diagnostic)return;
        nextReport=DateTime.Now.AddSeconds(30);
        if(!TimeOnly.TryParseExact(Prefs.S("report_time"),"HH:mm",out var target)||TimeOnly.FromDateTime(DateTime.Now)<target)return;
        if(desk?.IsEnabled==false)return;
        var state=Data.Load("notes","tasks","last_report");if(state.S("last_report")==J.Now)return;
        var text=Work.Report(state,J.Now,J.Now);if(text=="")return;
        Data.Change(["last_report"],x=>x["last_report"]=J.Now);
        var w=Dialog("每日日报预览",550,465);var p=Column(w);
        var content=Field(p,"今日材料，仅保留在本机。",text,264);
        var actions=Bar(p);actions.Children.Add(Button("复制",()=>Copy(content.Text)));
        actions.Children.Add(Button("交给 AI 整理",()=>{w.Close();ToggleAssistant("整理日报\n"+content.Text);},true));
        actions.Children.Add(Button("手动发送",()=>ShareReport(w,"工作日报",content.Text)));
        actions.Children.Add(Button("加入粘贴队列",()=>QueueReport(content.Text)));actions.Children.Add(Button("关闭",w.Close));w.Show();
    }
}
internal sealed partial class Studio
{
    void Typesetting(StackPanel p){
        p.Children.Add(Label("编辑器排版和日报",17));
        foreach(bool mini in new[]{false,true}){
            string prefix=mini?"mini_":"journal_";
            var row=Bar(p);row.Children.Add(Label(mini?"迷你  ":"主窗  "));var prefs=app.Prefs;
            string[] Values(int min,int max,int step,string suffix)=>Enumerable.Range(0,(max-min)/step+1).Select(i=>(min+i*step)+suffix).ToArray();
            var size=Choice(row,Values(12,28,1," 号"),prefs.N(prefix+"size",mini?15:17)+" 号");
            int initial=prefs.N(prefix+"gap",mini?138:158);
            var gap=Choice(row,Values(110,220,10,"% 行距").Append(initial+"% 行距").Distinct().ToArray(),initial+"% 行距");
            var space=Choice(row,Values(0,20,1," 间距"),prefs.N(prefix+"space",mini?7:8)+" 间距");
            CheckBox Option(string name,string key){
                var c=new CheckBox{Content=name,IsChecked=prefs[prefix+key]==null||prefs.B(prefix+key),Margin=new Thickness(4,9,6,0)};
                row.Children.Add(c);return c;
            }
            var numbers=Option("行号","numbers");var lines=Option("横线","rules");
            row.Children.Add(Button("应用",()=>{
                app.Preferences(d=>{
                    d[prefix+"size"]=12+size.SelectedIndex;d[prefix+"gap"]=int.Parse(gap.Text.Split('%')[0]);
                    d[prefix+"space"]=space.SelectedIndex;d[prefix+"numbers"]=numbers.IsChecked==true;d[prefix+"rules"]=lines.IsChecked==true;
                });if(mini)app.RedrawMini();status.Text="已保存，下次打开编辑器时应用。";
            }));
        }
        var daily=Bar(p);daily.Children.Add(Label("每天预览日报   "));
        var when=Choice(daily,["关闭","17:00","18:00","20:00","22:00"],app.Prefs.S("report_time"));
        when.SelectionChanged+=(_,_)=>Safe(()=>app.Preferences(x=>x["report_time"]=when.SelectedIndex==0?"":when.Text));
        daily.Children.Add(Label("只预览，不自动发送。"));
    }
    void FindNext(TextBox body,Panel parent){
        var bar=Bar(parent);var phrase=Box();phrase.Width=200;phrase.ToolTip="当前正文查找 · Ctrl+F";bar.Children.Add(phrase);
        var msg=Label("");
        void Find(){
            string key=phrase.Text;if(key=="")return;
            var i=body.Text.IndexOf(key,body.SelectionStart+body.SelectionLength,StringComparison.OrdinalIgnoreCase);
            if(i<0)i=body.Text.IndexOf(key,StringComparison.OrdinalIgnoreCase);
            if(i<0){msg.Text="未找到";return;}
            msg.Text="";body.Focus();body.Select(i,key.Length);body.ScrollToLine(body.GetLineIndexFromCharacterIndex(i));
        }
        bar.Children.Add(Button("查找下一个",Find));bar.Children.Add(msg);
        body.PreviewKeyDown+=(_,e)=>{if(e.Key==Key.F&&Keyboard.Modifiers==ModifierKeys.Control){phrase.Focus();phrase.SelectAll();e.Handled=true;}};
        phrase.PreviewKeyDown+=(_,e)=>{if(e.Key==Key.Enter){Safe(Find);e.Handled=true;}};
    }
    void Commands(){
        var w=Dialog("快捷指令",490,510);w.Owner=this;var p=Column(w);
        var keyword=Field(p,"输入操作或页面名称，方向键选择，回车执行");
        var list=new ListBox{Height=319,FontSize=15};p.Children.Add(list);
        var actions=links.Keys.ToDictionary(k=>"打开 · "+k,k=>(Action)(()=>Go(k)));
        actions.Add("写一条今日记录",()=>Edit("notes"));actions.Add("新建待办",()=>Edit("tasks"));actions.Add("打开迷你速记",()=>app.OpenMini());
        actions.Add("新建备忘录",()=>Book(true));actions.Add("新建贴签",()=>Pin(""));actions.Add("查看提醒箱",Inbox);
        actions.Add("打开 AI 助手",()=>Chat(""));actions.Add("检查更新",CheckRelease);actions.Add("导出备份",Backup);
        actions.Add("框选截图",()=>app.CaptureScreen());actions.Add("收集剪贴板",Collection);actions.Add("暂停或恢复监听",app.TogglePause);
        void Draw(){list.ItemsSource=actions.Keys.Where(x=>x.Contains(keyword.Text.Trim(),StringComparison.OrdinalIgnoreCase)).ToArray();list.SelectedIndex=0;}
        void Run(){if(list.SelectedItem is string key){w.Close();Safe(actions[key]);}}
        keyword.TextChanged+=(_,_)=>Draw();list.MouseDoubleClick+=(_,_)=>Run();
        w.PreviewKeyDown+=(_,e)=>{
            if(e.Key==Key.Escape)w.Close();
            else if(e.Key==Key.Enter){e.Handled=true;Run();}
            else if(e.Key is Key.Up or Key.Down&&list.Items.Count>0){list.SelectedIndex=Math.Clamp(list.SelectedIndex+(e.Key==Key.Down?1:-1),0,list.Items.Count-1);list.ScrollIntoView(list.SelectedItem);e.Handled=true;}
        };
        Draw();w.Loaded+=(_,_)=>keyword.Focus();w.ShowDialog();
    }
    void EditOrder(){
        var w=Dialog("导航顺序",575,605);w.Owner=this;var p=Column(w);
        foreach(string name in new[]{"sidebar_order","quick_order"}){
            var keys=name=="sidebar_order"?links.Keys.ToArray():new[]{"今日记录","待办事项","剪贴板","备忘录"};
            p.Children.Add(Label((name=="quick_order"?"迷你窗":"工作台")+"  ·  拖动可排序"));
            var order=Workspace.Order(keys,app.Prefs[name]).ToList();
            var list=new ListBox{Height=name=="sidebar_order"?260:115,ItemsSource=order,FontSize=14};p.Children.Add(list);
            DragRows.Setup(list,(a,b)=>{
                var value=order[a];order.RemoveAt(a);order.Insert(b,value);list.Items.Refresh();list.SelectedIndex=b;
                app.Preferences(d=>d[name]=new JsonArray(order.Select(v=>(JsonNode?)v).ToArray()));SortNav();
            });
        }
        p.Children.Add(Button("完成",w.Close,true));w.ShowDialog();
    }
    internal void SortNav(){
        foreach(var b in links.Values)nav.Children.Remove(b);
        foreach(var key in Workspace.Order(links.Keys,app.Prefs["sidebar_order"]))nav.Children.Add(links[key]);
    }
}
