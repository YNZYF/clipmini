using System;
using System.Threading;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.IO;
using static Qingyan.UI;
namespace Qingyan;

internal sealed partial class Studio
{
    async void DiagnosePair(JsonObject pair){
        if(app.Busy||app.Syncing||app.Privacy!="sync"||app.Prefs.B("p4_pause_sync")){status.Text="请切换到同步模式并在同步空闲时检查";return;}
        if(!Confirm("只读检查以下服务的版本、解密及合并冲突？不上传记录，不改变同步基线。\n"+pair.S("url")))return;
        using var cancel=new CancellationTokenSource(TimeSpan.FromSeconds(30));
        try{
            app.Busy=true;IsEnabled=false;
            var state=Db.Load("notes","tasks","pages","preview_sync");
            var local=Sync.Journal(state);var previous=state.O("preview_sync");
            if(previous.S("service")!=J.Hash(pair.S("url")+pair.S("encryption")))previous=new();
            var remote=await Sync.Exchange(pair,null,cancel.Token);int rev=remote.N("rev",-1);
            if(rev<previous.N("rev"))throw new InvalidDataException("云端版本回退或版本无效，请检查配对");
            var cloud=rev==0?new JsonObject{["notes"]=new JsonArray(),["tasks"]=new JsonArray()}:Sync.Open(remote.S("payload"),pair);
            var (combined,conflicts)=Sync.Merge(previous.O("base"),local,cloud);
            string Summary(JsonObject d)=>$"记录 {d.A("notes").Count} · 待办 {d.A("tasks").Count} · 页面 {(d["pages"] as JsonArray)?.Count??0}";
            status.Text="只读核对完成，未写入";
            MessageBox.Show($"本机上次确认版本 {previous.N("rev")}，云端版本 {rev}\n本机  {Summary(local)}\n云端  {Summary(cloud)}\n预计冲突 {conflicts} 项 · "+(Sync.SafeForAutomaticApply(local,cloud,combined)?"无单边删除":"有删除需要确认"),"轻延 · 只读同步诊断");
        }catch(Exception ex){status.Text="诊断失败，未更改同步状态";Error(ex);}
        finally{IsEnabled=true;app.Busy=false;}
    }
}
internal sealed partial class Program
{
    internal void ShareReport(Window owner,string title,string text){
        if(string.IsNullOrWhiteSpace(text))return;
        var dialog=Dialog("发送报表",620,530);dialog.Owner=owner;
        var panel=Column(dialog);var editable=Field(panel,"发送前核对内容，可直接修改",text,290);
        panel.Children.Add(Label("转交默认邮件应用后，请自行填写收件人并确认发送。长报表可复制全文后粘贴。"));
        var bar=Bar(panel);
        bar.Children.Add(Button("打开邮件草稿",()=>{
            string url="mailto:?subject="+Uri.EscapeDataString(title)+"&body="+Uri.EscapeDataString(editable.Text.ReplaceLineEndings("\r\n"));
            if(url.Length>1960)throw new InvalidDataException("内容超过邮件链接长度，请使用复制全文或导出文本");
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(url){UseShellExecute=true});
        },true));
        bar.Children.Add(Button("复制全文",()=>Copy(editable.Text)));
        bar.Children.Add(Button("关闭",dialog.Close));dialog.ShowDialog();
    }
}
