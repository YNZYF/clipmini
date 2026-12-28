using System;
using System.IO;
using System.Text;
using System.Threading;
using System.Linq;
using System.Drawing;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Runtime.InteropServices;
using ScreenRecorderLib;
class Worker {
 [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr value);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
 [DllImport("user32.dll")] static extern bool IsWindow(IntPtr hwnd);
 static Dictionary<string,string> cfg;
 static string Get(string name,string def=""){string value;return cfg.TryGetValue(name,out value)?value:def;}
 static int N(string name,int def=0){int v;return int.TryParse(Get(name),out v)?v:def;}
 static bool Flag(string name){return Get(name)=="1";}
 static void Emit(string line){try{Console.WriteLine(line);}catch(IOException){}}
 static void Device(string type,string name,string id){Emit(type+" "+Convert.ToBase64String(Encoding.UTF8.GetBytes(name))+" "+Convert.ToBase64String(Encoding.UTF8.GetBytes(id)));}
 static int Main(string[] args){
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);
  try{return Run(args);}catch(Exception e){Emit("ERROR "+e.GetBaseException().Message);return 2;}
 }
 static int Run(string[] args){
  if(args.Length==1&&args[0]=="devices"){
   foreach(var d in Recorder.GetDisplays())Device("DISPLAY",d.FriendlyName,d.DeviceName);
   foreach(var win in Recorder.GetWindows())Device("WINDOW",win.Title,win.Handle.ToInt64().ToString());
   foreach(var d in Recorder.GetSystemAudioLoopbackDevices())Device("SYS",d.FriendlyName,d.DeviceName);
   foreach(var d in Recorder.GetSystemAudioCaptureDevices())Device("MIC",d.FriendlyName,d.DeviceName);
   foreach(var d in Recorder.GetSystemVideoCaptureDevices())Device("CAM",d.FriendlyName,d.DeviceName);
   return 0;
  }
  cfg=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(Console.ReadLine());
  string path=Get("path");if(File.Exists(path)||!path.EndsWith(".partial.mp4",StringComparison.OrdinalIgnoreCase))throw new IOException("临时路径无效");
  var opt=RecorderOptions.Default;
  var sources=new List<RecordingSourceBase>();
  var hwnd=new IntPtr(long.Parse(Get("window","0")));
  bool cursor=Flag("cursor");
  if(Flag("test"))sources.Add(new ImageRecordingSource(Get("image")));
  else if(hwnd!=IntPtr.Zero){
   if(!IsWindow(hwnd)||IsIconic(hwnd))throw new Exception("窗口不可见");
   sources.Add(new WindowRecordingSource(hwnd){IsCursorCaptureEnabled=cursor});
  }else foreach(var monitor in Get("screens").Split('|')){
   var s=new DisplayRecordingSource(monitor){RecorderApi=Flag("dxgi")?RecorderApi.DesktopDuplication:RecorderApi.WindowsGraphicsCapture,IsCursorCaptureEnabled=cursor};
   if(N("width")>0)s.SourceRect=new ScreenRect(N("x"),N("y"),N("width")&~1,N("height")&~1);
   sources.Add(s);
  }
  var size=Recorder.GetOutputDimensionsForRecordingSources(sources).CombinedOutputSize;
  double scale=Math.Min(1,Math.Min(N("maxW",16384)/size.Width,N("maxH",16384)/size.Height));
  int w=(int)(size.Width*scale)&~1,h=(int)(size.Height*scale)&~1;
  if(w<2||h<2)throw new Exception("无效画面尺寸");
  opt.SourceOptions=new SourceOptions{RecordingSources=sources};
  opt.OutputOptions=new OutputOptions{RecorderMode=RecorderMode.Video,OutputFrameSize=new ScreenSize(w,h),Stretch=StretchMode.Uniform,IsVideoFramePreviewEnabled=true,VideoFramePreviewSize=new ScreenSize(48,28)};
  int fps=N("fps",30);
  opt.VideoEncoderOptions=new VideoEncoderOptions{Framerate=fps,Bitrate=(int)Math.Min(95000000,Math.Max(500000,(double)w*h*fps*N("quality",12)/100)),IsFixedFramerate=true,IsHardwareEncodingEnabled=!Flag("soft"),IsFragmentedMp4Enabled=true,IsMp4FastStartEnabled=false,Encoder=new H264VideoEncoder{BitrateMode=H264BitrateControlMode.CBR,EncoderProfile=H264Profile.High}};
  opt.MouseOptions=new MouseOptions{IsMousePointerEnabled=cursor,IsMouseClicksDetected=Flag("click"),MouseLeftClickDetectionColor="#39AAFF",MouseRightClickDetectionColor="#FF732C",MouseClickDetectionRadius=N("radius",24),MouseClickDetectionDuration=280};
  var audio=new List<AudioSourceBase>();
  AudioSourceBase sys=null,mic=null;
  if(Flag("sys")){sys=Get("SYS")==""?LoopbackAudioSource.Default:new LoopbackAudioSource(Get("SYS"));if(sys==null)throw new Exception("找不到系统播放设备，请关闭系统声音或检查耳机");sys.Volume=N("sv",100)/100f;audio.Add(sys);}
  if(Flag("mic")){mic=Get("MIC")==""?CaptureAudioSource.Default:new CaptureAudioSource(Get("MIC"));if(mic==null)throw new Exception("没有可用麦克风");mic.Volume=N("mv",100)/100f;audio.Add(mic);}
  opt.AudioOptions=new AudioOptions{IsAudioEnabled=audio.Count>0,AudioSources=audio,IsAudioPacketPreviewEnabled=audio.Count>0,Channels=AudioChannels.Stereo,Bitrate=AudioBitrate.bitrate_160kbps};
  if(Get("CAM")!="")opt.OverlayOptions=new OverLayOptions{Overlays=new List<RecordingOverlayBase>{new VideoCaptureOverlay(Get("CAM")){AnchorPoint=Anchor.BottomRight,Size=new ScreenSize(w/5,h/5),Offset=new ScreenSize(12,12)}}};
  int exit=2,black=0,frames=0,peak=0;
  using(var end=new ManualResetEvent(false))
  using(var rec=Recorder.CreateRecorder(opt)){
   rec.OnStatusChanged+=(sender,e)=>Emit("STATUS "+e.Status);
   rec.OnRecordingFailed+=(sender,e)=>{Emit("ERROR "+e.Error);end.Set();};
   rec.OnRecordingComplete+=(sender,e)=>{exit=0;end.Set();};
   rec.OnAudioPacketRecorded+=(sender,e)=>{
    var bytes=e.AudioData.Data;if(bytes==null)return;
    int max=0;for(int i=0;i+1<bytes.Length;i+=4)max=Math.Max(max,Math.Abs((int)BitConverter.ToInt16(bytes,i)));
    Interlocked.Exchange(ref peak,Math.Max(peak,max));
   };
   rec.OnFrameRecorded+=(sender,e)=>{
    int n=Interlocked.Increment(ref frames);
    if(n%fps!=0)return;
    var b=e.BitmapData;if(b==null||b.Data==IntPtr.Zero)return;
    bool dark=true;
    for(int i=0;i+4<=b.Length&&dark;i+=32)dark=(Marshal.ReadInt32(b.Data,i)&0xf0f0f0)==0;
    if(!dark)black=0;else if(++black==4)Emit("BLACK");
   };
   string command=null;
   var cmds=new System.Collections.Concurrent.ConcurrentQueue<string>();
   var reader=new Thread(()=>{try{while((command=Console.ReadLine())!=null)cmds.Enqueue(command);}finally{cmds.Enqueue("stop");}}){IsBackground=true};
   Emit("SIZE "+w+"×"+h);
   rec.Record(path);if(!Flag("test"))reader.Start();
   var watch=Stopwatch.StartNew();bool stopping=false;
   int last=0,stall=0;
   while(!end.WaitOne(200)){
    if(stopping){if(watch.Elapsed.TotalSeconds>30)throw new Exception("封装超时");continue;}
    Emit("LEVEL "+Interlocked.Exchange(ref peak,0));
    if(rec.Status==RecorderStatus.Recording){
     if(last==frames){if(++stall==30)Emit("BLACK");}else{stall=0;last=frames;}
     if(hwnd!=IntPtr.Zero&&IsIconic(hwnd)){rec.Pause();Emit("MINIMIZED");}
    }
    if(hwnd!=IntPtr.Zero&&!IsWindow(hwnd))cmds.Enqueue("stop");
    if(Flag("test")&&watch.Elapsed.TotalSeconds>=5)cmds.Enqueue("stop");
    if(watch.Elapsed.TotalSeconds>15&&frames==0&&rec.Status!=RecorderStatus.Paused)throw new Exception("未收到画面，请切换捕获方式");
    string c;
    while(cmds.TryDequeue(out c)){
     if(c=="stop"){watch.Restart();stopping=true;rec.Stop();break;}
     if(c=="pause"&&rec.Status==RecorderStatus.Recording)rec.Pause();
     if(c=="resume"&&rec.Status==RecorderStatus.Paused)rec.Resume();
     if(c.StartsWith("sys ")||c.StartsWith("mic ")){
      var a=c.StartsWith("sys ")?sys:mic;
      if(a!=null){a.Volume=int.Parse(c.Substring(4))/100f;rec.GetDynamicOptionsBuilder().SetUpdatedAudioSource(a).Apply();}
     }
    }
   }
   if(Flag("test")){var proc=Process.GetCurrentProcess();Emit("TEST CPUms "+proc.TotalProcessorTime.TotalMilliseconds+" PeakWorkingSet "+proc.PeakWorkingSet64);}
   Emit("FRAMES "+frames);return frames==0?3:exit;
  }
 }
}
