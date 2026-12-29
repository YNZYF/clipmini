using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;
using Qingyan;
partial class Run {
 [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr hwnd,IntPtr after,int x,int y,int width,int height,uint flags);
 static void Report(string s){File.AppendAllText(Path.Combine(home,"metrics.txt"),s+Environment.NewLine);}
 async Task Sample(){
  tile.ClientSize=new Size(1920,1080); SetWindowPos(tile.Handle,IntPtr.Zero,0,0,1920,1080,0x0040|0x0400|0x0004);
  var cfg=Window();cfg["sys"]="1";cfg["mic"]="1";
  string path=NewFile();int last=-1;bool white=false,pause=false,resume=false;
  tile.BackColor=Color.FromArgb(34,34,34);
  using(var tone=new PulseClock(5,2.5)){
   await Record(cfg,path,33,(proc,t)=>{
    Motion(t);
    if(!pause&&t>=15){tone.Pause();proc.StandardInput.WriteLine("pause");pause=true;}
    if(pause&&!resume&&t>=17){tone.Resume();proc.StandardInput.WriteLine("resume");resume=true;}
    if(pause&&!resume)return;
    t=tone.Position();
    int i=(int)(t/5);
    if(i!=last){
     last=i;
     proc.StandardInput.WriteLine("mic "+(i%3==0?"0":"100"));
     proc.StandardInput.WriteLine("sys "+(i%3==1?"0":"100"));
    }
    bool on=t%5>=2.5&&t%5<2.9;
    if(on!=white){white=on;tile.BackColor=white?Color.White:Color.FromArgb(34,34,34);tile.Refresh();}
   });
  }
  var v=await Task.Run(()=>Decode.Scan(path,false,1920,1080));
  var a=await Task.Run(()=>Decode.Scan(path,true));
  Report("short Full HD seconds="+((v.last-v.first)/1000.0)+" fps="+(v.frames-1)*1000.0/(v.last-v.first)+" maximum frame interval ms="+v.maxGap);
  Report("short video "+string.Join(",",v.marks)+" audio "+string.Join(",",a.marks));
 }
 static int Hosted(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 9;
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  Directory.CreateDirectory(temp);
  int rc=1;
  using(var form=new Run()){
   form.Shown-=form.StartNormal;
   form.Shown+=async(s,e)=>{
    try{
     form.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange};
     form.tile.Show();
     form.dual=InterruptionGuard.Endpoint(0)!=""&&InterruptionGuard.Endpoint(1)!="";
     Report("dual="+form.dual);
     if(!form.dual)return;
     await Task.Delay(1500);char mic='F',mix='F';try{mic=await form.Audio(false);}catch(Exception e1){Report(e1.ToString());}try{mix=await form.Audio(true);}catch(Exception e2){Report(e2.ToString());}
     Report("mic="+mic+" mix="+mix);
     await Task.Delay(2200);await form.Sample();await Task.Delay(2000);
     char sync=await form.Long();
     Report("long="+sync+" "+form.metrics);
     if(mic=='P'&&mix=='P'&&sync=='P')rc=0;
    }catch(Exception ex){Report(ex.ToString());}
    finally{form.done=true;form.tile?.Dispose();form.Close();}
   };
   Application.Run(form);
  }
  Directory.Delete(temp,true);return rc;
 }
}
