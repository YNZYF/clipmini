using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using static Qingyan.UI;
namespace Qingyan;

// Vector scenes share a clock and geometry primitives. No captured desktop pixels.
internal sealed class Backdrop:FrameworkElement
{
    internal static readonly string[] Styles=["随主题组合","水墨晕染","液态融合球","祥云流动","分层流波","磁流体尖峰","雨打玻璃","星尘漩涡","沙丘流纹","熔岩灯","油膜虹彩","深海荧光","蜂蜜琥珀"];
    readonly DispatcherTimer clock=new(DispatcherPriority.Background);
    readonly Window owner;
    bool motion;
    double phase;
    int style;
    string last="";
    ImageSource? picture;
    double opacity;
    Brush ink=Brushes.Transparent,sun=Brushes.Transparent;
    public Backdrop(Window window){
        owner=window;IsHitTestVisible=false;
        clock.Tick+=(_,_)=>{phase+=clock.Interval.TotalSeconds*.43;InvalidateVisual();};
        IsVisibleChanged+=(_,_)=>Play();owner.Activated+=(_,_)=>Play();owner.Deactivated+=(_,_)=>clock.Stop();
        owner.StateChanged+=(_,_)=>Play();owner.Closed+=(_,_)=>clock.Stop();
    }
    void Play(){
        if(IsVisible&&motion&&owner.IsActive&&owner.WindowState!=WindowState.Minimized)clock.Start();
        else clock.Stop();
    }
    internal void Apply(Program app,Brush tint,Brush gold,bool quick){
        var p=app.Prefs;
        var key=$"{app.Data?.Root}/{app.Theme}/{app.Dark}/{p.S("background")}/{p.S("flow_effect")}/{p.S("flow_strength")}/{p.S("wallpaper")}/{p.S("veil")}/{p.B("reduce_motion")}";
        if(key==last)return;
        last=key;ink=tint;sun=gold;picture=null;
        style=Math.Clamp(p.N("flow_effect"),0,Styles.Length-1);
        int strength=Math.Clamp(p.N("flow_strength",1),0,2);
        string mode=p.S("background","液态");
        if(mode=="图片"&&app.Data!=null&&p.S("wallpaper") is "background-a.jpg" or "background-b.jpg"){
            try{picture=ReadPicture(app.Data.Asset(p.S("wallpaper")),1360);}
            catch{picture=null;}
        }
        Visibility=picture!=null||mode=="液态"?Visibility.Visible:Visibility.Collapsed;
        opacity=picture!=null?Math.Clamp(1-p.N("veil",48)/100.0,.05,.86):strength==2?.28:.18;
        motion=mode=="液态"&&!quick&&!app.IsCheck&&strength!=0&&SystemParameters.ClientAreaAnimation&&!p.B("reduce_motion");
        clock.Interval=TimeSpan.FromMilliseconds(strength==2?43:72);Play();InvalidateVisual();
    }
    internal static BitmapSource ReadPicture(string path,int limit){
        if(!Path.IsPathFullyQualified(path)||path.StartsWith(@"\\"))throw new InvalidDataException("请选择本机图片");
        Migration.Plain(path);
        using var s=File.OpenRead(path);
        if(s.Length>64L*1024*1024)throw new InvalidDataException("图片文件过大");
        var decoder=BitmapDecoder.Create(s,BitmapCreateOptions.DelayCreation,BitmapCacheOption.None);
        if(decoder is not (JpegBitmapDecoder or PngBitmapDecoder))throw new InvalidDataException("请选择 JPEG 或 PNG 图片");
        var f=decoder.Frames[0];
        int w=f.PixelWidth,h=f.PixelHeight;
        if(w<1||h<1||(long)w*h>48000000)throw new InvalidDataException("图片尺寸过大");
        s.Position=0;
        var bmp=new BitmapImage();bmp.BeginInit();bmp.CacheOption=BitmapCacheOption.OnLoad;bmp.StreamSource=s;
        if(Math.Max(w,h)>limit){if(w>=h)bmp.DecodePixelWidth=limit;else bmp.DecodePixelHeight=limit;}
        bmp.EndInit();bmp.Freeze();return bmp;
    }
    protected override void OnRender(DrawingContext dc){
        double w=ActualWidth,h=ActualHeight;
        if(w<=0||h<=0)return;
        dc.PushClip(new RectangleGeometry(new Rect(0,0,w,h),23,23));
        dc.PushOpacity(opacity);
        if(picture!=null){
            double scale=Math.Max(w/picture.Width,h/picture.Height),pw=picture.Width*scale,ph=picture.Height*scale;
            dc.DrawImage(picture,new Rect((w-pw)*.5,(h-ph)*.5,pw,ph));
        }else{
            double t=phase;
            double Sin(double x)=>Math.Sin(x);
            double Cos(double x)=>Math.Cos(x);
            void Bubble(Brush brush,double x,double y,double radius,double stretch=1){
                dc.DrawEllipse(brush,null,new Point(x*w,y*h),w*radius,w*radius*stretch);
            }
            if(style is 0 or 3 or 4 or 5 or 8 or 10){
                int n=style switch{8=>21,4=>6,10=>11,_=>4};
                for(int i=0;i<n;i++){
                    var wave=new StreamGeometry();
                    using(var c=wave.Open()){
                        c.BeginFigure(new Point(0,h+1),true,true);
                        for(int j=0;j<=54;j++){
                            double x=j/54.0,a=Sin(x*6+i*.32+t*.71),b=Cos(x*12-t+i*.24);
                            double y=style switch{
                                3=>.44+.09*i-.10*Math.Abs(a)-.06*Math.Abs(b),
                                5=>.78-.22*Math.Pow(Math.Abs(Sin(x*31+t)),6)*(.8+.45*a)+.06*i,
                                8=>.24+i*.032+.08*a+.018*b,
                                10=>.36+i*.035+.15*a+.03*b,
                                _=>.48+i*.078+.12*a+.04*b};
                            c.LineTo(new Point(x*w,y*h),true,false);
                        }
                        c.LineTo(new Point(w,h+1),true,false);
                    }
                    wave.Freeze();var color=i%3==1?sun:ink;
                    dc.PushOpacity(style is 8 or 10?.55:.27);
                    if(style is 8 or 10)dc.DrawGeometry(null,new Pen(color,style==8?1:5),wave);
                    else dc.DrawGeometry(color,null,wave);
                    dc.Pop();
                }
            }
            if(style is 6 or 7 or 11){
                for(int i=1;i<=50;i++){
                    double r=(i%19)/34.0,a=i*2.41+t*.45;
                    double x=(i*.61803)%1,y=(i*.379+t*(style==6?.18:.04))%1;
                    if(style==7){x=.52+r*Cos(a);y=.45+r*Sin(a);}
                    Bubble(i%4==0?sun:ink,x,style==11?1-y:y,.002+i%5*.001,style==6?2.8:1);
                }
            }
            if(style is 0 or 1 or 2 or 3 or 9 or 12){
                for(int i=0;i<7;i++){
                    var color=style==12||i%3==0?sun:ink;
                    double x=.5+.43*Cos(i*1.3+t*.42),y=.49+.39*Sin(i*2.4+t*.53);
                    double r=.065+.019*(i%5);
                    if(style==3)y=.38+.1*Sin(i+t*.3);
                    if(style==9)y=1.16-((i*.235+t*.06)%1.3);
                    if(style==1||style==0){
                        var c=((SolidColorBrush)color).Color;
                        color=new RadialGradientBrush(c,ColorFrom(c));r*=2.4;
                    }
                    dc.PushOpacity(style==2?.56:.44);
                    Bubble(color,x,y,r,style==9?1.68:style==3?.5:style==12?1.27:1);
                    dc.Pop();
                }
            }
        }
        dc.Pop();dc.Pop();
    }
    static System.Windows.Media.Color ColorFrom(System.Windows.Media.Color c)=>System.Windows.Media.Color.FromArgb(0,c.R,c.G,c.B);
}
internal sealed partial class Studio
{
    void SceneOptions(StackPanel p){
        var prefs=app.Prefs;
        var effects=Bar(p);string[] names=["静态纹样",..Backdrop.Styles,"本机壁纸"];
        var mode=Choice(effects,names,prefs.S("background","液态") switch{"默认"=>names[0],"图片"=>names[^1],_=>names[1+Math.Clamp(prefs.N("flow_effect"),0,12)]});
        string[] levels=["静止","柔和","明显"];var intensity=Choice(effects,levels,levels[Math.Clamp(prefs.N("flow_strength",1),0,2)]);
        var calm=new CheckBox{Content="减少动效",IsChecked=prefs.B("reduce_motion"),VerticalAlignment=VerticalAlignment.Center};effects.Children.Add(calm);
        var settings=Bar(p);settings.Children.Add(Label("壁纸遮罩  "));
        var veil=new Slider{Minimum=14,Maximum=95,Value=Math.Clamp(prefs.N("veil",48),14,95),Width=134,VerticalAlignment=VerticalAlignment.Center};
        settings.Children.Add(veil);
        settings.Children.Add(Button("选择壁纸",()=>{
            var file=new Microsoft.Win32.OpenFileDialog{Filter="本机图片|*.jpg;*.jpeg;*.png"};
            if(file.ShowDialog(this)!=true)return;
            var image=Backdrop.ReadPicture(file.FileName,2560);
            var name=app.Prefs.S("wallpaper")=="background-a.jpg"?"background-b.jpg":"background-a.jpg";
            string path=Db.Asset(name),tmp=path+"."+J.Id()+".tmp";
            try{
                var jpg=new JpegBitmapEncoder{QualityLevel=92};jpg.Frames.Add(BitmapFrame.Create(image));
                using(var stream=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){jpg.Save(stream);stream.Flush(true);}
                File.Move(tmp,path,true);
                app.Preferences(x=>{x["wallpaper"]=name;x["background"]="图片";x["veil"]=(int)veil.Value;});
                mode.SelectedIndex=names.Length-1;app.RefreshNotice();status.Text="已保存到此资料库。";
            }finally{if(File.Exists(tmp))File.Delete(tmp);}
        }));
        settings.Children.Add(Button("应用背景",()=>{
            bool photo=mode.SelectedIndex==names.Length-1;
            if(photo&&(app.Prefs.S("wallpaper") is not ("background-a.jpg" or "background-b.jpg")||!File.Exists(Db.Asset(app.Prefs.S("wallpaper")))))throw new InvalidDataException("请先选择壁纸");
            app.Preferences(x=>{
                x["background"]=photo?"图片":mode.SelectedIndex==0?"默认":"液态";
                if(!photo&&mode.SelectedIndex>0)x["flow_effect"]=mode.SelectedIndex-1;
                x["flow_strength"]=intensity.SelectedIndex;x["reduce_motion"]=calm.IsChecked==true;x["veil"]=(int)veil.Value;
            });
            app.RefreshNotice();status.Text="已应用背景。主窗失焦时暂停动画。";
        },true));
    }
}
