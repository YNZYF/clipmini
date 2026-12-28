using System;
using System.IO;
using System.Diagnostics;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Threading;
using System.Runtime.InteropServices;

namespace Qingyan;
internal sealed partial class Program : Application
{
    private static readonly Stopwatch Started=Stopwatch.StartNew();
    internal readonly Vault store=new();
    internal History History {get;private set;}=new();
    internal string Draft="";
    internal bool Dark,Grid,Paused,Testing,TrayOk,Failed;
    private bool listener,ending,pasting;
    internal string KeysWarning="";
    private HwndSource source=null!;
    private nint Handle=>source.Handle;
    private Native.Notify tray;
    private uint taskbar;
    private nint target;
    private uint targetPid;
    private uint selfSequence;
    private int captureTicket, noteVersion;
    private WindowView? main,quick;
    private long trayMs,firstPaint;
    private readonly DispatcherTimer saveDraft=new(){Interval=TimeSpan.FromMilliseconds(400)};
    private readonly DispatcherTimer watch=new(){Interval=TimeSpan.FromMilliseconds(125)};
    public event Action? Changed,State;
    internal string Notice="";
    internal string Hotkeys="";
    private bool diagnostic;internal bool IsCheck=>diagnostic;
    private const string Instance=@"Local\Qingyan.Preview4.P1.";
    [STAThread]
    public static int Main(string[] args){
        if(args.SequenceEqual(new[]{"--windows-audit"})){try{return RunAudit();}catch{return 2;}}
        bool preflight=args.SequenceEqual(new[]{"--inno-preflight"});
        bool probe=preflight||args.SequenceEqual(new[]{"--preview-health"});
        if(!probe&&(args.SequenceEqual(new[]{"--install"})||Path.GetFileName(Environment.ProcessPath!).StartsWith("Qingyan-Setup-",StringComparison.OrdinalIgnoreCase))){
            try{return new Program{ShutdownMode=ShutdownMode.OnExplicitShutdown}.InstallWizard();}
            catch(Exception ex){UI.Error(ex);return 2;}
        }
        var check=probe||args.Contains("--ui-check")||args.Contains("--migration-check");
        using var mutex=new Mutex(true,Instance+"Mutex",out var owns);
        using var summon=new EventWaitHandle(false,EventResetMode.AutoReset,Instance+"Open");
        if(!owns){if(check)return 3;summon.Set();return 0;}
        try{
            var app=new Program{ShutdownMode=ShutdownMode.OnExplicitShutdown};
            var reg=ThreadPool.RegisterWaitForSingleObject(summon,(_,_)=>{if(!check)app.Dispatcher.BeginInvoke(new Action(()=>app.ShowMain()));},null,-1,false);
            try{
                if(preflight){try{BackupBeforeInstall();}catch{return 2;}}
                if(probe)return app.Trial();
                if(args.Contains("--migration-check"))return app.VerifyMigration();
                int code=app.RunWith(args);
                if(app.LaunchAfterExit is {} launch){
                    try{
                        using var guard=app.LaunchDigest==null?null:File.OpenRead(launch.FileName);
                        if(app.LaunchDigest!=null&&app.LaunchDigest!=J.HashFile(launch.FileName))throw new InvalidDataException();
                        Process.Start(launch);
                    }
                    catch{MessageBox.Show("无法启动目标程序，已保留本地文件。\n"+launch.WorkingDirectory,"轻延");return 2;}
                }
                return code;
            }finally{reg.Unregister(null);}
        }catch(Exception e){
            if(probe)return 2;
            MessageBox.Show("启动未完成，原有数据未改动。\n"+e.GetBaseException().GetType().Name,"轻延 4.1",MessageBoxButton.OK,MessageBoxImage.Warning);return 1;
        }finally{mutex.ReleaseMutex();}
    }
    private int RunWith(string[] args){
        diagnostic=args.Contains("--ui-check");
        if(diagnostic){
            History=new([new("样例 · 青花瓷和敦煌主题",DateTime.UtcNow,true),new("产品尺寸 29 × 13 × 28 cm",DateTime.UtcNow),new("https://example.org/",DateTime.UtcNow)]);
            Startup+=async (_,_)=>{
                try{
                    ShowMain();await Task.Delay(520);main!.UpdateLayout();
                    if(main.ActualWidth<350||!main.IsVisible)throw new InvalidOperationException();
                    var renders=new System.Collections.Generic.HashSet<string>();
                    foreach(var (mode,label) in new[]{("浅色","Porcelain"),("松烟","Ink"),("杏茶","Tea"),("暮紫","Violet"),("深色","Dunhuang")}){
                        ApplyTheme(mode);await Task.Delay(350);main.CheckLayout();
                        if(!renders.Add(CheckReader.Render(main,label)))throw new InvalidDataException("主题画面重复 "+label);
                    }
                    Mark(History.Rows[1].Text);Mark(History.Rows[0].Text);
                    main.CheckBatch();CheckReader.Render(main,"OrderedSelection");
                    var selection=Chosen.ToArray();
                    for(int i=0;i<4;i++)if(JoinText(i)!=string.Join(new[]{"\r\n"," ","，",""}[i],selection))throw new InvalidDataException("拼接异常");
                    EnqueueMarked();
                    if(!Queue.Select(q=>q.Text).SequenceEqual(selection)||Chosen.Count!=0)throw new InvalidDataException("粘贴顺序异常");
                    Queue.Clear();
                    if(Keys.Select(k=>ParseKey(k.fallback)).Distinct().Count()!=Keys.Length)throw new InvalidDataException("默认键位冲突");
                    Snip.VerifyEditor(this);
                    ShowMain(true);await Task.Delay(200);main.CheckLayout();
                    var probe=new WindowView(this,true);probe.Show();Native.NearPointer(probe);await Task.Delay(260);probe.CheckLayout();CheckReader.Render(probe,"Flyout");probe.Close();CheckReader.VerifyVault();
                    string id=J.Id();
                    var sample=Vault.At(id);
                    try{
                        var data=Migration.Normalize(System.Text.Json.Nodes.JsonNode.Parse("""
                        {"notes":[],"tasks":[],"history":["样例"],"pinned":["示例"],"pages":[]}
                        """)!.AsObject());
                        data.A("notes").Add(new System.Text.Json.Nodes.JsonObject{["id"]=J.Id(),["date"]=J.Now,["time"]="09:00",["text"]="验收样例",["tags"]=new System.Text.Json.Nodes.JsonArray()});
                        data.A("tasks").Add(new System.Text.Json.Nodes.JsonObject{["id"]=J.Id(),["created"]=J.Now,["due"]=J.Now,["text"]="验证任务",["completed"]=""});
                        sample.Create(new System.Text.Json.Nodes.JsonObject{["fields"]=data});
                        store.Open(id,false);ResetPrefs();RestoreFocus();
                        main.InlineAI("离线样本");main.UpdateLayout();CheckReader.Render(main,"InlineAI");main.EndAssistant();
                        var hub=new Studio(this);hub.Show();hub.VerifyRich();ApplyTheme("浅色");hub.CheckPages();ApplyTheme("深色");hub.CheckPages("Dark-");CheckReader.Render(hub,"DarkWorkspace");hub.VerifyWorkspace();hub.VerifyDialogs();hub.Close();ApplyTheme("浅色");
                        var micro=new Mini(this);micro.Show();micro.UpdateLayout();CheckReader.Render(micro,"Mini");micro.Collapse();micro.UpdateLayout();
                        if(micro.Expanded)throw new InvalidDataException("贴边收起异常");
                        micro.Expand(false);micro.UpdateLayout();
                        if(!micro.Expanded)throw new InvalidDataException("贴边展开异常");
                        micro.CheckHistory();CheckReader.Render(micro,"MiniHistory");micro.Close();
                    }finally{store.Release();if(Directory.Exists(sample.Root))Directory.Delete(sample.Root,true);}
                    var recording=new RecordingPanel(this);recording.Show();recording.UpdateLayout();
                    CheckReader.Render(recording,"RecordingPanel");recording.Close();
                    await RecordingPanel.CheckPackage();
                    Shutdown(0);
                }catch(Exception ex){
                    try{Directory.CreateDirectory(Vault.Folder);File.WriteAllText(Path.Combine(Vault.Folder,"UI-check.log"),ex.GetBaseException().GetType().Name+" / "+ex.GetBaseException().Message);}catch{}
                    Shutdown(2);
                }
            };
            return Run();
        }
        Snapshot s;
        try{s=store.Read();}
        catch{
            MessageBox.Show("无法打开或锁定资料库。请先退出使用该目录的程序。若仍无法打开，可将下方目录的 active.id 改名后重新启动，原资料将保留。\n"+Vault.Folder,"轻延",MessageBoxButton.OK,MessageBoxImage.Warning);return 2;
        }
        History=new History(s.Items,store.Active!=null);History.SetSlots(store.Slots);Draft=s.Draft;Dark=s.Dark;Grid=s.Grid;Paused=s.Paused;
        store.Report=ok=>Dispatcher.BeginInvoke(new Action(()=>{Failed=!ok;State?.Invoke();}));
        saveDraft.Tick+=(_,_)=>{saveDraft.Stop();Persist();};
        watch.Tick+=(_,_)=>{
            if(quick?.IsVisible!=true)return;
            if(Native.Down(27)||target!=Native.GetForegroundWindow()){
                CloseQuick();return;
            }
            if(!quick.IsMouseCaptureWithin&&Native.Down(1)&&Native.GetCursorPos(out var p)){
                var pt=quick.PointFromScreen(new Point(p.X,p.Y));
                if(pt.X<0||pt.Y<0||pt.X>=quick.ActualWidth||pt.Y>=quick.ActualHeight)CloseQuick();
            }
        };
        Startup+=(_,_)=>{
            source=new HwndSource(new HwndSourceParameters("QingyanPreview.Message"){
                Width=1,Height=1,WindowStyle=unchecked((int)0x80000000),ExtendedWindowStyle=0x80});
            source.AddHook(Hook);
            taskbar=Native.RegisterWindowMessage("TaskbarCreated");
            Native.ExtractIconEx(Environment.ProcessPath!,0,out var large,out var small,1);
            if(large!=0 && small!=0)Native.DestroyIcon(large);
            tray=new Native.Notify{cbSize=(uint)Marshal.SizeOf<Native.Notify>(),hWnd=Handle,id=1,flags=7,callback=0x8041,icon=small!=0?small:large,tip="轻延 · 4.1",info="",title=""};
            TrayOk=Native.Shell_NotifyIcon(0,ref tray);
            listener=Native.AddClipboardFormatListener(Handle);
            if(!listener)KeysWarning="剪贴板监听未能启动  ";
            StartWork();InstallKeys();Acknowledge(args);
            trayMs=Started.ElapsedMilliseconds;
            if(args.Contains("--welcome"))Desk("资料库");
            else if(!args.Contains("--tray")||!TrayOk||KeysWarning.Length>0){
                if(TrayOk&&KeysWarning.Length==0&&Prefs.B("p4_remember",true)&&Prefs.S("p4_last_mode") is "mini" or "dock")OpenMini(Prefs.S("p4_last_mode")=="dock");
                else ShowMain();
            }
        };
        SessionEnding+=(_,_)=>{try{RememberWindows();}finally{Flush();}};
        Exit+=(_,_)=>{
            ending=true;watch.Stop();saveDraft.Stop();
            if(listener)Native.RemoveClipboardFormatListener(Handle);
            for(int i=1;i<=17;i++)Native.UnregisterHotKey(Handle,i);
            Native.Shell_NotifyIcon(2,ref tray);
            if(tray.icon!=0)Native.DestroyIcon(tray.icon);
            source.Dispose();Flush();store.Release();
        };
        return Run();
    }
    private nint Hook(nint hwnd,int msg,nint wp,nint lp,ref bool handled){
        if(msg==0x031D){if(!Paused)ReadClip(++captureTicket,Native.GetClipboardSequenceNumber());}
        else if(msg==0x0312){int id=(int)wp;Dispatcher.BeginInvoke(new Action(()=>Command(id,true)));handled=true;}
        else if(msg==0x8041){
            if((int)lp==0x202)Dispatcher.BeginInvoke(new Action(()=>ShowMain()));
            else if((int)lp==0x205)Dispatcher.BeginInvoke(new Action(()=>Command(Native.Menu(Handle,Paused),false)));
        }else if(taskbar!=0&&msg==taskbar){
            TrayOk=Native.Shell_NotifyIcon(0,ref tray);if(!TrayOk)Dispatcher.BeginInvoke(new Action(()=>ShowMain()));
        }
        return 0;
    }
    private void Command(int id,bool keyboard){
        if(id>=14&&id<=18&&!ending){UI.Safe(()=>RecordAction(id==18?0:id));return;}
        if(ending||EditingSecret||Busy)return;
        if(snipping)return;
        switch(id){
        case 1:
            if(keyboard&&main?.IsActive==true)main.Close();else ShowMain();break;
        case 2:
            if(quick!=null){CloseQuick();break;}
            if(main?.IsActive==true){main.OpenPage(false);Message("请先选中目标输入框，再按 Alt+V");return;}
            Remember();
            quick=new WindowView(this,true);quick.Show();Native.NearPointer(quick);watch.Start();
            break;
        case 3: ToggleMini();break;
        case 4: TogglePause();break;
        case 5: Measure();break;
        case 6: Quit();break;
        case 7: Desk("全局搜索");break;
        case 8: NextPaste();break;
        case 10:case 11:CaptureScreen(ocr:id==11);break;
        case 9: CollectSelected(false);break;
        case 12: CollectSelected(true);break;
        case 13: ToggleAssistant();break;
        }
    }
    private void Remember(){
        var h=Native.GetForegroundWindow();
        target=Native.CanTarget(h)?h:0;targetPid=target==0?0:Native.Pid(target);
    }
    internal void ShowMain(bool notes=false){
        if(ending)return;
        CloseQuick();
        if(main==null){
            Remember();main=new WindowView(this,false);
            main.ContentRendered+=(_,_)=>{if(firstPaint==0)firstPaint=Started.ElapsedMilliseconds;};
            main.Show();
        }else{if(!main.IsActive)Remember();if(!main.IsVisible)main.Show();}
        main.WindowState=WindowState.Normal;main.Activate();main.OpenPage(notes);
    }
    internal void WindowClosed(WindowView w){
        if(w==main){main=null;if(!ending&&!diagnostic&&!Testing&&Prefs.B("p4_dock")&&!pasting)OpenMini(true);}
        if(w==quick){watch.Stop();quick=null;}
    }
    private void CloseQuick(){watch.Stop();quick?.Close();}
    internal void Quit(){
        if(recorder?.InUse==true){MessageBox.Show("请先停止录制或等待视频处理完成。","轻延");return;}
        if(Busy||maintaining){Message("正在处理资料，请稍后退出");return;}
        if(ending)return;
        if(!diagnostic){
            try{RememberWindows();}catch{Message("未能保存窗口模式");}
            CancelSync();StopQuery();if(!CloseCards())return;
            Persist();store.Wait();
            if(!lastWriteOk && MessageBox.Show("未保存到磁盘。仍然退出并放弃未保存的改动？","轻延",MessageBoxButton.YesNo,MessageBoxImage.Warning)!=MessageBoxResult.Yes)return;
        }
        ending=true;Shutdown();
    }
    private bool lastWriteOk=>store.LastWriteOk;
    internal bool Ending=>ending||diagnostic;
    private void Flush(){if(!diagnostic){Persist();store.Wait();}}
    private void Persist(){if(!diagnostic)store.Save(new(History.Rows.ToArray(),Draft,Dark,Grid,Paused));}
    internal void EditDraft(string v){Draft=v;DraftChanged?.Invoke();saveDraft.Stop();saveDraft.Start();}
    private void Update(){TrimSelection();Persist();Changed?.Invoke();State?.Invoke();}
    internal void Pin(Entry e){if(History.Pin(e))Update();}
    internal bool CanUndo{get;private set;}
    private int undoId;
    internal int RemovedCount{get;private set;}
    internal void Delete(Entry e)=>DeleteMany([e]);
    internal async void DeleteMany(Entry[] entries){
        var count=History.RemoveMany(entries,DateTime.UtcNow);
        if(count==0)return;
        RemovedCount=count;
        int id=++undoId;CanUndo=true;Update();
        await Task.Delay(8000);if(id==undoId){CanUndo=false;History.Forget();TrimTags();State?.Invoke();}
    }
    private void TrimTags(){
        if(store.Tags.Count==0)return;
        var live=History.Rows.Select(x=>x.Text).ToHashSet();
        foreach(var k in store.Tags.Select(x=>x.Key).Where(k=>!live.Contains(k)).ToArray())store.Tags.Remove(k);
    }
    internal void Undo(){
        CanUndo=false;++undoId;
        if(History.Undo(DateTime.UtcNow)){Update();Message($"已恢复 {History.Restored} / {RemovedCount} 条，保留新复制的内容");}
        else Message("无法恢复，已保留新内容");
        TrimTags();
    }
    internal void ToggleTheme()=>UI.Safe(()=>ApplyTheme(Dark?"浅色":"深色"));
    internal void ToggleGrid()=>UI.Safe(()=>{Preferences(p=>p["clip_grid"]=!Grid);Grid=!Grid;Persist();State?.Invoke();});
    internal void TogglePause(){store.Resume=0;Paused=!Paused;captureTicket++;Persist();State?.Invoke();}
    internal async void Message(string text){
        int version=++noteVersion;Notice=text;State?.Invoke();
        await Task.Delay(3300);if(version==noteVersion){Notice="";State?.Invoke();}
    }
    private async void ReadClip(int ticket,uint sequence){
        for(int i=0;i<5;i++){
            await Task.Delay(28+i*22);
            if(ticket!=captureTicket||EditingSecret||ending||Paused||sequence==selfSequence||sequence!=Native.GetClipboardSequenceNumber())return;
            try{
                if(Clipboard.ContainsFileDropList())return;
                if(Clipboard.ContainsData("ExcludeClipboardContentFromMonitorProcessing")
                    ||Clipboard.ContainsData("Clipboard Viewer Ignore")
                    ||Clipboard.ContainsData("application/x-keepass2"))return;
                if(!Clipboard.ContainsText(TextDataFormat.UnicodeText)){
                    if(store.Active!=null&&Clipboard.ContainsImage())CaptureImage(sequence);
                    return;
                }
                string text=Clipboard.GetText(TextDataFormat.UnicodeText);
                if(sequence!=Native.GetClipboardSequenceNumber())return;
                if(!(store.Active!=null&&text.StartsWith("[图片] "))&&History.Accept(text)&&store.Allowed(text)&&History.Capture(text,DateTime.UtcNow)){Update();ClipTools(text);}
                return;
            }catch(ExternalException){}catch(Exception){return;}
        }
        Message("剪贴板正忙，未读取本次内容");
    }
    internal bool Copy(string text,bool show=true){
        if(string.IsNullOrEmpty(text))return false;
        try{
            if(store.Active is Profile a&&text.StartsWith("[图片] ")){
                if(a.Image(text) is not string img){Message("图片文件缺失");return false;}
                Clipboard.SetImage(Bitmap(img));
            }else Clipboard.SetText(text,TextDataFormat.UnicodeText);
            selfSequence=Native.GetClipboardSequenceNumber();++captureTicket;
            if(show)Message("已复制到剪贴板");
            return true;
        }catch(Exception){Message("剪贴板正忙，请重试");return false;}
    }
    internal async Task<bool> Send(Entry e,bool fromQuick){
        if(pasting)return false;
        nint dest=target;uint pid=targetPid;
        if(!fromQuick&&!TrayOk){Message("托盘未就绪，请使用复制");return false;}
        if(!Native.CanTarget(dest)||Native.Pid(dest)!=pid){Message("没有可靠的目标，请先选中输入框再按 Alt+V");return false;}
        if(fromQuick&&Native.GetForegroundWindow()!=dest){Message("目标已变，已取消粘贴");return false;}
        pasting=true;
        try{
            if(!Copy(e.Text,false))return false;
            uint seq=selfSequence;bool grid=Grid;
            if(fromQuick){if(quick?.KeepOpen!=true)CloseQuick();}
            else{main?.Hide();Native.SetForegroundWindow(dest);}
            await Task.Delay(65);
            for(int i=0;i<25 && !Native.Released();i++)await Task.Delay(25);
            if(ending)return false;
            var actual=Native.GetForegroundWindow();
            if(!Delivery.Allowed(dest,actual,pid,Native.Pid(actual),(uint)Environment.ProcessId,seq,Native.GetClipboardSequenceNumber(),Native.Released())
              ||!ClipboardMatches(e.Text,seq)||Native.GetForegroundWindow()!=dest||!Native.Paste(grid)){
                ShowMain();Message("未确认投递，请检查焦点及内容。已停止自动操作");return false;
            }
            if(!fromQuick){if(TrayOk)main?.Close();else ShowMain();}
            return true;
        }finally{pasting=false;}
    }
    private bool ClipboardMatches(string text,uint seq){
        try{return (store.Active!=null&&text.StartsWith("[图片] ")?Clipboard.ContainsImage():Clipboard.GetText()==text) && Native.GetClipboardSequenceNumber()==seq;}
        catch{return false;}
    }
    internal async void Measure(){
        if(Testing||diagnostic)return;
        if(!TrayOk){Message("系统托盘尚未就绪");return;}
        if(MessageBox.Show("将收起窗口，静置 60 秒后采样 120 秒。期间可继续使用电脑，但请勿打开轻延窗口。完成后自动打开本机报告。","轻延 · 测量当前版本",MessageBoxButton.OKCancel)!=MessageBoxResult.OK)return;
        Testing=true;CloseQuick();mini?.Close();desk?.Close();main?.Close();tray.tip="轻延 · 内存自测中";Native.Shell_NotifyIcon(1,ref tray);
        try{
            double[] priv=new double[120],ws=new double[120],privateSet=new double[120];
            bool valid=true;
            using var proc=Process.GetCurrentProcess();
            for(int i=-60;i<120;i++){
                await Task.Delay(1000);if(ending)return;
                if(main!=null||quick!=null||desk!=null||mini!=null||ringing!=null||Windows.OfType<Window>().Any(w=>w.IsVisible)){Message("自测中止，请保持托盘状态");return;}
                if(i<0)continue;
                proc.Refresh();var resident=Sampling.PrivateWorkingSet(proc);if(!resident.HasValue)valid=false;privateSet[i]=resident??0;priv[i]=proc.PrivateMemorySize64/1048576.0;ws[i]=proc.WorkingSet64/1048576.0;
            }
            string residentReport=valid?Sampling.Summary("私有工作集",privateSet):"当前系统未返回私有工作集，请用包内脚本。";
            string file=Path.Combine(Vault.Folder,"Performance-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".txt");
            string[] report=[
                $"轻延 4.1.0 | {DateTime.Now:yyyy-MM-dd HH:mm}",
                "当前进程，静置 60 秒，采样 120 秒",
                $"托盘初始化 {trayMs} ms，首次主窗显示 {firstPaint} ms（0 代表未打开）",
                "托管入口计时，未含进程解包。此报告包含自测工具本身的内存开销。",
                residentReport,Sampling.Summary("总工作集",ws),Sampling.Summary("专用提交",priv),
                "旧版对照请用包内脚本分别测量两个版本。"
            ];
            File.WriteAllLines(file,report,Encoding.UTF8);
            Process.Start(new ProcessStartInfo(file){UseShellExecute=true});
        }catch{ShowMain();Message("报告生成或打开失败，请检查体验版目录");}
        finally{Testing=false;tray.tip="轻延 · 4.1";Native.Shell_NotifyIcon(1,ref tray);}
    }
}
