using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using static Qingyan.UI;
namespace Qingyan;

internal partial class WindowView
{
    internal void CheckBatch(){
        Search.Text="Chile";Reload();UpdateLayout();
        if(Batch.Visibility!=Visibility.Visible||HiddenMarks.Visibility!=Visibility.Visible||app.Chosen.Count!=2)throw new InvalidOperationException("多选状态异常");
        Search.Text="";Reload();PreviewRow(app.History.Rows[1]);UpdateLayout();
        if(Peek.ActualHeight<10)throw new InvalidOperationException("预览未展开");
    }
    Entry? shown;
    void PreviewRow(Entry? row){
        shown=row;
        Peek.Visibility=VisibleIf(row!=null);
        Photo.Source=null;Details.Text="";
        if(row==null)return;
        Details.Text=row.Text;
        if(row.Kind=="图片"){
            try{
                if(app.Data?.Image(row.Text) is string path){Photo.Source=Program.Bitmap(path,560);Details.Text="";}
                else Details.Text="原图缺失  ·  "+row.Text;
            }catch{Details.Text="无法读取此图片  ·  "+row.Text;}
        }
        Details.Visibility=VisibleIf(Photo.Source==null);
        Photo.Visibility=VisibleIf(Photo.Source!=null);
        Details.ScrollToHome();
    }
    void Dismiss(object sender,RoutedEventArgs e)=>PreviewRow(null);
    void FoldClick(object sender,RoutedEventArgs e)=>UI.Safe(()=>{
        app.Preferences(p=>p["fold_pins"]=!p.B("fold_pins"));Reload();
    });
}
internal sealed partial class Mini
{
    DockPanel? history;
    TextBox? phrase;
    ListBox? results;
    TextBlock? selection;
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern uint GetDoubleClickTime();
    readonly System.Windows.Threading.DispatcherTimer singleTap=new();
    Entry? tapping;bool doubleTap;
    bool Browsing=>history?.Visibility==Visibility.Visible;
    void ToggleHistory(){
        singleTap.Stop();
        if(history==null){
            singleTap.Interval=TimeSpan.FromMilliseconds(Math.Clamp(GetDoubleClickTime(),100u,2000u));
            singleTap.Tick+=(_,_)=>{
                singleTap.Stop();
                if(IsVisible&&IsActive&&Expanded&&Browsing&&tapping!=null&&ReferenceEquals(results?.SelectedItem,tapping))Safe(PreviewSelected);
                tapping=null;
            };
            Closed+=(_,_)=>singleTap.Stop();
            history=new DockPanel{Background=Color("#F4F8FD")};
            editor.Child=history;
            var top=new DockPanel();DockPanel.SetDock(top,Dock.Top);history.Children.Add(top);
            var close=Button("返回",ToggleHistory);DockPanel.SetDock(close,Dock.Right);top.Children.Add(close);
            phrase=Box();phrase.ToolTip="搜索文字与标签  ·  ↑ ↓ 选择  ·  回车复制或直贴";top.Children.Add(phrase);
            var footer=new WrapPanel();DockPanel.SetDock(footer,Dock.Bottom);history.Children.Add(footer);
            results=new ListBox{BorderThickness=new Thickness(0),Background=Brushes.Transparent,DisplayMemberPath="Summary",Foreground=app.Dark?Brushes.White:Ink,FontSize=14};
            ScrollViewer.SetHorizontalScrollBarVisibility(results,ScrollBarVisibility.Disabled);
            var style=new Style(typeof(ListBoxItem));style.Setters.Add(new Setter(Control.PaddingProperty,new Thickness(6,5,6,5)));results.ItemContainerStyle=style;
            history.Children.Add(results);
            void WithSelected(Action<Entry> action){if(results.SelectedItem is Entry row)action(row);}
            footer.Children.Add(Button("预览",PreviewSelected));
            footer.Children.Add(Button("收藏",()=>WithSelected(x=>app.Star(x.Text))));
            var mode=new CheckBox{Content="回车直贴",IsChecked=app.Prefs.B("p5_mini_direct"),VerticalAlignment=VerticalAlignment.Center};
            mode.Click+=(_,_)=>Safe(()=>app.Preferences(x=>x["p5_mini_direct"]=mode.IsChecked==true));footer.Children.Add(mode);
            footer.Children.Add(Button("选取",()=>WithSelected(x=>app.Mark(x.Text))));
            footer.Children.Add(Button("全选",()=>app.SelectMore(results.Items.OfType<Entry>())));
            footer.Children.Add(Button("收藏",()=>WithSelected(x=>app.Star(x.Text))));
            footer.Children.Add(Button("拼接",()=>{
                if(app.Chosen.Count==0)return;
                if(app.Data!=null){app.ArrangeMarks();return;}
                if(app.JoinText(0) is string t&&app.Copy(t))app.ClearMarks();
            },true));
            mode.Foreground=app.Dark?Brushes.White:Ink;selection=Label("");selection.Foreground=app.Dark?Brushes.White:Muted;footer.Children.Add(selection);
            selection.Cursor=Cursors.Hand;selection.ToolTip="单击移除筛选外的选择，没有隐藏项时清空选择";
            selection.MouseLeftButtonUp+=(_,_)=>{
                var visible=results.Items.OfType<Entry>().Select(x=>x.Text).ToHashSet();
                if(app.Chosen.RemoveAll(x=>!visible.Contains(x))==0)app.ClearMarks();else app.RefreshNotice();
            };
            phrase.TextChanged+=(_,_)=>ReloadRows();
            results.MouseLeftButtonUp+=(_,e)=>{if(ItemsControl.ContainerFromElement(results,e.OriginalSource as DependencyObject) is ListBoxItem&&Keyboard.Modifiers==ModifierKeys.None){
                    singleTap.Stop();
                    if(doubleTap)return;
                    tapping=results.SelectedItem as Entry;singleTap.Start();
                }};
            results.PreviewMouseLeftButtonDown+=(_,e)=>{
                doubleTap=e.ClickCount==2;if(!doubleTap||ItemsControl.ContainerFromElement(results,e.OriginalSource as DependencyObject) is not ListBoxItem hit||hit.Content is not Entry selected)return;
                singleTap.Stop();tapping=null;e.Handled=true;UseHistory(selected);
            };
            app.State+=UpdateMarks;app.Changed+=ReloadRows;
            Closed+=(_,_)=>{app.State-=UpdateMarks;app.Changed-=ReloadRows;};
            history.Visibility=Visibility.Collapsed;
        }
        if(Browsing){
            history.Visibility=Visibility.Collapsed;editor.Child=writing;results!.ItemsSource=null;note.Focus();return;
        }
        editor.Child=history;history.Visibility=Visibility.Visible;ReloadRows();phrase!.Focus();phrase.SelectAll();
    }
    internal void CheckHistory(){
        string original=note.Text;
        ToggleHistory();phrase!.Text="example.org";UpdateLayout();
        if(results!.Items.Count!=1||!Browsing||note.Text!=original)throw new InvalidOperationException("迷你历史查询异常");
    }
    void UpdateMarks(){
        if(!Browsing)return;
        var visible=results!.Items.OfType<Entry>().Select(x=>x.Text).ToHashSet();
        int hidden=app.Chosen.Count(x=>!visible.Contains(x));
        selection!.Text=app.Chosen.Count==0?$"{visible.Count} 条":$"已选 {app.Chosen.Count}"+(hidden>0?$" · 隐藏 {hidden}":"");
    }
    void ReloadRows(){
        if(!Browsing)return;
        var rows=app.History.Search(phrase!.Text,0,app.store.Labels);
        results!.ItemsSource=rows;results.SelectedIndex=rows.Length==0?-1:0;UpdateMarks();
    }
    async void UseHistory(Entry row){
        singleTap.Stop();if(!app.Prefs.B("p5_mini_direct")){app.Copy(row.Text);return;}
        if(await app.Send(row,false)&&IsVisible)Collapse();
    }
    bool HandleHistory(KeyEventArgs e){
        if(e.Key==Key.F&&Keyboard.Modifiers==ModifierKeys.Control){
            if(!Browsing)ToggleHistory();else{phrase!.Focus();phrase.SelectAll();}return true;
        }
        if(!Browsing)return false;
        if(e.Key==Key.Escape){if(phrase!.Text.Length!=0)phrase.Clear();else ToggleHistory();return true;}
        if(e.Key==Key.Enter){if(results!.SelectedItem is Entry row&&!e.IsRepeat)UseHistory(row);return true;}
        if(e.Key is Key.Up or Key.Down){
            if(results!.Items.Count>0){
                results.SelectedIndex=Math.Clamp(results.SelectedIndex+(e.Key==Key.Up?-1:1),0,results.Items.Count-1);
                results.ScrollIntoView(results.SelectedItem);
            }
            return true;
        }
        return false;
    }
}
