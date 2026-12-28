using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Input;
using System.Windows.Controls;
using System.Windows.Threading;
using System.Windows.Media.Imaging;
using System.Threading.Tasks;
using Microsoft.Win32;
using Windows.UI.Notifications;
using Windows.Media.Ocr;
using Windows.Graphics.Imaging;
using Windows.Storage.Streams;
using static Qingyan.UI;
namespace Qingyan;

internal sealed partial class Program
{
    private ToastNotifier? notifier;
    private ToastNotification? toast;
    void HideAlarm(){
        if(toast!=null)try{notifier?.Hide(toast);}catch(Exception){}
        toast=null;
    }
    void Alarm(){
        if(Prefs.B("p4_mute_alarm")||diagnostic)return;
        try{
            const string name="Qingyan.Preview4.Reminders";
            if(notifier==null){
                using var key=Registry.CurrentUser.CreateSubKey(@"Software\Classes\AppUserModelId\"+name);
                key.SetValue("DisplayName","轻延 · 预览版");
                notifier=ToastNotificationManager.CreateToastNotifier(name);
            }
            if(notifier.Setting!=NotificationSetting.Enabled)return;
            HideAlarm();
            var doc=new Windows.Data.Xml.Dom.XmlDocument();
            doc.LoadXml("""
                <toast scenario="alarm" duration="long">
                 <visual><binding template="ToastGeneric"><text>轻延 · 待办提醒</text><text>请打开桌面提醒卡查看或选择稍后提醒。</text></binding></visual>
                 <audio src="ms-winsoundevent:Notification.Reminder" loop="false"/>
                 <actions><action activationType="system" arguments="dismiss" content="关闭系统提示"/></actions>
                </toast>
                """);
            toast=new ToastNotification(doc){Tag="due-preview4"};notifier.Show(toast);
        }catch{Message("系统提醒不可用，已保留桌面提醒卡");}
    }
    DateTime nagAt=DateTime.MaxValue;
    void ScheduleNag(){
        int minutes=Math.Clamp(Prefs.N("nag_minutes"),0,1440);
        nagAt=minutes==0?DateTime.MaxValue:DateTime.UtcNow.AddMinutes(minutes);
    }
    bool selecting;
    static (string text,string[] files) Selected(nint target,uint pid){
        if(!Native.CanTarget(target)||Native.GetForegroundWindow()!=target||pid!=Native.Pid(target))return ("",[]);
        var element=AutomationElement.FocusedElement;
        if(element==null||element.Current.IsPassword)return ("",[]);
        if(element.Current.ProcessId==pid&&element.TryGetCurrentPattern(TextPattern.Pattern,out var candidate)&&candidate is TextPattern pattern){
            var text=string.Join("\r\n",pattern.GetSelection().Take(50).Select(x=>x.GetText(200001)));
            if(!string.IsNullOrWhiteSpace(text))return (text,[]);
        }
        if(!string.Equals(System.Diagnostics.Process.GetProcessById((int)pid).ProcessName,"explorer",StringComparison.OrdinalIgnoreCase))return ("",[]);
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("Shell.Application",true)!)!;
        foreach(dynamic w in shell.Windows()){
            if((long)w.HWND!=target.ToInt64())continue;
            List<string> files=new();
            foreach(dynamic file in w.Document.SelectedItems()){
                string path=file.Path;
                if(Path.IsPathFullyQualified(path)&&!path.StartsWith(@"\")&&files.Count<100)files.Add(path);
            }
            return ("",files.ToArray());
        }
        return ("",[]);
    }
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern nint GetClipboardOwner();
    async void CollectSelected(bool translate){
        if(selecting||Busy||EditingSecret||diagnostic)return;
        if(Data==null){Desk();return;}
        var profile=Data;var target=Native.GetForegroundWindow();uint pid=Native.Pid(target);
        selecting=true;
        try{
            (string text,string[] files) selection;
            try{selection=await Task.Run(()=>Selected(target,pid)).WaitAsync(TimeSpan.FromSeconds(2));}
            catch{selection=("",[]);}
            if(profile!=Data||ending||Busy||EditingSecret||Native.GetForegroundWindow()!=target||Native.Pid(target)!=pid)return;
            var (text,files)=selection;
            if(text.Length>200000||text!=""&&!History.Accept(text)){MessageBox.Show("选区过长或可能含敏感信息，未收集。","轻延");return;}
            if(string.IsNullOrWhiteSpace(text)&&(translate||files.Length==0)){
                uint seq=Native.GetClipboardSequenceNumber();
                if(!Confirm("此应用无法直接读取选区。是否在返回原窗口后等待 12 秒，收集你下一次手动复制的选区？只接受原应用的内容。"))return;
                if(!Native.CanTarget(target)||Native.Pid(target)!=pid)return;
                Native.SetForegroundWindow(target);await Task.Delay(160);
                for(int n=0;n<120;n++){
                    if(Data!=profile||ending||Busy||EditingSecret||Native.GetForegroundWindow()!=target||Native.Pid(target)!=pid)return;
                    uint next=Native.GetClipboardSequenceNumber();
                    if(next!=seq){
                        if(Native.Pid(GetClipboardOwner())!=pid)return;
                        if(Clipboard.ContainsData("ExcludeClipboardContentFromMonitorProcessing")||Clipboard.ContainsData("Clipboard Viewer Ignore")||Clipboard.ContainsData("application/x-keepass2"))return;
                        string copied=Clipboard.GetText();
                        if(translate&&!History.Accept(copied)||next!=Native.GetClipboardSequenceNumber())return;
                        Desk(translate?"同步与 AI":"灵机一动");
                        if(translate)desk?.OpenChat("请翻译为简体中文。\n"+copied);
                        else if(next==Native.GetClipboardSequenceNumber())desk?.Collection();
                        return;
                    }
                    await Task.Delay(100);
                }
                Message("已结束选区等待");return;
            }
            Desk(translate?"同步与 AI":"灵机一动");
            if(translate)desk?.OpenChat("请翻译为简体中文。\n"+text);
            else desk?.ShowCollection(text,files);
        }catch(Exception ex){Error(ex);}finally{selecting=false;}
    }
    Window? clipActions;
    internal void ClipTools(string text,string? image=null){
        clipActions?.Close();
        if(Data==null||diagnostic||Busy||snipping||EditingSecret||!(image!=null?Prefs.B("image_bar"):Prefs.B("text_bar")))return;
        var source=Data;
        var popup=new Window{SizeToContent=SizeToContent.WidthAndHeight,ShowInTaskbar=false,ShowActivated=false,Topmost=true,ResizeMode=ResizeMode.NoResize,
            WindowStyle=WindowStyle.None,AllowsTransparency=true,Background=System.Windows.Media.Brushes.Transparent,WindowStartupLocation=WindowStartupLocation.Manual};
        var bar=new WrapPanel{Margin=new Thickness(6,2,2,2)};
        popup.Content=new Border{Background=Color("#F9F5FAFF"),CornerRadius=new CornerRadius(14),Child=bar};
        void Add(string label,Action fn){bar.Children.Add(Button(label,()=>{popup.Close();if(Data==source&&!Busy&&!ending)fn();}));}
        Add("收藏",()=>Star(text));
        if(image!=null){
            Add("标注",()=>CaptureScreen(image));Add("本机提字",()=>LocalText(image));
        }
        Add("翻译",()=>{Desk("同步与 AI");desk?.OpenChat("请翻译为简体中文。\n"+(image==null?text:""),image);});
        Add("AI",()=>{Desk("同步与 AI");desk?.OpenChat(image==null?text:"",image);});
        Add("×",()=>{});
        var stop=new DispatcherTimer{Interval=TimeSpan.FromSeconds(6)};
        stop.Tick+=(_,_)=>{if(!popup.IsMouseOver)popup.Close();};
        popup.Closed+=(_,_)=>{stop.Stop();if(clipActions==popup)clipActions=null;};
        popup.SourceInitialized+=(_,_)=>Native.Setup(popup,true);
        var area=SystemParameters.WorkArea;popup.Left=area.Right-430;popup.Top=area.Bottom-76;
        clipActions=popup;popup.Show();popup.Left=Math.Max(area.Left,area.Right-popup.ActualWidth-12);stop.Start();
    }
    internal async void LocalText(string file){
        var profile=Data;
        try{
            if(!File.Exists(file)||new FileInfo(file).Length>160*1024*1024)throw new InvalidDataException("无法读取图片或图片过大");
            var engine=OcrEngine.TryCreateFromUserProfileLanguages()??throw new InvalidOperationException("系统缺少适用的 OCR 语言包。");
            using var stream=new InMemoryRandomAccessStream();
            using(var output=stream.AsStreamForWrite()){
                using(var input=File.OpenRead(file))await input.CopyToAsync(output);
                await output.FlushAsync();stream.Seek(0);
                var decoder=await global::Windows.Graphics.Imaging.BitmapDecoder.CreateAsync(stream);
                double ratio=Math.Min(1,OcrEngine.MaxImageDimension/(double)Math.Max(decoder.PixelWidth,decoder.PixelHeight));
                var transform=new BitmapTransform{ScaledWidth=Math.Max(1,(uint)(ratio*decoder.PixelWidth)),ScaledHeight=Math.Max(1,(uint)(ratio*decoder.PixelHeight))};
                using var bmp=await decoder.GetSoftwareBitmapAsync(BitmapPixelFormat.Bgra8,BitmapAlphaMode.Ignore,transform,ExifOrientationMode.RespectExifOrientation,ColorManagementMode.DoNotColorManage);
                var result=await engine.RecognizeAsync(bmp);
                if(profile!=Data||ending)return;
                var w=Dialog("本机文字识别",560,470);var p=Column(w);
                var field=Field(p,"Windows 本机识别结果，可编辑",string.Join("\r\n",result.Lines.Select(x=>x.Text)),262);
                var actions=Bar(p);actions.Children.Add(Button("复制",()=>Copy(field.Text),true));
                actions.Children.Add(Button("转为记录",()=>{w.Close();Desk();desk?.OpenNote(field.Text);}));
                actions.Children.Add(Button("翻译",()=>{w.Close();Desk("同步与 AI");desk?.OpenChat("翻译为简体中文\n"+field.Text);}));
                w.ShowDialog();
            }
        }catch{MessageBox.Show("本机识别未完成。请检查图片、Windows OCR 语言包及系统支持。未发送图片。","轻延");}
    }
    internal void ToggleAssistant(string seed=""){Desk("同步与 AI");if(desk?.IsEnabled==true)Safe(()=>desk.OpenChat(seed));}
}
internal sealed partial class Studio
{
    internal void OpenChat(string seed,string? pic=null)=>Chat(seed,pic);
    internal void OpenNote(string text)=>Edit("notes",seed:text);
    internal void ShowCollection(string text,string[] files){
        var links=new JsonArray();
        foreach(string path in files)links.Add(new JsonObject{["url"]=new Uri(path).AbsoluteUri,["name"]=Path.GetFileName(path),["image"]=Path.GetExtension(path).ToLowerInvariant() is ".png" or ".jpg" or ".jpeg" or ".bmp" or ".webp"});
        if(Uri.TryCreate(text.Trim(),UriKind.Absolute,out var url)&&url.Scheme is "http" or "https")links.Add(new JsonObject{["url"]=url.AbsoluteUri,["name"]=url.Host,["image"]=false});
        var r=new JsonObject{["uid"]=J.Id(),["book"]=false,["star"]=false,["trash"]=false,["kind"]=files.Length>0?"文件":links.Count>0?"链接":"文字",["rich"]="",["links"]=links,["floats"]=new JsonArray(),["hue"]=-1,["body"]=text.Length>0?text:string.Join("\n",files.Select(Path.GetFileName))};
        Book(false,r);
    }
    internal void Collection(){
        if(Clipboard.ContainsData("ExcludeClipboardContentFromMonitorProcessing")||Clipboard.ContainsData("Clipboard Viewer Ignore")||Clipboard.ContainsData("application/x-keepass2"))throw new InvalidDataException("该来源不允许剪贴板采集");
        if(Clipboard.ContainsFileDropList())ShowCollection("",Clipboard.GetFileDropList().Cast<string>().Where(x=>Path.IsPathFullyQualified(x)&&!x.StartsWith(@"\")).Take(100).ToArray());
        else if(Clipboard.ContainsImage()&&Clipboard.GetImage() is BitmapSource img){
            if((long)img.PixelWidth*img.PixelHeight>40000000)throw new InvalidDataException("图片过大");
            string id=J.Id();var dest=Db.Asset("qingyan-notebook/"+id+".png");Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
            var enc=new PngBitmapEncoder();enc.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(img));
            using(var f=new FileStream(dest,FileMode.CreateNew))enc.Save(f);
            try{ShowCollection("剪贴板图片",[dest]);}
            finally{if(!Db.Books().Any(b=>b.A("links").Any(x=>x.S("url")==new Uri(dest).AbsoluteUri)))File.Delete(dest);}
        }else if(History.Accept(Clipboard.GetText()))ShowCollection(Clipboard.GetText(),[]);
        else throw new InvalidDataException("剪贴板为空或包含疑似敏感信息");
    }
    void Reminders(StackPanel p){
        p.Children.Add(Label("提醒和快捷工具",17));var row=Bar(p);
        void Option(string field,string title,bool invert=false){
            var c=new CheckBox{Content=title,IsChecked=app.Prefs.B(field)!=invert,Margin=new Thickness(3,7,18,5)};
            c.Click+=(_,_)=>Safe(()=>app.Preferences(x=>x[field]=(c.IsChecked==true)!=invert));row.Children.Add(c);
        }
        Option("p4_mute_alarm","系统闹钟",true);Option("image_bar","复制图片后显示工具");Option("text_bar","复制文字后显示工具");
        row=Bar(p);row.Children.Add(Label("未读提醒重复间隔  "));
        int[] minutes=[0,1,3,5,10,15,30,60];var options=minutes.Select(x=>x==0?"不重复":x+" 分钟").ToArray();
        var box=Choice(row,options,options[Math.Max(0,Array.IndexOf(minutes,app.Prefs.N("nag_minutes")))]);
        box.SelectionChanged+=(_,_)=>Safe(()=>app.Preferences(x=>x["nag_minutes"]=minutes[box.SelectedIndex]));
        row.Children.Add(Button("查看待提醒",Inbox));
    }
    void Inbox(){
        var w=Dialog("跨页提醒",550,535);w.Owner=this;var p=Column(w);
        var due=Work.Alarms(Db.Load("tasks","task_options")).OrderBy(x=>x.Stamp).ToArray();
        if(due.Length==0)p.Children.Add(Label("没有待处理的提醒。"));
        foreach(var x in due){
            p.Children.Add(Label(x.Stamp.Replace("T","  ")+"    "+x.Text,15));var bar=Bar(p);
            void Act(int n){if(n<0)Work.Toggle(x.Id);else Work.Acknowledge(x,n);app.RefreshAlarms();w.Close();}
            bar.Children.Add(Button("稍后 5 分钟",()=>Act(5)));bar.Children.Add(Button("已读",()=>Act(0)));
            bar.Children.Add(Button("改至明天",()=>{new TaskBatch(Db).Apply(Db.Load("tasks","task_options"),[x.Id],"改期",J.Day(DateTime.Today.AddDays(1)));app.RefreshAlarms();w.Close();}));
            bar.Children.Add(Button("完成",()=>Act(-1)));
        }
        w.ShowDialog();Reload();
    }
}
