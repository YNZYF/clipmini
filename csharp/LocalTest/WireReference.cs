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
 int flow;volatile bool stop;Thread th;public string Error,Spec;public int bad;public List<double> marks=new List<double>();public double[] Snapshot(){lock(marks){return marks.ToArray();}}public WireReference(int f){flow=f;th=new Thread(Loop){IsBackground=true};th.SetApartmentState(ApartmentState.MTA);th.Start();}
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
      if(s>.02){double tm=stamp/10000.0+i*1000.0/rate;lock(marks){if(marks.Count==0||tm-marks[marks.Count-1]>2000)marks.Add(tm);}break;}
     }
    }finally{Ok(rel(cap,n));}
   }
  }catch(Exception ex){Error=ex.GetType().Name+":"+ex.Message;}finally{if(client!=IntPtr.Zero){V<Action0>(client,11)(client);}if(cap!=IntPtr.Zero)Marshal.Release(cap);if(client!=IntPtr.Zero)Marshal.Release(client);if(fmt!=IntPtr.Zero)Marshal.FreeCoTaskMem(fmt);if(dev!=IntPtr.Zero)Marshal.Release(dev);if(en!=IntPtr.Zero)Marshal.Release(en);if(initialized)CoUninitialize();}
 }
 public void Dispose(){stop=true;if(!th.Join(5000))throw new TimeoutException("raw source");}
}
partial class Run{
 [DllImport("dwmapi.dll")]static extern int DwmFlush();
 static double QpcMs()=>Stopwatch.GetTimestamp()*(1000.0/Stopwatch.Frequency);
 sealed class EventProof{public double baseWall,lo,hi,system,mic;public int route;}
 static double Nearby(double[] values,double target){return values.Where(x=>Math.Abs(x-target)<650).OrderBy(x=>Math.Abs(x-target)).FirstOrDefault();}
 static double Median(IEnumerable<double> values){var a=values.OrderBy(x=>x).ToArray();return a.Length==0?double.NaN:a[a.Length/2];}
 async Task SourceSynchronousGate(){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted")throw new InvalidOperationException("Hosted synthetic channels required");
  using(var system=new WireReference(0))using(var mic=new WireReference(1)){
   await Task.Delay(1200);var sd=new List<double>();var md=new List<double>();
   // Establish presentation delay from raw device-clock observations alone, before running the recorder. No output file exists at calibration.
   using(var pre=new PulseClock(4,1.3)){
    var sw=Stopwatch.StartNew();var wave=new Dictionary<int,double>();
    while(sw.Elapsed.TotalSeconds<17){
     double logical=pre.Position();int i=(int)(logical/4);double phase=logical-4*i;double now=QpcMs();
     if(phase>1.28&&phase<1.35&&!wave.ContainsKey(i))wave[i]=now-(phase-1.3)*1000;
     await Task.Delay(7);
    }
    foreach(var entry in wave){double ys=Nearby(system.Snapshot(),entry.Value),ym=Nearby(mic.Snapshot(),entry.Value);if(ys!=0)sd.Add(ys-entry.Value);if(ym!=0)md.Add(ym-entry.Value);}
   }
   if(sd.Count<3||md.Count<3||system.Error!=null||mic.Error!=null)throw new Exception("Both raw endpoint clocks must be calibrated");
   Report("Independent source calibration ms: system="+Median(sd).ToString("F1")+" mic="+Median(md).ToString("F1")+" (input fixture only; no output offsets)");
   await Task.Delay(1200);
   tile.ClientSize=new Size(1920,1080);SetWindowPos(tile.Handle,IntPtr.Zero,0,0,1920,1080,0x0040|0x0400|0x0004);
   tile.BackColor=Color.FromArgb(34,34,34);tile.Refresh();
   string f=NewFile();var cfg=Window();cfg["sys"]="1";cfg["mic"]="1";
   var logEvents=new Dictionary<int,EventProof>();int last=-1,lastFlash=-1;bool lit=false,pause=false,resume=false;double off=0;
   string log;
   using(var tone=new PulseClock(30,5)){
    log=await Record(cfg,f,1862,(p,wall)=>{
     Motion(wall);
     if(!pause&&wall>=915){tone.Pause();p.StandardInput.WriteLine("pause");pause=true;}
     if(pause&&!resume&&wall>=917){tone.Resume();p.StandardInput.WriteLine("resume");resume=true;}
     if(pause&&!resume)return;
     double t=tone.Position();int i=(int)(t/30);double phase=t-i*30;
     if(i!=last){last=i;p.StandardInput.WriteLine("mic "+(i%3==0?"0":"100"));p.StandardInput.WriteLine("sys "+(i%3==1?"0":"100"));}
     double now=QpcMs();
     if(lit&&now>=off){lit=false;tile.BackColor=Color.FromArgb(34,34,34);tile.Refresh();}
     if(i>=62||phase<4.65||phase>5.9)return;
     EventProof e;if(!logEvents.TryGetValue(i,out e)){e=new EventProof{route=i%3,baseWall=now-(phase-5)*1000};logEvents.Add(i,e);}
     double s=Nearby(system.Snapshot(),e.baseWall),m=Nearby(mic.Snapshot(),e.baseWall);
     if(e.system==0&&s!=0){e.system=s;sd.Add(s-e.baseWall);if(sd.Count>5)sd.RemoveAt(0);}
     if(e.mic==0&&m!=0){e.mic=m;md.Add(m-e.baseWall);if(md.Count>5)md.RemoveAt(0);}
     double plannedSys=s!=0?s:e.baseWall+Median(sd),plannedMic=m!=0?m:e.baseWall+Median(md);
     double target=e.route==0?plannedSys:e.route==1?plannedMic:Math.Min(plannedSys,plannedMic);
     // Time a new physical flash prospectively, using only the independent endpoint reference. Never inspect the packaged recorder or decoded output here.
     if(i!=lastFlash&&now>=target){
      e.lo=QpcMs();tile.BackColor=Color.White;tile.Refresh();DwmFlush();e.hi=QpcMs();lit=true;off=e.hi+400;lastFlash=i;
     }
    });
   }
   system.Dispose();mic.Dispose();
   if(system.Error!=null||mic.Error!=null||!log.Contains("STATUS Paused")||log.Split(new[]{"STATUS Recording"},StringSplitOptions.None).Length!=3)throw new Exception("Endpoint reference or pause/resume failed");
   if(logEvents.Count!=62)throw new Exception("Missing generated events");
   var errors=new List<double>();var gaps=new List<double>();
   foreach(var pair in logEvents.OrderBy(x=>x.Key)){
    var e=pair.Value;double s=Nearby(system.Snapshot(),e.baseWall),m=Nearby(mic.Snapshot(),e.baseWall);
    if(s==0||m==0||e.lo==0||e.hi<e.lo)throw new Exception("Independent source event absent: "+pair.Key);
    double raw=e.route==0?s:e.route==1?m:Math.Min(s,m);
    errors.Add(Math.Max(Math.Abs(e.lo-raw),Math.Abs(e.hi-raw)));gaps.Add(e.hi-e.lo);
   }
   Report("Independent source: both raw endpoints and physical flashes for all "+errors.Count+"; maximum absolute raw-to-paint/compositor interval "+errors.Max().ToString("F1")+" ms; max compositor wait "+gaps.Max().ToString("F1")+" ms; timestamp errors "+system.bad+"/"+mic.bad);
   Report("Source verifier ms per pair: "+string.Join(",",errors.Select(x=>x.ToString("F1"))));
   var v=await Task.Run(()=>Decode.Scan(f,false,1920,1080));var a=await Task.Run(()=>Decode.Scan(f,true));a.marks.RemoveAll(x=>x<750);
   double span=v.last-v.first,fps=(v.frames-1)*1000/span;
   Report("decoded="+v.width+"x"+v.height+" seconds="+(span/1000.0)+" fps="+fps+" frames="+v.frames+" video marks="+v.marks.Count+" audio marks="+a.marks.Count+" maximum frame interval ms="+v.maxGap);
   Report("v "+string.Join(",",v.marks));Report("a "+string.Join(",",a.marks));
   if(v.marks.Count!=62||a.marks.Count!=62)throw new Exception("Missing decoded signal");
   var delta=v.marks.Zip(a.marks,(vs,as0)=>as0-vs).ToArray();
   double peak=delta.Max(x=>Math.Abs(x)),drift=delta[61]-delta[0];Report("RAW output, no compensation: max "+peak.ToString("F3")+" ms / start-to-end drift "+drift.ToString("F3")+" ms");
   bool valid=v.width==1920&&v.height==1080&&span>=1800000&&fps>=29.5&&fps<=30.5&&Decode.Sync(v.marks.ToArray(),a.marks.ToArray());
   for(int j=0;j<3;j++)if(Math.Abs(delta[j+57]-delta[j])>100)valid=false;
   if(!valid||errors.Max()>55||system.bad>0||mic.bad>0)throw new Exception("Output criteria or independent <=55 ms input-synchrony requirement not met");
   Report("long=P 62/62 independent source events and encoded pairs, <=100 ms, verified with system-only, mic-only and mixed inputs plus pause/resume");
  }
 }
}
