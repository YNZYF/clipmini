using System.Linq;
using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Input;
using System.Windows.Threading;

namespace Qingyan;
internal partial class WindowView : Window
{
    private readonly Program app;
    private readonly Backdrop scene;
    private readonly bool quick;
    private bool ready,direct;
    private int filter;
    private bool? lastDark;private string lastTheme="";
    internal bool NotesOpen=>Notes.Visibility==Visibility.Visible;
    private readonly DispatcherTimer debounce=new(){Interval=TimeSpan.FromMilliseconds(85)};
    private static Visibility VisibleIf(bool b)=>b?Visibility.Visible:Visibility.Collapsed;
    private SolidColorBrush Brush(string key)=>(SolidColorBrush)Resources[key];
    public WindowView(Program host,bool floating){
        app=host;quick=floating;direct=!floating&&app.Prefs.B("p5_direct");
        InitializeComponent();
        scene=new Backdrop(this);Scenery.Children.Add(scene);
        if(quick){
            Width=Math.Clamp(app.Prefs.N("clip_width",436),420,880);Height=Math.Clamp(app.Prefs.N("clip_height",470),365,940);ShowActivated=false;ShowInTaskbar=false;Topmost=true;Focusable=false;
            Hub.Visibility=Tabs.Visibility=SearchBar.Visibility=Build.Visibility=ExitApp.Visibility=Perf.Visibility=Min.Visibility=Visibility.Collapsed;
            Other.Visibility=Visibility.Collapsed;Stay.Visibility=Grip.Visibility=Visibility.Visible;KeepOpen=app.Prefs.B("clip_pinned");Stay.Content=KeepOpen?"已固定":"固定";Brand.Text="剪贴板";QuickGrid.Visibility=Visibility.Visible;Body.Margin=new Thickness(14,11,14,11);
        }else{
            app.Enhance(Draft,false);Draft.Text=app.Draft;app.DraftChanged+=SyncDraft;
            Width=Math.Min(Width,SystemParameters.WorkArea.Width);
            Height=Math.Min(Height,SystemParameters.WorkArea.Height);
        }
        SourceInitialized+=(_,_)=>{Native.Setup(this,quick);if(quick)Native.NearPointer(this);};
        Loaded+=(_,_)=>{
            if(SystemParameters.ClientAreaAnimation&&!app.Prefs.B("reduce_motion"))
                Shell.BeginAnimation(OpacityProperty,new DoubleAnimation(.6,1,TimeSpan.FromMilliseconds(130)));
        };
        Closing+=(_,e)=>{
            if(!quick&&!app.Ending&&!app.TrayOk){
                e.Cancel=true;WindowState=WindowState.Minimized;
            }
        };
        Closed+=(_,_)=>{
            debounce.Stop();app.DraftChanged-=SyncDraft;EndAssistant();app.State-=Refresh;app.Changed-=Reload;app.WindowClosed(this);
        };
        debounce.Tick+=(_,_)=>{debounce.Stop();Reload();};
        app.State+=Refresh;app.Changed+=Reload;
        ready=true;Refresh();Reload();DraftInfo();
    }
    private void Colors(){
        if(lastDark==app.Dark&&lastTheme==app.Theme)return;lastDark=app.Dark;lastTheme=app.Theme;
        void Put(string key,string light,string dark){
            var b=new SolidColorBrush((Color)ColorConverter.ConvertFromString(app.Dark?dark:light));b.Freeze();Resources[key]=b;
        }
        Put("Ink","#132F49","#FFF3D8");Put("Sub","#4D657A","#D5C9B3");
        Put("Accent","#1458AA","#F2BE70");Put("On","#FFFFFF","#352415");
        Put("Tint","#DEECFC","#523E32");Put("Card","#DBFFFFFF","#E2293947");
        Put("Edge","#B7CDE2F1","#4FC6AE8D");Put("Hover","#F1F8FF","#374754");
        Put("Sun","#E8BA71","#C47D36");Put("Mist","#77ACD2","#B2773B");
        var tone=app.Theme switch{
            "松烟"=>new[]{"#236954","#D8EEE4","#F3FAF5","#87BCA2"},
            "杏茶"=>new[]{"#955026","#F8E2C9","#FFF8ED","#D0A87A"},
            "暮紫"=>new[]{"#684A94","#EAE1FA","#F9F6FF","#A398CD"},_=>null};
        if(tone!=null){
            Put("Accent",tone[0],tone[0]);Put("Tint",tone[1],tone[1]);Put("Mist",tone[3],tone[3]);
            Resources["Canvas"]=new LinearGradientBrush(UI.Color(tone[1]).Color,UI.Color(tone[2]).Color,84);return;
        }
        Resources["Canvas"]=new LinearGradientBrush((Color)ColorConverter.ConvertFromString(app.Dark?"#FC142839":"#F6E4F1FD"),
            (Color)ColorConverter.ConvertFromString(app.Dark?"#FC17212E":"#FCF4F9FF"),84);
    }
    private void Active(Button b,bool on){
        b.Background=on?Brush("Accent"):Brushes.Transparent;
        b.Foreground=Brush(on?"On":"Sub");
    }
    private void Refresh(){
        Colors();scene.Apply(app,Brush("Mist"),Brush("Sun"),quick);PaintMarks();Mode.Content=app.Theme+" ◑";
        Active(ClipsTab,!NotesOpen);Active(NoteTab,NotesOpen);
        Active(All,filter==0);Active(Pinned,filter==1);Active(Links,filter==2);
        Active(GridMode,app.Grid);Active(QuickGrid,app.Grid);Active(Pause,app.Paused);Active(Direct,direct);
        Direct.Content=direct?"回车直贴":"回车复制";
        GridMode.Content=QuickGrid.Content=app.Grid?"表格 ✓":"表格";
        Pause.Content=app.Paused?"恢复":"暂停";
        GridMode.Visibility=Direct.Visibility=VisibleIf(!NotesOpen);
        Hint.Text=quick?"单击正文粘贴 · Esc 收起":direct?"双击正文或回车，粘贴到唤起前的窗口":"↑ ↓ 选择     Enter 复制     Ctrl+F 搜索     Alt+V 直贴";
        Revert.Visibility=VisibleIf(app.CanUndo);
        Dot.Fill=app.Failed||app.Paused?Brushes.DarkOrange:Brush("Accent");
        Active(Images,filter==3);Images.Visibility=VisibleIf(app.store.Active!=null);
        string baseStatus=app.Paused?"已暂停记录":app.store.Active!=null?"图文记录 · 本地副本 · "+(app.Privacy=="local"?"本机":app.Privacy=="sync"?(app.Prefs.B("p4_pause_sync")?"暂停同步":app.Prefs.S("p4_auto_sync")==""?"手动同步":"自动同步"):"离线"):quick?"仅文字 · 当前用户加密保存":"文字记录 · 本机加密 · 与旧版资料隔离";
        Status.Text=app.Failed?"保存失败，请检查磁盘空间":app.Notice!=""?app.Notice:app.CanUndo?$"已删除 {app.RemovedCount} 条":app.KeysWarning!=""?app.KeysWarning:baseStatus;
        Status.ToolTip=app.Hotkeys+"\n"+Status.Text;
        EmptyTitle.Text=Search.Text!=""?"没有匹配的文字":filter==1?"还没有置顶记录":filter==2?"还没有复制链接":app.Paused?"已暂停记录":"在其他应用复制一段文字";
        EmptyHelp.Text=Search.Text!=""?"试试更短的关键词":filter!=0?"切回全部，查看其他记录":app.Paused?"点恢复后继续记录":"这里只记录启动后新复制的文字";
    }
    private void Reload(){
        var selected=Rows.SelectedItem as Entry;
        var data=app.History.Search(Search.Text,filter,app.store.Labels);
        if(more!="全部"){
            if(!app.Kinds().Contains(more))more="全部";
            else data=data.Where(x=>app.MatchKind(x,more)).ToArray();
        }
        Other.Content=more=="全部"?"分类 ▾":more.Length>7?more[..7]+"…":more;Active(Other,more!="全部");
        bool fold=app.Prefs.B("fold_pins");
        Fold.Content=fold?"展开置顶":"折叠置顶";Fold.Visibility=VisibleIf(!quick&&filter==0&&more=="全部"&&Search.Text==""&&data.Any(x=>x.Pinned));
        if(fold&&Fold.Visibility==Visibility.Visible&&data.Any(x=>!x.Pinned))data=data.Where(x=>!x.Pinned).ToArray();
        if(shown!=null&&!data.Any(x=>ReferenceEquals(shown,x)))PreviewRow(null);
        Rows.ItemsSource=data;
        Rows.SelectedIndex=data.Length==0?-1:selected!=null&&Array.IndexOf(data,selected)>=0?Array.IndexOf(data,selected):0;
        Count.Text=data.Length+" 条";Empty.Visibility=VisibleIf(data.Length==0);
        Placeholder.Visibility=VisibleIf(Search.Text.Length==0);ClearSearch.Visibility=VisibleIf(Search.Text.Length!=0);
        Refresh();
    }
    internal void OpenPage(bool note){
        EndAssistant();
        if(quick)return;
        Notes.Visibility=VisibleIf(note);Library.Visibility=VisibleIf(!note);Refresh();
        if(note){Draft.Focus();Draft.CaretIndex=Draft.Text.Length;}else{Search.Focus();Search.SelectAll();}
    }
    internal void CheckLayout(){
        UpdateLayout();
        if(Body.ActualWidth<=0||Body.ActualHeight<=0 || (!NotesOpen&&Rows.Items.Count!=3))throw new InvalidOperationException("Layout");
    }
    private void KeyAction(object sender,KeyEventArgs e){
        if(assistant!=null){if(e.Key==Key.Escape){EndAssistant();e.Handled=true;}return;}
        if(e.Key==Key.Escape){
            if(!NotesOpen&&shown!=null)PreviewRow(null);else if(!NotesOpen&&Search.Text.Length>0)Search.Clear();else Close();e.Handled=true;return;
        }
        if(!quick&&e.Key==Key.K&&Keyboard.Modifiers==ModifierKeys.Control){app.Desk("全局搜索");e.Handled=true;return;}
        if(NotesOpen||Details.IsKeyboardFocusWithin)return;
        if(Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.Z&&app.CanUndo&&Search.Text==""){app.Undo();e.Handled=true;return;}
        if(Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.Space&&Rows.SelectedItem is Entry current){app.Mark(current.Text);e.Handled=true;return;}
        if(e.Key==Key.F&&Keyboard.Modifiers==ModifierKeys.Control){Search.Focus();Search.SelectAll();e.Handled=true;return;}
        if(e.Key is not (Key.Up or Key.Down or Key.Enter))return;
        if(debounce.IsEnabled){debounce.Stop();Reload();}
        if(Rows.Items.Count==0)return;
        if(e.Key==Key.Enter){
            if(!e.IsRepeat&&Rows.SelectedItem is Entry row)Choose(row);
        }else{
            Rows.SelectedIndex=Math.Clamp(Rows.SelectedIndex+(e.Key==Key.Down?1:-1),0,Rows.Items.Count-1);
            Rows.ScrollIntoView(Rows.SelectedItem);
        }
        e.Handled=true;
    }
    private void Choose(Entry e){if(quick||direct)_=app.Send(e,quick);else app.Copy(e.Text);}
    private Entry? activePress;
    private void RowRelease(object sender,MouseButtonEventArgs e){
        var row=activePress;activePress=null;
        if(row==null&&!quick&&((FrameworkElement)sender).DataContext is Entry item&&ReferenceEquals(Rows.SelectedItem,item))PreviewRow(item);
        if(row!=null&&ReferenceEquals(((FrameworkElement)sender).DataContext,row)){e.Handled=true;Choose(row);}
    }
    private void RowClick(object sender,MouseButtonEventArgs e){
        if(((FrameworkElement)sender).DataContext is not Entry row)return;
        e.Handled=true;Rows.SelectedItem=row;
        activePress=(quick||e.ClickCount==2)?row:null;
    }
    private void OnSearch(object sender,TextChangedEventArgs e){if(ready){debounce.Stop();debounce.Start();}}
    private void ClearClick(object sender,RoutedEventArgs e){Search.Clear();Search.Focus();}
    private void FilterClick(object sender,RoutedEventArgs e){more="全部";filter=sender==Pinned?1:sender==Links?2:sender==Images?3:0;Reload();}
    private void DirectClick(object sender,RoutedEventArgs e){UI.Safe(()=>{app.Preferences(x=>x["p5_direct"]=!direct);direct=!direct;Refresh();});}
    private void DeskClick(object sender,RoutedEventArgs e)=>app.Desk();
    private void StarClick(object sender,RoutedEventArgs e)=>app.Star(((Entry)((Button)sender).DataContext).Text);
    private void GridClick(object sender,RoutedEventArgs e)=>app.ToggleGrid();
    private void PauseClick(object sender,RoutedEventArgs e)=>app.TogglePause();
    private void ThemeClick(object sender,RoutedEventArgs e)=>app.ToggleTheme();
    private void PinClick(object sender,RoutedEventArgs e)=>app.Pin((Entry)((Button)sender).DataContext);
    private void CopyClick(object sender,RoutedEventArgs e)=>app.Copy(((Entry)((Button)sender).DataContext).Text);
    private void DeleteClick(object sender,RoutedEventArgs e)=>app.Delete((Entry)((Button)sender).DataContext);
    private void UndoClick(object sender,RoutedEventArgs e)=>app.Undo();
    private void SyncDraft(){if(Draft.Text!=app.Draft)ResetDraft();}
    internal void ResetDraft(){direct=app.Prefs.B("p5_direct");ready=false;Draft.Text=app.Draft;ready=true;DraftInfo();}
    private void DraftEdit(object sender,TextChangedEventArgs e){if(ready){app.EditDraft(Draft.Text);DraftInfo();}}
    private void DraftInfo(){DraftHint.Visibility=VisibleIf(Draft.Text.Length==0);DraftCount.Text=Draft.Text.Length+" 字符 · 本机独立草稿";}
    private void CopyDraft(object sender,RoutedEventArgs e)=>app.Copy(Draft.Text);
    private void GoNote(object sender,RoutedEventArgs e)=>app.ShowMain(true);
    private void PageClick(object sender,RoutedEventArgs e)=>OpenPage(sender==NoteTab);
    private void MinClick(object sender,RoutedEventArgs e)=>WindowState=WindowState.Minimized;
    private void CloseClick(object sender,RoutedEventArgs e)=>Close();
    private void ExitClick(object sender,RoutedEventArgs e)=>app.Quit();
    private void MeasureClick(object sender,RoutedEventArgs e)=>app.Measure();
    private void Drag(object sender,MouseButtonEventArgs e){
        if(e.LeftButton!=MouseButtonState.Pressed)return;
        if(quick)StartMove(e,false);else DragMove();
    }
}
