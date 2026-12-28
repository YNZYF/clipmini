using System;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace Qingyan;

internal static class Native
{
    [DllImport("user32.dll")] internal static extern bool RegisterHotKey(nint h,int id,uint mod,uint key);
    [DllImport("user32.dll")] internal static extern bool UnregisterHotKey(nint h,int id);
    [DllImport("user32.dll")] internal static extern bool AddClipboardFormatListener(nint h);
    [DllImport("user32.dll")] internal static extern bool RemoveClipboardFormatListener(nint h);
    [DllImport("user32.dll")] internal static extern uint GetClipboardSequenceNumber();
    [DllImport("user32.dll")] internal static extern nint GetForegroundWindow();
    [DllImport("user32.dll")] internal static extern bool SetForegroundWindow(nint hwnd);
    [DllImport("user32.dll")] internal static extern bool IsWindowVisible(nint hwnd);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(nint h,out uint pid);
    public static uint Pid(nint h){GetWindowThreadProcessId(h,out uint id);return id;}
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    public static bool Down(int key)=>(GetAsyncKeyState(key)&0x8000)!=0;
    public static bool Released()=>!Down(0x10)&&!Down(0x11)&&!Down(0x12)&&!Down(0x5B)&&!Down(0x5C)&&!Down(0x0D)&&!Down(1);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetClassName(nint h,System.Text.StringBuilder sb,int count);
    public static bool CanTarget(nint h){
        if(h==0||!IsWindowVisible(h)||Pid(h)==Environment.ProcessId)return false;
        var b=new System.Text.StringBuilder(128);
        return GetClassName(h,b,b.Capacity)>0 && b.ToString() is not ("Progman" or "WorkerW" or "Shell_TrayWnd" or "Shell_SecondaryTrayWnd" or "NotifyIconOverflowWindow");
    }
    [DllImport("user32.dll")]static extern nint GetWindowLongPtrW(nint h,int index);
    [DllImport("user32.dll")]static extern nint SetWindowLongPtrW(nint h,int index,nint value);
    [DllImport("user32.dll")]static extern bool SetWindowPos(nint h,nint order,int x,int y,int w,int height,uint flags);
    [DllImport("user32.dll")]static extern nint MonitorFromPoint(XY pt,uint flags);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern bool GetMonitorInfo(nint mon,ref Monitor info);
    [DllImport("user32.dll")]internal static extern bool GetCursorPos(out XY point);
    [DllImport("user32.dll")]static extern uint GetDpiForWindow(nint h);
    [DllImport("dwmapi.dll")]static extern int DwmSetWindowAttribute(nint w,int attr,ref int v,int len);
    [StructLayout(LayoutKind.Sequential)] internal struct XY{public int X,Y;}
    [StructLayout(LayoutKind.Sequential)] struct Rect{public int Left,Top,Right,Bottom;}
    [StructLayout(LayoutKind.Sequential)] struct Monitor{public int size;public Rect monitor,work;public uint flags;}
    internal static void Setup(Window w,bool floating){
        var h=new WindowInteropHelper(w).Handle;
        if(floating){
            SetWindowLongPtrW(h,-20,GetWindowLongPtrW(h,-20)|0x08000080);
            HwndSource.FromHwnd(h)?.AddHook(NoFocus);
        }
        if(OperatingSystem.IsWindowsVersionAtLeast(10,0,22000)){
            int round=2;DwmSetWindowAttribute(h,33,ref round,4);
        }
    }
    private static nint NoFocus(nint h,int m,nint wp,nint lp,ref bool handled){
        if(m==0x0021){handled=true;return 3;} // WM_MOUSEACTIVATE: MA_NOACTIVATE
        return 0;
    }
    internal static System.Windows.Rect WorkArea(Window window){
        if(!window.IsLoaded)return SystemParameters.WorkArea;
        var point=window.PointToScreen(new Point(window.ActualWidth/2,window.ActualHeight/2));
        Monitor m=new(){size=Marshal.SizeOf<Monitor>()};
        if(!GetMonitorInfo(MonitorFromPoint(new XY{X=(int)point.X,Y=(int)point.Y},2),ref m))return SystemParameters.WorkArea;
        var a=window.PointFromScreen(new Point(m.work.Left,m.work.Top));
        var b=window.PointFromScreen(new Point(m.work.Right,m.work.Bottom));
        return new System.Windows.Rect(window.Left+a.X,window.Top+a.Y,b.X-a.X,b.Y-a.Y);
    }
    internal static void NearPointer(Window w){
        var h=new WindowInteropHelper(w).Handle;
        if(!GetCursorPos(out var p))return;
        Monitor m=new(){size=Marshal.SizeOf<Monitor>()};
        if(!GetMonitorInfo(MonitorFromPoint(p,2),ref m))return;
        var r=m.work;
        for(int step=0;step<2;step++){
            double scale=Math.Max(96u,GetDpiForWindow(h))/96.0;
            int width=Math.Min(r.Right-r.Left,(int)Math.Ceiling(w.Width*scale));
            int height=Math.Min(r.Bottom-r.Top,(int)Math.Ceiling(w.Height*scale));
            int x=Math.Clamp(p.X-36,r.Left,r.Right-width);
            int y=Math.Clamp(p.Y+12,r.Top,r.Bottom-height);
            SetWindowPos(h,-1,x,y,width,height,0x10);
        }
    }
    // INPUT on Windows x64 includes padding for the largest union member.
    [StructLayout(LayoutKind.Explicit,Size=40)] struct Input{
        [FieldOffset(0)]public uint Type;
        [FieldOffset(10)]public ushort Scan;
        [FieldOffset(12)]public uint Flags;
    }
    [DllImport("user32.dll")]static extern uint SendInput(uint n,Input[] events,int size);
    internal static bool Paste(bool grid){
        var (mod,key,ext)=Delivery.Chord(grid);
        static Input K(ushort scan,bool up=false,bool extended=false)=>new(){Type=1,Scan=scan,Flags=8u|(up?2u:0)|(extended?1u:0)};
        Input[] steps=[K(mod),K(key,false,ext),K(key,true,ext),K(mod,true)];
        uint sent=SendInput(4,steps,40);
        if(sent is >0 and <4)SendInput(2,[K(key,true,ext),K(mod,true)],40);
        return sent==4;
    }
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]internal static extern uint RegisterWindowMessage(string name);
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    internal struct Notify{
        internal uint cbSize;internal nint hWnd;internal uint id,flags,callback;internal nint icon;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)]internal string tip;
        internal uint state,stateMask;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)]internal string info;
        internal uint timeout;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=64)]internal string title;
        internal uint infoFlags;internal Guid guid;internal nint balloonIcon;
    }
    [DllImport("shell32.dll",CharSet=CharSet.Unicode)]internal static extern bool Shell_NotifyIcon(uint command,ref Notify data);
    [DllImport("shell32.dll",CharSet=CharSet.Unicode)]internal static extern uint ExtractIconEx(string path,int index,out nint big,out nint small,uint count);
    [DllImport("user32.dll")]internal static extern bool DestroyIcon(nint icon);
    [DllImport("user32.dll")]static extern nint CreatePopupMenu();
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern bool AppendMenu(nint menu,uint flags,nuint id,string? label);
    [DllImport("user32.dll")]static extern int TrackPopupMenu(nint menu,uint flags,int x,int y,int reserved,nint hwnd,nint rect);
    [DllImport("user32.dll")]static extern bool DestroyMenu(nint menu);
    [DllImport("user32.dll")]static extern bool PostMessage(nint hwnd,uint msg,nint w,nint l);
    internal static int Menu(nint h,bool paused){
        GetCursorPos(out var p);var menu=CreatePopupMenu();
        try{
            AppendMenu(menu,0,1,"打开轻延 4.1     Ctrl+Alt+V");
            AppendMenu(menu,0,7,"工作台与数据导入   Ctrl+Alt+K");
            AppendMenu(menu,0,10,"截图与标注           Ctrl+Alt+S");
            AppendMenu(menu,0,18,"录屏设置与历史");AppendMenu(menu,0,14,"开始录屏");AppendMenu(menu,0,15,"暂停或继续录屏");AppendMenu(menu,0,16,"结束并保存录屏");AppendMenu(menu,0,17,"取消录屏");
            AppendMenu(menu,0,2,"剪贴板悬浮板          Alt+V");
            AppendMenu(menu,0,3,"速记草稿               Ctrl+Alt+M");
            AppendMenu(menu,0x800,0,null);
            AppendMenu(menu,0,4,paused?"恢复记录":"暂停记录");
            AppendMenu(menu,0,5,"运行内存自测");
            AppendMenu(menu,0x800,0,null);AppendMenu(menu,0,6,"退出轻延 4.1");
            SetForegroundWindow(h);
            int result=TrackPopupMenu(menu,0x102,p.X,p.Y,0,h,0);
            PostMessage(h,0,0,0);return result;
        }finally{DestroyMenu(menu);}
    }
}
