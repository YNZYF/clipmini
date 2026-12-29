using System;
using System.Diagnostics;
using System.IO;
using System.Drawing;
using System.Text;
using System.Windows.Forms;
using System.Threading.Tasks;
using System.Collections.Generic;
partial class Run{
 public static int DisplayRun(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")return 2;
  try{Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);}catch(IOException){}
  SetProcessDpiAwarenessContext(new IntPtr(-4));
  bin=Path.Combine(home,"engine");engine=Path.Combine(bin,"Engine.exe");
  Directory.CreateDirectory(temp);int rc=2;
  try{using(var f=new Run()){
   f.Shown-=f.StartNormal;
   f.Shown+=async(s,e)=>{try{
    f.tile=new Form{FormBorderStyle=FormBorderStyle.None,ClientSize=new Size(480,320),BackColor=Color.Orange};f.tile.Show();await Task.Delay(1500);
    var scales=new HashSet<uint>();var screens=Screen.AllScreens;
    foreach(var screen in screens){
     f.tile.Location=new Point(screen.WorkingArea.X+20,screen.WorkingArea.Y+20);f.tile.ClientSize=new Size(480,320);await Task.Delay(650);
     scales.Add(GetDpiForWindow(f.tile.Handle));string path=NewFile();
     await f.Record(f.Window(),path,5,(p,t)=>{f.tile.BackColor=t%2<1?Color.Orange:Color.Navy;});
     var video=await Task.Run(()=>Decode.Scan(path,false,480,320));if(video.max-video.min<60||video.frames<30)throw new InvalidDataException();
    }
    File.WriteAllText(Path.Combine(home,"display-check.txt"),"Decoded generated moving window on "+screens.Length+" monitor(s); observed per-window DPI: "+string.Join(",",scales));
    rc=screens.Length>=2&&scales.Count>=2?0:3;
   }catch(Exception x){File.WriteAllText(Path.Combine(home,"display-check.txt"),"Desktop configuration unsupported: "+x.GetType().Name);}
    finally{f.done=true;f.tile?.Dispose();f.Close();}
   };Application.Run(f);}
  }finally{Directory.Delete(temp,true);}return rc;
 }
}
class TestDisplayEntry{[STAThread]static int Main(){return Run.DisplayRun();}}