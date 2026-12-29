using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class RecordingPanel{
    readonly Program app;
    readonly Dictionary<string,string> cfg=new();
    readonly List<Action> reads=new();
    readonly TextBlock info=Label("正在检测本机设备…"),area=Label("尚未选择区域");
    readonly StackPanel recent=new();
    readonly Button start;
    bool ready,active,closing;
    readonly string config=Path.Combine(Vault.Folder,"recording-v1.json");
    string Get(string key,string fallback="")=>cfg.GetValueOrDefault(key,fallback);
    int Int(string key)=>int.TryParse(Get(key),out var i)?i:0;
    string Id(string key){
        int i=pickers[key].SelectedIndex;
        return i<0||i>=devices[key].Count?"":devices[key][i].id;
    }
    string Videos=>Environment.GetFolderPath(Environment.SpecialFolder.MyVideos);
    string Folder=>Get("folder",Path.Combine(Videos,"轻延录屏"));
    public RecordingPanel(Program host){
        app=host;
        if(!app.IsCheck&&File.Exists(config)){
            try{cfg=JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(config))??new();}
            catch(JsonException){File.Copy(config,config+"."+J.Id()+".bak");}
        }
        cfg.Remove("WINDOW");
        Title="轻延   /   录屏";Width=685;Height=Math.Min(780,SystemParameters.WorkArea.Height);MinWidth=480;MinHeight=440;
        FontFamily=new FontFamily("Microsoft YaHei UI");WindowStartupLocation=WindowStartupLocation.CenterScreen;
        var tint=host.Theme switch{"敦煌"=>"#FFE4BA","杏茶"=>"#FFF2DC","暮紫"=>"#EAE6FB","松烟"=>"#DEF3E9",_=>"#E0EFFF"};
        Background=new LinearGradientBrush(Color(tint).Color,Colors.White,70);
        var root=new DockPanel{Margin=new Thickness(18)};
        Content=root;
        var header=new DockPanel{Margin=new Thickness(3,0,0,13)};
        var heading=Label("录屏",22);header.Children.Add(heading);
        var tagline=Label("本机录制   /   H.264   ·   画面与音频",13);tagline.HorizontalAlignment=HorizontalAlignment.Right;header.Children.Add(tagline);
        DockPanel.SetDock(header,Dock.Top);root.Children.Add(header);
        if(app.Dark){
            Background=new LinearGradientBrush(Color("#172636").Color,Color("#2E3D51").Color,70);
            heading.Foreground=tagline.Foreground=info.Foreground=Brushes.White;
        }
        var foot=new StackPanel();DockPanel.SetDock(foot,Dock.Bottom);root.Children.Add(foot);
        foot.Children.Add(info);
        var actions=Bar(foot);
        start=Button("●   开始录制",()=>_ = Begin(),true);start.IsEnabled=false;
        actions.Children.Add(start);actions.Children.Add(Button("保存设置",()=>{Save();info.Text="录屏设置已保存";}));
        actions.Children.Add(Button("快捷键",()=>app.RecordKeys(this)));
        actions.Children.Add(Button("打开目录",()=>{Save();Directory.CreateDirectory(Folder);Open(Folder);}));
        var tabs=new TabControl{Background=Brushes.White,BorderThickness=new Thickness(0),Padding=new Thickness(10)};
        root.Children.Add(tabs);
        StackPanel Page(string name,StackPanel? content=null){
            var panel=content??new StackPanel();
            tabs.Items.Add(new TabItem{Header="   "+name+"   ",Padding=new Thickness(10),Content=new ScrollViewer{Content=panel,VerticalScrollBarVisibility=ScrollBarVisibility.Auto}});
            return panel;
        }
        ComboBox Option(Panel owner,string title,string key,string[] names,int initial=0){
            owner.Children.Add(Label(title));int index=Math.Clamp(int.TryParse(Get(key),out int i)?i:initial,0,names.Length-1);
            var box=Choice(owner,names,names[index]);reads.Add(()=>cfg[key]=box.SelectedIndex.ToString());return box;
        }
        void Toggle(Panel owner,string title,string key,bool value=false){
            var check=new CheckBox{Content=title,IsChecked=Get(key,value?"1":"0")=="1",Margin=new Thickness(3,9,16,8),Foreground=Ink};
            owner.Children.Add(check);reads.Add(()=>cfg[key]=check.IsChecked==true?"1":"0");
        }
        void Device(Panel owner,string title,string key,string first){
            owner.Children.Add(Label(title));devices[key]=new(){(first,"")};var b=Choice(owner,[first],first);pickers[key]=b;
            reads.Add(()=>{if(ready)cfg[key]=Id(key);});
        }
        void Input(Panel owner,string title,string key,string fallback){
            var field=Field(owner,title,Get(key,fallback));reads.Add(()=>cfg[key]=field.Text.Trim());
        }
        var p=Page("录制");
        p.Children.Add(Label("选择录制范围",19));
        var mode=Option(p,"录制模式","mode",["全屏","框选区域","指定窗口","GIF 动图 · 区域"]);
        Device(p,"显示器","DISPLAY","所有显示器");
        Device(p,"窗口  ·  窗口移动时跟随","WINDOW","选择窗口");
        p.Children.Add(Button("刷新窗口与设备",async()=>{
            if(!ready)return;
            ready=start.IsEnabled=false;
            foreach(var list in devices.Values)list.RemoveRange(1,list.Count-1);
            await Discover();
        }));
        var strip=Bar(p);
        strip.Children.Add(Button("框选区域",()=>{if(Id("DISPLAY")=="")throw new InvalidDataException("请先选一块显示器");if(mode.SelectedIndex!=3)mode.SelectedIndex=1;Region();}));
        if(Int("width")>0)area.Text=$"{Int("width")} × {Int("height")} px";
        strip.Children.Add(area);
        var row=Bar(p);
        Option(row,"帧率 ","rate",["15 fps","24 fps","30 fps","60 fps"],2);
        Option(row,"画质 ","level",["流畅","均衡","高清","原画 · 高码率"],1);
        Option(row,"尺寸 ","size",["原尺寸","1080p","720p"]);
        Option(p,"编码器  ·  H.264 / AAC","encoder",["硬件优先 · 系统自动选择","软件编码 · Media Foundation"]);
        Option(p,"屏幕捕获方式  ·  窗口始终使用 Windows Graphics Capture","api",["Windows Graphics Capture","DXGI 桌面复制"]);
        var marks=Bar(p);
        Toggle(marks,"倒计时 3 秒","count",true);Toggle(marks,"显示光标","cursor",true);Toggle(marks,"点击高亮","click",true);
        Toggle(marks,"区域边框","border",true);
        p.Children.Add(Label("系统可能显示黄色捕获边框。录制前请关闭敏感内容。暂停、停止和取消可在托盘或热键中操作。"));
        var sound=Page("声音与画面");
        foreach(var k in new[]{"SYS","MIC"}){
            var name=k=="SYS"?"系统声音":"麦克风";Toggle(sound,"录制"+name,k.ToLowerInvariant(),k=="SYS");
            Device(sound,name+"设备",k,"系统默认");
            var field=k=="SYS"?"sv":"mv";
            var slider=new Slider{Minimum=0,Maximum=100,Value=cfg.ContainsKey(field)?Int(field):100,TickFrequency=10,Margin=new Thickness(4,8,6,12)};
            sound.Children.Add(slider);reads.Add(()=>cfg[field]=((int)slider.Value).ToString());
        }
        Toggle(sound,"放大光标 · 单屏或区域使用演示箭头","large");
        Toggle(sound,"显示常用 Ctrl 快捷键 · A / C / V / X / S / Z / Y / P / F","keys");
        Device(sound,"摄像头  ·  右下角小窗","CAM","关闭摄像头");
        Option(sound,"点击提示大小","ring",["小","中","大"],1);
        sound.Children.Add(Label("左键蓝色，右键橙色。音频混合为一条 AAC 音轨。录制中可分别静音，GIF 不含声音。"));
        var files=Page("保存与处理");
        var folder=Field(files,"保存目录",Folder);reads.Add(()=>cfg["folder"]=folder.Text.Trim());
        files.Children.Add(Button("选择目录",()=>{var d=new OpenFolderDialog();if(d.ShowDialog(this)==true)folder.Text=d.FolderName;}));
        Input(files,"文件名  ·  {时间}、{窗口}","template","轻延-{时间}-{窗口}");
        Toggle(files,"有声录制也使用分片保护（优先异常恢复）","audioFragments");
        files.Children.Add(Label("有声录制默认优先保持音画时间戳，需要正常结束才能保存。分片模式在掉帧时可能不同步。无声录制始终使用分片。"));
        Toggle(files,"完成后复制路径","copy",true);
        Option(files,"保存格式","format",["MP4 · 本机编码","MKV · 需要 FFmpeg"]);
        var ff=Field(files,"本机 FFmpeg 路径  ·  GIF、MKV 与裁剪使用",Get("ff"));
        reads.Add(()=>cfg["ff"]=ff.Text.Trim());
        files.Children.Add(Button("选择可信的 ffmpeg.exe",()=>{var d=new OpenFileDialog{Filter="FFmpeg|ffmpeg.exe"};if(d.ShowDialog(this)==true)ff.Text=d.FileName;}));
        files.Children.Add(Button("查找系统已安装的 FFmpeg",()=>{
            foreach(var item in (Environment.GetEnvironmentVariable("PATH")??"").Split(';',StringSplitOptions.TrimEntries|StringSplitOptions.RemoveEmptyEntries)){
                var dir=item.Trim('"');
                if(!Path.IsPathFullyQualified(dir)||dir.StartsWith(@"\")||dir.StartsWith("/"))continue;
                var local=Path.Combine(dir,"ffmpeg.exe");
                if(!File.Exists(local))continue;
                if(Confirm("请核实此路径来自可信的安装。使用以下程序处理视频？\n"+local)){ff.Text=local;return;}
            }
            info.Text="未选中 FFmpeg。仍可使用 MP4 录制。";
        }));
        var gif=Bar(files);Option(gif,"GIF 帧率","gifrate",["8","12","15","24"],1);Option(gif,"最大宽度","gifwidth",["480","720","960","1280"],1);
        Option(files,"GIF 调色板","palette",["64 色","128 色","256 色"],2);
        Page("历史与恢复",recent);
        Loaded+=async(_,_)=>{if(app.IsCheck||ready)return;RefreshFiles();await Discover();if(!closing&&auto&&ready&&!active)_=Begin();};
        Closing+=(_,e)=>{if(active||converting){e.Cancel=true;return;}closing=true;};
    }
    bool auto;
    void Save(){
        foreach(var read in reads)read();
        if(string.IsNullOrWhiteSpace(Folder)||!Path.IsPathFullyQualified(Folder)||new Uri(Folder).IsUnc)throw new InvalidDataException("请选择本机完整路径");
        cfg.Remove("WINDOW");
        J.Replace(config,JsonSerializer.Serialize(cfg));
        RefreshFiles();
    }
    internal void Command(int id){
        if(active){
            if(id==15)Pause();else if(id==16)Stop(false);else if(id==17)Stop(true);else if(bar?.IsVisible==true)bar.Activate();
            return;
        }
        if(id>14||converting||!IsEnabled)return;
        auto=id==14;
        if(!IsVisible)Show();Activate();
        if(!closing&&auto&&ready&&!active)_=Begin();
    }
    internal bool InUse=>active||converting;
    static void Open(string file)=>Process.Start(new ProcessStartInfo(file){UseShellExecute=true});
}
