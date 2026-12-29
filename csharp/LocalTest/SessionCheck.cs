using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using Microsoft.Win32;
using Qingyan;
partial class Run {
 static void SessionLog(string s){File.AppendAllText(Path.Combine(home,"session-results.log"),s+Environment.NewLine);}
 async Task<bool> MissingCam(){
  string file=NewFile();var settings=Window();settings["CAM"]="missing-qy-test-device-87cf";settings["path"]=file;
  using(var p=Launch(engine)){
   var lines=p.StandardOutput.ReadToEndAsync();
   try{
    var data=Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(settings)+"\n");
    p.StandardInput.BaseStream.Write(data,0,data.Length);p.StandardInput.BaseStream.Flush();
    bool early=await Task.Run(()=>p.WaitForExit(10000));
    if(!early){p.StandardInput.WriteLine("stop");if(!await Task.Run(()=>p.WaitForExit(15000)))return false;}
    string report=await lines;
    bool error=report.Contains("ERROR 所选摄像头");
    SessionLog("stale camera: immediate="+early+" refused="+(p.ExitCode!=0)+" diagnostic="+error);
    return early && p.ExitCode!=0 && error;
   }finally{End(p);}
  }
 }
 async Task<bool> NativeLock(){
  int locked=0,events=0;string reason="",file=NewFile();bool requested=false,api=false,sent=false;
  SessionSwitchEventHandler witness=(s,e)=>{if(e.Reason==SessionSwitchReason.SessionLock)Interlocked.Exchange(ref locked,1);};
  SystemEvents.SessionSwitch+=witness;
  try{using(var guard=new InterruptionGuard(r=>{Interlocked.Increment(ref events);Interlocked.Exchange(ref reason,r);})){
   string report=await Record(Window(),file,22,(p,t)=>{
    if(!requested && Volatile.Read(ref reason)!="")throw new InvalidOperationException("Unexpected event before test");
    if(!requested){tile.BackColor=t%2<1?Color.Orange:Color.Navy;}
    if(t>6 && !requested){requested=true;expectedLock=true;api=LockWorkStation();SessionLog("lock API requested="+api);}
    if(!sent && Volatile.Read(ref reason)=="lock"){sent=true;p.StandardInput.WriteLine("stop");}
   });
   var frames=await Task.Run(()=>Decode.Scan(file,false,480,320));
   bool fileOk=frames.frames>=25 && frames.last-frames.first>=1000 && frames.max-frames.min>=50;
   bool final=report.Contains("STATUS Finishing")&&report.Contains("STATUS Idle");
   SessionLog("real lock: requested="+api+" sessionLock="+locked+" reason="+reason+" single="+(events==1)+" stop="+sent+" finalized="+final+" dynamic-video-decodes="+fileOk);
   return api&&Volatile.Read(ref locked)==1&&events==1&&sent&&final&&fileOk;
  }}finally{SystemEvents.SessionSwitch-=witness;}
 }
 public static int IsolatedSession(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted" || Environment.GetEnvironmentVariable("CI")!="true")return 3;
  try{Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);}catch(IOException){}
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
  Directory.CreateDirectory(temp);int rc=2;
  try{using(var f=new Run()){f.Shown-=f.StartNormal;
   f.Shown+=async(s,e)=>{try{
    f.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange};f.tile.Show();f.tile.Refresh();await Task.Delay(1500);
    bool cam=false,locking=false;
    try{cam=await f.MissingCam();}catch(Exception x){SessionLog("stale camera: "+x.GetType().Name);}
    try{locking=await f.NativeLock();}catch(Exception x){SessionLog("real lock: "+x.GetType().Name);}
    SessionLog("results: missing-camera="+cam+" lock-finalize="+locking+" (unlock not attempted)");
    rc=cam&&locking?0:2;
   }finally{f.done=true;f.tile?.Dispose();f.Close();}};
   Application.Run(f);}
  }finally{if(Directory.Exists(temp))Directory.Delete(temp,true);}
  return rc;
 }
}
class SessionEntry{[STAThread]static int Main(){return Run.IsolatedSession();}}