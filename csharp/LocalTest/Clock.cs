#if HOSTED
using System;
using System.Runtime.InteropServices;
// Test stimulus only. Drive the flash from the wave driver's actual sample cursor,
// not the time a request to open the audio device was submitted.
sealed class PulseClock:IDisposable {
 [StructLayout(LayoutKind.Sequential,Pack=2)]struct Format{
  public ushort tag,channels; public uint rate,bytes;public ushort align,bits,extra;
 }
 [StructLayout(LayoutKind.Sequential)]struct Header{
  public IntPtr data; public uint length,recorded; public IntPtr user;
  public uint flags,loops;public IntPtr next,reserved;
 }
 [StructLayout(LayoutKind.Sequential)]struct Time {public uint type,value,extra;}
 [DllImport("winmm")]static extern int waveOutOpen(out IntPtr h,uint dev,ref Format fmt,IntPtr callback,IntPtr user,uint flags);
 [DllImport("winmm")]static extern int waveOutPrepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int waveOutUnprepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int waveOutWrite(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int waveOutPause(IntPtr h);
 [DllImport("winmm")]static extern int waveOutRestart(IntPtr h);
 [DllImport("winmm")]static extern int waveOutGetPosition(IntPtr h,ref Time t,int size);
 [DllImport("winmm")]static extern int waveOutReset(IntPtr h);
 [DllImport("winmm")]static extern int waveOutClose(IntPtr h);
 IntPtr handle,header,buffer;
 int size=Marshal.SizeOf(typeof(Header));bool prepared;
 static void Ok(int result){if(result!=0)throw new InvalidOperationException("wave "+result);}
 public PulseClock(int seconds,double offset){
  try{
   var fmt=new Format{tag=1,channels=1,rate=48000,bytes=96000,align=2,bits=16};
   Ok(waveOutOpen(out handle,uint.MaxValue,ref fmt,IntPtr.Zero,IntPtr.Zero,0));
   var pcm=new short[48000*seconds];
   for(int i=0;i<19200;i++){
    double t=i/48000.0;
    pcm[(int)(48000*offset)+i]=(short)(4600*Math.Sin(2*Math.PI*(490*t+1250*t*t)));
   }
   buffer=Marshal.AllocHGlobal(pcm.Length*2);Marshal.Copy(pcm,0,buffer,pcm.Length);
   header=Marshal.AllocHGlobal(size);
   Marshal.StructureToPtr(new Header{data=buffer,length=(uint)pcm.Length*2,flags=12,loops=65},header,false);
   Ok(waveOutPrepareHeader(handle,header,size));prepared=true;
   Ok(waveOutWrite(handle,header,size));
  }catch{Dispose();throw;}
 }
 public double Position(){
  var t=new Time{type=2};Ok(waveOutGetPosition(handle,ref t,12));
  if(t.type==2)return t.value/48000.0;
  if(t.type==1)return t.value/1000.0;
  if(t.type==4)return t.value/96000.0;
  throw new InvalidOperationException("Unexpected clock");
 }
 public void Pause(){Ok(waveOutPause(handle));}
 public void Resume(){Ok(waveOutRestart(handle));}
 public void Dispose(){
  if(handle!=IntPtr.Zero){
   waveOutReset(handle);
   if(prepared&&waveOutUnprepareHeader(handle,header,size)!=0)return;
   waveOutClose(handle);handle=IntPtr.Zero;
  }
  if(buffer!=IntPtr.Zero)Marshal.FreeHGlobal(buffer);
  if(header!=IntPtr.Zero)Marshal.FreeHGlobal(header);
 }
}
#endif
