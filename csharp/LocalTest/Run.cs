using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Collections.Generic;
using System.Media;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using Microsoft.Win32;

partial class Run:Form {
 [DllImport("user32.dll")]static extern bool SetProcessDpiAwarenessContext(IntPtr value);
 [DllImport("kernel32.dll")]static extern uint SetThreadExecutionState(uint mask);
 [DllImport("user32.dll")]static extern uint GetDpiForWindow(IntPtr h);
 static string home=AppDomain.CurrentDomain.BaseDirectory,bin=Path.Combine(home,"bin");
 static string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
 static string temp=Path.Combine(local,"QYTest-"+Guid.NewGuid().ToString("N"));
 static string engine=Path.Combine(bin,"Engine.exe");
 static string audit=Path.Combine(bin,"Qingyan-Offline-Audit.exe");
 static string[] labels={"旧库试迁移与备份还原","1080p30 软件编码及暂停","1080p60 硬件优先与 GPU 负载","窗口跨屏与不同 DPI","异常中断后片段可读","摄像头叠加","麦克风信号","双路混音及分路静音","31 分钟音画同步及暂停恢复","临时文件清理","锁屏事件回放与封装","耳机断连事件回放与封装","真实播放端点断开和重连","真实 Windows 锁屏与解锁"};
 char[] state=Enumerable.Repeat('-',labels.Length).ToArray();
 Label info=new Label{AutoSize=false,Bounds=new Rectangle(24,16,626,84)};
 ListBox list=new ListBox{Bounds=new Rectangle(24,105,620,284),IntegralHeight=false,BorderStyle=BorderStyle.None};
 TextBox code=new TextBox{ReadOnly=true,Bounds=new Rectangle(24,403,620,35)};
 Button stop=new Button{Text="停止并清理",Bounds=new Rectangle(450,452,194,42)};
 volatile bool cancel,expectedLock;
 bool done;Form tile;
 void PrivacyLock(object sender,SessionSwitchEventArgs e){
  if((e.Reason==SessionSwitchReason.SessionLock&&!expectedLock)||e.Reason==SessionSwitchReason.ConsoleDisconnect||e.Reason==SessionSwitchReason.RemoteDisconnect)cancel=true;
 }
 [STAThread] static int Main(string[] args){
#if HOSTED
  if(args.Length==1&&args[0]=="--hosted")return Hosted();
#endif
  if(args.Length==2&&args[0]=="--self"&&Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")=="github-hosted"){try{
   var x=Decode.Scan(Path.GetFullPath(args[1]),false,1920,1080);
   var a=Enumerable.Range(0,62).Select(i=>i*30000.0).ToArray();
   using(var sound=Beep()){
    using(var wave=File.Create(Path.Combine(home,"sound.wav"))){sound.Stream.Position=0;sound.Stream.CopyTo(wave);}
    var audio=Decode.Scan(Path.Combine(home,"sound.wav"),true);
    if(audio.peak<1000)throw new Exception("No PCM");
   }
   bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
   Directory.CreateDirectory(temp);
   try{
    using(var form=new Run()){
     char result=Task.Run(()=>form.Codec(true)).GetAwaiter().GetResult();
     if(result!='P')throw new Exception("Codec test failed");
     form.Shown-=form.StartNormal;
     Exception failure=null;
     form.Shown+=async(s,e)=>{
      try{
       form.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange};
       form.tile.Show();
       var f=NewFile();
       await form.Record(form.Window(),f,7,(child,t)=>form.tile.BackColor=t%2<1?Color.Orange:Color.Navy);
       var video=await Task.Run(()=>Decode.Scan(f,false,480,320));
       if(video.max-video.min<60)throw new Exception("Color sequence not decoded");
       string lens=NewFile();
       await form.Record(new Dictionary<string,string>{{"test","1"},{"testLens",form.tile.Handle.ToInt64().ToString()},{"image",Path.Combine(temp,"source.png")},{"fps","30"},{"soft","1"}},lens,18,(child,t)=>form.tile.BackColor=t%2<1?Color.Orange:Color.Navy);
       var pip=await Task.Run(()=>Decode.Scan(lens,false,1920,1080,true));
       var background=await Task.Run(()=>Decode.Scan(lens,false,1920,1080));
       if(pip.max-pip.min<50||background.max-background.min>15||background.min<70)throw new Exception("Generated video overlay not in lower right "+pip.max+" "+pip.min+" "+background.min);
       if(await form.EventTest("lock",true)!='P'||await form.EventTest("output",true)!='P')throw new Exception("Interruption handling failed");
      }catch(Exception err){failure=err;}finally{form.done=true;form.tile?.Dispose();form.Close();}
     };
     Application.Run(form);
     if(failure!=null)throw failure;
    }
   }finally{Directory.Delete(temp,true);}
   Console.WriteLine("Decoded "+x.frames);
   return x.frames>75&&Decode.Sync(a,a)&&!Decode.Sync(a,a.Select(t=>t+251).ToArray())&&!Decode.Sync(a,a.Take(61).ToArray())?0:1;
  }catch(Exception ex){File.WriteAllText(Path.Combine(home,"decoder-error.txt"),ex.ToString());return 3;}}
  try{SetProcessDpiAwarenessContext(new IntPtr(-4));}catch{}
  Application.EnableVisualStyles();
  using(var m=new Mutex(true,@"Local\QYLocal410Auto",out bool first)){
   if(!first)return 1;
   Application.Run(new Run());
  }return 0;
 }
 Run(){
  Text="轻延 4.1.0   /   离线自动验收";Font=new Font("Microsoft YaHei UI",11);
  BackColor=Color.FromArgb(242,246,250);ClientSize=new Size(670,518);StartPosition=FormStartPosition.CenterScreen;
  FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;
  Controls.AddRange(new Control[]{info,list,code,stop,allowLock});
  stop.Click+=(s,e)=>{if(done)Close();else cancel=true;};
  FormClosing+=(s,e)=>{if(!done){cancel=true;e.Cancel=true;}};
  Shown+=StartNormal;
 }
 async void StartNormal(object sender,EventArgs args){
  await Begin();
 }
 void PaintState(){
  list.BeginUpdate();list.Items.Clear();
  for(int i=0;i<state.Length;i++)list.Items.Add("   "+(i+1).ToString("00")+"     "+(state[i]=='P'?"通过":state[i]=='F'?"失败":state[i]=='U'?"待核实":state[i]=='R'?"检测中":"未执行")+"     "+labels[i]);
  if(Array.IndexOf(state,'R')>=0)list.TopIndex=Math.Max(0,Array.IndexOf(state,'R')-6);
  list.EndUpdate();
 }
 void Check(){if(cancel)throw new OperationCanceledException();}
 async Task Test(int i,Func<Task<char>> action){
  Check();state[i]='R';PaintState();info.Text="正在检查　"+labels[i]+"\n请勿锁屏、关闭色块窗口或启动其他音视频程序。";
  try{state[i]=await action();}catch(OperationCanceledException){state[i]='-';throw;}catch{state[i]='F';}
  PaintState();
  if(i>0)foreach(var f in Directory.GetFiles(temp,"*.partial.mp4"))try{File.Delete(f);}catch{}
 }
 static Process Launch(string file,string arg=""){
  var pi=new ProcessStartInfo(file,arg){WorkingDirectory=bin,UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,StandardOutputEncoding=Encoding.UTF8};
  pi.EnvironmentVariables["DOTNET_CLI_TELEMETRY_OPTOUT"]="1";
  return Process.Start(pi);
 }
 static void End(Process p){try{if(!p.HasExited){p.Kill();p.WaitForExit(5000);}}catch{}}
 static bool Safe(string dir){
  try{
   if(!Path.IsPathRooted(dir)||dir.StartsWith(@"\")||new DriveInfo(Path.GetPathRoot(dir)).DriveType!=DriveType.Fixed)return false;
   for(var d=new DirectoryInfo(dir);d!=null;d=d.Parent)
    if((d.Attributes&(FileAttributes.ReparsePoint|FileAttributes.Offline))!=0)return false;
   return true;
  }catch{return false;}
 }
 static IEnumerable<string> Roots(){
  yield return home;yield return Path.GetDirectoryName(home.TrimEnd('\\'));
  foreach(string root in new[]{local,Path.Combine(local,"Programs"),Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)})
   foreach(string n in new[]{"LennyCopy","ClipMini","Qingyan","轻延","轻记","Lenny","Lenny 轻延","Lenny 轻记"})yield return Path.Combine(root,n);
  foreach(var hive in new[]{Registry.CurrentUser,Registry.LocalMachine})
   using(var k=hive.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall")){
    if(k==null)continue;
    foreach(string n in k.GetSubKeyNames())using(var v=k.OpenSubKey(n)){
     string name=v?.GetValue("DisplayName") as string;
     if(name!=null&&new[]{"轻延","轻记","LennyCopy","ClipMini"}.Any(t=>name.IndexOf(t,StringComparison.OrdinalIgnoreCase)>=0)){
      string path=v.GetValue("InstallLocation") as string;if(!string.IsNullOrWhiteSpace(path))yield return path;
     }
    }
   }
 }
 async Task<char> Migrate(){
  var found=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
  foreach(var dir in Roots()){
   if(!Safe(dir))continue;
   foreach(string name in new[]{"clipmini-v3.sqlite","clipmini.json"}){
    string f=Path.GetFullPath(Path.Combine(dir,name));if(!File.Exists(f))continue;
    if(File.Exists(Path.Combine(dir,"clipmini-v3.lock")))return 'U';
    if((File.GetAttributes(f)&(FileAttributes.ReparsePoint|FileAttributes.Offline))!=0||new FileInfo(f).Length<3)return 'U';
    found.Add(f);break;
   }
  }
  if(found.Count==0)return 'U';
  foreach(string file in found){
   Check();
   using(var p=Launch(audit,"--check \""+file+"\"")){
    // Never terminate a migration in the middle of cleanup.
    await Task.Run(()=>p.WaitForExit());
    if(p.ExitCode!=0)return 'F';
   }
  }return 'P';
 }
 static string NewFile()=>Path.Combine(temp,Guid.NewGuid().ToString("N")+".partial.mp4");
 static bool Boxes(string path,bool audio=false){
  bool video=false,sound=false,frag=false,data=false;
  using(var f=File.OpenRead(path))using(var b=new BinaryReader(f)){
   while(f.Position+8<=f.Length){
    long start=f.Position;var bytes=b.ReadBytes(4);Array.Reverse(bytes);long len=BitConverter.ToUInt32(bytes,0);
    string kind=Encoding.ASCII.GetString(b.ReadBytes(4));
    if(len<8||start+len>f.Length)break;
    if(kind=="moov"&&len<4000000){var header=Encoding.ASCII.GetString(b.ReadBytes((int)len-8));video=header.Contains("avc1");sound=header.Contains("mp4a");}
    if(kind=="moof")frag=true;if(kind=="mdat"&&len>512)data=true;
    f.Position=start+len;
   }
  }return video&&data&&(audio?sound:frag);
 }
 static SoundPlayer Beep(){
  var ms=new MemoryStream();var w=new BinaryWriter(ms);
  Action<string> tag=t=>w.Write(Encoding.ASCII.GetBytes(t));
  tag("RIFF");w.Write(36+38400);tag("WAVEfmt ");w.Write(16);w.Write((short)1);w.Write((short)1);w.Write(48000);w.Write(96000);w.Write((short)2);w.Write((short)16);tag("data");w.Write(38400);
  // Sweep across frequencies. A delayed virtual loopback can null a single continuous tone.
  for(int i=0;i<19200;i++){
   double t=i/48000.0;
   w.Write((short)(4600*Math.Sin(2*Math.PI*(490*t+1250*t*t))));
  }
  ms.Position=0;var player=new SoundPlayer(ms);player.Load();return player;
 }
 static bool Gpu(int pid){
  try{
   var c=new PerformanceCounterCategory("GPU Engine");
   foreach(string s in c.GetInstanceNames().Where(s=>s.StartsWith("pid_"+pid+"_")&&s.EndsWith("engtype_VideoEncode",StringComparison.OrdinalIgnoreCase)))
    using(var counter=new PerformanceCounter("GPU Engine","Utilization Percentage",s,true)){
     counter.NextValue();Thread.Sleep(350);if(counter.NextValue()>0)return true;
    }
  }catch{}return false;
 }
 bool hw;string metrics="";bool dual;
 async Task<string> Record(Dictionary<string,string> cfg,string path,int seconds,Action<Process,double> tick=null,bool crash=false){
  cfg["path"]=path;cfg["quality"]="12";
#if HOSTED
  if(cfg.ContainsKey("sys"))cfg["SYS"]=Qingyan.InterruptionGuard.Endpoint(0);
  if(cfg.ContainsKey("mic"))cfg["MIC"]=Qingyan.InterruptionGuard.Endpoint(1);
#endif
  using(var p=Launch(engine)){
   var read=p.StandardOutput.ReadToEndAsync();
   try{
    var json=new JavaScriptSerializer().Serialize(cfg);
    p.StandardInput.BaseStream.Write(Encoding.UTF8.GetBytes(json+"\n"),0,Encoding.UTF8.GetByteCount(json+"\n"));p.StandardInput.BaseStream.Flush();
    var sw=Stopwatch.StartNew();Task<bool> perf=null;
    while(!p.HasExited){
     Check();double t=sw.Elapsed.TotalSeconds;
     if(cfg.ContainsKey("test")&&cfg["soft"]=="0"&&t>=1&&perf==null)perf=Task.Run(()=>Gpu(p.Id));
     if(t>seconds){
      if(crash)End(p);else if(!cfg.ContainsKey("test"))p.StandardInput.WriteLine("stop");
      break;
     }
     tick?.Invoke(p,t);await Task.Delay(seconds>=30?8:50);
    }
    if(!await Task.Run(()=>p.WaitForExit(30000)))throw new TimeoutException();
    if(perf!=null)hw=await perf;
    var log=await read;
    if(Environment.GetEnvironmentVariable("QY_GENERATED_SESSION_TEST")=="1"){
     var msg="engine exit="+p.ExitCode+" states="+string.Join(" | ",log.Split('\n').Where(line=>line.StartsWith("STATUS ")||line.StartsWith("ERROR ")||line.StartsWith("SIZE ")).Take(16));
     Console.WriteLine(msg);File.AppendAllText(Path.Combine(home,"session-results.log"),msg+Environment.NewLine);
    }
#if HOSTED
    Report("exit="+p.ExitCode+" "+string.Join(" ",log.Split('\n').Where(t=>!t.StartsWith("LEVEL ")).Take(18)));
#endif
    if((!crash&&p.ExitCode!=0)||!log.Contains("STATUS Recording")||(!crash&&!log.Contains("STATUS Idle"))||!Boxes(path,cfg.ContainsKey("sys")||cfg.ContainsKey("mic")))throw new InvalidDataException();
    return log;
   }finally{End(p);}
  }
 }
 async Task<char> Codec(bool soft){
  string img=Path.Combine(temp,"source.png");
  using(var b=new Bitmap(1920,1080)){using(var g=Graphics.FromImage(b))g.Clear(Color.Orange);b.Save(img,System.Drawing.Imaging.ImageFormat.Png);}
  string f=NewFile();
  string log=await Record(new Dictionary<string,string>{{"image",img},{"test","1"},{"cycle","1"},{"fps",soft?"30":"60"},{"soft",soft?"1":"0"}},f,22);
  var x=await Task.Run(()=>Decode.Scan(f,false,1920,1080));
  if(!log.Contains("STATUS Paused")||log.Split(new[]{"STATUS Recording"},StringSplitOptions.None).Length<3||x.max<50||x.last-x.first<2500||Math.Abs((x.frames-1)*1000/(x.last-x.first)-(soft?30:60))>2)return 'F';
  return soft||hw?'P':'U';
 }
 Dictionary<string,string> Window()=>new Dictionary<string,string>{{"window",tile.Handle.ToInt64().ToString()},{"soft","1"},{"fps","30"}};
 async Task<char> Screens(){
  var dpi=new HashSet<uint>();
  foreach(var screen in Screen.AllScreens){
   tile.Location=new Point(screen.WorkingArea.X+15,screen.WorkingArea.Y+15);
   await Task.Delay(300);dpi.Add(GetDpiForWindow(tile.Handle));string f=NewFile();
   await Record(Window(),f,6,(p,t)=>{tile.BackColor=t%2<1?Color.Orange:Color.Navy;if(t>3)tile.Width=520;});
   var v=await Task.Run(()=>Decode.Scan(f,false,480,320));if(v.max-v.min<60)return 'F';
  }return dpi.Count>1?'P':'U';
 }
 async Task<char> Crash(){
  string f=NewFile();tile.BackColor=Color.Orange;
  await Record(Window(),f,10,(p,t)=>tile.BackColor=t%2<1?Color.Orange:Color.Navy,true);
  return (await Task.Run(()=>Decode.Scan(f,false,480,320))).frames>20?'P':'F';
 }
 async Task<char> Camera(string id){
  tile.BackColor=Color.White;tile.ClientSize=new Size(480,320);
  var cfg=Window();cfg["CAM"]=id;string f=NewFile();
  await Record(cfg,f,7,(p,t)=>tile.BackColor=t%2<1?Color.Black:Color.White);
  var corner=await Task.Run(()=>Decode.Scan(f,false,480,320,true));
  var middle=await Task.Run(()=>Decode.Scan(f,false,480,320));
  return middle.max-middle.min>130&&corner.max>30&&corner.max-corner.min<150?'P':'U';
 }
 async Task<char> Audio(bool mixed){
  tile.BackColor=Color.RoyalBlue;var cfg=Window();cfg["mic"]="1";if(mixed)cfg["sys"]="1";
  string f=NewFile();int phase=-1;
  using(var beep=Beep()){
   try{
    await Record(cfg,f,mixed?16:7,(p,t)=>{
     int i=(int)(t/4);if(i==phase)return;phase=i;
     if(mixed){
      p.StandardInput.WriteLine("mic "+(i==1||i==3?"0":"100"));
      p.StandardInput.WriteLine("sys "+(i==2||i==3?"0":"100"));
     }
     if(i==0)beep.PlayLooping();
    });
   }finally{beep.Stop();}
  }
  var a=await Task.Run(()=>Decode.Scan(f,true));
  if(!mixed)return a.peak>120?'P':'U';
#if HOSTED
  Report("levels "+string.Join(",",a.levels));
#endif
  return a.levels[0]>600&&a.levels[1]>600&&a.levels[2]>120&&a.levels[3]<100?'P':'U';
 }
 int animate;
 void Motion(double t){
  int next=(int)(t*30);
  if(animate==next)return;
  animate=next;
  using(var g=tile.CreateGraphics()){
   g.FillRectangle(Brushes.SlateGray,0,280,480,16);
   g.FillRectangle(Brushes.Cyan,(next*3)%420,280,60,16);
  }
 }
 async Task<char> Long(){
  if(new DriveInfo(Path.GetPathRoot(temp)).AvailableFreeSpace<800000000)return 'U';
  const int w=1920,h=1080;
  tile.ClientSize=new Size(w,h);
#if HOSTED
  // A CI monitor may be smaller than a real HD window; never substitute a small capture.
  SetWindowPos(tile.Handle,IntPtr.Zero,0,0,w,h,0x0040|0x0400|0x0004);
  if(tile.ClientSize.Width!=w||tile.ClientSize.Height!=h)throw new InvalidOperationException("Could not create a Full HD source: "+tile.ClientSize);
#endif
  tile.BackColor=Color.FromArgb(34,34,34);
  string f=NewFile();var cfg=Window();cfg["sys"]="1";
  if(dual)cfg["mic"]="1";
  int prev=-1,cycle=-1;bool light=false,paused=false,resumed=false;
#if HOSTED
  using(var generator=new PulseClock(30,5))
#endif
  using(var beep=Beep()){
   var log=await Record(cfg,f,1862,(p,wall)=>{
    Motion(wall);
    if(!paused&&wall>=915){
#if HOSTED
     generator.Pause();
#endif
     p.StandardInput.WriteLine("pause");paused=true;}
    if(paused&&!resumed&&wall>=917){
#if HOSTED
     generator.Resume();
#endif
     p.StandardInput.WriteLine("resume");resumed=true;}
    if(paused&&!resumed)return;
    double t=wall-(resumed?2:0);
#if HOSTED
    t=generator.Position();
#endif
    int index=(int)(t/30);
    if(dual&&cycle!=index){
     cycle=index;
     p.StandardInput.WriteLine("mic "+(cycle%3==0?"0":"100"));
     p.StandardInput.WriteLine("sys "+(cycle%3==1?"0":"100"));
    }
    if((int)t!=prev){prev=(int)t;info.Text=(dual?"系统声、麦克风与画面":"系统声与画面")+"同步　剩余 "+TimeSpan.FromSeconds(1860-prev).ToString(@"mm\:ss")+"\n请勿播放其他声音。录制完成后将解码核对 62 对标记。";}
    bool on=t%30>=5&&t%30<5.4;
    if(light!=on){light=on;tile.BackColor=on?Color.White:Color.FromArgb(34,34,34);tile.Refresh();
#if !HOSTED
     if(on)beep.Play();
#endif
    }
   });
   if(!log.Contains("STATUS Paused")||log.Split(new[]{"STATUS Recording"},StringSplitOptions.None).Length!=3)return 'F';
  }
  info.Text="正在本机解码，核对 62 对画面和声音标记…";
  var v=await Task.Run(()=>Decode.Scan(f,false,w,h));Check();
  var a=await Task.Run(()=>Decode.Scan(f,true));
#if HOSTED
  Report("video marks="+v.marks.Count+" audio="+a.marks.Count+" frames="+v.frames+" duration="+(v.last-v.first));
  Report("v "+string.Join(",",v.marks)); Report("a "+string.Join(",",a.marks));
#endif
  double span=v.last-v.first;
  double fps=span>0?(v.frames-1)*1000.0/span:0;
#if HOSTED
  Report("decoded="+v.width+"x"+v.height+" seconds="+(span/1000.0)+" fps="+fps+" maximum frame interval ms="+v.maxGap);
#endif
  if(v.width!=w||v.height!=h||span<1800000||fps<29.5||fps>30.5)return 'F';
  a.marks.RemoveAll(ms=>ms<750);
  if(v.marks.Count!=62||a.marks.Count!=62)return 'U';
  var delta=v.marks.Zip(a.marks,(video,sound)=>sound-video).ToArray();
  double drift=delta[61]-delta[0],peak=delta.Max(t=>Math.Abs(t));
  metrics=(dual?"-D":"-S")+Math.Round(drift).ToString(System.Globalization.CultureInfo.InvariantCulture)+"M"+Math.Ceiling(peak).ToString(System.Globalization.CultureInfo.InvariantCulture);
  if(!dual)return 'U';
  for(int j=0;j<3;j++)if(Math.Abs(delta[j+57]-delta[j])>100)return 'F';
  return Decode.Sync(v.marks.ToArray(),a.marks.ToArray())?'P':'F';
 }
 async Task Begin(){
  try{
   PaintState();
   SystemEvents.SessionSwitch+=PrivacyLock;
   for(int n=20;n>0;n--){
    Check();info.Text="将在 "+n+" 秒后核验旧库、录制测试色块，短时启用摄像头。\n系统声和麦克风会启用约 31 分钟。请关闭私人内容，不同意请停止。\n仅本地运行。请先退出旧版，耳机设为默认播放设备，调低音量。";await Task.Delay(1000);
   }
   allowLock.Enabled=false;
   if(!Safe(local)||!Safe(bin)||!Safe(home))throw new IOException();
   Directory.CreateDirectory(temp);SetThreadExecutionState(0x80000003);
   await Test(0,Migrate);
   await Test(1,()=>Codec(true));await Test(2,()=>Codec(false));
   string dev="";
   using(var p=Launch(engine,"devices")){
    var task=p.StandardOutput.ReadToEndAsync();
    if(!await Task.Run(()=>p.WaitForExit(20000)))End(p);
    dev=await task;
   }
   var d=dev.Split('\n');string cam=d.FirstOrDefault(x=>x.StartsWith("CAM "));
   bool mic=d.Any(x=>x.StartsWith("MIC ")),sys=d.Any(x=>x.StartsWith("SYS "));
   tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange,ShowInTaskbar=false,StartPosition=FormStartPosition.Manual};
   tile.FormClosing+=(s,e)=>{if(!done){cancel=true;e.Cancel=true;}};
   tile.Show();
   BringToFront();Activate();
   await Test(10,()=>EventTest("lock",true));
   await Test(11,()=>EventTest("output",true));
   await Test(12,()=>EventTest("output",false));
   if(state[12]=='P'){
    for(int n=15;n>0;n--){Check();info.Text="耳机重连测试完成，请切回外放以便麦克风采集测试音。剩余 "+n+" 秒";await Task.Delay(1000);}
   }
   await Test(13,()=>EventTest("lock",false));
   await Test(3,Screens);await Test(4,Crash);
   await Test(5,()=>cam==null?Task.FromResult('U'):Camera(Encoding.UTF8.GetString(Convert.FromBase64String(cam.Trim().Split(' ').Last()))));
   BringToFront();
   await Test(6,()=>mic?Audio(false):Task.FromResult('U'));
   await Test(7,()=>mic&&sys?Audio(true):Task.FromResult('U'));
   dual=mic&&sys;
   await Test(8,()=>sys?Long():Task.FromResult('U'));
  }catch(OperationCanceledException){}catch{for(int i=0;i<9;i++)if(state[i]=='-')state[i]='U';}
  finally{
   SystemEvents.SessionSwitch-=PrivacyLock;
   done=true;tile?.Dispose();SetThreadExecutionState(0x80000000);
   try{if(Directory.Exists(temp))Directory.Delete(temp,true);state[9]='P';}catch{state[9]='F';}
   PaintState();string result="QY410-A2-"+new string(state)+metrics;
   code.Text=result;
   info.Text=(state.All(c=>c=='P')?"自动检查全部通过，仍须区分未覆盖的人工场景。":"未全部通过。P 通过，F 失败，U 未能确认，- 未执行。")+"\n只需反馈下方结果码。";
   if(state[0]=='F')info.Text+=" 检查本机 QingyanAudit 临时目录。";
   if(state[9]=='F')info.Text+="请清理本机 %LOCALAPPDATA% 下本次 QYTest 临时目录。";
   try{using(var output=new StreamWriter(new FileStream(Path.Combine(home,"验收结果-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".txt"),FileMode.CreateNew,FileAccess.Write),Encoding.ASCII))output.WriteLine(result);}catch{info.Text+="结果文件未写入，请复制结果码。";}
   stop.Text="关闭";
  }
 }
}
