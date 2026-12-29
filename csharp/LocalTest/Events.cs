using System;
using System.Diagnostics;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;
using Qingyan;

partial class Run {
 [DllImport("user32.dll")] static extern bool LockWorkStation();
 readonly CheckBox allowLock=new CheckBox{Text="允许本次真实锁屏一次（需本人解锁）",Bounds=new Rectangle(22,452,416,42),AutoSize=false};
 async Task<char> EventTest(string kind,bool simulated){
  bool audio=kind=="output";
  string id=audio&&!simulated?InterruptionGuard.Endpoint(0):"";
  if(!simulated&&((audio&&id=="")||(!audio&&!allowLock.Checked)))return 'U';
  tile.ClientSize=new Size(480,320);tile.BackColor=Color.Orange;
  string path=NewFile(),cause="";
  var options=Window();
  if(audio&&!simulated)options["sys"]="1";
  bool sent=false,requested=false,absent=false;
  int unlocked=0,notifications=0;
  SessionSwitchEventHandler callback=(s,e)=>{if(e.Reason==SessionSwitchReason.SessionUnlock)Interlocked.Exchange(ref unlocked,1);};
  if(!simulated&&!audio)SystemEvents.SessionSwitch+=callback;
  try{
   using(var monitor=new InterruptionGuard(reason=>{Interlocked.Increment(ref notifications);Interlocked.Exchange(ref cause,reason);},audio&&!simulated?"":null)){
    if(!simulated)BringToFront();
    if(!simulated)info.Text=audio?"先保持耳机连接，听到提示音并看到拔出提示后再拔出默认播放耳机。":"8 秒后将锁屏一次，请自行解锁。停止验收可取消。";
    using(var sound=Beep()){
     string log=await Record(options,path,simulated?14:45,(p,t)=>{
      tile.BackColor=t%2<1?Color.Orange:Color.Navy;
      if(!simulated&&audio&&t>2&&!requested){sound.Play();requested=true;}
      if(simulated&&t>4&&!requested){
       requested=true;
       monitor.Compare(0,"same","same");
       monitor.Session(SessionSwitchReason.SessionUnlock);
       if(Volatile.Read(ref cause)!="")throw new Exception();
       if(audio)monitor.Compare(0,"test-output","");else monitor.Session(SessionSwitchReason.SessionLock);
       monitor.Compare(1,"test-input","");
      }
      if(!simulated&&!audio&&t>8&&!requested){
       requested=true;
       expectedLock=true;
       if(!LockWorkStation()){expectedLock=false;info.Text="本机未允许锁屏，等待测试结束。";}
      }
      if(!simulated&&audio){
       if(t>5&&!sent)info.Text="现在拔出默认播放耳机，等待提示后重新连接。剩余 "+(45-(int)t)+" 秒";
       if(InterruptionGuard.Endpoint(0,id)=="")absent=true;
       monitor.Poll();
      }
      if(!sent&&Volatile.Read(ref cause)!=""){p.StandardInput.WriteLine("stop");sent=true;}
     });
     Console.WriteLine("event stop="+sent+" observed="+cause+" notifications="+notifications+" requested="+requested+" disconnected="+absent);
     if(!sent||cause!=kind||notifications!=1||!requested)return 'U';
     if(!log.Contains("STATUS Finishing")||!log.Contains("STATUS Idle"))return 'F';
    }
   }
   if(!simulated&&!audio){
    info.Text="已请求结束录制，等待 Windows 解锁事件…";
    for(int i=0;i<1800&&Volatile.Read(ref unlocked)==0;i++){Check();await Task.Delay(100);}
    if(unlocked==0){cancel=true;return 'U';}
    expectedLock=false;
   }
   var frames=await Task.Run(()=>Decode.Scan(path,false,480,320));
   if(frames.frames<25||frames.last-frames.first<1000)return 'F';
   if(!simulated&&audio){
    if(!absent|| (await Task.Run(()=>Decode.Scan(path,true))).peak<120)return 'U';
    info.Text="已检测到播放端点离线，请重新接入同一耳机并恢复为默认播放设备。";
    for(int i=0;i<240&&InterruptionGuard.Endpoint(0)!=id;i++){Check();await Task.Delay(250);}
    if(InterruptionGuard.Endpoint(0)!=id)return 'U';
    await Task.Delay(1600);
    string again=NewFile();options=Window();options["sys"]="1";
    using(var sound=Beep()){
     bool played=false;
     await Record(options,again,6,(p,t)=>{if(!played&&t>2){played=true;sound.Play();}});
    }
    if((await Task.Run(()=>Decode.Scan(again,true))).peak<120||InterruptionGuard.Endpoint(0)!=id)return 'U';
   }
   return 'P';
  }finally{
   if(!simulated&&!audio){
    if(expectedLock&&Volatile.Read(ref unlocked)==0)cancel=true;
    expectedLock=false;
    SystemEvents.SessionSwitch-=callback;
   }
  }
 }
}
