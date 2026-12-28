using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    static JsonArray Identity(Item i)=>new(i.Kind switch{"今日记录"=>"记录","待办事项"=>"待办","常用语"=>"常用",_=>i.Kind},
        i.Kind=="剪贴板"?J.Hash(i.Body):i.Row.S("id",i.Row.S("uid")));
    void Relations(Item origin){
        var left=Identity(origin);
        if(left[1]!.ToString()=="")return;
        var w=Dialog("关联内容",610,560);w.Owner=this;var panel=Column(w);
        string old=section,selected=filter;
        Item[] items;
        try{section="全局搜索";filter="全部";items=Rows().Where(i=>!JsonNode.DeepEquals(Identity(i),left)).ToArray();}
        finally{section=old;filter=selected;}
        var input=Field(panel,"搜索目标，已关联项目排在最前");
        var list=new ListBox{Height=298};panel.Children.Add(list);
        var bar=Bar(panel);var d=Db.Load();
        bool Match(JsonNode? pair,JsonArray right,bool notes){
            if(pair is not JsonArray a||a.Count!=2)return false;
            if(notes&&(left[0]!.ToString()!="记录"||right[0]!.ToString()!="记录"))return false;
            JsonNode? x=notes?left[1]:left,y=notes?right[1]:right;
            return JsonNode.DeepEquals(a[0],x)&&JsonNode.DeepEquals(a[1],y)||JsonNode.DeepEquals(a[1],x)&&JsonNode.DeepEquals(a[0],y);
        }
        bool Linked(Item target){
            var right=Identity(target);return d.A("content_links").Any(a=>Match(a,right,false))||d.A("note_links").Any(a=>Match(a,right,true));
        }
        void Fill(){
            var candidates=items.Where(i=>input.Text.Split(' ',StringSplitOptions.RemoveEmptyEntries).All(x=>(i.Kind+i.Body+i.Extra).Contains(x,StringComparison.OrdinalIgnoreCase))).OrderByDescending(Linked).ToArray();
            list.ItemsSource=candidates;list.SelectedIndex=candidates.Length==0?-1:0;
        }
        list.SelectionChanged+=(_,_)=>{
            bar.Children.Clear();if(list.SelectedItem is not Item target)return;
            bool active=Linked(target);
            bar.Children.Add(Button(active?"解除关联":"建立关联",()=>{
                var right=Identity(target);
                Db.Change(["content_links","note_links"],state=>{
                    foreach(var key in new[]{"content_links","note_links"}){
                        var pairs=state.A(key);
                        foreach(var match in pairs.Where(x=>Match(x,right,key=="note_links")).ToArray())pairs.Remove(match);
                    }
                    if(!active)state.A("content_links").Add(new JsonArray(left.DeepClone(),right.DeepClone()));
                });d=Db.Load();Fill();
            },true));
            bar.Children.Add(Button("打开",()=>{w.Close();OpenItem(target);}));
        };
        input.TextChanged+=(_,_)=>Fill();Fill();w.ShowDialog();Reload();
    }
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    struct IconResult{
        public nint icon; public int index;public uint attributes;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)]public string display;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=80)]public string type;
    }
    [DllImport("shell32.dll",CharSet=CharSet.Unicode)]
    static extern nuint SHGetFileInfo(string path,uint attributes,out IconResult value,uint size,uint flags);
    static FrameworkElement FileTile(JsonNode? file){
        var path=file.S("path");var tile=new StackPanel{Orientation=Orientation.Horizontal,ToolTip=path};
        if(Path.IsPathFullyQualified(path)&&path.Length>2&&path[1]==':'&&(Directory.Exists(path)||File.Exists(path))&&
            SHGetFileInfo(path,0,out var result,(uint)Marshal.SizeOf<IconResult>(),0x101)!=0&&result.icon!=0){
            try{
                var image=System.Windows.Interop.Imaging.CreateBitmapSourceFromHIcon(result.icon,Int32Rect.Empty,System.Windows.Media.Imaging.BitmapSizeOptions.FromEmptyOptions());
                image.Freeze();tile.Children.Add(new Image{Width=18,Height=18,Source=image});
            }finally{Native.DestroyIcon(result.icon);}
        }
        tile.Children.Add(Label("  "+file.S("name"),13));return tile;
    }
    void Zone(Window window,StackPanel panel,Profile profile,JsonObject row){
        string id=row.S("id");var links=row.A("links").DeepClone().AsArray();
        panel.Children.Add(Label("拖入本机文件或文件夹，双击打开。",13));
        var list=new ListBox{Height=148};panel.Children.Add(list);window.AllowDrop=true;
        void Paint(int index){
            list.ItemsSource=links.Select(FileTile).ToArray();list.SelectedIndex=Math.Clamp(index,-1,links.Count-1);
        }
        void Persist(JsonArray next,int select){
            var cards=profile.Cards();cards.OfType<JsonObject>().First(x=>x.S("id")==id)["links"]=next.DeepClone();
            J.Replace(profile.Asset("desktop-pins/cards.json"),cards.ToJsonString());links=next;Paint(select);
        }
        void Launch(bool folder){
            if(list.SelectedIndex<0)return;
            var path=links[list.SelectedIndex].S("path");
            if(!Path.IsPathFullyQualified(path)||path.StartsWith(@"\\")||path.Contains(':',StringComparison.Ordinal)&&path.LastIndexOf(':')!=1||!File.Exists(path)&&!Directory.Exists(path))throw new InvalidDataException("本机路径已失效");
            if(folder&&File.Exists(path))path=Path.GetDirectoryName(path)!;
            if(File.Exists(path)&&!Confirm("使用系统默认程序打开？\n"+path))return;
            Process.Start(new ProcessStartInfo(path){UseShellExecute=true});
        }
        void Move(int delta){
            int index=list.SelectedIndex;var next=links.DeepClone().AsArray();
            if(index<0||index+delta<0||index+delta>=next.Count)return;
            var link=next[index];next.RemoveAt(index);if(delta!=0)next.Insert(index+delta,link);
            Persist(next,index+delta);
        }
        DragRows.Setup(list,(a,b)=>{list.SelectedIndex=a;Move(b-a);});
        list.MouseDoubleClick+=(_,_)=>Safe(()=>Launch(false));
        window.Drop+=(_,e)=>Safe(()=>{
            if(e.Data.GetData(DataFormats.FileDrop) is not string[] files)return;
            var next=links.DeepClone().AsArray();
            foreach(var path in files){
                if(next.Count>=100)break;
                if(path.StartsWith(@"\\")||!Path.IsPathFullyQualified(path)||next.Any(x=>string.Equals(x.S("path"),path,StringComparison.OrdinalIgnoreCase)))continue;
                next.Add(new JsonObject{["name"]=Path.GetFileName(path) is {Length:>0} name?name:path,["path"]=path});
            }
            Persist(next,next.Count-1);
        });
        Paint(0);var tools=Bar(panel);
        tools.Children.Add(Button("上移",()=>Move(-1)));tools.Children.Add(Button("下移",()=>Move(1)));tools.Children.Add(Button("移出",()=>Move(0)));
        tools.Children.Add(Button("目录",()=>Launch(true)));tools.Children.Add(Button("复制路径",()=>{if(list.SelectedIndex>=0)app.Copy(links[list.SelectedIndex].S("path"));}));
    }
}
