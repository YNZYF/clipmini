using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;
using static Qingyan.UI;
namespace Qingyan;
internal sealed class DockFace:FrameworkElement
{
    internal static readonly string[] Faces=["cloud","cat","bunny","star","panda","frog","penguin","ghost","peach","text"];
    internal static readonly string[] Labels=["微笑云","小橘猫","桃桃兔","眨眼星","团团熊","青豆蛙","冰冰鹅","小幽灵","蜜桃酱","经典文字"];
    readonly DispatcherTimer blink=new(){Interval=TimeSpan.FromSeconds(4)};
    readonly string kind;
    bool closed;
    internal DockFace(string face,bool animate){
        kind=face;
        if(!animate||face=="text")return;
        blink.Tick+=(_,_)=>{closed=!closed;blink.Interval=TimeSpan.FromMilliseconds(closed?135:4200);InvalidateVisual();};
        IsVisibleChanged+=(_,_)=>{if(IsVisible)blink.Start();else blink.Stop();};
        Unloaded+=(_,_)=>blink.Stop();
    }
    protected override void OnRender(DrawingContext c){
        var scale=Math.Min(ActualWidth,ActualHeight)/48;
        if(scale<=0)return;
        c.PushTransform(new ScaleTransform(scale,scale));
        var dark=Color("#233D5C");var white=Brushes.White;
        var fill=Color(kind switch{"cat"=>"#FFBD61","star"=>"#FFD65B","frog"=>"#8DD294","peach"=>"#FFA896","penguin"=>"#466180","ghost"=>"#D0C6F9","bunny"=>"#FFEDF3",_=>"#F5FBFF"});
        void Dot(Brush b,double x,double y,double r,double h=0)=>c.DrawEllipse(b,null,new Point(x,y),r,h==0?r:h);
        void Path(Brush b,string path)=>c.DrawGeometry(b,null,Geometry.Parse(path));
        if(kind=="text"){
            var text=new FormattedText("轻延",System.Globalization.CultureInfo.CurrentCulture,FlowDirection.LeftToRight,new Typeface("Microsoft YaHei UI"),17,white,VisualTreeHelper.GetDpi(this).PixelsPerDip);
            c.DrawText(text,new Point((48-text.Width)/2,(48-text.Height)/2));
        }else{
            if(kind=="cat")Path(fill,"M7 25 L8 6 20 14 28 14 40 6 41 25Z");
            if(kind=="panda"){Dot(dark,11,13,7);Dot(dark,37,13,7);}
            if(kind=="frog"){Dot(fill,14,15,9);Dot(fill,34,15,9);}
            if(kind=="bunny")foreach(int x in new[]{16,32}){Dot(fill,x,13,5,11);Dot(Color("#FFBBD0"),x,11,2,7);}
            if(kind=="peach")Path(Color("#85DB96"),"M24 15 Q23 3 40 5 Q36 15 24 15");
            if(kind=="cloud"){Dot(fill,12,28,10);Dot(fill,35,28,11);Dot(fill,22,20,12);}
            if(kind=="ghost")Path(fill,"M7 26 L7 40 Q13 33 18 40 Q23 34 29 40 Q34 34 41 40 L41 25Z");
            if(kind=="star")Path(fill,"M24 2 L31 15 47 19 36 30 38 45 24 38 10 45 12 30 1 19 17 15Z");
            else Dot(fill,24,26,kind=="peach"?19:17,kind=="cloud"?13:16);
            if(kind=="penguin")Dot(white,24,29,13,12);
            foreach(int x in new[]{17,31}){
                if(kind=="panda")Dot(dark,x,25,5,6);
                Dot(kind=="panda"?white:dark,x,25,1.9,closed?.5:2.5);
                Dot(Color("#EBA1A3"),x==17?12:36,30,2.4,1.4);
            }
            if(kind=="penguin")Path(Color("#F2A834"),"M19 29 L29 29 24 34Z");
            else c.DrawGeometry(null,new Pen(dark,1.6),Geometry.Parse("M20 29 Q24 35 28 29"));
        }
        c.Pop();
    }
}
internal sealed partial class Studio
{
    void DockSettings(StackPanel p){
        var line=Bar(p);
        int index=Math.Max(0,Array.IndexOf(DockFace.Faces,app.Prefs.S("dock_face")));
        var face=Choice(line,DockFace.Labels,DockFace.Labels[index]);
        var scale=new Slider{Minimum=75,Maximum=200,Value=Math.Clamp(app.Prefs.N("dock_size",100),75,200),TickFrequency=5,IsSnapToTickEnabled=true,Width=130,VerticalAlignment=VerticalAlignment.Center};
        line.Children.Add(scale);
        var sample=new Border{Background=Blue,Margin=new Thickness(10,0,12,0)};
        line.Children.Add(sample);
        void Paint(){
            sample.Width=sample.Height=scale.Value*.44;sample.CornerRadius=new CornerRadius(scale.Value*.19);
            sample.Child=new DockFace(DockFace.Faces[face.SelectedIndex],false);sample.ToolTip=scale.Value+"%";
        }
        scale.ValueChanged+=(_,_)=>Paint();face.SelectionChanged+=(_,_)=>Paint();Paint();
        line.Children.Add(Button("应用浮标",()=>{
            app.Preferences(x=>{x["dock_face"]=DockFace.Faces[face.SelectedIndex];x["dock_size"]=(int)scale.Value;});
            app.RedrawMini();status.Text="已更新浮标";
        }));
    }
}
