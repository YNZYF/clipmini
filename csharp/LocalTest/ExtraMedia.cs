using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using ScreenRecorderLib;
class Extra:Form {
 string root,engine,folder,png;int rc=1;System.Windows.Forms.Timer flip;
 Extra(string home){root=home;engine=Path.Combine(home,"Engine.exe");folder=Path.Combine(Path.GetTempPath(),"QySyntheticMedia-"+Guid.NewGuid().ToString("N"));png=Path.Combine(folder,"background.png");FormBorderStyle=FormBorderStyle.None;ClientSize=new Size(480,320);BackColor=Color.Black;}
 void Note(string s){File.AppendAllText(Path.Combine(root,"extra-results.txt"),s+Environment.NewLine);}
 async Task<string> Engine(Dictionary<string,string> cfg,string f,int duration){
  cfg["path"]=f;cfg["fps"]=cfg.ContainsKey("fps")?cfg["fps"]:"30";
  var pi=new ProcessStartInfo(engine){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
  using(var p=Process.Start(pi)){
   try{
    var read=p.StandardOutput.ReadToEndAsync();var err=p.StandardError.ReadToEndAsync();
    var bytes=Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(cfg)+"\n");
    p.StandardInput.BaseStream.Write(bytes,0,bytes.Length);p.StandardInput.BaseStream.Flush();
    if(!cfg.ContainsKey("test")){await Task.Delay(duration);if(!p.HasExited)p.StandardInput.WriteLine("stop");}
    if(!await Task.Run(()=>p.WaitForExit(30000)))throw new TimeoutException();
    string report=await read;await err;
    if(p.ExitCode!=0||!report.Contains("STATUS Recording")||!report.Contains("STATUS Idle"))throw new InvalidOperationException("recording failed, exit="+p.ExitCode);
    return report;
   }finally{if(!p.HasExited){p.Kill();p.WaitForExit(5000);}}
  }
 }
 async Task<bool> Sixty(bool soft){
  string f=Path.Combine(folder,soft?"soft.partial.mp4":"preferred.partial.mp4");
  try{
   var cfg=new Dictionary<string,string>{{"image",png},{"test","1"},{"cycle","1"},{"soft",soft?"1":"0"},{"fps","60"}};
   var log=await Engine(cfg,f,0);
   var v=await Task.Run(()=>Decode.Scan(f,false,1920,1080));
   double fps=(v.frames-1)*1000.0/(v.last-v.first);
   Note("1080p60 mode="+(soft?"software":"hardware-preferred, hardware use not asserted")+" decoded="+v.width+"x"+v.height+" fps="+fps.ToString("0.00",System.Globalization.CultureInfo.InvariantCulture)+" pause="+log.Contains("STATUS Paused"));
   return v.width==1920&&v.height==1080&&v.last-v.first>2500&&Math.Abs(fps-60)<=2&&log.Contains("STATUS Paused");
  }catch(Exception ex){Note("1080p60 mode="+(soft?"software":"hardware-preferred")+" unavailable: "+ex.GetType().Name);return false;}
 }
 async Task<bool> Overlay(){
  string input=Path.Combine(folder,"camera-shaped.partial.mp4"),output=Path.Combine(folder,"from-media.partial.mp4");
  await Engine(new Dictionary<string,string>{{"window",Handle.ToInt64().ToString()},{"soft","1"}},input,6200);
  var src=await Task.Run(()=>Decode.Scan(input,false,480,320));
  if(src.max-src.min<150)throw new InvalidDataException("No dynamic test input");
  var source=new ImageRecordingSource(png);
  var overlay=new VideoOverlay(input){AnchorPoint=ScreenRecorderLib.Anchor.BottomRight,Size=new ScreenSize(384,216),Offset=new ScreenSize(12,12)};
  var opt=RecorderOptions.Default;
  opt.SourceOptions=new SourceOptions{RecordingSources=new List<RecordingSourceBase>{source}};opt.OverlayOptions=new OverLayOptions{Overlays=new List<RecordingOverlayBase>{overlay}};
  opt.OutputOptions=new OutputOptions{RecorderMode=RecorderMode.Video,OutputFrameSize=new ScreenSize(1920,1080)};
  opt.VideoEncoderOptions=new VideoEncoderOptions{Framerate=30,Bitrate=5500000,IsFixedFramerate=true,IsHardwareEncodingEnabled=false,IsFragmentedMp4Enabled=true,Encoder=new H264VideoEncoder{BitrateMode=H264BitrateControlMode.CBR,EncoderProfile=H264Profile.High}};
  opt.AudioOptions=new AudioOptions{IsAudioEnabled=false};
  var ended=new TaskCompletionSource<bool>();
  using(var rec=Recorder.CreateRecorder(opt)){
   rec.OnRecordingFailed+=(s,e)=>ended.TrySetResult(false);
   rec.OnRecordingComplete+=(s,e)=>ended.TrySetResult(true);
   rec.Record(output);await Task.Delay(5000);rec.Stop();
   if(await Task.WhenAny(ended.Task,Task.Delay(25000))!=ended.Task||!ended.Task.Result)throw new InvalidDataException("Compositor did not finalize");
  }
  var mid=await Task.Run(()=>Decode.Scan(output,false,1920,1080));
  var pip=await Task.Run(()=>Decode.Scan(output,false,1920,1080,true));
  Note("Media Foundation generated moving video overlay: inputDelta="+(src.max-src.min)+" lowerRightDelta="+(pip.max-pip.min)+" backgroundDelta="+(mid.max-mid.min)+" frames="+mid.frames+" (does not test a camera device)");
  return mid.width==1920&&mid.height==1080&&mid.frames>=75&&pip.max-pip.min>130&&mid.max-mid.min<20;
 }
 async Task RunAll(){
  try{
   try{Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);}catch(IOException){}
   Directory.CreateDirectory(folder);
   using(var b=new Bitmap(1920,1080)){using(var g=Graphics.FromImage(b)){g.Clear(Color.LightSlateGray);}b.Save(png,System.Drawing.Imaging.ImageFormat.Png);}
   flip=new System.Windows.Forms.Timer{Interval=400};flip.Tick+=(s,e)=>{BackColor=BackColor==Color.Black?Color.White:Color.Black;Refresh();};flip.Start();
   bool pref=await Sixty(false),soft=await Sixty(true),pip=await Overlay();
   Note("results: preferred="+pref+" software60="+soft+" video-overlay="+pip);
   rc=(pref||soft)&&pip?0:2;
  }catch(Exception ex){Note(ex.GetType().Name+": "+ex.Message);}
  finally{flip?.Stop();flip?.Dispose();if(Directory.Exists(folder))Directory.Delete(folder,true);Close();}
 }
 [STAThread]static int Main(){if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 3;using(var f=new Extra(AppDomain.CurrentDomain.BaseDirectory)){f.Shown+=async(s,e)=>await f.RunAll();Application.Run(f);return f.rc;}}
}
