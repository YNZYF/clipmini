using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using System.Text.Json.Nodes;
using System.Threading;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    internal static System.Collections.Generic.List<Model> ReadModels(string path){
        if(new FileInfo(path).Length>131072)throw new InvalidDataException("配置文件过大");
        var saved=Unwrap(File.ReadAllBytes(path)).AsObject();
        if(saved.S("format") is not ("clipmini.ai.1" or "clipmini.ai.2"))throw new InvalidDataException("不支持的 AI 配置");
        var loaded=new System.Collections.Generic.List<Model>{new(saved.S("endpoint"),saved.S("model"),saved.S("key"))};
        foreach(var o in saved.A("others").Take(15))loaded.Add(new Model(o![0]!.ToString(),o[1]!.ToString(),o[2]!.ToString()));
        return loaded;
    }
}
internal partial class WindowView
{
    Border? assistant;
    CancellationTokenSource? request;
    internal void EndAssistant(){
        request?.Cancel();
        if(assistant!=null)Shell.Children.Remove(assistant);
        assistant=null;
    }
    internal void InlineAI(string prompt){
        if(app.Data is not Profile profile){app.Desk("资料库");return;}
        EndAssistant();
        string path=Path.Combine(profile.Root,"clipmini-ai.bin");
        var models=File.Exists(path)?Studio.ReadModels(path):new();
        var dock=new DockPanel{Margin=new Thickness(16)};
        var overlay=new Border{CornerRadius=new CornerRadius(18),Background=UI.Color(app.Dark?"#142A3C":"#F5FAFF"),Child=dock,Margin=new Thickness(8)};
        assistant=overlay;Shell.Children.Add(overlay);Panel.SetZIndex(overlay,100);
        var top=new WrapPanel();DockPanel.SetDock(top,Dock.Top);dock.Children.Add(top);
        var choice=new ComboBox{MinWidth=178,MaxWidth=255,Height=34,ItemsSource=models,SelectedIndex=models.Count>0?0:-1};top.Children.Add(choice);
        var bottom=new StackPanel();DockPanel.SetDock(bottom,Dock.Bottom);dock.Children.Add(bottom);
        var info=Label(models.Count==0?"请先在独立助手中添加模型":"仅在确认后发送，沿用本机历史偏好");
        if(app.Dark)info.Foreground=System.Windows.Media.Brushes.White;
        bottom.Children.Add(info);
        var ask=Box(prompt,75);bottom.Children.Add(ask);
        var actions=Bar(bottom);
        var reply=Box("",180);reply.Height=double.NaN;reply.IsReadOnly=true;reply.VerticalAlignment=VerticalAlignment.Stretch;dock.Children.Add(reply);
        var turns=new JsonArray();string id=J.Id();string? file=null;
        top.Children.Add(UI.Button("独立助手",()=>{EndAssistant();app.ToggleAssistant(ask.Text);}));
        top.Children.Add(UI.Button("返回速记",EndAssistant));
        actions.Children.Add(UI.Button("附图",()=>{
            var select=new OpenFileDialog{Filter="图片|*.png;*.jpg;*.jpeg;*.bmp"};
            if(select.ShowDialog(this)==true){file=select.FileName;info.Text="将附带 "+Path.GetFileName(file);}
        }));
        actions.Children.Add(UI.Button("移除",()=>{file=null;info.Text="不含图片";}));
        actions.Children.Add(UI.Button("复制回复",()=>app.Copy(reply.Text)));
        actions.Children.Add(UI.Button("追加草稿",()=>{if(reply.Text!=""){Draft.AppendText((Draft.Text==""?"":"\r\n")+reply.Text);EndAssistant();}}));
        var stop=UI.Button("停止",()=>request?.Cancel());top.Children.Add(stop);
        async void Send(){
            if(request!=null||choice.SelectedItem is not Model model||app.Data!=profile)return;
            if(app.Privacy is not ("sync" or "local")){info.Text="离线模式禁止联网";return;}
            string text=ask.Text.Trim();if(text==""){info.Text="请输入问题";return;}
            if(!Confirm($"发送到 {model.Name} · {model.Url}？\n包含问题、{Math.Min(12,turns.Count)} 条上下文和 {(file==null?0:1)} 张图片，可能产生费用。"))return;
            if(app.Data!=profile||assistant!=overlay||app.Privacy is not ("sync" or "local"))return;
            using var cancel=new CancellationTokenSource(TimeSpan.FromMinutes(2));
            request=cancel;actions.IsEnabled=choice.IsEnabled=ask.IsEnabled=false;
            try{
                string? encoded=null;
                if(file!=null){
                    var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(Program.Bitmap(file)));
                    using var stream=new MemoryStream();png.Save(stream);if(stream.Length>8*1024*1024)throw new InvalidDataException("图片超过 8 MiB");
                    encoded=Convert.ToBase64String(stream.ToArray());
                }
                reply.Clear();info.Text="正在接收…";
                var result=await model.Ask(turns,text,encoded,s=>{reply.AppendText(s);reply.ScrollToEnd();},cancel.Token);
                if(assistant!=overlay||profile!=app.Data||cancel.IsCancellationRequested)return;
                turns.Add(Model.Message("user",text));turns.Add(Model.Message("assistant",result.text));while(turns.Count>60)turns.RemoveAt(0);
                ask.Clear();file=null;info.Text="已完成，可继续追问";
                profile.Transaction(c=>{
                    if(app.Prefs.B("ai_history"))Profile.Exec(c,"INSERT OR REPLACE INTO ai_history VALUES($p0,$p1,'','',$p2)",id,DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss.ffffff"),Studio.Protect(new JsonArray("对话",model.Name,turns.DeepClone())));
                    Profile.Exec(c,"INSERT INTO ai_usage VALUES($p0,$p1,1,$p2,$p3) ON CONFLICT(day,model) DO UPDATE SET calls=calls+1,reported=reported+excluded.reported,tokens=tokens+excluded.tokens",J.Now,model.Name,result.tokens>=0?1:0,Math.Max(0,result.tokens));
                });
            }catch(OperationCanceledException){info.Text="已停止或超时";}
            catch{info.Text="处理未完成，请检查服务、图片或本机存储";}
            finally{request=null;actions.IsEnabled=choice.IsEnabled=ask.IsEnabled=true;}
        }
        actions.Children.Add(UI.Button("确认发送",Send,true));ask.Focus();
    }
}
