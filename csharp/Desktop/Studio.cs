using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using System.Windows.Threading;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio:Window
{
    readonly Program app;
    Profile Db=>app.Data??throw new InvalidOperationException("请先打开资料库");
    Work Work=>new(Db);
    readonly StackPanel nav=new();
    readonly TextBox search=Box();
    readonly TextBlock heading=Label("",23),status=Label("");
    readonly DockPanel body=new();
    readonly DispatcherTimer typing=new(){Interval=TimeSpan.FromMilliseconds(130)};
    readonly Dictionary<string,Button> links=new();
    string section="",filter="全部",scope="";
    DateTime day=DateTime.Today;
    JsonObject data=new();
    bool loading;

    internal Studio(Program app){
        this.app=app;
        Title="轻延   /   工作台";Width=Math.Min(1010,SystemParameters.WorkArea.Width);Height=Math.Min(730,SystemParameters.WorkArea.Height);
        MinWidth=660;MinHeight=450;WindowStartupLocation=WindowStartupLocation.CenterScreen;
        FontFamily=new FontFamily("Microsoft YaHei UI");FontSize=14;Foreground=Ink;UseLayoutRounding=true;
        Background=new LinearGradientBrush(Color("#D7EAFB").Color,Color("#F1F6FD").Color,64);
        DockPanel root=new(){Margin=new Thickness(16)};
        var canvas=new Grid();Content=canvas;studioScene=new Backdrop(this);canvas.Children.Add(studioScene);canvas.Children.Add(root);
        nav.Width=133;nav.Children.Add(Label("  轻延",23));nav.Children.Add(Label("   工作台    4.0.0"));
        foreach(var name in new[]{"全局搜索","今日记录","待办事项","专注计时","每日回顾","灵机一动","备忘录","常用语","桌面贴签","剪贴板","记忆窗格","页面管理","恢复中心","同步与 AI","资料库","设置"}){
            var b=Button(name,()=>Go(name));nav.Children.Add(b);links[name]=b;
        }
        nav.Children.Add(Button("指令    Ctrl+P",Commands));SortNav();
        var rail=new ScrollViewer{Content=nav,VerticalScrollBarVisibility=ScrollBarVisibility.Auto,Margin=new Thickness(0,0,10,0)};
        DockPanel.SetDock(rail,Dock.Left);root.Children.Add(rail);
        DockPanel content=new();surface.CornerRadius=new CornerRadius(19);surface.Padding=new Thickness(22,14,22,15);surface.Child=content;root.Children.Add(surface);
        DockPanel top=new(){Margin=new Thickness(0,0,0,10)};DockPanel.SetDock(top,Dock.Top);content.Children.Add(top);
        top.Children.Add(heading);search.Margin=new Thickness(24,0,0,0);search.ToolTip="输入关键词，用空格组合搜索  ·  Ctrl+F";top.Children.Add(search);
        DockPanel.SetDock(status,Dock.Bottom);content.Children.Add(status);content.Children.Add(body);
        search.TextChanged+=(_,_)=>{if(!loading){typing.Stop();typing.Start();}};
        typing.Tick+=(_,_)=>{typing.Stop();Reload();};
        PreviewKeyDown+=(_,e)=>{
            if(app.Data!=null&&Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.P){Safe(Commands);e.Handled=true;return;}
            if(app.Data!=null&&Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.Z&&section is "今日记录" or "待办事项"&&!search.IsKeyboardFocusWithin){Safe(UndoPage);e.Handled=true;return;}
            if(Keyboard.Modifiers==ModifierKeys.Control&&e.Key is Key.F or Key.K){
                if(e.Key==Key.K)Go("全局搜索");search.Focus();search.SelectAll();e.Handled=true;
            }else if(e.Key==Key.Escape){if(search.Text!="")search.Clear();else Close();e.Handled=true;}
        };
        Closing+=(_,e)=>{if(app.Busy&&!app.Ending)e.Cancel=true;};
        Closed+=(_,_)=>{typing.Stop();SheetsClose();};
    }
    internal void CheckPages(string prefix=""){
        foreach(var page in links.Keys){
            Go(page);UpdateLayout();
            if(body.Children.Count==0||body.ActualWidth<200)throw new InvalidOperationException("工作台布局 "+page);
            if(page is "今日记录" or "待办事项" or "剪贴板" or "资料库")CheckReader.Render(this,prefix+"Workspace-"+page);
        }
    }
    internal void Go(string name){
        if(app.Busy)return;

        if(app.Data==null)name="资料库";
        if(name is not ("今日记录" or "待办事项" or "页面管理"))chosenSpace="全部空间";
        section=name;scope="";filter="全部";day=DateTime.Today;loading=true;search.Clear();loading=false;
        foreach(var (label,b) in links){
            b.Background=label==name?Blue:Brushes.Transparent;b.Foreground=label==name?Brushes.White:Ink;
            b.IsEnabled=app.Data!=null||label=="资料库";
        }
        heading.Text=name;search.Visibility=name is "资料库" or "同步与 AI" or "专注计时" or "设置" or "每日回顾"?Visibility.Collapsed:Visibility.Visible;
        Reload();if(name=="全局搜索")search.Focus();
    }
    void DockTop(UIElement x){DockPanel.SetDock(x,Dock.Top);body.Children.Add(x);}
    WrapPanel Actions(){var bar=new WrapPanel{Margin=new Thickness(0,0,0,6)};DockTop(bar);return bar;}
    StackPanel Page(){
        var panel=new StackPanel{Margin=new Thickness(0,0,9,0)};
        body.Children.Add(new ScrollViewer{Content=panel,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});return panel;
    }
    internal void Reload(){
        if(app.Busy)return;
        typing.Stop();loading=true;
        try{
            body.Children.Clear();status.Text="";focusLabel=null;
            if(section=="资料库"){Library();return;}
            data=Db.Load("notes","tasks","task_options","pages","snippets","page_spaces","row_pins","snippet_aliases");
            switch(section){
                case "同步与 AI":Network();break;
                case "设置":Settings();break;
                case "专注计时":FocusPage();break;
                case "每日回顾":Report();break;
                default:Browse();break;
            }
        }catch(Exception ex){if(app.IsCheck)throw;status.Text="读取失败，未替换资料。";Error(ex);}
        finally{loading=false;Palette();}
    }
    void Library(){
        var panel=Page();
        panel.Children.Add(Label("导入旧版，或创建独立资料库",18));
        panel.Children.Add(Label("先从托盘退出旧版。导入会在本机创建独立副本，原文件保持不变。支持 clipmini-v3.sqlite、clipmini.json、.json.bak 和 .qybackup。"));
        panel.Children.Add(Label("工作台沿用 3.x 本地 SQLite 和图片目录，新建默认本机，导入默认离线。记录和剪贴板在磁盘上可直接读取。请保管好资料库和备份。初始模式只存文字，继续使用 Windows 用户加密。"));
        var bar=Bar(panel);
        bar.Children.Add(Button("导入旧版或备份",()=>Import(null),true));
        bar.Children.Add(Button("新建资料库",()=>{
            if(!Confirm("新建并切换到本地 SQLite 资料库？初始模式的内容仍单独保留。"))return;
            var id=J.Id();var p=Vault.At(id);
            var fields=Migration.Normalize(new JsonObject{["notes"]=new JsonArray()});fields["privacy_mode"]="local";p.Create(new JsonObject{["fields"]=fields});app.Switch(id);
        }));
        if(app.Data!=null){
            bar.Children.Add(Button("导出备份",Backup));
            bar.Children.Add(Button("用经典版打开副本",Classic));
            bar.Children.Add(Button("切回加密文字模式",()=>app.Switch("")));
        }
        ArchivePanel(panel);
        var candidates=new List<string>{AppContext.BaseDirectory};
        try{if(!app.IsCheck&&Registry.GetValue(@"HKEY_CURRENT_USER\Software\Qingyan","LastDataDir",null) is string path&&Path.IsPathFullyQualified(path)&&!path.StartsWith(@"\\"))candidates.Add(path);}catch{}
        if(app.IsCheck)candidates.Clear();
        foreach(var path in candidates.Distinct(StringComparer.OrdinalIgnoreCase)){
            var file=new[]{Profile.DB,"clipmini.json","clipmini.json.bak"}.Select(x=>Path.Combine(path,x)).FirstOrDefault(File.Exists);
            if(file!=null)panel.Children.Add(Button("导入检测到的资料    "+file,()=>Import(file)));
        }
        var classicDir=Path.Combine(Vault.Folder,"ClassicCopies");
        if(!app.IsCheck&&Directory.Exists(classicDir)){
            foreach(string path in Directory.GetDirectories(classicDir).OrderDescending()){
                var db=Path.Combine(path,"Data",Profile.DB);
                if(File.Exists(db))panel.Children.Add(Button("导回经典版副本  "+Path.GetFileName(path),()=>Import(db)));
            }
        }
        panel.Children.Add(Label("本机副本",18));
        Directory.CreateDirectory(Vault.Homes);
        foreach(var dir in Directory.EnumerateDirectories(Vault.Homes).OrderByDescending(Directory.GetCreationTimeUtc)){
            string id=Path.GetFileName(dir);if(!Guid.TryParseExact(id,"N",out _))continue;
            if(app.IsCheck&&dir!=app.Data?.Root)continue;
            var profile=Vault.At(id);if(!File.Exists(profile.DbFile))continue;
            bool active=profile.Root==app.Data?.Root;
            var row=Bar(panel);var btn=Button(active?"当前使用":"切换",()=>app.Switch(id),active);btn.IsEnabled=!active;row.Children.Add(btn);
            row.Children.Add(Label($" {Directory.GetCreationTime(dir):yyyy-MM-dd  HH:mm}    ·    {id[..8]}    ·    {(File.Exists(Path.Combine(dir,"import.id"))?"导入副本":"新建")}"));
            if(active&&!app.IsCheck)panel.Children.Add(Label(profile.Root));
        }
        status.Text=app.Data==null?"当前使用加密文字模式。选择资料库后即可使用工作台。":"仅在所选副本内保存，不会回写原目录。";
    }
    async void Import(string? file){
        if(app.Busy)return;
        try{
            if(file==null){
                var picker=new OpenFileDialog{Title="选择旧版主数据库或备份文件",Filter="轻延数据|*.sqlite;*.json;*.json.bak;*.qybackup"};
                if(picker.ShowDialog(this)!=true)return;file=picker.FileName;
            }
            var id=J.Id();var p=Vault.At(id);
            app.Busy=true;IsEnabled=false;status.Text="正在核对源文件、附件并试恢复完整备份…";
            var result=await Task.Run(()=>Migration.Import(file,p.Root,audit:true));
            var previous=Directory.EnumerateDirectories(Vault.Homes).FirstOrDefault(dir=>dir!=p.Root&&Guid.TryParseExact(Path.GetFileName(dir),"N",out _)&&File.Exists(Path.Combine(dir,"import.id"))&&File.ReadAllText(Path.Combine(dir,"import.id"))==result.Fingerprint);
            app.Busy=false;IsEnabled=true;
            if(previous!=null&&File.Exists(Path.Combine(previous,Profile.DB))&&Confirm("此前已经导入此版本。使用已有副本，跳过本次重复导入？")){
                Directory.Delete(p.Root,true);if(previous!=app.Data?.Root)app.Switch(Path.GetFileName(previous));else Reload();
                return;
            }
            if(Confirm("副本与备份试恢复均已校验\n\n"+result.Summary+"\n\n切换到这个离线资料库？选择否将保留副本，稍后可以切换。"))app.Switch(id);
            else Reload();
        }catch(Exception ex){Error(ex);status.Text="本次未切换，请检查旧版是否退出和文件是否完整。";}
        finally{app.Busy=false;IsEnabled=true;}
    }
    async void Backup(){
        if(app.Busy)return;
        try{
            var picker=new SaveFileDialog{FileName="轻延-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".qybackup",Filter="轻延备份|*.qybackup"};
            if(picker.ShowDialog(this)!=true)return;
            var choice=MessageBox.Show("同时导出剪贴板历史、置顶和截图？\n两种方式均包含收藏和笔记。备份未加密，不含配对凭据。","轻延",MessageBoxButton.YesNoCancel);
            if(choice==MessageBoxResult.Cancel)return;
            app.SaveNow();var p=Db;string path=picker.FileName;
            app.Busy=true;IsEnabled=false;status.Text="正在导出并逐项核对备份…";
            await Task.Run(()=>Migration.Backup(p,path,choice==MessageBoxResult.Yes));
            status.Text="备份已校验并保存。";
        }catch(Exception ex){Error(ex);status.Text="未能导出，请换用新的文件名并检查磁盘空间。";}
        finally{app.Busy=false;IsEnabled=true;}
    }
    void Dates(WrapPanel bar){
        bar.Children.Add(Button("‹",()=>{day=day.AddDays(-1);Reload();}));
        var date=new DatePicker{SelectedDate=day,Margin=new Thickness(0,4,6,4),Width=157,Height=30};
        date.SelectedDateChanged+=(_,_)=>{if(date.SelectedDate is DateTime d){day=d;Reload();}};
        bar.Children.Add(date);bar.Children.Add(Button("›",()=>{day=day.AddDays(1);Reload();}));bar.Children.Add(Button("今天",()=>{day=DateTime.Today;Reload();}));
    }
    void Filters(Panel bar,string[] values){
        var pick=Choice(bar,values,filter);pick.SelectionChanged+=(_,_)=>{if(!loading&&pick.SelectedItem is string s){filter=s;Reload();}};
    }
    string reportScope="全部";
    internal void MiniLayout()=>Layout(true);
    void Report(){
        var bar=Actions();Dates(bar);Filters(bar,["日报","周报","月报"]);
        DateTime start=filter switch{"周报"=>day.AddDays(-(((int)day.DayOfWeek+6)%7)),"月报"=>new DateTime(day.Year,day.Month,1),_=>day};
        var end=filter switch{"周报"=>start.AddDays(6),"月报"=>start.AddMonths(1).AddDays(-1),_=>start};
        var cat=Choice(bar,["全部","记录","已完成","到期待办"],reportScope);
        cat.SelectionChanged+=(_,_)=>{if(!loading&&cat.SelectedItem is string scope){reportScope=scope;Reload();}};
        string report=Work.Report(data,J.Day(start),J.Day(end),reportScope);
        var b=Actions();b.Children.Add(Button("复制回顾",()=>app.Copy(report),true));
        b.Children.Add(Button("AI 整理",()=>Chat("请整理"+(filter=="全部"?"日报":filter)+"，保留已完成和待处理的区别。\n"+report)));
        b.Children.Add(Button("加入粘贴队列",()=>app.QueueReport(report)));
        b.Children.Add(Button("手动发送",()=>app.ShareReport(this,J.Day(start)+" 工作报表",report)));
        b.Children.Add(Button("导出文本",()=>{
            var file=new SaveFileDialog{FileName=J.Day(start)+"-回顾.txt",Filter="文本文档|*.txt"};
            if(file.ShowDialog(this)==true)J.Replace(file.FileName,report);
        }));
        status.Text=J.Day(start)+"   —   "+J.Day(end);
        var box=Box(report.Length>0?report:"此时间段暂无记录或待办",180);box.Height=double.NaN;box.IsReadOnly=true;body.Children.Add(box);
    }
}
