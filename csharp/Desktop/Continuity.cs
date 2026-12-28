using System;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Program
{
    CancellationTokenSource? updateRequest;
    DateTime nextQuery;
    internal void StopQuery(){updateRequest?.Cancel();nextQuery=default;}
    async void DailyQuery(){
        if(diagnostic||ending||Testing||Busy||updateRequest!=null||Data==null||Privacy is not ("local" or "sync")||
            !Prefs.B("p4_check_updates")||DateTime.Now<nextQuery||Prefs.S("p4_last_query")==J.Now)return;
        nextQuery=DateTime.Now.AddHours(1);var db=Data;
        try{
            updateRequest=new CancellationTokenSource(TimeSpan.FromSeconds(40));
            using var client=Download.Client();
            var latest=await new Download(client,TimeSpan.FromSeconds(18)).Check(new Version(4,1,0),updateRequest.Token);
            if(ending||Data!=db||Busy||updateRequest.IsCancellationRequested)return;
            Preferences(x=>x["p4_last_query"]=J.Now);
            if(latest!=null)Message("正式版 "+latest.Tag+" 已可用，请到「同步与 AI」检查更新");
        }catch(OperationCanceledException){}catch{if(!ending&&db==Data)Message("暂时无法检查版本，稍后再试");}
        finally{updateRequest?.Dispose();updateRequest=null;}
    }
    void RememberWindows(){
        if(Data==null||Testing||diagnostic)return;
        Preferences(x=>{
            x["p4_last_mode"]=main?.IsVisible==true?"main":mini?.Expanded==true?"mini":mini!=null?"dock":"main";
            if(mini?.Expanded==true){x["p4_x"]=(int)mini.Left;x["p4_y"]=(int)mini.Top;}
        });
    }
    internal void EncryptHistory(){
        if(diagnostic||Data is not Profile db)return;
        try{
            db.Transaction(c=>{
                var pending=new List<(string key,byte[] data)>();
                using(var q=Profile.Cmd(c,"SELECT id,kind,model,turns FROM ai_history WHERE typeof(turns)='text'")){
                    using var reader=q.ExecuteReader();
                    while(reader.Read()){
                        var turns=JsonNode.Parse(reader.GetString(3))!.AsArray();
                        var value=new JsonArray(reader.GetString(1),reader.GetString(2),turns);
                        var blob=Studio.Protect(value);
                        if(!JsonNode.DeepEquals(Studio.Unwrap(blob),value))throw new InvalidOperationException();
                        pending.Add((reader.GetString(0),blob));
                    }
                }
                foreach(var row in pending)Profile.Exec(c,"UPDATE ai_history SET kind='',model='',turns=$p0 WHERE id=$p1",row.data,row.key);
            });
        }catch{Message("旧对话加密未完成，已保留原记录。请检查资料库");}
    }
}
internal sealed partial class Mini
{
    // A single in-memory frame, optionally refreshed when foreground and active. Never write pixels to the clipboard or disk.
    void Frost(){
        var p=app.Prefs;
        editor.Background=Color(app.Dark?(p.B("glass",true)?"#EC1F3341":"#FF1F3341"):(p.B("glass",true)?"#EEF5FAFF":"#FFF5FAFF"));
        if(!p.B("desktop")||!p.B("p4_glass_allowed")||!p.B("glass",true)||app.IsCheck)return;
        try{
            var dpi=VisualTreeHelper.GetDpi(this);
            int width=(int)(Width*dpi.DpiScaleX),height=(int)(Height*dpi.DpiScaleY);
            if(width<50||height<50||width*(long)height>4800000)return;
            var point=PointToScreen(new Point(0,0));
            var src=Snip.Capture((int)point.X,(int)point.Y,width,height);
            var small=new TransformedBitmap(src,new ScaleTransform(.1,.1));
            var img=new FormatConvertedBitmap(small,PixelFormats.Bgr32,null,0);
            int w=img.PixelWidth,h=img.PixelHeight;
            byte[] values=new byte[w*h*4],pixels=new byte[values.Length];img.CopyPixels(values,w*4,0);
            double strength=Math.Clamp(p.N("strength",16),0,60)/60d;
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                double dx=2d*x/w-1,dy=2d*y/h-1;
                double distortion=strength*(Math.Pow(dx,6)+Math.Pow(dy,6));
                int sx=Math.Clamp(x-(int)Math.Round(dx*distortion*4),1,w-2),sy=Math.Clamp(y-(int)Math.Round(dy*distortion*4),1,h-2);
                for(int k=0;k<3;k++){
                    int total=0;
                    for(int u=-1;u<=1;u++)for(int v=-1;v<=1;v++)total+=values[((sy+v)*w+sx+u)*4+k];
                    int tone=app.Dark?66-16*k:255-6*k;
                    pixels[(y*w+x)*4+k]=(byte)(tone*.8+total/45d);
                }
            }
            var output=BitmapSource.Create(w,h,96,96,PixelFormats.Bgr32,null,pixels,w*4);output.Freeze();
            editor.Background=new ImageBrush(output){Stretch=Stretch.Fill};
        }catch{ /* Keep the solid tint on unsupported surfaces. */ }
    }
}
internal sealed partial class Studio
{
    void GlassControls(StackPanel panel){
        var bar=Bar(panel);
        void Toggle(string title,string key,bool fallback){
            bar.Children.Add(Button(title+ (app.Prefs.B(key,fallback)&&(key!="desktop"||app.Prefs.B("p4_glass_allowed"))?"  ✓":""),()=>{
                bool enable=key=="desktop"?!app.Prefs.B("p4_glass_allowed")||!app.Prefs.B(key):!app.Prefs.B(key,fallback);
                if(key=="desktop"&&enable&&!Confirm("展开迷你速记时读取该区域一次桌面画面，用于毛玻璃折射。仅在本机内存显示，拖动或收起后清除。"))return;
                app.Preferences(p=>{p[key]=enable;if(key=="desktop"){p["p4_glass_allowed"]=enable;if(enable)p["glass"]=true;else p["p5_live"]=false;}});
                app.RedrawMini();Reload();
            }));
        }
        Toggle("记住模式","p4_remember",true);Toggle("迷你窗置顶","p4_top",true);Toggle("毛玻璃","glass",true);Toggle("展开时桌面折射","desktop",false);
        bar.Children.Add(Button(app.Prefs.B("p5_live")?"关闭实时折射":"实时桌面折射",()=>{
            var enabled=!app.Prefs.B("p5_live");
            if(enabled&&!Confirm("迷你速记处于前台时持续读取窗口下方画面，仅在本机内存生成模糊背景。此时迷你窗会从系统截图和屏幕共享中排除。失焦或收起后停止，减少动效时暂停。开启？"))return;
            app.Preferences(p=>{p["p5_live"]=enabled;if(enabled){p["p4_glass_allowed"]=true;p["desktop"]=true;p["glass"]=true;}});
            app.RedrawMini();Reload();
        }));
        foreach(var (key,name,min,max,d) in new[]{("opacity","迷你窗不透明度",50,100,100),("strength","折射强度",0,60,16)}){
            var row=Bar(panel);var label=Label(name+"   "+app.Prefs.N(key,d));row.Children.Add(label);
            var range=new Slider{Width=245,Minimum=min,Maximum=max,Value=Math.Clamp(app.Prefs.N(key,d),min,max),VerticalAlignment=VerticalAlignment.Center};
            range.ValueChanged+=(_,_)=>label.Text=name+"   "+(int)range.Value;row.Children.Add(range);
            row.Children.Add(Button("应用",()=>{app.Preferences(x=>x[key]=(int)range.Value);app.RedrawMini();}));
        }
    }
}
