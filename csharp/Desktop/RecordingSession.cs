using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Threading;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class RecordingPanel{
    Process? child;
    Window? bar,border;
    readonly Stopwatch elapsed=new();
    readonly DispatcherTimer tick=new(){Interval=TimeSpan.FromMilliseconds(400)};
    bool paused,stopping,cancelled,firstFrame;
    string issue="",codec="",dimensions="";
    TextBlock clock=null!;
    Button pause=null!;
    ProgressBar meter=null!;
    string duration=>elapsed.Elapsed.ToString(@"hh\:mm\:ss");
    void Send(string c){
        try{if(child is {HasExited:false})child.StandardInput.WriteLine(c);}catch(IOException){issue="录制进程已退出";}
    }
    void Pause(){if(!stopping&&firstFrame)Send(paused?"resume":"pause");}
    async void Stop(bool discard){
        if(!active||stopping)return;
        if(discard&&!Confirm("取消录制并删除本次临时视频？"))return;
        if(!active||stopping)return;
        cancelled=discard;stopping=true;elapsed.Stop();Send("stop");
        var pending=child;
        if(pending==null)return;
        try{await pending.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(40));}
        catch(TimeoutException){if(child==pending){issue="封装超时，已保留临时文件";try{pending.Kill(true);}catch{}}}
        catch(InvalidOperationException){}
    }
    InterruptionGuard? guard;
    void Watch(Dictionary<string,string> options){
        InterruptionGuard? instance=null;
        instance=new InterruptionGuard(why=>Dispatcher.BeginInvoke(()=>{
            if(!active||stopping||guard!=instance)return;
            issue=why switch{"output"=>"播放设备断开或切换","input"=>"麦克风断开或切换","display"=>"屏幕配置变化",_=>"锁屏或会话断开"};
            issue+="，已请求停止录制，请确认文件后重新开始";
            Stop(false);
        }),options.GetValueOrDefault("sys")=="1"?Id("SYS"):null,options.GetValueOrDefault("mic")=="1"?Id("MIC"):null);
        guard=instance;
    }
    void Status(string line){
        if(!active)return;
        if(line=="STATUS Recording"){firstFrame=true;paused=false;if(!stopping)elapsed.Start();pause.Content="暂停";}
        if(line=="STATUS Paused"){paused=true;elapsed.Stop();pause.Content="继续";}
        if(line.StartsWith("SIZE "))dimensions=line[5..];
        if(line.StartsWith("LEVEL ")&&int.TryParse(line[6..],out int peak))meter.Value=peak;
        if(line.StartsWith("ERROR "))issue="录制失败，请检查媒体组件、设备和目录权限。"+line[6..];
        if(!stopping&&(line=="MINIMIZED"||line=="BLACK")){
            if(!paused)Send("pause");
            issue=line=="MINIMIZED"?"窗口最小化，恢复窗口后可继续":"长时间黑屏或画面中断，请检查窗口、锁屏和受保护内容";
            if(bar!=null)MessageBox.Show(bar,issue,"轻延录屏");
        }
    }
    void Pulse(object? sender,EventArgs e){
        if(!stopping)guard?.Poll();
        string state=stopping?"正在封装":paused?"已暂停":firstFrame?"录制中":"准备中";
        clock.Text=state+"   "+duration+"   "+dimensions+"   "+codec;
        app.RecordTip("🔴 轻延  "+state+"  "+duration);
        try{if(!stopping&&new DriveInfo(Path.GetPathRoot(Folder)!).AvailableFreeSpace<128L*1024*1024){issue="剩余空间不足 128 MB，已提前结束";Stop(false);}}catch(Exception){issue="保存磁盘不可用";Stop(false);}
    }
    bool Exclude(Window win){
        var handle=new WindowInteropHelper(win).EnsureHandle();
        if(!SetWindowDisplayAffinity(handle,0x11))return false;
        win.Show();return true;
    }
    void Controls(){
        var panel=new StackPanel{Margin=new Thickness(12,5,10,5)};
        bar=new Window{Title="轻延 · 录制控制",Content=panel,WindowStyle=WindowStyle.None,Topmost=true,ShowInTaskbar=false,SizeToContent=SizeToContent.WidthAndHeight,ResizeMode=ResizeMode.NoResize,Background=Brushes.White,WindowStartupLocation=WindowStartupLocation.CenterScreen};
        clock=Label("准备录制   ·   拖动这里移动控制条",14);clock.Foreground=Brushes.Firebrick;
        clock.MouseLeftButtonDown+=(_,_)=>{if(Mouse.LeftButton==MouseButtonState.Pressed)bar?.DragMove();};
        panel.Children.Add(clock);
        var buttons=Bar(panel);pause=Button("暂停",Pause);buttons.Children.Add(pause);
        buttons.Children.Add(Button("停止",()=>Stop(false),true));
        buttons.Children.Add(Button("取消",()=>Stop(true)));
        foreach(var k in new[]{"sys","mic"}){
            if(Get(k)!="1"||Int("mode")==3)continue;
            var caption=k=="sys"?"系统声":"麦克风";bool mute=false;
            Button b=null!;
            b=Button(caption,()=>{mute=!mute;Send(k+" "+(mute?0:Int(k=="sys"?"sv":"mv")));b.Content=mute?caption+" · 静音":caption;});
            buttons.Children.Add(b);
        }
        meter=new ProgressBar{Minimum=0,Maximum=32768,Height=4,Foreground=Brushes.SeaGreen};panel.Children.Add(meter);
        bar.Closing+=(_,e)=>{if(active){e.Cancel=true;Stop(false);}};
        if(!Exclude(bar)){
            if(!app.TrayOk)throw new InvalidDataException("无法排除控制条且托盘不可用，已取消");
            if(!Confirm("系统无法排除控制条。录制时隐藏控制条，改用托盘或录屏快捷键，继续？"))throw new OperationCanceledException();
        }
        if(Int("mode") is 1 or 3&&Get("border")=="1"){
            var dm=ScreenArea(Id("DISPLAY"));
            border=new Window{WindowStyle=WindowStyle.None,AllowsTransparency=true,Background=Brushes.Transparent,ShowActivated=false,Topmost=true,ShowInTaskbar=false,IsHitTestVisible=false,ResizeMode=ResizeMode.NoResize,Content=new Border{BorderThickness=new Thickness(2),BorderBrush=Brushes.DeepSkyBlue}};
            if(Exclude(border))SetWindowPos(new WindowInteropHelper(border).Handle,-1,dm.x+Int("x")-2,dm.y+Int("y")-2,Int("width")+4,Int("height")+4,0x10);
        }
    }
    async Task<int> RunEngine(Dictionary<string,string> options){
        using var p=Spawn(engine,false);child=p;
        var errors=p.StandardError.ReadToEndAsync();
        try{
            await p.StandardInput.WriteLineAsync(JsonSerializer.Serialize(options));
            p.StandardInput.AutoFlush=true;
            if(stopping)Send("stop");
            while(await p.StandardOutput.ReadLineAsync() is string line)Status(line);
            await p.WaitForExitAsync();
            if(p.ExitCode!=0&&issue=="")issue="编码器退出，请检查显卡驱动、Windows 媒体功能包、音频输入或麦克风权限";
            await errors;return p.ExitCode;
        }finally{child=null;if(!p.HasExited){p.StandardInput.Close();try{await p.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(8));}catch{p.Kill(true);}}}
    }
    bool starting;
    async Task Begin(){
        if(starting)return;auto=false;
        starting=true;
        try{await StartSession();}finally{starting=false;}
    }
    async Task StartSession(){
        if(!ready||active||closing||converting||!IsEnabled)return;
        string temp="",target="",outcome="";
        bool success=false;
        try{
            Save();
            if(Get("CAM")!=""&&!Confirm("将摄像头画面叠加到本次录制，继续？"))return;
            int mode=Int("mode");var display=Id("DISPLAY");
            if(mode==2&&Id("WINDOW")=="")throw new InvalidDataException("请选择要录制的窗口");
            if(mode is 1 or 3){
                if(display=="")throw new InvalidDataException("请为区域录制指定一块屏幕");
                if(Get("areaDevice")!=display||Int("width")<2){Region();Save();if(Get("areaDevice")!=display||Int("width")<2)return;}
                var dm=ScreenArea(display);
                if(Int("x")+Int("width")>dm.width||Int("y")+Int("height")>dm.height)throw new InvalidDataException("原区域超出屏幕，请重新框选");
            }
            if(mode==3||Int("format")==1)FF();
            Directory.CreateDirectory(Folder);
            if(new DriveInfo(Path.GetPathRoot(Folder)!).AvailableFreeSpace<256L*1024*1024)throw new InvalidDataException("录制前至少需要 256 MB 可用空间");
            string title=mode==2?pickers["WINDOW"].Text:mode==0?"屏幕":"区域";
            string stem=Get("template").Replace("{时间}",DateTime.Now.ToString("yyyyMMdd-HHmmss")).Replace("{窗口}",title);
            foreach(char c in Path.GetInvalidFileNameChars())stem=stem.Replace(c,'_');
            stem=stem[..Math.Min(100,stem.Length)].Trim(' ','.');
            if(stem=="")stem="轻延";
            target=Unique(Path.Combine(Folder,stem+".mp4"));
            temp=Path.Combine(Folder,"QY-"+J.Id()+".partial.mp4");
            using(var test=File.Create(temp,4096,FileOptions.DeleteOnClose)){}
            var options=new Dictionary<string,string>(cfg){
                ["screens"]=display==""?string.Join("|",devices["DISPLAY"].Skip(1).Select(d=>d.id)):display,
                ["window"]=mode==2?Id("WINDOW"):"0",["fps"]=new[]{"15","24","30","60"}[Int("rate")],
                ["quality"]=new[]{"6","12","22","42"}[Int("level")],["radius"]=new[]{"15","24","36"}[Int("ring")],
                ["dxgi"]=Get("api"),["soft"]=Get("encoder"),["path"]=temp
            };
            options.Remove("test");options.Remove("image");
            if(display!=""&&mode!=2){
                var origin=ScreenArea(display);
                options["left"]=(origin.x+(mode==0?0:Int("x"))).ToString();
                options["top"]=(origin.y+(mode==0?0:Int("y"))).ToString();
            }
            if(mode is 0 or 2)options["width"]="0";
            if(mode==3)options["sys"]=options["mic"]="0";
            if(Int("size")>0){options["maxW"]=Int("size")==1?"1920":"1280";options["maxH"]=Int("size")==1?"1080":"720";}
            firstFrame=paused=stopping=cancelled=false;issue=dimensions="";elapsed.Reset();active=true;
            Watch(options);Hide();Controls();
            if(Get("count")=="1")for(int i=3;i>0&&!stopping;i--){clock.Text="即将录制    "+i;app.RecordTip("录屏倒计时  "+i);await Task.Delay(1000);}
            if(stopping)return;
            tick.Tick+=Pulse;tick.Start();
            guard?.Poll();if(stopping)return;
            codec=options["soft"]=="1"?"H.264 软件":"H.264 硬件优先";
            int result=await RunEngine(options);
            if(result!=0&&!stopping&&!firstFrame&&options["soft"]!="1"){
                if(File.Exists(temp)&&new FileInfo(temp).Length>512){
                    temp=Path.Combine(Folder,"QY-"+J.Id()+".partial.mp4");options["path"]=temp;
                }else if(File.Exists(temp))File.Delete(temp);
                options["soft"]="1";issue="";codec="H.264 软件回退";result=await RunEngine(options);
            }
            if(cancelled){File.Delete(temp);outcome="已取消录制";return;}
            if(result!=0||!File.Exists(temp)||new FileInfo(temp).Length<512)throw new InvalidDataException(issue!=""?issue:"未生成有效画面，已保留可用临时文件");
            File.Move(temp,target);success=true;
            outcome=issue;
        }catch(OperationCanceledException){outcome="已取消";}
        catch(Exception ex){outcome=ex switch{UnauthorizedAccessException=>"没有目录写入权限，请更换位置",IOException=>"文件写入失败，请检查磁盘空间及目录",_=>ex.Message};}
        finally{
            active=false;tick.Stop();tick.Tick-=Pulse;elapsed.Stop();
            guard?.Dispose();guard=null;
            app.RecordTip("轻延 · 4.1");bar?.Close();bar=null;border?.Close();border=null;
            if(!closing){Show();Activate();info.Text=outcome;RefreshFiles();}
        }
        if(success){
            try{
                if(Int("mode")==3||Int("format")==1){
                    string exported=await ProcessVideo(target,Int("mode")==3?"gif":"mkv");
                    if(Int("mode")==3)File.Delete(target);
                    target=exported;
                }
                RememberFile(target,duration);
                if(Get("copy")=="1")app.Copy(target);
                info.Text=outcome+"  已保存  "+duration+"   "+Path.GetFileName(target);
                RefreshFiles();Complete(target);
            }catch(Exception ex){info.Text="原视频已保留。"+ex.Message;RefreshFiles();}
        }
    }
}
