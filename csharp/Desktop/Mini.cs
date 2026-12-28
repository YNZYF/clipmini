using System;
using System.IO;
using System.Windows;
using System.Linq;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Controls;
using System.Windows.Threading;
using System.Text.Json.Nodes;
using System.Collections.Generic;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Mini:Window
{
    readonly Program app;
    readonly TextBox note;
    readonly TextBlock count;
    readonly DispatcherTimer leave=new(){Interval=TimeSpan.FromMilliseconds(820)};
    readonly Border editor,handle;
    readonly Grid root;
    readonly DockPanel writing;
    bool loading,collapsed,sliding,mouseDown;
    int edge,pageIndex;
    readonly double expandedWidth,expandedHeight;
    internal bool Expanded=>!collapsed;
    public Mini(Program host){
        app=host;
        var prefs=app.Prefs;
        leave.Interval=TimeSpan.FromMilliseconds(Math.Clamp(prefs.N("hide_ms",1250),120,6000));
        Title="轻延 · 迷你速记";WindowStyle=WindowStyle.None;AllowsTransparency=true;Background=Brushes.Transparent;
        ShowInTaskbar=false;ResizeMode=ResizeMode.NoResize;UseLayoutRounding=true;Topmost=prefs.B("p4_top",true);Opacity=Math.Clamp(prefs.N("opacity",100),50,100)/100d;FontFamily=new FontFamily("Microsoft YaHei UI");
        expandedWidth=Math.Clamp(prefs.N("mini_width",386),336,700);expandedHeight=Math.Clamp(prefs.N("mini_height",304),230,690);
        Width=expandedWidth;Height=expandedHeight;
        var area=SystemParameters.WorkArea;
        var saved=new Rect(prefs.N("p4_x"),prefs.N("p4_y"),Width,Height);
        if(new Rect(SystemParameters.VirtualScreenLeft,SystemParameters.VirtualScreenTop,SystemParameters.VirtualScreenWidth,SystemParameters.VirtualScreenHeight).IntersectsWith(saved)&&prefs.ContainsKey("p4_x"))
            area=new Rect(SystemParameters.VirtualScreenLeft,SystemParameters.VirtualScreenTop,SystemParameters.VirtualScreenWidth,SystemParameters.VirtualScreenHeight);
        Left=Math.Clamp(prefs.N("p4_x",(int)(area.Right-Width-18)),area.Left,Math.Max(area.Left,area.Right-Width));
        Top=Math.Clamp(prefs.N("p4_y",(int)(area.Top+area.Height*.24)),area.Top,Math.Max(area.Top,area.Bottom-Height));
        root=new Grid();Content=root;
        editor=new Border{Background=Color(app.Dark?"#FC1F3341":"#F8F5FAFF"),BorderBrush=Color("#ABC1D8EC"),BorderThickness=new Thickness(1),CornerRadius=new CornerRadius(21),Padding=new Thickness(13,8,13,9)};
        var body=writing=new DockPanel();editor.Child=body;root.Children.Add(editor);
        var bar=new DockPanel{Background=Brushes.Transparent};
        DockPanel.SetDock(bar,Dock.Top);body.Children.Add(bar);
        void Right(string title,Action action){var btn=Button(title,action);DockPanel.SetDock(btn,Dock.Right);bar.Children.Add(btn);}
        Right("×",Close);Right("贴边",Collapse);Right("主窗",()=>{app.ShowMain(true);Close();});
        Right("历史",ToggleHistory);var title=Label("  速记",17);title.Foreground=app.Dark?Brushes.AntiqueWhite:Ink;bar.Children.Add(title);
        bar.MouseLeftButtonDown+=(_,e)=>{
            if(e.ButtonState!=MouseButtonState.Pressed)return;
            editor.Background=Color(app.Dark?"#F01F3341":"#F0F5FAFF");mouseDown=true;try{DragMove();}finally{mouseDown=false;SavePosition();}
        };
        var line=new DockPanel();DockPanel.SetDock(line,Dock.Bottom);body.Children.Add(line);
        var save=Button("记入今天",Commit,true);DockPanel.SetDock(save,Dock.Right);line.Children.Add(save);
        line.Children.Add(Button("复制",()=>app.Copy(note!.Text)));
        count=Label("");count.Foreground=app.Dark?Brushes.Wheat:Muted;line.Children.Add(count);
        note=Box(app.Draft,100);note.Height=double.NaN;note.FontSize=Math.Clamp(prefs.N("mini_size",16),12,28);note.BorderThickness=new Thickness(0);
        note.Background=Brushes.Transparent;note.Foreground=app.Dark?Brushes.White:Ink;note.CaretBrush=note.Foreground;
        app.Enhance(note,true);body.Children.Add(note);
        handleMenu();
        void handleMenu(){
            var menu=new ContextMenu();
            foreach(var name in Workspace.Order(["今日记录","待办事项","备忘录","剪贴板"],app.Prefs["quick_order"])){
                var entry=new MenuItem{Header=name};entry.Click+=(_,_)=>{if(name=="剪贴板"){if(!Browsing)ToggleHistory();}else app.Desk(name);};menu.Items.Add(entry);
            }
            var ai=new MenuItem{Header="AI 处理草稿"};ai.Click+=(_,_)=>app.ToggleAssistant(note.Text);menu.Items.Add(ai);
            var layout=new MenuItem{Header="迷你排布"};layout.Click+=(_,_)=>app.ArrangeMini();menu.Items.Add(layout);
            bar.ContextMenu=menu;
        }
        note.TextChanged+=(_,_)=>{if(!loading)app.EditDraft(note.Text);UpdateCount();};
        handle=new Border{Visibility=Visibility.Collapsed,CornerRadius=new CornerRadius(22),Background=Blue,Cursor=Cursors.Hand,ToolTip="轻延 · 展开速记",Child=new DockFace(prefs.S("dock_face","cloud"),!prefs.B("reduce_motion")&&SystemParameters.ClientAreaAnimation)};
        root.Children.Add(handle);
        handle.ContextMenu=bar.ContextMenu;
        handle.MouseWheel+=(_,e)=>{
            var order=Workspace.Order(["今日记录","待办事项","备忘录","剪贴板"],app.Prefs["quick_order"]);
            pageIndex=(pageIndex+(e.Delta>0?-1:1)+order.Length)%order.Length;app.Desk(order[pageIndex]);e.Handled=true;
        };
        handle.MouseLeftButtonUp+=(_,_)=>Expand(true);
        var hover=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(Math.Clamp(prefs.N("hover_ms",350),1,3000))};
        hover.Tick+=(_,_)=>{hover.Stop();if(IsVisible&&collapsed&&handle.IsMouseOver&&handle.ContextMenu?.IsOpen!=true)Expand(false);};
        handle.MouseEnter+=(_,_)=>{if(prefs.S("activation")!="点击")hover.Start();};
        handle.MouseLeave+=(_,_)=>hover.Stop();Closed+=(_,_)=>hover.Stop();
        leave.Tick+=(_,_)=>{leave.Stop();if(!collapsed&&!IsMouseOver&&!mouseDown&&!IsKeyboardFocusWithin&&bar.ContextMenu?.IsOpen!=true&&Docked())Collapse();};
        MouseEnter+=(_,_)=>leave.Stop();MouseLeave+=(_,_)=>leave.Start();Deactivated+=(_,_)=>leave.Start();
        PreviewKeyDown+=(_,e)=>{
            if(HandleHistory(e)){e.Handled=true;return;}
            if(e.Key==Key.Escape){Close();e.Handled=true;}
            if(e.Key==Key.Enter&&Keyboard.Modifiers==ModifierKeys.Control){Safe(Commit);e.Handled=true;}
        };
        BindGlass();app.DraftChanged+=SyncDraft;
        Closed+=(_,_)=>{leave.Stop();app.DraftChanged-=SyncDraft;if(!collapsed)SavePosition();};
        Loaded+=(_,_)=>{var screen=Native.WorkArea(this);
            Left=Math.Clamp(Left,screen.Left,Math.Max(screen.Left,screen.Right-Width));Top=Math.Clamp(Top,screen.Top,Math.Max(screen.Top,screen.Bottom-Height));
            note.CaretIndex=note.Text.Length;note.Focus();};UpdateCount();
    }
    void UpdateCount(){count.Text="  "+note.Text.Length+" 字";}
    void SyncDraft(){
        if(note.Text==app.Draft)return;
        loading=true;note.Text=app.Draft;note.CaretIndex=note.Text.Length;loading=false;UpdateCount();
    }
    void SavePosition(){
        if(app.Data==null||collapsed||app.Ending)return;
        Safe(()=>app.Preferences(d=>{d["p4_x"]=(int)Left;d["p4_y"]=(int)Top;}));
    }
    double[] Gaps(Rect a)=>[Math.Abs(Left-a.Left),Math.Abs(Left+Width-a.Right),Math.Abs(Top-a.Top),Math.Abs(Top+Height-a.Bottom)];
    bool Docked()=>Gaps(Native.WorkArea(this)).Min()<=12;
    void Place(Rect a){
        Left=edge==0?a.Left:edge==1?a.Right-Width:Math.Clamp(Left,a.Left,Math.Max(a.Left,a.Right-Width));
        Top=edge==2?a.Top:edge==3?a.Bottom-Height:Math.Clamp(Top,a.Top,Math.Max(a.Top,a.Bottom-Height));
    }
    internal void Collapse(){
        if(collapsed||sliding)return;
        var a=Native.WorkArea(this);var gaps=Gaps(a);edge=Array.IndexOf(gaps,gaps.Min());
        SavePosition();editor.Background=null;collapsed=true;editor.Visibility=Visibility.Collapsed;handle.Visibility=Visibility.Visible;
        Width=Height=Math.Clamp(app.Prefs.N("dock_size",100)*.44,33,88);
        handle.CornerRadius=new CornerRadius(Width*.43);Place(a);
    }
    internal void Expand(bool activate){
        if(!collapsed)return;
        collapsed=false;
        var a=Native.WorkArea(this);Width=expandedWidth;Height=expandedHeight;Place(a);
        Frost();editor.Visibility=Visibility.Visible;handle.Visibility=Visibility.Collapsed;
        if(SystemParameters.ClientAreaAnimation&&!app.Prefs.B("reduce_motion")){
            var move=new TranslateTransform();editor.RenderTransform=move;
            var slide=new DoubleAnimation(edge is 0 or 2?-52:52,0,TimeSpan.FromMilliseconds(175)){EasingFunction=new BackEase{Amplitude=.25,EasingMode=EasingMode.EaseOut}};
            sliding=true;slide.Completed+=(_,_)=>sliding=false;move.BeginAnimation(edge<2?TranslateTransform.XProperty:TranslateTransform.YProperty,slide);
        }
        if(activate){Activate();if(Browsing)phrase!.Focus();else note.Focus();}
    }
    void Commit(){
        if(app.Data==null){app.Desk();return;}
        if(string.IsNullOrWhiteSpace(note.Text))return;
        var row=new JsonObject{["id"]=J.Id(),["date"]=J.Now,["time"]=DateTime.Now.ToString("HH:mm:ss"),["text"]=note.Text,["tags"]=new JsonArray()};
        new Work(app.Data).Write("notes",row);note.Clear();app.SaveNow();app.NotifyNote();
    }
}
internal sealed partial class Program
{
    Mini? mini;
    internal event Action? DraftChanged;
    internal JsonObject Prefs=new();
    internal string Theme=>"深色"==Prefs.S("appearance")?"敦煌":Prefs.S("appearance") is "松烟" or "杏茶" or "暮紫" or "跟随系统"?Prefs.S("appearance"):Dark?"敦煌":"青花";
    internal void Preferences(Action<JsonObject> update){
        var settings=Prefs.DeepClone().AsObject();update(settings);
        Data?.Change(["floating"],data=>data["floating"]=settings.DeepClone());
        Prefs=settings;
    }
    internal void ResetPrefs(){
        Prefs=Data?.Load("floating")["floating"] as JsonObject??new JsonObject();
        if(Data!=null&&Prefs.ContainsKey("appearance"))Dark=DarkMode(Prefs.S("appearance"));
    }
    static bool DarkMode(string value)=>value=="深色"||value=="跟随系统"&&Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize","AppsUseLightTheme",1) is 0;
    internal void ApplyTheme(string value){
        Preferences(p=>p["appearance"]=value);
        Dark=DarkMode(value);Persist();State?.Invoke();
        RedrawMini();
    }
    internal void ArrangeMini(){
        if(Data==null){Desk("资料库");return;}
        if(mini==null||Busy)return;
        Safe(()=>{var view=new Studio(this);try{view.Go("今日记录");view.Layout(true,mini);}finally{view.Close();}});
    }
    internal void RedrawMini(){
        if(mini!=null){bool small=!mini.Expanded;mini.Close();OpenMini(small);}
    }
    internal void NotifyNote(){desk?.Reload();Message("已记入今天");}
    internal void OpenMini(bool dock=false){
        if(ending||diagnostic||snipping)return;
        if(!dock&&Native.CanTarget(Native.GetForegroundWindow()))Remember();
        if(mini==null){mini=new Mini(this);mini.Closed+=(_,_)=>mini=null;mini.Show();}
        if(dock)mini.Collapse();else{mini.Expand(true);mini.Activate();}
    }
    internal void ToggleMini(){
        if(mini?.Expanded==true)mini.Close();else OpenMini();
    }
}
