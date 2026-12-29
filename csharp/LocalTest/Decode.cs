using System;
using System.IO;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Linq;
using System.Threading;
internal static class Decode {
 [DllImport("mfplat.dll")] static extern int MFStartup(int version,int flags);
 [DllImport("mfplat.dll")] static extern int MFShutdown();
 [DllImport("mfplat.dll")] static extern int MFCreateMediaType(out IntPtr p);
 [DllImport("mfreadwrite.dll",CharSet=CharSet.Unicode,ExactSpelling=true)] static extern int MFCreateSourceReaderFromURL(string url,IntPtr attr,out IntPtr p);
 delegate int Select(IntPtr r,int stream,int yes);
 delegate int GuidAttr(IntPtr a,ref Guid k,ref Guid v);
 delegate int SetType(IntPtr r,int s,IntPtr reserved,IntPtr type);
 delegate int Read(IntPtr r,int s,int opt,out int actual,out int flags,out long t,out IntPtr sample);
 delegate int Buffer(IntPtr s,out IntPtr b);
 delegate int Lock(IntPtr b,out IntPtr data,out int cap,out int count);
 delegate int Unlock(IntPtr b);
 delegate int Current(IntPtr r,int s,out IntPtr type);
 delegate int GetUInt64(IntPtr a,ref Guid key,out ulong value);
 delegate int GetInt(IntPtr a,ref Guid key,out int value);
 static T Fn<T>(IntPtr p,int n) where T:Delegate => Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(p),n*IntPtr.Size));
 static void Ok(int hr){Marshal.ThrowExceptionForHR(hr);}
 static void Attr(IntPtr p,string key,string val){Guid k=new Guid(key),v=new Guid(val);Ok(Fn<GuidAttr>(p,24)(p,ref k,ref v));}
 static int Num(IntPtr p,string key){Guid k=new Guid(key);int i;Ok(Fn<GetInt>(p,7)(p,ref k,out i));return i;}
 static void Free(IntPtr p){if(p!=IntPtr.Zero)Marshal.Release(p);}
 public sealed class Track{
  public int[] levels=new int[4];
  public int width,height,frames;public double first,last,maxGap;public int min=256,max=0,peak;
  public List<double> marks=new List<double>();
  public bool rising;
  public void Mark(double t,bool on){
   if(on&&!rising&&(marks.Count==0||t-marks.Last()>1500))marks.Add(t);
   rising=on;
  }
 }
 // Windows Media Foundation SourceReader. Request NV12 luminance or signed PCM.
 public static unsafe Track Scan(string path,bool audio,int width=0,int height=0,bool corner=false){
  if(!File.Exists(path)||!Path.IsPathRooted(path)||path.StartsWith(@"\\"))throw new IOException();
  IntPtr r=IntPtr.Zero,mt=IntPtr.Zero,fmt=IntPtr.Zero;
  int stream=audio?-3:-4;
  var track=new Track();
  Ok(MFStartup(0x20070,0));
  try{
   Ok(MFCreateSourceReaderFromURL(path,IntPtr.Zero,out r));
   var select=Fn<Select>(r,4);Ok(select(r,-2,0));Ok(select(r,stream,1));
   Ok(MFCreateMediaType(out mt));
   Attr(mt,"48eba18e-f8c9-4687-bf11-0a74c9f96a8f",(audio?"73647561":"73646976")+"-0000-0010-8000-00aa00389b71");
   Attr(mt,"f7e34c9a-42e8-4714-b74b-cb29d72c35e5",(audio?"00000001":"3231564e")+"-0000-0010-8000-00aa00389b71");
   Ok(Fn<SetType>(r,7)(r,stream,IntPtr.Zero,mt));
   Ok(Fn<Current>(r,6)(r,stream,out fmt));
   int rate=0,channels=0;
   if(audio){
    rate=Num(fmt,"5faeeae7-0290-4c31-9e8a-c534f68d9dba");
    channels=Num(fmt,"37e48bf5-645e-4c5b-89de-ada9e29b696a");
    if(Num(fmt,"f2deb57f-40fa-4764-aa33-ed4f2d1ff669")!=16||rate<=0||channels<1)throw new InvalidDataException();
   }
   if(!audio){
    Guid dim=new Guid("1652c33d-d6b2-4012-b834-72030849a37d");
    ulong packed;Ok(Fn<GetUInt64>(fmt,8)(fmt,ref dim,out packed));
    track.width=(int)(packed>>32);track.height=(int)(uint)packed;
   }
   var read=Fn<Read>(r,9);
   while(true){
    int actual,flags;long time;IntPtr s,b=IntPtr.Zero;
    Ok(read(r,stream,0,out actual,out flags,out time,out s));
    try{
     if((flags&1)!=0)throw new InvalidDataException();
     if((flags&2)!=0)break;
     if(s==IntPtr.Zero)continue;
     double t=time/10000.0;
     if(track.frames++==0)track.first=t; else track.maxGap=Math.Max(track.maxGap,t-track.last);
     track.last=t;
     Ok(Fn<Buffer>(s,41)(s,out b));
     IntPtr data;int cap,n;Ok(Fn<Lock>(b,3)(b,out data,out cap,out n));
     try{
      if(audio){
       short* p=(short*)data;
       for(int i=0;i<n/2;i+=channels){
        int a=Math.Abs((int)p[i]);track.peak=Math.Max(a,track.peak);
        if(t>=0&&t<16000&&t%4000>1000&&t%4000<3000){int j=(int)t/4000;track.levels[j]=Math.Max(a,track.levels[j]);}
        if(a>600)track.Mark(t+1000.0*i/channels/rate,true);
        else track.rising=false;
       }
      }else{
       byte* p=(byte*)data;
       // Sample an interior pixel of the actual decoded NV12 luma plane, not the left border.
       int k=corner?(int)(track.height*.88)*track.width+(int)(track.width*.88):(track.height/2)*track.width+track.width/2;
       if(k<0||k+8>=n)throw new InvalidDataException();
       int v=0;for(int j=0;j<8;j++)v+=p[k+j];v/=8;
       track.min=Math.Min(track.min,v);track.max=Math.Max(track.max,v);track.Mark(t,v>195);
      }
     }finally{Ok(Fn<Unlock>(b,4)(b));}
    }finally{Free(b);Free(s);}
   }
   if(track.frames==0)throw new InvalidDataException();
   return track;
  }finally{Free(fmt);Free(mt);Free(r);MFShutdown();}
 }
 public static bool Sync(double[] v,double[] a){
  if(v.Length!=62||a.Length!=62||v[61]-v[0]<1800000)return false;
  for(int i=0;i<62;i++){
   if(Math.Abs(v[i]-a[i])>100)return false;
   if(i>0&&Math.Abs(v[i]-v[i-1]-30000)>1000)return false;
  }
  return Math.Abs((v[61]-a[61])-(v[0]-a[0]))<=100;
 }
}
