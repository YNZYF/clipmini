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
 [DllImport("user32.dll")] static extern bool GetCursorPos(out Point point);
 [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
 // Only predefined presentation shortcuts. No unmodified keys or typed text.
 static string Shortcut(){
  if(GetAsyncKeyState(0x11)>=0)return "";
  foreach(char c in "ACVXSZYPF")if(GetAsyncKeyState(c)<0)return "Ctrl + "+c;
  return "";
 }
 static MemoryStream Artwork(string label){
  var stream=new MemoryStream();
  using(var image=new Bitmap(label==null?52:208,52))
  using(var g=Graphics.FromImage(image)){
   g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
   if(label==null){
    Point[] shape={new Point(3,3),new Point(6,44),new Point(17,34),new Point(25,49),new Point(33,45),new Point(25,30),new Point(41,29)};
    g.FillPolygon(Brushes.White,shape);using(var pen=new Pen(Color.Black,3))g.DrawPolygon(pen,shape);
   }else if(label.Length>0){
    using(var brush=new SolidBrush(Color.FromArgb(215,23,33,52)))g.FillRectangle(brush,0,0,208,52);
    using(var font=new Font("Segoe UI",19,FontStyle.Bold))g.DrawString(label,font,Brushes.White,36,6);
   }
   image.Save(stream,System.Drawing.Imaging.ImageFormat.Png);
  }
  stream.Position=0;return stream;
 }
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
  bool big=Flag("large")&&Flag("cursor")&&hwnd==IntPtr.Zero&&!Get("screens").Contains("|")&&!Flag("test");
  bool cursor=Flag("cursor")&&!big;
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
  opt.VideoEncoderOptions=new VideoEncoderOptions{Framerate=fps,Bitrate=(int)Math.Min(95000000,Math.Max(500000,(double)w*h*fps*N("quality",12)/100)),IsFixedFramerate=true,IsHardwareEncodingEnabled=!Flag("soft"),IsFragmentedMp4Enabled=(!Flag("sys")&&!Flag("mic"))||Flag("audioFragments"),IsMp4FastStartEnabled=false,Encoder=new H264VideoEncoder{BitrateMode=H264BitrateControlMode.CBR,EncoderProfile=H264Profile.High}};
  opt.MouseOptions=new MouseOptions{IsMousePointerEnabled=cursor,IsMouseClicksDetected=Flag("click"),MouseLeftClickDetectionColor="#39AAFF",MouseRightClickDetectionColor="#FF732C",MouseClickDetectionRadius=N("radius",24),MouseClickDetectionDuration=280};
  var audio=new List<AudioSourceBase>();
  AudioSourceBase sys=null,mic=null;
  if(Flag("sys")){sys=Get("SYS")==""?LoopbackAudioSource.Default:new LoopbackAudioSource(Get("SYS"));if(sys==null)throw new Exception("找不到系统播放设备，请关闭系统声音或检查耳机");sys.Volume=N("sv",100)/100f;audio.Add(sys);}
  if(Flag("mic")){mic=Get("MIC")==""?CaptureAudioSource.Default:new CaptureAudioSource(Get("MIC"));if(mic==null)throw new Exception("没有可用麦克风");mic.Volume=N("mv",100)/100f;audio.Add(mic);}
  opt.AudioOptions=new AudioOptions{IsAudioEnabled=audio.Count>0,AudioSources=audio,IsAudioPacketPreviewEnabled=audio.Count>0,Channels=AudioChannels.Stereo,Bitrate=AudioBitrate.bitrate_160kbps};
  var overlays=new List<RecordingOverlayBase>();
  RecordingOverlayBase lens=null;
  if(Flag("test")&&Get("testLens")!="")lens=new WindowOverlay(new IntPtr(long.Parse(Get("testLens"))));
  else if(Get("CAM")!=""){
   string id=Get("CAM");
   if(!Recorder.GetSystemVideoCaptureDevices().Any(d=>string.Equals(d.DeviceName,id,StringComparison.OrdinalIgnoreCase)))
    throw new InvalidOperationException("所选摄像头已断开或不可用。请重新选择摄像头，或关闭画中画后录制。");
   lens=new VideoCaptureOverlay(id);
  }
  if(lens!=null){
   lens.AnchorPoint=Anchor.BottomRight;lens.Size=new ScreenSize(w/5,h/5);lens.Offset=new ScreenSize(12,12);
   overlays.Add(lens);
  }
  ImageOverlay pointer=null,keys=null;
  if(big){pointer=new ImageOverlay(Artwork(null)){AnchorPoint=Anchor.TopLeft,Size=new ScreenSize(52,52),Offset=new ScreenSize(0,0)};overlays.Add(pointer);}
  var images=new Dictionary<string,MemoryStream>();
  if(Flag("keys")){
   images[""]=Artwork("");
   keys=new ImageOverlay(images[""]){AnchorPoint=Anchor.BottomLeft,Size=new ScreenSize(208,52),Offset=new ScreenSize(20,20)};
   overlays.Add(keys);
  }
  if(overlays.Count>0)opt.OverlayOptions=new OverLayOptions{Overlays=overlays};
  string previous="";long showUntil=0,nextCheck=0;Point oldPosition=new Point(-999,-999);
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
   bool didPause=false,didResume=false;
   string command=null;
   var cmds=new System.Collections.Concurrent.ConcurrentQueue<string>();
   // Wake immediately for pause, resume, mute and stop, including during static frames.
   var wake=new AutoResetEvent(false);
   var signals=new WaitHandle[]{end,wake};
   var reader=new Thread(()=>{try{while((command=Console.ReadLine())!=null){cmds.Enqueue(command);wake.Set();}}catch(IOException){}finally{cmds.Enqueue("stop");wake.Set();}}){IsBackground=true};
   Emit("SIZE "+w+"×"+h);
   rec.Record(path);if(!Flag("test"))reader.Start();
   var watch=Stopwatch.StartNew();bool stopping=false;
   int last=0,stall=0;
   while(WaitHandle.WaitAny(signals,big?33:keys!=null?50:200)!=0){
    if(stopping){if(watch.Elapsed.TotalSeconds>30)throw new Exception("封装超时");continue;}
    if(rec.Status==RecorderStatus.Recording){
     if(keys!=null){
      string current=Shortcut();
      if(current!="")showUntil=watch.ElapsedMilliseconds+950;
      else if(watch.ElapsedMilliseconds<showUntil)current=previous;
      if(previous!=current){
       if(!images.ContainsKey(current))images[current]=Artwork(current);
       images[current].Position=0;keys.SourceStream=images[current];
       rec.GetDynamicOptionsBuilder().SetUpdatedOverlay(keys).Apply();previous=current;
      }
     }
     Point pt;
     if(pointer!=null&&GetCursorPos(out pt)&&pt!=oldPosition){
      oldPosition=pt;
      int x=pt.X-N("left"),y=pt.Y-N("top");
      pointer.Offset=x<0||y<0||x>=size.Width||y>=size.Height?new ScreenSize(w+64,h+64):new ScreenSize(x*w/size.Width,y*h/size.Height);
      rec.GetDynamicOptionsBuilder().SetUpdatedOverlay(pointer).Apply();
     }
    }
    if(watch.ElapsedMilliseconds<nextCheck&&cmds.IsEmpty)continue;
    nextCheck=watch.ElapsedMilliseconds+200;
    Emit("LEVEL "+Interlocked.Exchange(ref peak,0));
    if(rec.Status==RecorderStatus.Recording){
     if(last==frames){if(++stall==30)Emit("BLACK");}else{stall=0;last=frames;}
     if(hwnd!=IntPtr.Zero&&IsIconic(hwnd)){rec.Pause();Emit("MINIMIZED");}
    }
    if(hwnd!=IntPtr.Zero&&!IsWindow(hwnd))cmds.Enqueue("stop");
    if(Flag("test")&&Flag("cycle")){
     if(!didPause&&watch.ElapsedMilliseconds>1800){didPause=true;cmds.Enqueue("pause");}
     if(!didResume&&watch.ElapsedMilliseconds>2800){didResume=true;cmds.Enqueue("resume");}
    }
    if(Flag("test")&&watch.Elapsed.TotalSeconds>=(Flag("cycle")?6:5))cmds.Enqueue("stop");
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
