using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;
using Qingyan;
partial class Run {
 static void Report(string s){File.AppendAllText(Path.Combine(home,"metrics.txt"),s+Environment.NewLine);}
 static string Timing(string path){
  var pi=new System.Diagnostics.ProcessStartInfo(Environment.GetEnvironmentVariable("FFMPEG_EXE"),"-hide_banner -nostats -i \""+path+"\" -vf blackdetect=d=0.75:pix_th=0.4 -af silencedetect=noise=-35dB:d=0.75 -f null -"){UseShellExecute=false,RedirectStandardError=true,CreateNoWindow=true};
  using(var p=System.Diagnostics.Process.Start(pi)){
   string log=p.StandardError.ReadToEnd();p.WaitForExit();
   var b=new System.Text.StringBuilder();
   foreach(System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(log,@"(black_end:|silence_end:|Duration:|time=)\s*[0-9:.]+"))b.Append(m.Value+" ");
   return b.ToString();
  }
 }
 async Task Sample(int mode){
  var cfg=Window();cfg["sys"]="1";cfg["mic"]="1";
  cfg["vfr"]=(mode%2).ToString();cfg["flat"]=(mode/2).ToString();
  string path=NewFile();int last=-1;bool white=false,pause=false,resume=false;
  tile.BackColor=Color.FromArgb(34,34,34);
  using(var tone=Beep()){
   await Record(cfg,path,33,(proc,t)=>{
    if(!pause&&t>=15){proc.StandardInput.WriteLine("pause");pause=true;}
    if(pause&&!resume&&t>=17){proc.StandardInput.WriteLine("resume");resume=true;}
    if(pause&&!resume)return;
    if(resume)t-=2;
    int i=(int)(t/5);
    if(i!=last){
     last=i;
     proc.StandardInput.WriteLine("mic "+(i%3==0?"0":"100"));
     proc.StandardInput.WriteLine("sys "+(i%3==1?"0":"100"));
    }
    bool on=t%5>=2.5&&t%5<2.9;
    if(on!=white){white=on;tile.BackColor=white?Color.White:Color.FromArgb(34,34,34);tile.Refresh();if(on)tone.Play();}
   });
  }
  Report("trial "+mode+" "+Timing(path));
  var v=await Task.Run(()=>Decode.Scan(path,false,480,320));
  var a=await Task.Run(()=>Decode.Scan(path,true));
  Report("dur "+v.last+" "+a.last+" short video "+string.Join(",",v.marks)+" audio "+string.Join(",",a.marks));
 }
 static int Hosted(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 9;
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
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
     for(int i=0;i<4;i++){try{await form.Sample(i);}catch(Exception ex){Report(ex.ToString());}}
     rc=0;
    }catch(Exception ex){Report(ex.ToString());}
    finally{form.done=true;form.tile?.Dispose();form.Close();}
   };
   Application.Run(form);
  }
  Directory.Delete(temp,true);return rc;
 }
}
