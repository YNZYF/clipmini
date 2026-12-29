using System;
using System.IO;
using System.Drawing;
using System.Text;
using System.Windows.Forms;
using System.Windows.Automation;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Linq;
using System.Collections.Generic;
class MatrixFixture:Form{
 const string A="QY generated blue note 271",B="QY generated green note 958",X="QY excluded synthetic item 014";
 TextBox native=new TextBox{Multiline=true,Dock=DockStyle.Fill};string dir,appPath;int rc=1;Process app,web;
 [DllImport("user32.dll")]static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")]static extern void mouse_event(uint d,uint x,uint y,uint data,UIntPtr extra);
 [DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,out RECT r);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetWindowText(IntPtr h,StringBuilder b,int c);
 [DllImport("user32.dll")]static extern bool EnumWindows(EnumProc call,IntPtr state);
 delegate bool EnumProc(IntPtr hwnd,IntPtr state);
 [StructLayout(LayoutKind.Sequential)]struct RECT{public int left,top,right,bottom;}
 MatrixFixture(string file){dir=AppDomain.CurrentDomain.BaseDirectory;appPath=file;Controls.Add(native);Text="QY native paste fixture";ClientSize=new Size(530,280);StartPosition=FormStartPosition.CenterScreen;}
 void Log(string s){File.AppendAllText(Path.Combine(dir,"legacy-results.txt"),s+Environment.NewLine);}
 Task Delay(int ms)=>Task.Delay(ms);
 static void Click(double x,double y){SetCursorPos((int)x,(int)y);mouse_event(2,0,0,0,UIntPtr.Zero);mouse_event(4,0,0,0,UIntPtr.Zero);}
 static string Title(IntPtr h){var b=new StringBuilder(320);GetWindowText(h,b,b.Capacity);return b.ToString();}
 static IntPtr ByTitle(string title){IntPtr found=IntPtr.Zero;EnumWindows((h,s)=>{if(Title(h).StartsWith(title,StringComparison.Ordinal)){found=h;return false;}return true;},IntPtr.Zero);return found;}
 static void Put(object o){Clipboard.SetDataObject(o,true,12,60);}
 async Task SendTo(IntPtr target){
  for(int n=0;n<8 && GetForegroundWindow()!=target;n++){if(target==Handle){Show();BringToFront();Activate();native.Focus();}SetForegroundWindow(target);RECT b;if(GetWindowRect(target,out b))Click(b.left+(b.right-b.left)/2,b.top+(b.bottom-b.top)/2);await Delay(150);}if(GetForegroundWindow()!=target)throw new InvalidOperationException("Synthetic target is not foreground");
  SendKeys.SendWait("%v");await Delay(450);
 }
 AutomationElement Rows(){
  foreach(AutomationElement top in AutomationElement.RootElement.FindAll(TreeScope.Children,new PropertyCondition(AutomationElement.ProcessIdProperty,app.Id))){
   var box=top.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.AutomationIdProperty,"Rows"));
   if(box!=null && !box.Current.IsOffscreen)return box;
  }return null;
 }
 async Task<AutomationElement> GetRows(){for(int i=0;i<24;i++){try{var e=await Task.Run(()=>Rows());if(e!=null)return e;}catch(ElementNotAvailableException){}await Delay(190);}throw new InvalidOperationException("Could not find visible candidate list");}
 static List<AutomationElement> Items(AutomationElement rows){return rows.FindAll(TreeScope.Children,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.ListItem)).Cast<AutomationElement>().ToList();}
 static bool Has(AutomationElement el,string text){return el.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.NameProperty,text))!=null||el.Current.Name==text;}
 async Task Choose(AutomationElement rows,string value){
  var match=await Task.Run(()=>Items(rows).FirstOrDefault(x=>Has(x,value)));
  if(match==null)throw new InvalidOperationException("Generated entry not in candidate list");
  var txt=match.FindFirst(TreeScope.Descendants,new AndCondition(new PropertyCondition(AutomationElement.NameProperty,value),new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Text)))??match;
  var r=txt.Current.BoundingRectangle;if(r.IsEmpty||txt.Current.IsOffscreen)throw new InvalidOperationException("Generated row not visible");
  Click(r.Left+Math.Min(40,r.Width/2),r.Top+r.Height/2);await Delay(700);
 }
 async Task Execute(){
  try{
   app=Process.Start(new ProcessStartInfo(appPath,"--tray"){UseShellExecute=false});await Delay(2800);if(app.HasExited)throw new InvalidOperationException("Candidate quit during startup");
   using(var extra=Process.Start(new ProcessStartInfo(appPath,"--tray"){UseShellExecute=false})){var ok=await Task.Run(()=>extra.WaitForExit(7500));if(!ok||app.HasExited)throw new InvalidOperationException("Single-instance behavior not preserved");}Log("PASS single instance");
   Show();Activate();SetForegroundWindow(Handle);native.Focus();await Delay(300);if(GetForegroundWindow()!=Handle)throw new InvalidOperationException("Fixture could not own foreground");
   Put(A);await Delay(600);using(var bitmap=new Bitmap(48,32)){using(var g=Graphics.FromImage(bitmap)){g.Clear(Color.Cyan);g.FillEllipse(Brushes.Navy,3,3,24,24);}Clipboard.SetImage(bitmap);await Delay(900);}
   Put(B);await Delay(600);Put(A);await Delay(600);var excluded=new DataObject();excluded.SetData(DataFormats.UnicodeText,X);excluded.SetData("ExcludeClipboardContentFromMonitorProcessing",new MemoryStream(new byte[]{1,0,0,0}));Put(excluded);await Delay(700);
   await SendTo(Handle);var rows=await GetRows();var okRows=await Task.Run(()=>{
    var items=Items(rows);bool image=items.Any(x=>x.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Text)).Cast<AutomationElement>().Any(n=>n.Current.Name.StartsWith("[图片]")));
    bool dedup=items.Count(x=>Has(x,A))==1&&items.Count(x=>Has(x,B))==1,skip=!items.Any(x=>Has(x,X));
    Log("OS clipboard: unique generated text="+dedup+" generated image="+image+" exclusion marker honored="+skip);return dedup&&image&&skip;});
   if(!okRows)throw new InvalidDataException("Synthetic history did not match");
   await Choose(rows,A);if(native.Text!=A)throw new InvalidOperationException("Paste did not reach generated native editor");Log("PASS direct paste to a native editor");
   var edge=Environment.GetEnvironmentVariable("QY_EDGE");var html=Path.Combine(dir,"synthetic-sheet.html");
   File.WriteAllText(html,"<meta charset=utf-8><meta http-equiv=Content-Security-Policy content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'\"><title>QY synthetic sheet waiting</title><style>html,body,#cell{height:98%}</style><div id=cell contenteditable=true tabindex=0></div><script>cell.focus();cell.oninput=()=>{if(cell.textContent.trim()==='"+B+"')document.title='QY synthetic sheet passed'};document.onclick=()=>cell.focus()</script>");
   string profile=Path.Combine(dir,"empty-browser-profile");web=Process.Start(new ProcessStartInfo(edge,"--no-first-run --disable-sync --disable-background-networking --user-data-dir=\""+profile+"\" --app=\""+new Uri(html).AbsoluteUri+"\""){UseShellExecute=false});
   IntPtr target=IntPtr.Zero;for(int n=0;n<75 && target==IntPtr.Zero;n++){await Delay(200);target=ByTitle("QY synthetic sheet waiting");}if(target==IntPtr.Zero)throw new InvalidOperationException("Generated local browser fixture not available");
   SetForegroundWindow(target);RECT wr;if(!GetWindowRect(target,out wr))throw new Exception("No local browser rect");Click((wr.left+wr.right)/2,(wr.top+wr.bottom)/2);await Delay(300);await SendTo(target);rows=await GetRows();await Choose(rows,B);
   bool pasted=false;for(int i=0;i<30;i++){if(Title(target).StartsWith("QY synthetic sheet passed",StringComparison.Ordinal)){pasted=true;break;}await Delay(175);}if(!pasted)throw new InvalidOperationException("Generated local web cell did not receive the value");
   Log("PASS direct paste into a real browser's offline contenteditable cell; not a live Feishu/Tencent/Excel account test");rc=0;
  }catch(Exception ex){Log("NOT PASSED: "+ex.GetType().Name+" "+ex.Message);}
  finally{try{if(web!=null&&!web.HasExited)web.CloseMainWindow();}catch{}try{if(app!=null&&!app.HasExited){app.CloseMainWindow();if(!app.WaitForExit(2000))app.Kill();}}catch{}Close();}
 }
 [STAThread]static int Main(string[] a){if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted"||a.Length!=1)return 3;using(var f=new MatrixFixture(a[0])){f.Shown+=async(s,e)=>await f.Execute();Application.Run(f);return f.rc;}}
}
