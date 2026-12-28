using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    sealed record Item(string Kind,string Body,string Extra,JsonObject Row,string? Image=null){
        public override string ToString(){
            string text=Body.Length>118?Body[..118]+"…":Body;
            return Kind+"    ·    "+(Extra.Length>80?Extra[..80]+"…":Extra)+"\n"+text.ReplaceLineEndings(" ");
        }
    }
    IEnumerable<Item> Rows(){
        bool Show(string k)=>section==k||section=="全局搜索";
        string Title(JsonNode r)=>Work.Find(data,"pages",r.S("page")).S("title");
        if(Show("今日记录"))foreach(var r in Workspace.Sorted(data,"notes")){
            if(section=="今日记录"&&(r.S("date")!=J.Day(day)||!ScopeMatches(r.S("page"))))continue;
            yield return new("今日记录",r.S("text"),r.S("date")+"  "+r.S("time")+"   "+Title(r)+"  "+Work.Text(r.A("tags")),r);
        }
        if(Show("待办事项"))foreach(var r in Workspace.Sorted(data,"tasks")){
            var opt=data.O("task_options").O(r.S("id"));string due=r.S("due");bool done=r.S("completed")!="";
            bool overdue=due!=""&&!done&&string.CompareOrdinal(due+"T"+(opt.S("reminder")!=""?opt.S("reminder"):"23:59:59"),DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"))<0;
            if(section=="待办事项"&&(!ScopeMatches(r.S("page"))||!(filter switch{
                "未完成"=>!done,"今天"=>!done&&due==J.Now,"未来 7 天"=>!done&&string.CompareOrdinal(due,J.Now)>0&&string.CompareOrdinal(due,J.Day(DateTime.Today.AddDays(7)))<=0,
                "未排期"=>!done&&due=="","逾期"=>overdue,"已完成"=>done,"高优先级"=>!done&&opt.S("priority")=="高",_=>true})))continue;
            var tasks=opt.A("checklist");
            yield return new("待办事项",r.S("text"),(done?"✓ 已完成  ":overdue?"逾期  ":"")+due+" "+opt.S("reminder")+"  "+opt.S("priority","普通")+"  "+Title(r)+(tasks.Count==0?"":$"   {tasks.Count(x=>x.B("done"))}/{tasks.Count}  "+string.Join(" ",tasks.Select(x=>x.S("text")))),r);
        }
        if(Show("常用语"))foreach(var r in data.A("snippets").OfType<JsonObject>())yield return new("常用语",r.S("text"),r.S("group")+"  "+r.S("title"),r);
        if(section=="页面管理")foreach(var r in data.A("pages").OfType<JsonObject>().Where(x=>IncludesPage(x.S("id"))))yield return new(section,r.S("title"),SpaceOf(r.S("id"))+"  ·  "+(r.S("kind")=="notes"?"记录":"待办"),r);
        if(Show("备忘录")||Show("灵机一动"))foreach(var r in Db.Books().OrderByDescending(x=>x.B("star")).ThenByDescending(x=>x.S("stamp"))){
            string kind=r.B("book")?"备忘录":"灵机一动";
            if(!Show(kind)||r.B("trash")!=(filter=="最近删除"))continue;
            if(filter=="置顶"&&!r.B("star")||filter=="有附件"&&r.A("links").Count==0&&r.A("floats").Count==0&&!r.S("rich").Contains("<img"))continue;
            yield return new(kind,r.S("body"),(r.B("star")?"★  ":"")+r.S("title")+"  "+r.S("group")+"  "+r.S("tags")+"  "+string.Join(" ",r.A("links").Select(x=>x.S("name")+" "+x.S("url"))),r);
        }
        if(Show("桌面贴签"))foreach(var r in Db.Cards().OfType<JsonObject>().Where(r=>section!="桌面贴签"||filter switch{
            "已隐藏"=>r.B("hidden"),"文字"=>r.S("kind")=="text","分区"=>r.S("kind")=="zone","图片"=>r.S("kind")=="image","任务"=>r.S("kind")=="task",_=>true}))yield return new("桌面贴签",r.S("text"),r.S("kind")+" "+string.Join(" ",r.A("links").Select(x=>x.S("name"))),r,r.S("kind")=="image"?Db.Asset("desktop-pins/"+r.S("id")+".png"):null);
        if(Show("记忆窗格"))foreach(var row in RowsForMemory()){
            if(filter=="文字"&&row.Image!=null||filter=="图片"&&row.Image==null)continue;
            yield return row;
        }
        if(Show("剪贴板"))foreach(var row in app.History.Rows){
            if(!app.MatchKind(row,filter))continue;
            yield return new("剪贴板",row.Text,row.Kind+"  "+row.Stamp+"   "+app.store.Labels(row.Text),new(),row.Kind=="图片"?Db.Image(row.Text):null);
        }
        if(section=="恢复中心"){
            using var db=Db.Connect(read:true);
            using(var draft=Profile.Cmd(db,"SELECT page,body FROM local_draft"))using(var dr=draft.ExecuteReader()){
                while(dr.Read()){
                    string raw=dr.GetString(1);JsonObject? obj=null;
                    try{obj=JsonNode.Parse(raw) as JsonObject;}catch(System.Text.Json.JsonException){}
                    string text=obj==null?raw:string.Join("\n",new[]{obj.S("quick"),obj.S("text")}.Where(t=>t.Length>0));
                    if(text.Length==0)text=raw;
                    string key=dr.GetString(0);
                    if(key.StartsWith("preview-editor/")&&Guid.TryParseExact(key[15..],"N",out _))
                        yield return new("临时草稿",text,obj.S("updated")+"  "+obj.S("day")+"  "+obj.S("page"),new JsonObject{["session"]=key[15..],["kind"]=obj.S("kind"),["form"]=obj?["form"]?.DeepClone()});
                    else yield return new("旧版草稿",text,key+"   "+obj.S("due")+" "+obj.S("clock"),new());
                }
            }
            using var q=Profile.Cmd(db,"SELECT kind,day,body,id,page FROM recovery ORDER BY id DESC");using var rd=q.ExecuteReader();
            while(rd.Read()){
                var list=JsonNode.Parse(rd.GetString(2))!.AsArray();
                foreach(var r in list.OfType<JsonObject>().Where(x=>x.ContainsKey("text"))){
                    var clone=r.DeepClone().AsObject();if(r.ContainsKey("due")&&list.Count>1)clone["original_options"]=list[1]?.DeepClone();
                    clone["p4_recovery"]=new JsonObject{["id"]=rd.GetInt64(3),["digest"]=J.Hash(rd.GetString(2)),["count"]=list.Count(x=>x is JsonObject o&&o.ContainsKey("text"))};
                    string page=rd.GetString(4);var label=data.A("pages").FirstOrDefault(x=>x.S("id")==page).S("title",page);
                    yield return new(section,r.S("text"),rd.GetString(0)+"  "+rd.GetString(1)+"  "+label,clone);
                }
            }
        }
    }
    List<string> chosen=>app.Chosen;
    void Browse(){
        var bar=Actions();
        void Add(string label,Action fn)=>bar.Children.Add(Button(label,fn,true));
        switch(section){
            case "今日记录":Dates(bar);Add("月历",DateMap);Add("＋ 写记录",()=>Edit("notes"));break;
            case "待办事项":Add("日历与看板",Schedule);Add("提醒箱",Inbox);Filters(bar,["全部","未完成","今天","未来 7 天","未排期","高优先级","逾期","已完成"]);Add("＋ 新待办",()=>Edit("tasks"));break;
            case "常用语":Add("＋ 常用语",()=>Edit("snippets"));break;
            case "页面管理":SpaceMenu(bar);Add("空间改名",RenameSpace);Add("＋ 工作空间",Space);Add("＋ 记录页",()=>Edit("pages",seed:"notes"));Add("＋ 待办页",()=>Edit("pages",seed:"tasks"));break;
            case "备忘录":case "灵机一动":Filters(bar,["全部","置顶","有附件","最近删除"]);Add("＋ 新建",()=>Book(section=="备忘录"));if(section=="灵机一动")Add("收集剪贴板",Collection);else Add("收集文字",()=>Book(true,seed:Clipboard.GetText()));break;
            case "桌面贴签":Filters(bar,["全部","文字","图片","任务","分区","已隐藏"]);Add("全部隐藏",()=>{foreach(var c in cards.Values.ToArray())c.Close();Reload();});Add("＋ 文字贴签",()=>Pin(""));Add("＋ 桌面分区",()=>Pin("桌面分区","zone"));Add("显示全部",()=>{foreach(var x in Db.Cards().OfType<JsonObject>().Take(20))Safe(()=>ShowCard(x,true));Reload();});break;
            case "记忆窗格":Filters(bar,["全部","文字","图片"]);Add("重试旧相册导入",app.MemoryImport);break;
            case "剪贴板":Filters(bar,app.Kinds());Add("拼接与队列  ·  "+chosen.Count,Join);break;
        }
        if(section is "今日记录" or "待办事项" or "灵机一动" or "备忘录"){bar.Children.Add(Button("排布",()=>Layout(false)));bar.Children.Add(Button("迷你排布",()=>Layout(true)));}
        if(section is "今日记录" or "待办事项"){
            SpaceMenu(bar);Add("撤回",UndoPage);
            var pages=data.A("pages").Where(x=>IncludesPage(x.S("id"))&&x.S("kind")==(section=="今日记录"?"notes":"tasks")).ToList();
            if(pages.Count>0){
                var choices=new List<string>{"所有页面"};var ids=new List<string>{""};
                if(IncludesPage("")){choices.Add("默认页");ids.Add("@default");}
                foreach(var page in pages){choices.Add(page.S("title"));ids.Add(page.S("id"));}
                var box=Choice(bar,choices.ToArray(),"所有页面");box.SelectedIndex=Math.Max(0,ids.IndexOf(scope));scope=ids[box.SelectedIndex];
                box.SelectionChanged+=(_,_)=>{if(!loading&&box.SelectedIndex>=0){scope=ids[box.SelectedIndex];Reload();}};
            }
        }
        string[] words=search.Text.Split((char[]?)null,StringSplitOptions.RemoveEmptyEntries);
        var query=Workspace.Query(search.Text,DateTime.Today);
        if(section=="全局搜索")words=query.terms;
        var items=Rows().Where(x=>(section!="全局搜索"||DateMatches(x,query.from,query.to))&&words.All(w=>x.Body.Contains(w,StringComparison.OrdinalIgnoreCase)||x.Extra.Contains(w,StringComparison.OrdinalIgnoreCase)||x.Kind.Contains(w))).ToList();
        if(section=="待办事项"&&items.Count>0)Add("批量处理",()=>BatchPanel(items.ToArray()));
        status.Text=$"{items.Count} 项    ·    Ctrl+F 查找    ·    双击或回车打开";
        if(items.Count==0){var blank=Page();blank.Children.Add(Label(words.Length>0?"没有找到匹配内容":"这里暂时没有内容",17));return;}
        var grid=new Grid();body.Children.Add(grid);
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1.16,GridUnitType.Star)});
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star)});
        var rows=new ListBox{ItemsSource=items,BorderThickness=new Thickness(0),Background=Brushes.Transparent,Foreground=Ink,FontSize=13,Margin=new Thickness(0,0,10,0)};
        ScrollViewer.SetHorizontalScrollBarVisibility(rows,ScrollBarVisibility.Disabled);
        var style=new Style(typeof(ListBoxItem));style.Setters.Add(new Setter(Control.PaddingProperty,new Thickness(9,10,8,10)));style.Setters.Add(new Setter(FrameworkElement.MarginProperty,new Thickness(0,0,0,Math.Clamp(app.Prefs.N("journal_space",7),0,20))));rows.ItemContainerStyle=style;
        grid.Children.Add(rows);
        var preview=new StackPanel{Margin=new Thickness(14)};
        var border=new Border{Background=Color(app.Dark?"#26394C":"#F2F7FC"),CornerRadius=new CornerRadius(13),Child=new ScrollViewer{Content=preview,VerticalScrollBarVisibility=ScrollBarVisibility.Auto}};
        Grid.SetColumn(border,1);grid.Children.Add(border);
        void Open(){if(rows.SelectedItem is Item selected)Safe(()=>OpenItem(selected));}
        rows.MouseDoubleClick+=(_,_)=>Open();rows.KeyDown+=(_,e)=>{if(e.Key==Key.Enter){Open();e.Handled=true;}};
        rows.SelectionChanged+=(_,_)=>{if(rows.SelectedItem is Item i)Safe(()=>Detail(i,preview));};
        if(section is "今日记录" or "页面管理" or "待办事项" or "记忆窗格")DragRows.Setup(rows,(a,b)=>Reorder(items[a],items[b]));
        ContextActions(rows);
        rows.SelectedIndex=Math.Max(0,items.FindIndex(x=>x.Row.S("id",x.Row.S("uid",x.Body))==jump));jump=null;
        if(rows.SelectedIndex>0)rows.ScrollIntoView(rows.SelectedItem);
    }
    void OpenItem(Item i){
        switch(i.Kind){
            case "今日记录":Edit("notes",i.Row);break;
            case "待办事项":Edit("tasks",i.Row);break;
            case "常用语":Edit("snippets",i.Row);break;
            case "页面管理":Edit("pages",i.Row);break;
            case "备忘录":case "灵机一动":Book(i.Row.B("book"),i.Row);break;
            case "桌面贴签":ShowCard(i.Row);break;
            case "临时草稿":Edit(i.Row.S("kind")=="tasks"?"tasks":"notes",seed:i.Body,restore:i.Row["form"] as JsonObject);break;
            case "恢复中心":
                var row=i.Row.DeepClone().AsObject();row.Remove("p4_recovery");row["id"]=J.Id();var opt=row["original_options"]?.DeepClone().AsObject();row.Remove("original_options");
                if(Confirm("将此版本恢复为新条目？已有内容不会被覆盖。")){Work.Write(row.ContainsKey("due")?"tasks":"notes",row,opt);app.RefreshAlarms();status.Text="已恢复为独立副本";}break;
            default:
                bool ok=i.Image!=null?app.CopyImage(i.Image):app.Copy(i.Body);
                status.Text=ok?"已复制":"未复制，请检查文件或剪贴板。";break;
        }
    }
    void Detail(Item i,StackPanel panel){
        try{RenderItem(i,panel);}finally{Tone(panel);}
    }
    void RenderItem(Item i,StackPanel panel){
        panel.Children.Clear();panel.Background=Brushes.Transparent;panel.Children.Add(Label(i.Kind,17));panel.Children.Add(Label(i.Extra));
        var b=Bar(panel);var r=i.Row;
        void Btn(string name,Action f,bool primary=false)=>b.Children.Add(Button(name,f,primary));
        Btn(i.Kind switch{"剪贴板" or "记忆窗格" or "旧版草稿" or "临时草稿"=>"复制","桌面贴签"=>"显示贴签","恢复中心"=>"恢复副本",_=>"编辑"},()=>OpenItem(i),true);
        if(section=="全局搜索")Btn("定位来源",()=>Jump(i));
        if(i.Kind is "今日记录" or "待办事项")Btn(data.A("row_pins").Any(x=>x?.ToString()==r.S("id"))?"取消置顶":"置顶",()=>RowPin(i));
        if(i.Kind=="页面管理"){
            Btn("独立悬浮",()=>Sheet(r));Btn("调整空间",()=>Reassign(r));
            Btn("进入页面",()=>{chosenSpace=SpaceOf(r.S("id"));Go(r.S("kind")=="notes"?"今日记录":"待办事项");scope=r.S("id");Reload();});
        }
        if(i.Image!=null){
            Btn("重新标注",()=>app.CaptureScreen(i.Image));Btn("本机提字",()=>app.LocalText(i.Image));
            if(File.Exists(i.Image))panel.Children.Add(new Image{Source=Program.Bitmap(i.Image,520),MaxHeight=300,Stretch=Stretch.Uniform});
            else panel.Children.Add(Label("源文件缺失"));
        }
        if(i.Kind is not ("页面管理" or "恢复中心" or "旧版草稿" or "临时草稿"))Btn("关联",()=>Relations(i));
        if(i.Kind=="临时草稿"){
            Btn("继续编辑",()=>Edit(r.S("kind")=="tasks"?"tasks":"notes",seed:i.Body,restore:r["form"] as JsonObject));
            Btn("移除此草稿",()=>{if(Confirm("永久移除临时草稿？")){Recovery.Clear(Db,r.S("session"));Reload();}});
        }
        if(i.Kind=="恢复中心")Btn("永久删除此版本",()=>{
            var version=r.O("p4_recovery");
            if(!Confirm($"永久删除这份历史版本？此版本包含 {version.N("count")} 条内容，当前记录不受影响。"))return;
            Recovery.ForgetVersion(Db,version["id"]!.GetValue<long>(),version.S("digest"));Reload();
        });
        if(i.Kind=="待办事项")Btn("任务贴签",()=>Pin(i.Body,"task",r.S("id")));
        if(i.Kind=="待办事项")Btn(r.S("completed")==""?"完成":"重开",()=>{Work.Toggle(r.S("id"));app.RefreshAlarms();Reload();});
        if(i.Kind=="剪贴板"){
            Btn("上移",()=>app.Shift(i.Body,-1));Btn("下移",()=>app.Shift(i.Body,1));
            Btn("☆ 收藏",()=>{Work.Collect(i.Body);status.Text="已收藏";});
            Btn("标签",()=>{
                var win=Dialog("剪贴板标签",420,230);win.Owner=this;var form=Column(win);var tags=Field(form,"以逗号分隔",app.store.Labels(i.Body));
                SaveBar(win,form,()=>{app.store.Tags[i.Body]=Work.Tags(tags.Text);app.SaveNow();});win.ShowDialog();Reload();
            });
            if(i.Image==null&&!i.Body.StartsWith("[图片] "))Btn(chosen.Contains(i.Body)?"移出拼接":"加入拼接",()=>{
                app.Mark(i.Body);Detail(i,panel);status.Text="已选择 "+chosen.Count+" 条，跨筛选保留。";
            });
        }
        if(i.Kind=="记忆窗格")Btn("移除收藏",()=>{
            if(!Confirm("删除这份独立收藏？"))return;
            Db.Transaction(c=>Profile.Exec(c,"DELETE FROM memory_entries WHERE uid=$p0",r.S("id")));
            if(i.Image!=null)File.Delete(i.Image);Reload();
        });
        if(i.Kind is "灵机一动" or "备忘录"){
            if(i.Kind=="灵机一动")Btn("转为备忘录",()=>{r["book"]=true;SaveBook(r);Go("备忘录");});
            int color=r.N("hue",-1);
            if(color is >=0 and <=5)panel.Background=Color(app.Dark?new[]{"#544726","#24483B","#25405D","#44375B","#573435","#244746"}[color]:new[]{"#FFEFBD","#DEF3DF","#DCEFFC","#ECE4FB","#FFDCD6","#D7E9E6"}[color]);
            Btn(r.B("star")?"取消置顶":"置顶",()=>{r["star"]=!r.B("star");SaveBook(r);Reload();});
            Btn(r.B("trash")?"恢复":"移到最近删除",()=>{r["trash"]=!r.B("trash");SaveBook(r);Reload();});
        }
        if(i.Kind is "今日记录" or "待办事项" or "常用语"){
            Btn("删除",()=>{
                if(!Confirm("确认删除选中的条目？"))return;
                Work.Write(i.Kind=="今日记录"?"notes":i.Kind=="待办事项"?"tasks":"snippets",r,delete:true,expected:r);app.RefreshAlarms();Reload();
            });
        }
        Btn("AI 处理",()=>Chat(i.Image==null?i.Body:"",i.Image));
        if(i.Image==null){
            if(i.Kind is not ("剪贴板" or "记忆窗格" or "旧版草稿" or "临时草稿"))Btn("复制",()=>app.Copy(i.Body));
            if(i.Kind!="待办事项")Btn("转待办",()=>Edit("tasks",seed:i.Body));
            if(i.Kind!="今日记录")Btn("记入今天",()=>Edit("notes",seed:i.Body));
            if(i.Kind!="备忘录")Btn("存为备忘录",()=>Book(true,seed:i.Body));
            if(i.Kind is not ("桌面贴签" or "待办事项"))Btn("贴桌面",()=>Pin(i.Body));
            var txt=Box(i.Body,230);txt.IsReadOnly=true;txt.BorderThickness=new Thickness(0);txt.Background=Brushes.Transparent;panel.Children.Add(txt);
        }
    }

    void Join(){
        app.TrimSelection();
        if(chosen.Count==0){
            if(app.Queue.Count>0&&Confirm($"队列还有 {app.Queue.Count} 条，是否停止并清空队列？"))app.Queue.Clear();
            status.Text="先在右侧把文字加入拼接。";return;
        }
        var w=Dialog("拼接与队列",600,615);w.Owner=this;var p=Column(w);
        var list=new ListBox{Height=155,AllowDrop=true};p.Children.Add(list);
        var bar=Bar(p);var sep=Choice(bar,["换行","空格","逗号","无分隔"],"换行");var text=Field(p,"拼接预览","",155);
        void Refresh(int index){
            list.ItemsSource=chosen.Select((x,n)=>(n+1)+"   "+(x.Length>150?x[..150]+"…":x).ReplaceLineEndings(" ")).ToArray();list.SelectedIndex=Math.Min(index,chosen.Count-1);
            text.Text=app.JoinText(sep.SelectedIndex)??"";app.RefreshNotice();
        }
        void Move(int delta){
            int k=list.SelectedIndex;if(k<0)return;
            if(delta==0){chosen.RemoveAt(k);Refresh(k);return;}
            if(k+delta<0||k+delta>=chosen.Count)return;
            (chosen[k],chosen[k+delta])=(chosen[k+delta],chosen[k]);Refresh(k+delta);
        }
        bar.Children.Add(Button("上移",()=>Move(-1)));bar.Children.Add(Button("下移",()=>Move(1)));bar.Children.Add(Button("移除",()=>Move(0)));
        Point start=default;int dragged=-1;
        int Under(MouseEventArgs e)=>ItemsControl.ContainerFromElement(list,e.OriginalSource as DependencyObject) is ListBoxItem item?list.ItemContainerGenerator.IndexFromContainer(item):-1;
        list.PreviewMouseLeftButtonDown+=(_,e)=>{start=e.GetPosition(list);dragged=Under(e);};
        list.MouseMove+=(_,e)=>{
            if(dragged<0||e.LeftButton!=MouseButtonState.Pressed||(e.GetPosition(list)-start).Length<6)return;
            try{DragDrop.DoDragDrop(list,new DataObject("Qingyan.Item",dragged),DragDropEffects.Move);}
            finally{dragged=-1;}
        };
        list.Drop+=(_,e)=>{
            int dst=ItemsControl.ContainerFromElement(list,e.OriginalSource as DependencyObject) is ListBoxItem item?list.ItemContainerGenerator.IndexFromContainer(item):-1;
            if(dragged<0||dragged>=chosen.Count||dst<0||dst>=chosen.Count||!e.Data.GetDataPresent("Qingyan.Item"))return;
            var value=chosen[dragged];chosen.RemoveAt(dragged);chosen.Insert(dst,value);Refresh(dst);e.Handled=true;
        };
        sep.SelectionChanged+=(_,_)=>Refresh(list.SelectedIndex);Refresh(0);
        var act=Bar(p);act.Children.Add(Button("复制拼接",()=>{if(app.Copy(text.Text)){app.ClearMarks();w.Close();}},true));
        act.Children.Add(Button("加入粘贴队列",()=>{app.EnqueueMarked();w.Close();}));
        act.Children.Add(Button("停止队列",()=>{app.Queue.Clear();w.Close();}));
        act.Children.Add(Button("转待办",()=>{w.Close();SplitTasks(text.Text);}));
        act.Children.Add(Button("AI 处理",()=>{w.Close();Chat(text.Text);}));
        p.Children.Add(Label("在目标输入框按 Ctrl+Alt+N 逐条粘贴。投递失败保留当前项。"));w.ShowDialog();Reload();
    }
}
