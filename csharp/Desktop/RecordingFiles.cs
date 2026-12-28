using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Threading.Tasks;
using System.Globalization;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class RecordingPanel{
    static string Unique(string file){
        if(!File.Exists(file))return file;
        string stem=Path.Combine(Path.GetDirectoryName(file)!,Path.GetFileNameWithoutExtension(file));
        for(int i=2;i<100000;i++){var p=stem+" ("+i+")"+Path.GetExtension(file);if(!File.Exists(p))return p;}
        throw new IOException();
    }
    string FF(){
        var exe=Get("ff");
        if(!Path.IsPathFullyQualified(exe)||new Uri(exe).IsUnc||!File.Exists(exe)||!string.Equals(Path.GetFileName(exe),"ffmpeg.exe",StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("请在「保存与处理」选择本机可信的 ffmpeg.exe");
        return exe;
    }
    bool converting;
    async Task<string> ProcessVideo(string file,string kind,double from=0,double? end=null){
        if(converting)throw new InvalidOperationException("已有转换正在运行");
        var ps=new ProcessStartInfo(FF()){CreateNoWindow=true,UseShellExecute=false,RedirectStandardError=true};
        string target=Unique(Path.ChangeExtension(file,kind=="clip"?"trim.mp4":kind));
        string output=Path.Combine(Path.GetDirectoryName(file)!,"QY-"+J.Id()+".tmp"+Path.GetExtension(target));
        string palette=output+".png";
        async Task Run(params string[] args){
            ps.ArgumentList.Clear();
            foreach(var a in new[]{"-nostdin","-v","error","-n"}.Concat(args))ps.ArgumentList.Add(a);
            using var p=Process.Start(ps)??throw new InvalidDataException("FFmpeg 启动失败");
            var log=p.StandardError.ReadToEndAsync();
            await p.WaitForExitAsync();await log;
            if(p.ExitCode!=0)throw new InvalidDataException("转换失败，请检查编码支持与磁盘空间");
        }
        converting=true;IsEnabled=false;info.Text="正在本机处理视频…";
        try{
            if(kind=="gif"){
                int fps=new[]{8,12,15,24}[Int("gifrate")],width=new[]{480,720,960,1280}[Int("gifwidth")],colors=new[]{64,128,256}[Int("palette")];
                string scale=$"fps={fps},scale=min(iw\\,{width}):-2:flags=lanczos";
                await Run("-i",file,"-vf",scale+",palettegen=max_colors="+colors,"-frames:v","1",palette);
                await Run("-i",file,"-i",palette,"-filter_complex","[0:v]"+scale+"[v];[v][1:v]paletteuse=dither=sierra2_4a","-loop","0",output);
            }else if(kind=="clip"){
                if(!end.HasValue||end<=from)throw new InvalidDataException("结束时间需要晚于开始时间");
                await Run("-ss",from.ToString(CultureInfo.InvariantCulture),"-i",file,"-t",(end.Value-from).ToString(CultureInfo.InvariantCulture),"-c:v","libx264","-crf","18","-c:a","aac","-movflags","+faststart",output);
            }else await Run("-i",file,"-c","copy",output);
            if(new FileInfo(output).Length<64)throw new InvalidDataException("输出文件过小");
            File.Move(output,target);return target;
        }finally{converting=false;IsEnabled=true;File.Delete(palette);File.Delete(output);}
    }
    string Timeline=>Path.Combine(Vault.Folder,"recording-times.json");
    System.Collections.Generic.Dictionary<string,string> ReadTimes(){
        try{return System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string,string>>(File.ReadAllText(Timeline))??new();}catch{return new();}
    }
    void RememberFile(string path,string length){
        var times=ReadTimes();times[J.Hash(path)]=length;
        J.Replace(Timeline,System.Text.Json.JsonSerializer.Serialize(times.TakeLast(200).ToDictionary(x=>x.Key,x=>x.Value)));
    }
    void Complete(string path){
        var w=Dialog("录制完成",530,285);w.Owner=this;
        var p=Column(w);p.Children.Add(Label("已保存   ·   "+duration,18));p.Children.Add(Label(path));
        var controls=Bar(p);
        controls.Children.Add(Button("播放",()=>Open(path),true));controls.Children.Add(Button("文件夹",()=>Open(Path.GetDirectoryName(path)!)));
        controls.Children.Add(Button("复制路径",()=>app.Copy(path)));
        controls.Children.Add(Button("删除重录",()=>{if(Confirm("永久删除刚才的录制并重新开始？")){File.Delete(path);w.DialogResult=true;}}));
        if(w.ShowDialog()==true)Dispatcher.BeginInvoke(new Action(()=>_=Begin()));
    }
    async void Export(string file,string kind){
        try{
            Save();double from=0,to=0;
            if(kind=="clip"){
                var dialog=Dialog("裁剪另存",530,500);dialog.Owner=this;var panel=Column(dialog);
                var media=new MediaElement{Source=new Uri(file),LoadedBehavior=MediaState.Manual,Height=225};panel.Children.Add(media);
                var marker=Label("正在打开视频");panel.Children.Add(marker);
                var a=new Slider{IsEnabled=false};var b=new Slider{IsEnabled=false};panel.Children.Add(a);panel.Children.Add(b);
                media.MediaOpened+=(_,_)=>{if(media.NaturalDuration.HasTimeSpan){media.Pause();a.Maximum=b.Maximum=b.Value=media.NaturalDuration.TimeSpan.TotalSeconds;b.Value=b.Maximum;a.IsEnabled=b.IsEnabled=true;}};
                media.MediaFailed+=(_,_)=>marker.Text="本机无法解码此文件";
                foreach(var s in new[]{a,b})s.ValueChanged+=(_,_)=>{media.Position=TimeSpan.FromSeconds(s.Value);marker.Text=$"起点 {a.Value:F2} 秒   →   终点 {b.Value:F2} 秒";};
                panel.Children.Add(Button("另存片段",()=>{if(b.Value>a.Value&&b.IsEnabled)dialog.DialogResult=true;},true));
                dialog.Loaded+=(_,_)=>media.Play();dialog.Closed+=(_,_)=>media.Close();
                if(dialog.ShowDialog()!=true)return;from=a.Value;to=b.Value;
            }
            var next=await ProcessVideo(file,kind,from,to);
            info.Text="已另存  "+Path.GetFileName(next);RefreshFiles();
        }catch(Exception e){info.Text=e.Message;}
    }
    void RefreshFiles(){
        recent.Children.Clear();
        recent.Children.Add(Label("当前保存目录   ·   最近 50 个视频及动图",16));
        recent.Children.Add(Label("意外退出后，可尝试播放 .partial.mp4，使用「恢复」另存已完成的片段。"));
        try{
            if(!Directory.Exists(Folder))return;
            var times=ReadTimes();
            foreach(var f in new DirectoryInfo(Folder).EnumerateFiles().Where(x=>x.Extension.ToLowerInvariant() is ".mp4" or ".gif" or ".mkv").OrderByDescending(f=>f.LastWriteTimeUtc).Take(50)){
                var path=f.FullName;times.TryGetValue(J.Hash(path),out var length);
                recent.Children.Add(Label($"{f.Name}   {length}   ·   {f.Length/1048576d:F1} MB    {f.LastWriteTime:g}"));
                var line=Bar(recent);line.Children.Add(Button("打开",()=>Open(path)));line.Children.Add(Button("路径",()=>app.Copy(path)));
                if(f.Extension!=".gif"){
                    line.Children.Add(Button("裁剪",()=>Export(path,"clip")));line.Children.Add(Button("转 GIF",()=>Export(path,"gif")));
                    if(path.EndsWith(".partial.mp4"))line.Children.Add(Button("恢复",()=>Export(path,"mp4")));
                }
                line.Children.Add(Button("删除",()=>{if(Confirm("永久删除这个文件？\n"+path)){File.Delete(path);RefreshFiles();}}));
            }
        }catch(Exception){recent.Children.Add(Label("目录暂时不可读，请更换保存位置"));}
    }
}
