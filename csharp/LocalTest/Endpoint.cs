using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;
partial class Run {
 public static int Endpoints(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 3;
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
  Directory.CreateDirectory(temp);int rc=2;
  try{using(var f=new Run()){
   f.Shown-=f.StartNormal;f.Shown+=async (s,e)=>{
    try{
     f.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange};f.tile.Show();
     if(Qingyan.InterruptionGuard.Endpoint(0)=="")throw new Exception("No synthetic endpoint");
     File.WriteAllText(Path.Combine(home,"endpoint-ready.txt"),Qingyan.InterruptionGuard.Endpoint(0));
     var v=await f.EventTest("output",false);Console.WriteLine("Virtual endpoint disconnect/reconnect: "+v);
     rc=v=='P'?0:2;
    }catch(Exception ex){Console.WriteLine(ex.GetType().Name+": "+ex.Message);}
    finally{f.done=true;f.tile?.Dispose();f.Close();}
   };Application.Run(f);}
  }finally{if(Directory.Exists(temp))Directory.Delete(temp,true);}
  return rc;
 }
}
class EndpointEntry{[STAThread]static int Main(){return Run.Endpoints();}}
