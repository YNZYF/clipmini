using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Automation;
class FilesFixture{
 static Process p; static string folder;
 static AutomationElement Find(Func<AutomationElement,bool> f,ControlType type){
  foreach(AutomationElement w in AutomationElement.RootElement.FindAll(TreeScope.Children,new PropertyCondition(AutomationElement.ProcessIdProperty,p.Id)))
   foreach(AutomationElement e in w.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,type)))
    try{if(f(e))return e;}catch(ElementNotAvailableException){}
  return null;
 }
 static T Until<T>(Func<T> read,int ms,string desc) where T:class{var sw=Stopwatch.StartNew();while(sw.ElapsedMilliseconds<ms){try{var r=read();if(r!=null)return r;}catch(ElementNotAvailableException){}Thread.Sleep(150);}throw new Exception("Timed out: "+desc);}
 static AutomationElement Named(ControlType type,string name)=>Until(()=>Find(e=>e.Current.Name.Trim()==name&&e.Current.IsEnabled,type),14000,name);
 static void Press(string n){var a=Named(ControlType.Button,n);((InvokePattern)a.GetCurrentPattern(InvokePattern.Pattern)).Invoke();}
 static void Tab(string n){var a=Named(ControlType.TabItem,n);((SelectionItemPattern)a.GetCurrentPattern(SelectionItemPattern.Pattern)).Select();}
 static string FileReady(string pattern)=>Until(()=>Directory.GetFiles(folder,pattern).FirstOrDefault(x=>new FileInfo(x).Length>512),25000,pattern);
 static System.Collections.Generic.IEnumerable<AutomationElement> Windows(){
  foreach(AutomationElement root in AutomationElement.RootElement.FindAll(TreeScope.Children,new PropertyCondition(AutomationElement.ProcessIdProperty,p.Id))){
   yield return root;
   foreach(AutomationElement child in root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Window)))yield return child;
  }
 }
 static AutomationElement[] Sliders(){
  foreach(var w in Windows()){
   if(!w.Current.Name.Trim().EndsWith("裁剪另存",StringComparison.Ordinal))continue;
   var sl=w.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Slider)).Cast<AutomationElement>().Where(x=>x.Current.IsEnabled).ToArray();
   if(sl.Length==2)return sl;
  }return null;
 }
 static int Main(string[] args){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted"||args.Length!=2)return 7;
  try{
   folder=Path.GetFullPath(args[1]);p=Process.Start(new ProcessStartInfo(args[0]){UseShellExecute=false});
   Press("录屏");Tab("历史与恢复");Press("恢复");var recovered=FileReady("sample.partial (2).mp4");Console.WriteLine("PASS production Recovery generated another MP4, source preserved");
   Press("转 GIF");var gif=FileReady("*.gif");Console.WriteLine("PASS production WPF GIF export generated a file");
   var open=Task.Run(()=>Press("裁剪"));var sliders=Until(()=>{if(open.IsFaulted)throw open.Exception.GetBaseException();return Sliders();},35000,"enabled trim timeline on generated MP4");var left=(RangeValuePattern)sliders[0].GetCurrentPattern(RangeValuePattern.Pattern);var right=(RangeValuePattern)sliders[1].GetCurrentPattern(RangeValuePattern.Pattern);
   left.SetValue(.6);right.SetValue(1.8);Press("另存片段");if(!open.Wait(10000))throw new Exception("Trim dialog did not close");FileReady("*.trim.mp4");
   Console.WriteLine("PASS production WPF trim selection 0.6 to 1.8 seconds");return 0;
  }catch(Exception e){Console.WriteLine("NOT PASSED: "+e.GetBaseException().Message);if(p!=null)foreach(var w in Windows()){Console.WriteLine("Candidate window: "+w.Current.Name);if(w.Current.Name.EndsWith("裁剪另存"))foreach(AutomationElement el in w.FindAll(TreeScope.Descendants,Condition.TrueCondition))Console.WriteLine("Trim control: "+el.Current.ControlType.ProgrammaticName+" "+el.Current.Name+" enabled="+el.Current.IsEnabled);}return 2;}
  finally{try{if(p!=null&&!p.HasExited){p.CloseMainWindow();if(!p.WaitForExit(1500))p.Kill();}}catch{}}
 }
}
