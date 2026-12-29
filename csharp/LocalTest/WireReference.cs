using System;
using System.IO;
using System.Drawing;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Windows.Forms;
// Only reads the synthetic cable on a fresh hosted Windows runner. Keep event times only, never PCM.
sealed class WireReference : IDisposable{
 [DllImport("ole32.dll")]static extern int CoCreateInstance(ref Guid id,IntPtr outer,uint cls,ref Guid iid,out IntPtr ptr);
 [DllImport("ole32.dll")]static extern int CoInitializeEx(IntPtr r,uint mode);
 [DllImport("ole32.dll")]static extern void CoUninitialize();
 delegate int DefaultDev(IntPtr e,int flow,int role,out IntPtr device);
 delegate int ActivateDev(IntPtr d,ref Guid iid,int cls,IntPtr props,out IntPtr client);
 delegate int Init(IntPtr p,int mode,uint flags,long buffer,long period,IntPtr fmt,IntPtr group);
 delegate int OutP(IntPtr p,out IntPtr output);delegate int GetSvc(IntPtr p,ref Guid id,out IntPtr s);delegate int Action0(IntPtr p);
 delegate int Lat(IntPtr p,out long l);delegate int Size(IntPtr p,out uint n);
 delegate int Packet(IntPtr p,out IntPtr data,out uint frames,out uint flags,out ulong pos,out ulong qpc);delegate int Release(IntPtr p,uint n);
 static T V<T>(IntPtr p,int n)where T:Delegate=>Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(p),n*IntPtr.Size));
 static void Ok(int hr){Marshal.ThrowExceptionForHR(hr);}
 int flow;volatile bool stop;Thread th;public string Error,Spec;public int bad;public List<double> marks=new List<double>();public WireReference(int f){flow=f;th=new Thread(Loop){IsBackground=true};th.SetApartmentState(ApartmentState.MTA);th.Start();}
 unsafe void Loop(){
  IntPtr client=IntPtr.Zero,cap=IntPtr.Zero,fmt=IntPtr.Zero;IntPtr en=IntPtr.Zero,dev=IntPtr.Zero;bool initialized=false;
  try{int startup=CoInitializeEx(IntPtr.Zero,0);Ok(startup);initialized=true;Guid cls=new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E"),iid=new Guid("A95664D2-9614-4F35-A746-DE8DB63617E6");Ok(CoCreateInstance(ref cls,IntPtr.Zero,23,ref iid,out en));Ok(V<DefaultDev>(en,4)(en,flow,0,out dev));Guid ci=new Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2");Ok(V<ActivateDev>(dev,3)(dev,ref ci,23,IntPtr.Zero,out client));Ok(V<OutP>(client,8)(client,out fmt));
   int tag=(ushort)Marshal.ReadInt16(fmt,0),ch=(ushort)Marshal.ReadInt16(fmt,2),rate=Marshal.ReadInt32(fmt,4),stride=(ushort)Marshal.ReadInt16(fmt,12),bits=(ushort)Marshal.ReadInt16(fmt,14);
   if(tag==0xfffe)tag=Marshal.ReadInt32(fmt,24);
   if(!((tag==3&&bits==32)||(tag==1&&(bits==16||bits==24||bits==32))))throw new Exception("Unexpected audio mix format");
   Ok(V<Init>(client,3)(client,0,flow==0?0x20000u:0u,1000000,0,fmt,IntPtr.Zero));Guid cc=new Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317");Ok(V<GetSvc>(client,14)(client,ref cc,out cap));long latency;Ok(V<Lat>(client,5)(client,out latency));
   Spec=rate+"hz "+ch+"ch "+bits+"bit, reported stream latency="+(latency/10000d).ToString("F1")+"ms"; Ok(V<Action0>(client,10)(client));
   var get=V<Packet>(cap,3);var rel=V<Release>(cap,4);var sz=V<Size>(cap,5);
   while(!stop){uint words;Ok(sz(cap,out words));if(words==0){Thread.Sleep(2);continue;}
    IntPtr data;uint n,flags;ulong pos,stamp;Ok(get(cap,out data,out n,out flags,out pos,out stamp));
    try{if((flags&4)!=0){bad++;continue;} if(data==IntPtr.Zero||(flags&2)!=0)continue;
     byte* b=(byte*)data;for(int i=0;i<n;i++){byte* q=b+i*stride;double s;
      if(tag==3)s=Math.Abs(*(float*)q);else if(bits==16)s=Math.Abs((double)(*(short*)q))/32768.0;else if(bits==32)s=Math.Abs((double)(*(int*)q))/2147483648.0;else s=Math.Abs((double)(((q[0]|q[1]<<8|q[2]<<16)<<8)>>8))/8388608.0;
      if(s>.02){double tm=stamp/10000.0+i*1000.0/rate;if(marks.Count==0||tm-marks[marks.Count-1]>2000)marks.Add(tm);break;}
     }
    }finally{Ok(rel(cap,n));}
   }
  }catch(Exception ex){Error=ex.GetType().Name+":"+ex.Message;}finally{if(client!=IntPtr.Zero){V<Action0>(client,11)(client);}if(cap!=IntPtr.Zero)Marshal.Release(cap);if(client!=IntPtr.Zero)Marshal.Release(client);if(fmt!=IntPtr.Zero)Marshal.FreeCoTaskMem(fmt);if(dev!=IntPtr.Zero)Marshal.Release(dev);if(en!=IntPtr.Zero)Marshal.Release(en);if(initialized)CoUninitialize();}
 }
 public void Dispose(){stop=true;if(!th.Join(5000))throw new TimeoutException("raw source");}
}
partial class Run {
 [DllImport("dwmapi.dll")]static extern int DwmFlush();
 static double QpcMs()=>Stopwatch.GetTimestamp()*(1000.0/Stopwatch.Frequency);
 async Task DiagnoseWire(){
  tile.ClientSize=new Size(1920,1080);SetWindowPos(tile.Handle,IntPtr.Zero,0,0,1920,1080,0x0040|0x0400|0x0004);
  var cfg=Window();cfg["sys"]="1";cfg["mic"]="1";string path=NewFile();var screen=new List<double>();var endPaint=new List<double>();int prev=-1;bool white=false,paused=false,resumed=false;
  using(var system=new WireReference(0))using(var mic=new WireReference(1)){
   await Task.Delay(1800);using(var tone=new PulseClock(5,1.5)){await Record(cfg,path,188,(p,wall)=>{
    Motion(wall);if(!paused&&wall>=93){paused=true;tone.Pause();p.StandardInput.WriteLine("pause");}if(paused&&!resumed&&wall>=95){resumed=true;tone.Resume();p.StandardInput.WriteLine("resume");}if(paused&&!resumed)return;
    double t=tone.Position();int cycle=(int)(t/5);if(cycle!=prev){prev=cycle;p.StandardInput.WriteLine("mic "+(cycle%3==0?"0":"100"));p.StandardInput.WriteLine("sys "+(cycle%3==1?"0":"100"));}
    bool on=t%5>=1.5&&t%5<1.9;if(on!=white){white=on;var pre=QpcMs();tile.BackColor=on?Color.White:Color.FromArgb(34,34,34);tile.Refresh();DwmFlush();if(on){screen.Add(pre);endPaint.Add(QpcMs());}}
   });}
   system.Dispose();mic.Dispose();var v=await Task.Run(()=>Decode.Scan(path,false,1920,1080));var a=await Task.Run(()=>Decode.Scan(path,true));
   Report("Independent reference: system="+system.Spec+" mic="+mic.Spec+" flagged="+system.bad+"/"+mic.bad+" errors="+system.Error+"/"+mic.Error);
   Report("Marker count paint="+screen.Count+" OS loopback="+system.marks.Count+" OS microphone="+mic.marks.Count+" encoded video="+v.marks.Count+" encoded audio="+a.marks.Count+" decoded fps="+((v.frames-1)*1000d/(v.last-v.first)).ToString("F3")+" maxFrameMs="+v.maxGap);
   if(system.Error!=null||mic.Error!=null||screen.Count<34)throw new Exception("Reference acquisition not available");
   string raw(List<double> marks){return string.Join(",",screen.Select(t=>{double closest=marks.OrderBy(x=>Math.Abs(x-t)).FirstOrDefault();return Math.Abs(closest-t)<900?(closest-t).ToString("F1"):"missing";}));}
   Report("Raw sound minus true visual command ms (system): "+raw(system.marks));Report("Raw sound minus true visual command ms (microphone): "+raw(mic.marks));Report("Paint to compositor ms: "+string.Join(",",endPaint.Select((v1,i)=>(v1-screen[i]).ToString("F1"))));
   Report("Encoded video marks ms: "+string.Join(",",v.marks.Select(px=>px.ToString("F1"))));Report("Encoded audio marks ms: "+string.Join(",",a.marks.Select(px=>px.ToString("F1"))));
  }
 }
}