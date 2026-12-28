using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using System.Windows.Threading;
using System.Text.Json.Nodes;
using static Qingyan.UI;
namespace Qingyan;

internal sealed partial class Studio
{
    readonly Border surface=new();
    readonly Backdrop studioScene;
    void Palette(){
        bool dark=app.Dark;
        var fg=dark?Color("#EBF3FC"):Ink;
        var sub=dark?Color("#BCD1E5"):Muted;
        var (a,b,c,accent)=app.Theme switch{
            "松烟"=>("#D8EEE4","#F3FAF5","#87BCA2","#236954"),
            "杏茶"=>("#F8E2C9","#FFF8ED","#D0A87A","#955026"),
            "暮紫"=>("#EAE1FA","#F9F6FF","#A398CD","#684A94"),
            _ when dark=>("#142638","#29354C","#B2773B","#85592B"),
            _=>("#D7EAFB","#F1F6FD","#77ACD2","#1458AA")};
        Background=new LinearGradientBrush(Color(a).Color,Color(b).Color,64);
        studioScene.Apply(app,Color(c),Color(dark?"#C47D36":"#E8BA71"),false);
        surface.Background=Color(dark?"#EE192938":"#EAFFFFFF");
        heading.Foreground=fg;status.Foreground=sub;
        search.Background=dark?Color("#293E51"):Brushes.White;search.Foreground=search.CaretBrush=fg;
        foreach(var label in nav.Children.OfType<TextBlock>())label.Foreground=fg;
        foreach(var (name,navButton) in links){
            navButton.Foreground=name==section?Brushes.White:fg;
            navButton.Background=name==section?Color(accent):Brushes.Transparent;
        }
        if(dark)Tone(body);
    }
    void Tone(DependencyObject obj){
        if(!app.Dark)return;
        if(obj is TextBlock text){if(text.Foreground==Ink||text.Foreground==Muted)text.Foreground=Color(text.Foreground==Ink?"#EFF7FE":"#C2D7E9");return;}
        if(obj is ListBox list){list.Background=Color("#23374A");list.Foreground=Brushes.White;return;}
        if(obj is TextBox box){box.Background=Color("#2B4156");box.CaretBrush=box.Foreground=Brushes.White;return;}
        if(obj is CheckBox cb){cb.Foreground=Brushes.White;return;}
        if(obj is Button button){if(button.Background==Pale){button.Background=Color("#304A64");button.Foreground=Color("#D4EBFF");}return;}
        if(obj is Panel or Border or ScrollViewer)foreach(var node in LogicalTreeHelper.GetChildren(obj).OfType<DependencyObject>())Tone(node);
    }
    static void KeepOnScreen(Window w){
        var a=Native.WorkArea(w);
        w.Left=Math.Clamp(w.Left,a.Left,Math.Max(a.Left,a.Right-w.Width));
        w.Top=Math.Clamp(w.Top,a.Top,Math.Max(a.Top,a.Bottom-w.Height));
    }
}
internal sealed partial class Program
{
    internal void QueueReport(string text){
        if(string.IsNullOrWhiteSpace(text))return;
        if(Confirm($"将报表放入本机粘贴队列？前面还有 {Queue.Count} 条。请在目标输入框按逐条粘贴快捷键（默认 Ctrl+Alt+N），再自行确认发送。")){
            Queue.Enqueue(new(text,default));Message("报表已排到第 "+Queue.Count+" 位");RefreshNotice();
        }
    }
}
internal partial class WindowView
{
    void DraftAI(object sender,RoutedEventArgs e){
        var menu=new ContextMenu{PlacementTarget=(Button)sender};
        string text=Draft.SelectedText.Length>0?Draft.SelectedText:Draft.Text;
        foreach(string name in new[]{"自由提问","整理日报","提取待办，每行一项","润色","翻译为智利西班牙语"}){
            var item=new MenuItem{Header=name};
            item.Click+=(_,_)=>Safe(()=>InlineAI((name=="自由提问"?"":name+"\n")+text));menu.Items.Add(item);
        }
        menu.IsOpen=true;
    }
}
