using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using static Qingyan.UI;
namespace Qingyan;
internal static class DragRows
{
    public static void Setup(ListBox list,Action<int,int> reorder){
        string name="Qingyan.Reorder."+J.Id();
        int src=-1;Point start=default;
        int At(object origin)=>origin is DependencyObject d&&ItemsControl.ContainerFromElement(list,d) is ListBoxItem cell?list.ItemContainerGenerator.IndexFromContainer(cell):-1;
        list.AllowDrop=true;
        list.PreviewMouseLeftButtonDown+=(_,e)=>{src=At(e.OriginalSource);start=e.GetPosition(list);};
        list.MouseMove+=(_,e)=>{
            var delta=e.GetPosition(list)-start;
            if(src<0||e.LeftButton!=MouseButtonState.Pressed||delta.Length<7)return;
            if(Math.Abs(delta.X)>Math.Abs(delta.Y)*1.5)return;
            try{DragDrop.DoDragDrop(list,new DataObject(name,src),DragDropEffects.Move);}
            finally{src=-1;}
        };
        list.DragOver+=(_,e)=>{if(e.Data.GetDataPresent(name)){e.Effects=DragDropEffects.Move;e.Handled=true;}};
        list.Drop+=(_,e)=>{
            int dest=At(e.OriginalSource);
            if(!e.Data.GetDataPresent(name)||src<0||dest<0||src==dest)return;
            e.Handled=true;Safe(()=>reorder(src,dest));
        };
    }
}
internal sealed partial class Studio
{
    string? jump;
    string chosenSpace="全部空间";
    string[] Groups()=>["全部空间","默认空间",..data.O("page_spaces").Select(x=>x.Value?.ToString()??"").Where(x=>x.Length>0).Distinct()];
    string SpaceOf(string id)=>data.O("page_spaces").S(id,"默认空间");
    bool IncludesPage(string id)=>chosenSpace=="全部空间"||chosenSpace==SpaceOf(id);
    string PageFilter(string id)=>id==""?"@default":id;
    bool ScopeMatches(string page)=>IncludesPage(page)&&(scope==""||scope==PageFilter(page));
    void SpaceMenu(Panel bar){
        var menu=Choice(bar,Groups(),chosenSpace);
        chosenSpace=(string)menu.SelectedItem;
        menu.SelectionChanged+=(_,_)=>{if(!loading&&menu.SelectedItem is string name){chosenSpace=name;scope="";Reload();}};
    }
    void Reassign(JsonObject row){
        var w=Dialog("移动页面",420,234);w.Owner=this;var p=Column(w);
        p.Children.Add(Label("页面及其记录仍保留原来的编号。"));
        var dest=Choice(p,Groups().Skip(1).ToArray(),SpaceOf(row.S("id")));
        SaveBar(w,p,()=>Workspace.MovePage(Db,row.S("id"),null,dest.SelectedIndex==0?"":dest.Text));
        w.ShowDialog();Reload();
    }
    void RenameSpace(){
        if(chosenSpace is "全部空间" or "默认空间")throw new InvalidDataException("请选择要重命名的工作空间");
        var w=Dialog("重命名工作空间",420,240);w.Owner=this;var p=Column(w);
        var title=Field(p,"新名称",chosenSpace);
        SaveBar(w,p,()=>{
            var name=title.Text.Trim();if(name==chosenSpace)return;
            if(name.Length is <1 or >24||Groups().Contains(name))throw new InvalidDataException("名称重复或长度不符");
            Db.Change(["page_spaces"],d=>{
                var m=d.O("page_spaces");foreach(string k in m.Where(v=>v.Value?.ToString()==chosenSpace).Select(x=>x.Key).ToArray())m[k]=name;
            });chosenSpace=name;
        });w.ShowDialog();Reload();
    }
    void UndoPage(){
        string kind=section=="今日记录"?"notes":"tasks";
        if(!Db.UndoLog.Undo(Db,kind,scope==""?null:scope=="@default"?"":scope,J.Day(day))){status.Text="此页没有可撤回的编辑";return;}
        app.RefreshAlarms();Reload();status.Text="已撤回最近一次编辑";
    }
    void Reorder(Item source,Item dest){
        if(source.Kind!=dest.Kind)return;
        string id=source.Row.S("id"),target=dest.Row.S("id");
        switch(section){
            case "记忆窗格":
                var order=RowsForMemory().Select(x=>x.Row.S("id")).ToList();int index=order.IndexOf(target);
                if(index<0||!order.Remove(id))return;order.Insert(index,id);app.Preferences(p=>p["memory_order"]=new JsonArray(order.Select(s=>(JsonNode?)s).ToArray()));break;
            case "页面管理":Workspace.MovePage(Db,id,target,null);break;
            case "今日记录":case "待办事项":Workspace.Reorder(Db,section=="今日记录"?"notes":"tasks",id,target);break;
            default:return;
        }
        jump=id;Reload();
    }
    void RowPin(Item row){
        Workspace.Reorder(Db,row.Kind=="今日记录"?"notes":"tasks",row.Row.S("id"),null);jump=row.Row.S("id");Reload();
    }
    List<Item> RowsForMemory(){
        var items=new Dictionary<string,Item>();
        using var db=Db.Connect(read:true);
        using var q=Profile.Cmd(db,"SELECT uid,source,picture,stamp FROM memory_entries ORDER BY rowid DESC");using var rd=q.ExecuteReader();
        while(rd.Read()){
            string id=rd.GetString(0);bool pic=rd.GetBoolean(2);
            items[id]=new("记忆窗格",rd.GetString(1),rd.GetString(3),new JsonObject{["id"]=id},pic?Db.Asset("clipmini-memory/"+id+".bmp"):null);
        }
        return Workspace.Order(items.Keys,app.Prefs["memory_order"],true).Select(id=>items[id]).ToList();
    }
    void Jump(Item item){
        var id=item.Row.S("id",item.Row.S("uid"));
        chosenSpace="全部空间";Go(item.Kind);
        if(item.Kind=="今日记录"&&DateTime.TryParse(item.Row.S("date"),out var date))day=date;
        if(item.Kind is "今日记录" or "待办事项")scope=PageFilter(item.Row.S("page"));
        jump=id==""?item.Body:id;Reload();
    }
    void DateMap(){
        var w=Dialog("记录和待办日历",580,565);w.Owner=this;var p=Column(w);
        var line=Bar(p);DateTime first=new(day.Year,day.Month,1);
        var label=Label("",18);
        var calendar=new System.Windows.Controls.Primitives.UniformGrid{Columns=7};
        void Draw(){
            label.Text=first.ToString("yyyy 年 MM 月");calendar.Children.Clear();
            foreach(char x in "一二三四五六日")calendar.Children.Add(Label("     "+x));
            var start=first.AddDays(-((int)first.DayOfWeek+6)%7);
            var notes=data.A("notes").Where(x=>ScopeMatches(x.S("page"))).ToLookup(x=>x.S("date"));
            var due=data.A("tasks").Where(x=>IncludesPage(x.S("page"))&&x.S("completed")=="").ToLookup(x=>x.S("due"));
            for(int i=0;i<42;i++){
                DateTime target=start.AddDays(i);string key=J.Day(target);
                int n=notes[key].Count(),t=due[key].Count();
                var btn=Button(target.Day+"\n"+(n>0?"●":" ")+(t>0?" ◆":""),()=>{day=target;w.Close();Reload();},target==day);
                btn.Opacity=target.Month==first.Month?1:.48;btn.ToolTip=$"记录 {n} 条，未完成待办 {t} 项";calendar.Children.Add(btn);
            }
        }
        line.Children.Add(Button("上月",()=>{first=first.AddMonths(-1);Draw();}));line.Children.Add(label);
        line.Children.Add(Button("下月",()=>{first=first.AddMonths(1);Draw();}));
        p.Children.Add(Label("● 有记录      ◆ 有到期待办"));p.Children.Add(calendar);Draw();w.ShowDialog();
    }
    readonly Dictionary<string,Window> sheets=new();
    internal void SheetsClose(){foreach(var w in sheets.Values.ToArray())w.Close();}
    void Sheet(JsonObject page){
        string id=page.S("id");bool notes=page.S("kind")=="notes";
        if(sheets.TryGetValue(id,out var previous)){previous.Activate();return;}
        var profile=Db;var w=Dialog(page.S("title"),410,465);w.Topmost=true;
        using(var c=profile.Connect(read:true))using(var q=Profile.Cmd(c,"SELECT x,y,w,h FROM sheet_bounds WHERE page=$p0",id))using(var rd=q.ExecuteReader())if(rd.Read()){
            var area=SystemParameters.WorkArea;w.WindowStartupLocation=WindowStartupLocation.Manual;
            w.Width=Math.Clamp(rd.GetDouble(2),320,1000);w.Height=Math.Clamp(rd.GetDouble(3),240,820);
            w.Left=Math.Clamp(rd.GetDouble(0),area.Left,Math.Max(area.Left,area.Right-w.Width));
            w.Top=Math.Clamp(rd.GetDouble(1),area.Top,Math.Max(area.Top,area.Bottom-w.Height));
        }
        double expanded=w.Height;
        var root=new DockPanel{Margin=new Thickness(12)};w.Content=root;
        var bar=new WrapPanel();DockPanel.SetDock(bar,Dock.Top);root.Children.Add(bar);
        var list=new ListBox{DisplayMemberPath="Body"};root.Children.Add(list);
        var date=new DatePicker{SelectedDate=day,Width=143,Height=32};
        if(notes)bar.Children.Add(date);
        void Load(){
            if(profile!=app.Data){w.Close();return;}
            var d=profile.Load("notes","tasks","row_pins");
            list.ItemsSource=Workspace.Sorted(d,notes?"notes":"tasks").Where(x=>x.S("page")==id&&(!notes||x.S("date")==J.Day(date.SelectedDate??DateTime.Today)))
                .Select(x=>new Item(notes?"今日记录":"待办事项",x.S("completed")==""?x.S("text"):"✓ "+x.S("text"),"",x)).ToArray();
        }
        date.SelectedDateChanged+=(_,_)=>Safe(Load);w.Activated+=(_,_)=>Safe(Load);
        bar.Children.Add(Button("新增",()=>{
            chosenSpace="全部空间";Go(notes?"今日记录":"待办事项");scope=id;day=date.SelectedDate??DateTime.Today;
            Reload();Edit(notes?"notes":"tasks");Load();
        }));
        bar.Children.Add(Button("折叠",()=>{
            if(list.Visibility==Visibility.Visible){expanded=w.Height;list.Visibility=Visibility.Collapsed;w.Height=110;}
            else{w.Height=expanded;list.Visibility=Visibility.Visible;}
        }));
        list.MouseDoubleClick+=(_,_)=>Safe(()=>{if(list.SelectedItem is Item row){Jump(row);OpenItem(row);Load();}});
        w.Closed+=(_,_)=>{
            sheets.Remove(id);
            Safe(()=>profile.Transaction(c=>Profile.Exec(c,"INSERT OR REPLACE INTO sheet_bounds VALUES($p0,$p1,$p2,$p3,$p4)",id,(int)w.Left,(int)w.Top,(int)w.Width,(int)(list.IsVisible?w.Height:w.Height==110?expanded:w.Height))));
        };
        sheets[id]=w;Load();w.Show();
    }
    bool DateMatches(Item i,DateTime from,DateTime until){
        if(from==DateTime.MinValue)return true;
        var dates=new[]{i.Row.S("date"),i.Row.S("due"),i.Row.S("completed"),i.Row.S("created"),i.Extra.Split(' ')[0]};
        if(long.TryParse(i.Row.S("stamp"),out var stamp)&&stamp>0&&stamp<253402300800000)dates[0]=DateTimeOffset.FromUnixTimeMilliseconds(stamp).LocalDateTime.ToString("yyyy-MM-dd");
        return dates.Any(s=>DateTime.TryParse(s,out var dt)&&dt.Date>=from&&dt.Date<=until);
    }
    void ContextActions(ListBox rows){
        Point start=default;Item? swiping=null;
        rows.PreviewMouseLeftButtonDown+=(_,e)=>{
            start=e.GetPosition(rows);
            swiping=(ItemsControl.ContainerFromElement(rows,e.OriginalSource as DependencyObject) as ListBoxItem)?.Content as Item;
        };
        rows.PreviewMouseMove+=(_,e)=>{
            var delta=e.GetPosition(rows)-start;
            if(e.LeftButton!=MouseButtonState.Pressed||Math.Abs(delta.Y)>18||delta.X>12)swiping=null;
            if(swiping==null||delta.X> -54||swiping.Kind is not ("今日记录" or "待办事项"))return;
            var item=swiping;swiping=null;e.Handled=true;Menu(item);
        };
        rows.PreviewMouseRightButtonDown+=(_,e)=>{
            if(ItemsControl.ContainerFromElement(rows,e.OriginalSource as DependencyObject) is not ListBoxItem box||box.Content is not Item row)return;
            Menu(row);e.Handled=true;
        };
        void Menu(Item row){
            rows.SelectedItem=row;var menu=new ContextMenu();
            void Add(string title,Action fn){var item=new MenuItem{Header=title};item.Click+=(_,_)=>Safe(fn);menu.Items.Add(item);}
            Add("打开",()=>OpenItem(row));Add("复制",()=>{if(row.Image!=null)app.CopyImage(row.Image);else app.Copy(row.Body);});
            if(row.Kind is "今日记录" or "待办事项")Add("切换置顶",()=>RowPin(row));
            if(row.Image==null){Add("转为待办",()=>Edit("tasks",seed:row.Body));Add("转为备忘录",()=>Book(true,seed:row.Body));Add("贴桌面",()=>Pin(row.Body));}
            menu.PlacementTarget=rows;menu.IsOpen=true;
        }
    }
}
