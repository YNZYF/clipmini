using System;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Threading;
namespace Qingyan;
internal sealed partial class Mini
{
    [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(nint handle,uint affinity);
    [DllImport("user32.dll")] static extern bool GetWindowDisplayAffinity(nint handle,out uint affinity);
    readonly DispatcherTimer glassClock=new(DispatcherPriority.Background);
    nint excluded;
    void ReleaseGlass(){
        glassClock.Stop();
        if(excluded!=0){
            if(!SetWindowDisplayAffinity(excluded,0)&&IsVisible)app.Message("请关闭并重开迷你速记，恢复屏幕共享可见性");
            excluded=0;
        }
        editor.Background=UI.Color(app.Dark?"#EE1F3341":"#EEF5FAFF");
    }
    void BindGlass(){
        void Start(){
            if(!IsActive||!IsVisible||collapsed||app.IsCheck||app.Ending||mouseDown||excluded!=0||
               !app.Prefs.B("p5_live")||!app.Prefs.B("p4_glass_allowed")||!app.Prefs.B("desktop")||
               !app.Prefs.B("glass",true)||app.Prefs.B("reduce_motion")||!OperatingSystem.IsWindowsVersionAtLeast(10,0,19041))return;
            var h=new WindowInteropHelper(this).Handle;
            if(h==0||!SetWindowDisplayAffinity(h,0x11))return;
            excluded=h;glassClock.Interval=TimeSpan.FromMilliseconds(230);glassClock.Start();
        }
        glassClock.Tick+=(_,_)=>{
            if(!IsVisible||!IsActive||collapsed||app.Ending||WindowState==WindowState.Minimized||
                !GetWindowDisplayAffinity(excluded,out uint value)||value!=0x11){ReleaseGlass();return;}
            if(mouseDown||sliding)return;
            Frost();glassClock.Interval=TimeSpan.FromMilliseconds(IsMouseOver?320:950);
        };
        Activated+=(_,_)=>Start();Loaded+=(_,_)=>Start();
        editor.IsVisibleChanged+=(_,_)=>{if(editor.IsVisible)Start();else ReleaseGlass();};
        Deactivated+=(_,_)=>{if(excluded!=0)ReleaseGlass();};
        Closing+=(_,_)=>ReleaseGlass();
    }
}
