using System;
using System.Linq;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Threading.Tasks;
using System.Text.Json.Nodes;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Program
{
    readonly ClipImages imageIndex=new();
    internal string[] Kinds()=>["全部","文字","图片","链接","置顶","邮箱","电话","路径","色值",
        ..History.Rows.Where(x=>x.Pinned).SelectMany(x=>(store.Tags[x.Text] as JsonArray??new()).Select(t=>"置顶 · "+t)).Distinct()];
    internal bool MatchKind(Entry row,string category)=>category switch{
        "全部"=>true,"置顶"=>row.Pinned,"文字"=>row.Kind is "文字" or "邮箱" or "电话" or "路径" or "色值",
        _ when category.StartsWith("置顶 · ")=>row.Pinned&&store.Tags[row.Text] is JsonArray tags&&tags.Any(t=>"置顶 · "+t==category),
        _=>row.Kind==category};
    internal async void MemoryImport(){
        if(Data is not Profile db||diagnostic||maintaining||Busy)return;
        maintaining=true;
        try{
            var result=await Task.Run(()=>Workspace.MigrateAlbum(db));
            if(result.imported>0)desk?.RefreshMemory();
            if(result.missing>0)Message($"旧相册还有 {result.missing} 张图片找不到原件，已保留队列");
        }catch{Message("旧相册导入未完成，剩余项目将保留并在下次启动时重试");}
        finally{maintaining=false;}
    }
}
internal sealed partial class Studio
{
    internal void RefreshMemory(){if(section=="记忆窗格")Reload();}
}
internal partial class WindowView
{
    string more="全部";
    void OtherFilter(object sender,RoutedEventArgs e){
        var menu=new ContextMenu{PlacementTarget=Other};
        foreach(string name in app.Kinds()){
            var item=new MenuItem{Header=name,IsCheckable=true,IsChecked=more==name&&filter==0};
            item.Click+=(_,_)=>{more=name;filter=0;Reload();};menu.Items.Add(item);
        }
        menu.IsOpen=true;
    }
}
internal sealed partial class Mini
{
    void PreviewSelected(){
        if(results?.SelectedItem is not Entry entry)return;
        var w=Dialog("历史预览",460,370);w.Owner=this;var p=Column(w);
        if(app.Data?.Image(entry.Text) is string path)p.Children.Add(new Image{Source=Program.Bitmap(path,500),MaxHeight=220,Stretch=Stretch.Uniform});
        else{var text=Box(entry.Text,205);text.IsReadOnly=true;p.Children.Add(text);}
        var actions=Bar(p);actions.Children.Add(Button("复制",()=>app.Copy(entry.Text),true));actions.Children.Add(Button("收藏",()=>app.Star(entry.Text)));
        actions.Children.Add(Button("返回",w.Close));w.ShowDialog();
    }
}
