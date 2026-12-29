using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;
using Qingyan;
partial class Run {
 static void Report(string s){File.AppendAllText(Path.Combine(home,"metrics.txt"),s+Environment.NewLine);}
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
     char mic=await form.Audio(false),mix=await form.Audio(true);
     Report("mic="+mic+" mix="+mix);
     char sync=await form.Long();
     Report("long="+sync+" "+form.metrics);
     if(mic=='P'&&mix=='P'&&sync=='P')rc=0;
    }catch(Exception ex){Report(ex.GetType().Name+" "+ex.HResult);}
    finally{form.done=true;form.tile?.Dispose();form.Close();}
   };
   Application.Run(form);
  }
  Directory.Delete(temp,true);return rc;
 }
}
