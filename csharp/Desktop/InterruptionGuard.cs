#nullable disable
using System;
using System.Runtime.InteropServices;
using System.Threading;
using Microsoft.Win32;
namespace Qingyan {
 // No inventory, device names or IDs leave the process.
 internal sealed class InterruptionGuard:IDisposable {
  [ComImport,Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class Devices {}
  [ComImport,Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface Enumerator {
   [PreserveSig]int Enum(int f,uint mask,out IntPtr all);
   [PreserveSig]int Default(int f,int role,out Device d);
   [PreserveSig]int Find([MarshalAs(UnmanagedType.LPWStr)]string id,out Device d);
  }
  [ComImport,Guid("D666063F-1587-4E43-81F1-B948E807363F"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface Device {
   [PreserveSig]int Activate(ref Guid g,int ctx,IntPtr p,out IntPtr o);
   [PreserveSig]int Open(int mode,out IntPtr prop);
   [PreserveSig]int Id([MarshalAs(UnmanagedType.LPWStr)]out string id);
   [PreserveSig]int State(out uint flags);
  }
  internal static string Endpoint(int flow,string fixedId=""){
   Enumerator e=null;Device d=null;
   try{
    e=(Enumerator)new Devices();
    int hr=string.IsNullOrEmpty(fixedId)?e.Default(flow,0,out d):e.Find(fixedId,out d);
    if(hr<0||d==null||d.State(out uint state)<0||state!=1||d.Id(out string id)<0)return "";
    return id;
   }catch(COMException){return "";}
   finally{if(d!=null)Marshal.ReleaseComObject(d);if(e!=null)Marshal.ReleaseComObject(e);}
  }
  readonly Action<string> stop;
  readonly string[] requested,initial;
  int fired;volatile bool closed;
  internal InterruptionGuard(Action<string> callback,string output=null,string input=null){
   stop=callback;requested=new[]{output,input};initial=new string[2];
   for(int i=0;i<2;i++)if(requested[i]!=null)initial[i]=Endpoint(i,requested[i]);
   SystemEvents.SessionSwitch+=Switch;
   SystemEvents.DisplaySettingsChanged+=Display;
  }
  void Signal(string why){if(!closed&&Interlocked.Exchange(ref fired,1)==0)stop(why);}
  void Switch(object sender,SessionSwitchEventArgs e){Session(e.Reason);}
  void Display(object sender,EventArgs e){Signal("display");}
  internal void Session(SessionSwitchReason reason){
   if(reason==SessionSwitchReason.SessionLock||reason==SessionSwitchReason.ConsoleDisconnect||reason==SessionSwitchReason.RemoteDisconnect)Signal("lock");
  }
  internal void Compare(int flow,string before,string now){
   if(!string.IsNullOrEmpty(before)&&!string.Equals(before,now,StringComparison.OrdinalIgnoreCase))Signal(flow==0?"output":"input");
  }
  internal void Poll(){
   if(closed||fired!=0)return;
   for(int i=0;i<2;i++)if(!string.IsNullOrEmpty(initial[i]))Compare(i,initial[i],Endpoint(i,requested[i]));
  }
  public void Dispose(){closed=true;SystemEvents.SessionSwitch-=Switch;SystemEvents.DisplaySettingsChanged-=Display;}
 }
}
