using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
namespace Qingyan;

internal sealed partial class Program
{
    internal readonly List<string> Chosen=new();
    internal void TrimSelection(){
        if(Chosen.Count==0)return;
        var live=History.Rows.Select(x=>x.Text).ToHashSet();
        Chosen.RemoveAll(x=>!live.Contains(x));
    }
    internal void Mark(string text){
        if(text.StartsWith("[图片] ")){Message("图片可单独复制或收藏");return;}
        if(!Chosen.Remove(text))Chosen.Add(text);
        RefreshNotice();
    }
    internal void SelectMore(IEnumerable<Entry> entries){
        var seen=Chosen.ToHashSet();
        foreach(var row in entries)if(!row.Text.StartsWith("[图片] ")&&seen.Add(row.Text))Chosen.Add(row.Text);
        RefreshNotice();
    }
    internal void ClearMarks(){Chosen.Clear();RefreshNotice();}
    internal string? JoinText(int sep){
        if(Chosen.Sum(x=>(long)x.Length+2)>History.TextLimit){Message("拼接超过 200 万字，请减少选择或使用队列");return null;}
        return string.Join(new[]{"\r\n"," ","，",""}[Math.Clamp(sep,0,3)],Chosen);
    }
    internal void EnqueueMarked(){
        if(Chosen.Count==0)return;
        foreach(var text in Chosen)Queue.Enqueue(new(text,default));
        ClearMarks();Message($"队列共 {Queue.Count} 条，按 Ctrl+Alt+N 逐条粘贴");
    }
    internal void ArrangeMarks(){
        if(Data==null)return;
        Desk("剪贴板");if(!Busy&&desk?.IsVisible==true&&desk.IsEnabled)UI.Safe(desk.ArrangeSelection);
    }
}
internal sealed partial class Studio
{
    internal void ArrangeSelection()=>Join();
}
internal partial class WindowView
{
    private readonly HashSet<Button> marks=new();
    int separator;
    internal bool KeepOpen{get;private set;}
    void StayClick(object sender,RoutedEventArgs e){KeepOpen=!KeepOpen;UI.Safe(()=>app.Preferences(p=>p["clip_pinned"]=KeepOpen));Active(Stay,KeepOpen);Stay.Content=KeepOpen?"已固定":"固定";}
    void MarkLoaded(object sender,RoutedEventArgs e){var b=(Button)sender;marks.Add(b);PaintMark(b);}
    void MarkUnloaded(object sender,RoutedEventArgs e)=>marks.Remove((Button)sender);
    void MarkContext(object sender,DependencyPropertyChangedEventArgs e){if(ready)PaintMark((Button)sender);}
    void PaintMark(Button b){
        if(b.DataContext is not Entry row)return;
        int i=app.Chosen.IndexOf(row.Text);
        b.Visibility=VisibleIf(!row.Text.StartsWith("[图片] "));b.Content=i<0?"＋":(i+1).ToString();
        Active(b,i>=0);
    }
    void MarkClick(object sender,RoutedEventArgs e){if(((Button)sender).DataContext is Entry row)app.Mark(row.Text);}
    void PaintMarks(){
        foreach(var b in marks.ToArray())PaintMark(b);
        int n=app.Chosen.Count;
        Batch.Visibility=VisibleIf(n>0);if(n==0)return;
        var visible=Rows.Items.OfType<Entry>().Select(x=>x.Text).ToHashSet();
        int hidden=app.Chosen.Count(x=>!visible.Contains(x));
        Total.Text=$"已选 {n}";HiddenMarks.Content=$"移除筛选外 {hidden}";HiddenMarks.Visibility=VisibleIf(hidden>0);
        JoinAction.Content=quick?"拼接粘贴":app.Data!=null?"预览拼接":"拼接复制";
        Separator.Visibility=VisibleIf(quick||app.Data==null);
        Separator.Content=new[]{"换行","空格","逗号","无分隔"}[separator];
        BatchDelete.Visibility=VisibleIf(!quick);
    }
    void NextSeparator(object sender,RoutedEventArgs e){separator=(separator+1)%4;PaintMarks();}
    void HideClick(object sender,RoutedEventArgs e){
        var visible=Rows.Items.OfType<Entry>().Select(x=>x.Text).ToHashSet();
        app.Chosen.RemoveAll(x=>!visible.Contains(x));app.RefreshNotice();
    }
    void SelectClick(object sender,RoutedEventArgs e){if(debounce.IsEnabled){debounce.Stop();Reload();}app.SelectMore(Rows.Items.OfType<Entry>());}
    void ResetClick(object sender,RoutedEventArgs e)=>app.ClearMarks();
    void QueueClick(object sender,RoutedEventArgs e)=>app.EnqueueMarked();
    void RemoveClick(object sender,RoutedEventArgs e){
        var entries=app.Chosen.Select(t=>app.History.Rows.FirstOrDefault(x=>x.Text==t)).OfType<Entry>().ToArray();
        if(entries.Length>0&&UI.Confirm($"删除全部已选的 {entries.Length} 条历史（包括筛选外的项目）？\n8 秒内可撤销，独立收藏不受影响。"))app.DeleteMany(entries);
    }
    async void JoinClick(object sender,RoutedEventArgs e){
        if(!quick&&app.Data!=null){app.ArrangeMarks();return;}
        var selection=app.Chosen.ToArray();var text=app.JoinText(separator);
        if(string.IsNullOrEmpty(text))return;
        bool success=quick?await app.Send(new(text,default),true):app.Copy(text);
        if(success&&app.Chosen.SequenceEqual(selection))app.ClearMarks();
    }
    private void ResizeStart(object sender,MouseButtonEventArgs e)=>StartMove(e,true);
    private void StartMove(MouseButtonEventArgs e,bool resize){
        if(!quick||!CaptureMouse())return;
        e.Handled=true;
        var start=PointToScreen(e.GetPosition(this));var dpi=VisualTreeHelper.GetDpi(this);
        double x=Left,y=Top,width=Width,height=Height;
        void Move(object o,MouseEventArgs arg){
            if(arg.LeftButton!=MouseButtonState.Pressed){ReleaseMouseCapture();return;}
            var delta=PointToScreen(arg.GetPosition(this))-start;
            double dx=delta.X/dpi.DpiScaleX,dy=delta.Y/dpi.DpiScaleY;
            if(resize){Width=Math.Clamp(width+dx,420,880);Height=Math.Clamp(height+dy,365,940);}
            else{Left=x+dx;Top=y+dy;}
        }
        void End(object o,MouseButtonEventArgs arg){arg.Handled=true;ReleaseMouseCapture();}
        void Lost(object o,MouseEventArgs arg){
            MouseMove-=Move;PreviewMouseLeftButtonUp-=End;LostMouseCapture-=Lost;
            if(resize&&!app.Ending)UI.Safe(()=>app.Preferences(p=>{p["clip_width"]=(int)Width;p["clip_height"]=(int)Height;}));
        }
        MouseMove+=Move;PreviewMouseLeftButtonUp+=End;LostMouseCapture+=Lost;
    }
}
