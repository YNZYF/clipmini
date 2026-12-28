using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using Path=System.IO.Path;
using System.Windows.Input;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Interop;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed class Snip:Window
{
    internal string? LocalFile;
    [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr h);
    [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr h,IntPtr dc);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);
    [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
    [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc,IntPtr obj);
    [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleBitmap(IntPtr dc,int w,int h);
    [DllImport("gdi32.dll")] static extern bool BitBlt(IntPtr dc,int x,int y,int w,int h,IntPtr src,int sx,int sy,uint op);
    [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr dc);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int w,int height,uint flags);
    readonly Canvas ink=new();
    readonly Rectangle bounds=new(){Stroke=Brushes.DeepSkyBlue,StrokeThickness=2,IsHitTestVisible=false};
    readonly Border toolbar=new(){Background=Brushes.White,CornerRadius=new CornerRadius(11),Padding=new Thickness(7),Visibility=Visibility.Collapsed,Cursor=Cursors.Arrow};
    readonly ComboBox mode;
    readonly BitmapSource screen;
    readonly Program app;
    readonly TextBlock hint=Label("拖动选择区域    ·    Esc 退出");
    Rect selected;
    Point start;bool dragging,moving;
    Shape? current;
    double ScaleX=>screen.PixelWidth/ink.ActualWidth;
    double ScaleY=>screen.PixelHeight/ink.ActualHeight;
    internal static BitmapSource Capture(int x,int y,int w,int h){
        if(w<=0||h<=0||(long)w*h>65000000)throw new InvalidDataException("屏幕分辨率超出范围");
        IntPtr dc=GetDC(0),mem=CreateCompatibleDC(dc),bmp=CreateCompatibleBitmap(dc,w,h),old=SelectObject(mem,bmp);
        try{
            if(!BitBlt(mem,0,0,w,h,dc,x,y,0x40CC0020))throw new InvalidOperationException("未能获取屏幕画面");
            var image=Imaging.CreateBitmapSourceFromHBitmap(bmp,0,Int32Rect.Empty,BitmapSizeOptions.FromEmptyOptions());image.Freeze();return image;
        }finally{SelectObject(mem,old);DeleteObject(bmp);DeleteDC(mem);ReleaseDC(0,dc);}
    }
    internal Snip(Program host,BitmapSource? original=null,bool ocr=false){
        app=host;int x=GetSystemMetrics(76),y=GetSystemMetrics(77),width=GetSystemMetrics(78),height=GetSystemMetrics(79);
        screen=original??Capture(x,y,width,height);
        Title="轻延 · 截图";Topmost=true;WindowStyle=WindowStyle.None;ResizeMode=ResizeMode.NoResize;ShowInTaskbar=false;
        var grid=new Grid{Background=Brushes.Black};Content=grid;
        var container=new Grid();grid.Children.Add(container);
        if(original!=null){
            container.HorizontalAlignment=HorizontalAlignment.Center;container.VerticalAlignment=VerticalAlignment.Center;
            grid.SizeChanged+=(_,_)=>{
                double k=Math.Min(grid.ActualWidth/screen.PixelWidth,grid.ActualHeight/screen.PixelHeight);
                container.Width=k*screen.PixelWidth;container.Height=k*screen.PixelHeight;
            };
        }
        ink.Background=new ImageBrush(screen){Stretch=Stretch.Fill};ink.Cursor=Cursors.Cross;container.Children.Add(ink);
        var overlay=new Canvas{IsHitTestVisible=false};container.Children.Add(overlay);overlay.Children.Add(bounds);
        var tools=new Canvas();grid.Children.Add(tools);tools.Children.Add(toolbar);
        var help=new Border{Padding=new Thickness(14,2,14,2),Background=Brushes.White,CornerRadius=new CornerRadius(12),Child=hint,IsHitTestVisible=false};tools.Children.Add(help);Canvas.SetLeft(help,20);Canvas.SetTop(help,20);
        WrapPanel row=new();toolbar.Child=row;
        var handle=Label(" ⠿ ");handle.Cursor=Cursors.SizeAll;row.Children.Add(handle);
        void Position(double left,double top){
            toolbar.MaxWidth=ActualWidth;toolbar.Measure(new Size(ActualWidth,ActualHeight));
            Canvas.SetLeft(toolbar,Math.Clamp(left,0,Math.Max(0,ActualWidth-toolbar.DesiredSize.Width)));
            Canvas.SetTop(toolbar,Math.Clamp(top,0,Math.Max(0,ActualHeight-toolbar.DesiredSize.Height)));
        }
        handle.MouseLeftButtonDown+=(_,e)=>{moving=true;start=e.GetPosition(toolbar);handle.CaptureMouse();};
        handle.MouseMove+=(_,e)=>{if(moving){var p=e.GetPosition(tools);Position(p.X-start.X,p.Y-start.Y);}};
        handle.MouseLeftButtonUp+=(_,_)=>{moving=false;handle.ReleaseMouseCapture();};
        mode=Choice(row,["矩形","圆形","箭头","画笔","文字","马赛克"],"矩形");
        void Tool(string title,Action fn,bool primary=false)=>row.Children.Add(Button(title,fn,primary));
        Tool("撤回",Undo);Tool("重选",Reset);Tool("保存",Save);
        Tool("收藏",()=>{var file=app.SaveBitmap(Result());new Work(app.Data!).Collect(file);Close();});
        Tool("贴图",()=>{app.ImageCard(Result());Close();});
        Tool("本机提字",()=>{string name=app.SaveBitmap(Result());LocalFile=app.Data!.Image(name);Close();});
        Tool("AI 提字",()=>{string name=app.SaveBitmap(Result());AIFile=app.Data!.Image(name);Close();});
        Tool("复制",()=>{app.CopyBitmap(Result());Close();},true);Tool("×",Close);
        SourceInitialized+=(_,_)=>SetWindowPos(new WindowInteropHelper(this).Handle,-1,x,y,width,height,0x40);
        ink.MouseLeftButtonDown+=(_,e)=>{
            if(e.OriginalSource is TextBox)return;
            start=e.GetPosition(ink);help.Visibility=Visibility.Collapsed;
            if(!selected.IsEmpty&&selected.Width>=2&&!selected.Contains(start))return;
            if(selected.Width>=2&&mode.SelectedIndex==4){
                var text=new TextBox{Background=Brushes.Transparent,BorderThickness=new Thickness(0),FontSize=21,FontWeight=FontWeights.Bold,Foreground=Brushes.OrangeRed,AcceptsReturn=true,MinWidth=20,MaxWidth=Math.Max(20,selected.Right-start.X)};
                Place(text,start.X,start.Y);text.Focus();e.Handled=true;return;
            }
            dragging=true;ink.CaptureMouse();
            if(selected.Width>=2){
                current=mode.SelectedIndex switch{0=>new Rectangle(),1=>new Ellipse(),2=>new Polyline(),3=>new Polyline(),_=>new Rectangle()};
                current.Stroke=Brushes.OrangeRed;current.StrokeThickness=3;current.IsHitTestVisible=false;ink.Children.Add(current);
                if(current is Polyline line)line.Points.Add(start);
            }
        };
        ink.MouseMove+=(_,e)=>{if(dragging)Draw(e.GetPosition(ink));};
        ink.MouseLeftButtonUp+=(_,e)=>{
            if(!dragging)return;dragging=false;ink.ReleaseMouseCapture();
            Safe(()=>{
                var rect=Draw(e.GetPosition(ink));
                if(current==null){
                    if(rect.Width<3||rect.Height<3){Reset();return;}
                    selected=rect;toolbar.Visibility=Visibility.Visible;var point=ink.TranslatePoint(rect.BottomLeft,tools);
                    if(ocr){string name=app.SaveBitmap(Result());AIFile=app.Data!.Image(name);Close();return;}
                    Position(point.X,point.Y+68<ActualHeight?point.Y+5:point.Y-63);
                }else if(mode.SelectedIndex==5){
                    if(rect.Width<2||rect.Height<2)ink.Children.Remove(current);
                    else{
                        var crop=new CroppedBitmap(screen,Pixels(rect));
                        var pixel=new TransformedBitmap(crop,new ScaleTransform(1.0/Math.Min(13,crop.PixelWidth),1.0/Math.Min(13,crop.PixelHeight)));
                        var image=new Image{Source=pixel,Width=rect.Width,Height=rect.Height,Stretch=Stretch.Fill,IsHitTestVisible=false};
                        RenderOptions.SetBitmapScalingMode(image,BitmapScalingMode.NearestNeighbor);
                        ink.Children.Remove(current);Place(image,rect.X,rect.Y);
                    }
                }
                current=null;
            });
        };
        PreviewKeyDown+=(_,e)=>{
            if(e.Key==Key.Escape)Close();
            if(e.Key==Key.Z&&Keyboard.Modifiers==ModifierKeys.Control&&Keyboard.FocusedElement is not TextBox)Undo();
        };
        MouseRightButtonUp+=(_,_)=>{if(selected.Width>0)Reset();else Close();};
    }
    internal static void VerifyEditor(Program host){
        var image=BitmapSource.Create(320,180,96,96,PixelFormats.Bgra32,null,new byte[320*180*4],1280);
        var view=new Snip(host,image);
        try{
            view.Show();view.UpdateLayout();
            if(view.ink.ActualWidth<10||view.mode.Items.Count!=6)throw new InvalidDataException("截图布局异常");
            view.start=new Point(0,0);
            view.selected=view.Draw(new Point(view.ink.ActualWidth/2,view.ink.ActualHeight/2));
            view.Place(new Rectangle{Width=24,Height=22,Fill=Brushes.Red},4,4);
            view.Place(new TextBox{Text="标注"},30,20);
            var crop=view.Result();
            if(crop.PixelWidth!=160||crop.PixelHeight!=90)throw new InvalidDataException("裁剪尺寸异常");
            view.Undo();
            if(view.ink.Children.Count!=1)throw new InvalidDataException("标注撤回异常");
            view.Reset();
            if(view.ink.Children.Count!=0||view.selected.Width!=0)throw new InvalidDataException("重选异常");
        }finally{view.Close();}
    }
    internal string? AIFile;
    void Place(UIElement e,double x,double y){Canvas.SetLeft(e,x);Canvas.SetTop(e,y);ink.Children.Add(e);}
    void Undo(){if(!dragging&&ink.Children.Count>0)ink.Children.RemoveAt(ink.Children.Count-1);}
    void Reset(){ink.Children.Clear();selected=new();bounds.Width=bounds.Height=0;toolbar.Visibility=Visibility.Collapsed;current=null;}
    Rect Draw(Point end){
        end.X=Math.Clamp(end.X,0,ink.ActualWidth);end.Y=Math.Clamp(end.Y,0,ink.ActualHeight);
        var rect=new Rect(start,end);
        if(current is Polyline line){
            if(mode.SelectedIndex==3)line.Points.Add(end);
            else{
                Vector v=start-end;if(v.Length>0.01){v.Normalize();Vector tangent=new(-v.Y,v.X);line.Points=new PointCollection{start,end,end+v*14+tangent*7,end,end+v*14-tangent*7};}
            }
        }else{
            var shape=current??bounds;Canvas.SetLeft(shape,rect.Left);Canvas.SetTop(shape,rect.Top);shape.Width=rect.Width;shape.Height=rect.Height;
        }
        return rect;
    }
    Int32Rect Pixels(Rect r){
        int x=Math.Clamp((int)(r.X*ScaleX),0,screen.PixelWidth-1),y=Math.Clamp((int)(r.Y*ScaleY),0,screen.PixelHeight-1);
        return new Int32Rect(x,y,Math.Clamp((int)Math.Round(r.Width*ScaleX),1,screen.PixelWidth-x),Math.Clamp((int)Math.Round(r.Height*ScaleY),1,screen.PixelHeight-y));
    }
    BitmapSource Result(){
        var region=Pixels(selected);
        if(ink.Children.Count==0)return new CroppedBitmap(screen,region);
        Keyboard.ClearFocus();ink.UpdateLayout();
        var bmp=new RenderTargetBitmap(screen.PixelWidth,screen.PixelHeight,96*ScaleX,96*ScaleY,PixelFormats.Pbgra32);bmp.Render(ink);
        return new CroppedBitmap(bmp,region);
    }
    void Save(){
        var dlg=new SaveFileDialog{Filter="PNG|*.png",FileName="轻延-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".png"};
        if(dlg.ShowDialog(this)!=true)return;
        var encoder=new PngBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(Result()));
        string tmp=dlg.FileName+"."+J.Id()+".tmp";
        try{using(var dst=new FileStream(tmp,FileMode.CreateNew))encoder.Save(dst);File.Move(tmp,dlg.FileName,true);}
        finally{if(File.Exists(tmp))File.Delete(tmp);}
        Close();
    }
}
internal sealed partial class Program
{
    bool snipping;
    internal void CopyBitmap(BitmapSource image){
        Clipboard.SetImage(image);selfSequence=Native.GetClipboardSequenceNumber();++captureTicket;SaveBitmap(image);
    }
    internal async void CaptureScreen(string? existing=null,bool ocr=false){
        if(snipping||Busy||EditingSecret||ending||!Dispatcher.CheckAccess())return;
        if(Data==null){Desk();return;}
        if(Windows.OfType<Window>().Any(w=>w.IsVisible&&w.Owner!=null))return;
        snipping=true;CloseQuick();
        var hidden=Windows.OfType<Window>().Where(w=>w.IsVisible&&w.WindowState!=WindowState.Minimized).ToArray();
        string? ask=null,local=null;
        try{
            foreach(var win in hidden)win.Hide();
            await Task.Delay(160);
            if(!ending){var clip=new Snip(this,existing==null?null:Bitmap(existing),ocr);clip.ShowDialog();ask=clip.AIFile;local=clip.LocalFile;}
        }catch(Exception ex){Error(ex);}
        finally{
            snipping=false;
            if(!ending)foreach(var win in hidden)if(Windows.OfType<Window>().Contains(win))win.Show();
        }
        if(local!=null)LocalText(local);
        if(ask!=null){Desk("同步与 AI");Safe(()=>desk!.AskImage(ask));}
    }
    internal void ImageCard(BitmapSource bitmap){
        var db=Data!;var list=db.Cards();if(list.Count>=20)throw new InvalidDataException("贴签最多 20 个");
        string id=J.Id();var path=db.Asset("desktop-pins/"+id+".png");Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
        var enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(bitmap));
        using(var f=new FileStream(path,FileMode.CreateNew))enc.Save(f);
        var row=new System.Text.Json.Nodes.JsonObject{["kind"]="image",["id"]=id,["task"]="",["text"]="",["x"]=125,["y"]=100,["w"]=400,["h"]=360,["top"]=true};
        list.Add(row);J.Replace(db.Asset("desktop-pins/cards.json"),list.ToJsonString());
        if(desk==null){desk=new Studio(this);desk.Closed+=(_,_)=>desk=null;desk.Show();desk.Go("桌面贴签");}
        desk.OpenImage(row);
    }
}
internal sealed partial class Studio
{
    internal void AskImage(string path)=>Chat("",path);
    internal void OpenImage(System.Text.Json.Nodes.JsonObject row)=>ShowCard(row);
}
