using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;
using System.Threading.Tasks;
partial class Run{
 [STAThread] static int CameraHarness(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 8;
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
  string device;using(var probe=Launch(engine,"devices")){
   var labels=probe.StandardOutput.ReadToEnd().Split('\n').Where(l=>l.StartsWith("CAM ")).Select(l=>l.Trim().Split(' ')).Where(t=>t.Length==3).Select(t=>new[]{Encoding.UTF8.GetString(Convert.FromBase64String(t[1])),Encoding.UTF8.GetString(Convert.FromBase64String(t[2]))}).ToArray();
   var match=labels.Where(t=>t[0].StartsWith("QY generated chart",StringComparison.Ordinal)).ToArray();
   if(match.Length!=1){Console.WriteLine("Exact synthetic camera not found, camera count "+labels.Length);return 2;}
   device=match[0][1];
  }
  Directory.CreateDirectory(temp);
  int rc=3;using(var f=new Run()){
   f.Shown-=f.StartNormal;f.Shown+=async(s,e)=>{
    try{
     f.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Black};f.tile.Show();
     for(int i=0;i<2;i++){
      var options=f.Window();if(i==1)options["CAM"]=device;
      string path=NewFile();await f.Record(options,path,8,(proc,t)=>{f.tile.BackColor=t%2<1?Color.Black:Color.White;});
      var result=await Task.Run(()=>Inspect(path));
      Console.WriteLine("camera="+i+" checked="+result[0]+" differentialFrames="+result[1]);
      if(result[0]<60||(i==0?result[1]>result[0]/20:result[1]<result[0]/2))return;
     }
     rc=0;
    }catch(Exception ex){Console.WriteLine(ex);}finally{f.done=true;f.tile?.Dispose();f.Close();}
   };Application.Run(f);
  }Directory.Delete(temp,true);return rc;
 }
 static int[] Inspect(string path){
  var x=Decode.Scan(path,false,480,320);
  if(x.max-x.min<120)return new[]{0,0};
  return new[]{x.frames,x.cameraDiff};
 }
}
class VirtualCameraEntry{ [STAThread] static int Main(){return Run.CameraMainBridge();} }
partial class Run{public static int CameraMainBridge(){return CameraHarness();}}
