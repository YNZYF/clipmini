using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;

namespace Qingyan;
internal static class Sampling
{
    [StructLayout(LayoutKind.Sequential)]
    struct Counters
    {
        public uint Size, PageFaults;
        public nuint PeakSet, Set, PeakPaged, Paged, PeakNonPaged, NonPaged, PageFile, PeakPageFile, PrivateUsage, PrivateWorkingSet;
        public ulong SharedCommit;
    }
    [DllImport("psapi.dll",SetLastError=true)]
    static extern bool GetProcessMemoryInfo(nint process,ref Counters info,uint size);
    internal static double? PrivateWorkingSet(Process p)
    {
        var c=new Counters{Size=(uint)Marshal.SizeOf<Counters>()};
        return GetProcessMemoryInfo(p.Handle,ref c,c.Size)&&c.PrivateWorkingSet!=0
            ?(double)c.PrivateWorkingSet/1048576.0:null;
    }
    internal static string Summary(string name,double[] samples)
    {
        Array.Sort(samples);
        int half=samples.Length/2;
        double median=(samples[half]+samples[(samples.Length-1)/2])/2;
        return $"{name}    中位数 {median:F2} MiB    峰值 {samples[^1]:F2} MiB";
    }
}
