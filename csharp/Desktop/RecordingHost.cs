using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Reflection;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using System.Runtime.InteropServices;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Program{
    RecordingPanel? recorder;
    internal void RecordAction(int key=0){
        if(diagnostic||ending)return;
        if(recorder==null&&key>14)return;
        if(recorder==null){recorder=new RecordingPanel(this);recorder.Closed+=(_,_)=>recorder=null;}
        recorder.Command(key);
    }
    internal void RecordTip(string text){
        tray.tip=text;
        if(TrayOk)Native.Shell_NotifyIcon(1,ref tray);
    }
}
internal partial class WindowView{
    void RecordClick(object sender,RoutedEventArgs e)=>Safe(()=>app.RecordAction());
}
internal sealed partial class RecordingPanel:Window{
    [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(nint h,uint flag);
    [DllImport("user32.dll")] static extern bool SetWindowPos(nint h,nint after,int x,int y,int width,int height,uint flags);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern bool EnumDisplaySettings(string device,int index,ref DisplayMode mode);
    [StructLayout(LayoutKind.Explicit,CharSet=CharSet.Unicode,Size=220)]
    struct DisplayMode{
        [FieldOffset(68)] public ushort size;
        [FieldOffset(76)] public int x;
        [FieldOffset(80)] public int y;
        [FieldOffset(172)] public int width;
        [FieldOffset(176)] public int height;
    }
    static DisplayMode ScreenArea(string device){
        DisplayMode dm=new(){size=220};
        if(!EnumDisplaySettings(device,-1,ref dm)||dm.width<2||dm.height<2)throw new InvalidDataException("无法读取显示器尺寸，请重新选择屏幕");
        return dm;
    }
    static string Engine(){
        using var payload=Assembly.GetExecutingAssembly().GetManifestResourceStream("Qingyan.Capture")??throw new InvalidDataException("当前安装缺少录屏组件，请重新安装完整版");
        string root=Path.Combine(Vault.Folder,"Recorder",Convert.ToHexString(SHA256.HashData(payload))[..24]);
        payload.Position=0;using var zip=new ZipArchive(payload);
        Directory.CreateDirectory(root);
        foreach(var entry in zip.Entries){
            if(entry.Name!=entry.FullName||entry.Name.Length==0)throw new InvalidDataException();
            string path=Path.Combine(root,entry.Name);
            using(var input=entry.Open())if(File.Exists(path)&&J.HashFile(path)==J.Hex(SHA256.HashData(input)))continue;
            string tmp=path+"."+J.Id();
            try{entry.ExtractToFile(tmp);File.Move(tmp,path,true);}finally{File.Delete(tmp);}
        }
        return Path.Combine(root,"Engine.exe");
    }
    static Process Spawn(string exe,bool probe){
        var info=new ProcessStartInfo(exe){WorkingDirectory=Path.GetDirectoryName(exe)!,UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardInputEncoding=new UTF8Encoding(false),StandardOutputEncoding=Encoding.UTF8};
        if(probe)info.ArgumentList.Add("devices");
        return Process.Start(info)??throw new InvalidDataException("无法启动录屏引擎");
    }
    string engine="";
    readonly Dictionary<string,List<(string title,string id)>> devices=new();
    readonly Dictionary<string,ComboBox> pickers=new();
    async Task Discover(){
        try{
            engine=await Task.Run(Engine);
            using var child=Spawn(engine,true);
            child.StandardInput.Close();
            var lines=child.StandardOutput.ReadToEndAsync();_=child.StandardError.ReadToEndAsync();
            try{await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(16));}
            catch(TimeoutException){child.Kill(true);throw new InvalidDataException("设备查询超时");}
            static string Decode(string v)=>Encoding.UTF8.GetString(Convert.FromBase64String(v));
            foreach(var raw in (await lines).Split('\n')){
                var a=raw.Trim().Split(' ');
                if(a.Length!=3||!devices.ContainsKey(a[0]))continue;
                if(a[0]=="WINDOW"&&a[2]==Convert.ToBase64String(Encoding.UTF8.GetBytes(new WindowInteropHelper(this).Handle.ToString())))continue;
                var list=devices[a[0]];
                list.Add((Decode(a[1]),Decode(a[2])));
            }
            foreach(var (key,picker) in pickers){
                var list=devices[key];picker.ItemsSource=list.Select(d=>d.title).ToList();
                picker.SelectedIndex=Math.Max(0,list.FindIndex(d=>d.id==Get(key)));
            }
            ready=devices["DISPLAY"].Count>1||devices["WINDOW"].Count>1;
            info.Text=ready?"准备就绪  ·  录制期间请留意隐私内容":"未发现屏幕。请检查 Windows 媒体功能包、显卡驱动和 .NET Framework 4.8。";
            start.IsEnabled=ready;
        }catch(Exception e){info.Text="录屏组件加载失败  ·  "+e.Message;}
    }
    void Region(){
        var dm=ScreenArea(Id("DISPLAY"));
        var canvas=new Canvas{Background=new SolidColorBrush(System.Windows.Media.Color.FromArgb(76,0,0,0))};
        var w=new Window{WindowStyle=WindowStyle.None,AllowsTransparency=true,Background=Brushes.Transparent,Topmost=true,ShowInTaskbar=false,ResizeMode=ResizeMode.NoResize,Content=canvas,Cursor=Cursors.Cross};
        w.SourceInitialized+=(_,_)=>SetWindowPos(new WindowInteropHelper(w).Handle,-1,dm.x,dm.y,dm.width,dm.height,0x40);
        var rect=new Border{BorderBrush=Brushes.DeepSkyBlue,BorderThickness=new Thickness(2),Background=new SolidColorBrush(System.Windows.Media.Color.FromArgb(36,56,177,255))};
        var hint=Label("拖动框选  ·  方向键移动  ·  Shift + 方向键调整尺寸  ·  Enter 确认  ·  Esc 取消",15);
        hint.Background=Brushes.White;hint.Padding=new Thickness(8);
        canvas.Children.Add(rect);canvas.Children.Add(hint);
        int x=Int("x"),y=Int("y"),width=Int("width"),height=Int("height");
        void Draw(){
            width=Math.Clamp(width,0,dm.width)&~1;height=Math.Clamp(height,0,dm.height)&~1;
            x=Math.Clamp(x,0,dm.width-width);y=Math.Clamp(y,0,dm.height-height);
            var sx=canvas.ActualWidth/dm.width;var sy=canvas.ActualHeight/dm.height;
            rect.Width=width*sx;rect.Height=height*sy;Canvas.SetLeft(rect,x*sx);Canvas.SetTop(rect,y*sy);
            if(width>0)hint.Text=$" {width} × {height} px    方向键移动 · Shift 调整尺寸 · Enter 确认 · Esc 取消";
        }
        Point anchor=default;
        Point Pixel(MouseEventArgs e){var p=e.GetPosition(canvas);return new Point(Math.Round(p.X*dm.width/canvas.ActualWidth),Math.Round(p.Y*dm.height/canvas.ActualHeight));}
        canvas.SizeChanged+=(_,_)=>Draw();
        canvas.MouseLeftButtonDown+=(_,e)=>{anchor=Pixel(e);canvas.CaptureMouse();};
        canvas.MouseMove+=(_,e)=>{if(!canvas.IsMouseCaptured)return;var r=new Rect(anchor,Pixel(e));x=(int)r.X;y=(int)r.Y;width=(int)r.Width;height=(int)r.Height;Draw();};
        canvas.MouseLeftButtonUp+=(_,_)=>canvas.ReleaseMouseCapture();
        w.KeyDown+=(_,e)=>{
            if(e.Key==Key.Escape){w.DialogResult=false;return;}
            if(e.Key==Key.Enter&&width>=2&&height>=2){w.DialogResult=true;return;}
            int dx=e.Key==Key.Left?-1:e.Key==Key.Right?1:0,dy=e.Key==Key.Up?-1:e.Key==Key.Down?1:0;
            if(Keyboard.Modifiers.HasFlag(ModifierKeys.Shift)){width+=dx*2;height+=dy*2;}else{x+=dx;y+=dy;}
            Draw();
        };
        Hide();try{if(w.ShowDialog()==true){cfg["x"]=x.ToString();cfg["y"]=y.ToString();cfg["width"]=width.ToString();cfg["height"]=height.ToString();cfg["areaDevice"]=Id("DISPLAY");area.Text=$"重新框选   {width} × {height}";}}finally{Show();}
    }
}
