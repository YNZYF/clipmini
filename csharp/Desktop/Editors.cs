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
    void Edit(string key,JsonObject? original=null,string seed="",JsonObject? restore=null){
        var formState=new JsonObject();Action capture=()=>{};
        var w=Dialog(key switch{"notes"=>"记录","tasks"=>"待办详情","pages"=>"页面",_=>"常用语"},570,key=="tasks"?685:490);w.Owner=this;
        var p=Column(w);
        var row=original?.DeepClone().AsObject()??new JsonObject{["id"]=J.Id()};
        if(key=="pages"&&original==null)row["kind"]=seed;
        bool task=key=="tasks";
        var text=Field(p,key=="pages"?"页面名称":task?"待办内容":"正文",key=="pages"?row.S("title"):row.S("text",seed),key=="pages"?36:task?94:166);
        if(key is "notes" or "tasks"){app.Enhance(text,false,key=="notes");FindNext(text,p);}
        var id=row.S("id");TextBox? alias=null;Action changes=()=>{};JsonObject? opts=null;
        if(key=="notes"||task){
            var pages=data.A("pages").Where(x=>x.S("kind")==key).ToList();
            var page=Choice(p,["默认页",..pages.Select(x=>x.S("title"))],"默认页");
            page.SelectedIndex=pages.FindIndex(x=>x.S("id")==row.S("page",original==null?scope:""))+1;
            if(original==null&&page.SelectedIndex==0&&scope==""&&!IncludesPage(""))page.SelectedIndex=pages.FindIndex(x=>IncludesPage(x.S("id")))+1;
            if(restore!=null)page.SelectedIndex=pages.FindIndex(x=>x.S("id")==restore.S("page"))+1;
            var bar=Bar(p);bar.Children.Add(Label(task?"截止日   ":"记录日期   "));
            string date=row.S(task?"due":"date",task?"":J.Day(section=="今日记录"?day:DateTime.Today));
            if(restore!=null)date=restore.S("day",date);
            var calendar=new DatePicker{Width=160,Height=33,SelectedDate=date==""?null:Work.Day(date),Margin=new Thickness(0,2,6,2)};
            bar.Children.Add(calendar);
            capture=()=>{
                formState["day"]=calendar.SelectedDate is DateTime d?J.Day(d):"";
                formState["page"]=page.SelectedIndex>0?pages[page.SelectedIndex-1].S("id"):"";
            };
            foreach(int offset in new[]{0,1})bar.Children.Add(Button(offset==0?"今天":"明天",()=>calendar.SelectedDate=DateTime.Today.AddDays(offset)));
            if(task){
                bar.Children.Add(Button("清除",()=>calendar.SelectedDate=null));
                var old=data.O("task_options").O(id).DeepClone().AsObject();
                var form=Bar(p);form.Children.Add(Label("时间   "));var time=Box(old.S("reminder"));time.Width=108;form.Children.Add(time);
                form.Children.Add(Label("    提前（分钟）  "));var lead=Box(old.S("lead_minutes","0"));lead.Width=72;form.Children.Add(lead);
                form.Children.Add(Button("识别时间",()=>{
                    if(Work.ParseTime(text.Text,DateTime.Now) is not {} v)throw new InvalidDataException("可试试“明天下午三点”或“15分钟后”");
                    calendar.SelectedDate=v.day;time.Text=v.clock;
                }));
                p.Children.Add(Label("时间可填 09:30:00。留空则不提醒。"));
                var line=Bar(p);var priority=Choice(line,["高","普通","低"],old.S("priority","普通"));
                var repeat=Choice(line,["不重复","每天","工作日","每周","每月"],old.S("repeat","不重复"));
                var children=Field(p,"子任务   ·   每行一项，行首 [x] 表示完成",string.Join("\r\n",old.A("checklist").Select(x=>(x.B("done")?"[x] ":"")+x.S("text"))),130);
                if(restore!=null){
                    time.Text=restore.S("clock");lead.Text=restore.S("lead","0");children.Text=restore.S("children");
                    priority.SelectedItem=restore.S("priority","普通");repeat.SelectedItem=restore.S("repeat","不重复");
                }
                capture+=()=>{
                    formState["clock"]=time.Text;formState["lead"]=lead.Text;formState["children"]=children.Text;
                    formState["priority"]=priority.SelectedItem?.ToString();formState["repeat"]=repeat.SelectedItem?.ToString();
                };
                var sub=Bar(p);sub.Children.Add(Button("撤销子任务修改",()=>{if(children.CanUndo)children.Undo();children.Focus();}));
                sub.Children.Add(Button("重做",()=>{if(children.CanRedo)children.Redo();children.Focus();}));
                changes=()=>{
                    string due=calendar.SelectedDate is DateTime d?J.Day(d):"";
                    var latest=Db.Load("task_options");
                    if(original!=null&&!JsonNode.DeepEquals(latest.O("task_options").O(id),data.O("task_options").O(id))&&latest.O("task_options").O(id).S("delivered")!=old.S("delivered"))throw new InvalidDataException("提醒状态已变化，请重新打开");
                    opts=Work.Options(latest.O("task_options").O(id),date,due,time.Text.Trim(),lead.Text.Trim(),(string)priority.SelectedItem,(string)repeat.SelectedItem,children.Text);
                    row["due"]=due;row["created"]??=J.Now;row["completed"]??="";
                };
            }else{
                var tags=Field(p,"标签，用逗号分隔",restore.S("tags",Work.Text(row.A("tags"))));capture+=()=>formState["tags"]=tags.Text;
                var tools=Bar(p);
                foreach(var (name,prefix,suffix) in new[]{("标题","## ",""),("粗体","**","**"),("引用","> ",""),("列表","- ",""),("代码","`","`")})
                    tools.Children.Add(Button(name,()=>{string value=text.SelectedText;text.SelectedText=prefix+value+suffix;text.Focus();}));
                tools.Children.Add(Button("预览",()=>PreviewNote(w,text.Text)));
                changes=()=>{
                    row["date"]=J.Day(calendar.SelectedDate??DateTime.Today);row["time"]??=DateTime.Now.ToString("HH:mm:ss");row["tags"]=Work.Tags(tags.Text);
                };
            }
            var prior=changes;
            changes=()=>{prior();if(page.SelectedIndex>0)row["page"]=pages[page.SelectedIndex-1].S("id");else if(pages.Any(x=>x.S("id")==row.S("page"))||original==null)row.Remove("page");};
        }else if(key=="snippets"){
            alias=Field(p,"斜杠缩写（例如 chile，输入 /chile 再按空格）",data.O("snippet_aliases").S(id));
            var title=Field(p,"标题",row.S("title"));var group=Field(p,"分组",row.S("group"));
            changes=()=>{if(title.Text.Trim()=="")throw new InvalidDataException("需要标题");row["title"]=title.Text;row["group"]=group.Text;};
        }
        Action finish=()=>{};
        if(key=="notes"||task)finish=ProtectDraft(w,p,text,key,row.S("page",scope),row.S(task?"due":"date",J.Day(day)),()=>{capture();return formState;});
        SaveBar(w,p,()=>{
            changes();row[key=="pages"?"title":"text"]=text.Text;
            Work.Write(key,row,opts,expected:original,alias:alias?.Text);finish();app.RefreshAlarms();
        });w.Loaded+=(_,_)=>text.Focus();w.ShowDialog();Reload();
    }
    void SaveBook(JsonObject row){
        row["stamp"]=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        J.Replace(Db.Asset("qingyan-notebook/"+row.S("uid")+".json"),row.ToJsonString());
    }
    void Book(bool book,JsonObject? original=null,string seed=""){
        var w=Dialog(book?"备忘录":"灵机一动",620,740);w.Owner=this;var p=Column(w);
        var r=original?.DeepClone().AsObject()??new JsonObject{["uid"]=J.Id(),["book"]=book,["star"]=false,["trash"]=false,["kind"]="文字",["rich"]="",["links"]=new JsonArray(),["floats"]=new JsonArray(),["hue"]=-1};
        var initial=r.DeepClone();var title=Field(p,"标题",r.S("title"));var body=Field(p,"正文",r.S("body",seed),200);
        if(r.S("rich")!=""||r.A("floats").Count>0){body.IsReadOnly=true;p.Children.Add(Label("点击「图文与专注」编辑混排内容。关闭窗口前请保存。"));}
        var edit=Bar(p);
        if(book&&r.S("rich")!="")edit.Children.Add(Button("保留排版替换",()=>KeepLayout(w,r,body)));
        if(book)edit.Children.Add(Button("图文与专注",()=>Paper(w,r,body),true));
        if(r.A("floats").Count>0)edit.Children.Add(Button("浮动图片",()=>PhotoBoard(w,r)));
        if(r["p4_original"] is JsonObject back)edit.Children.Add(Button("恢复最初图文",()=>{
            if(!Confirm("在当前编辑器恢复最初版本？保存后生效。"))return;
            r["rich"]=back.S("rich");body.Text=back.S("body");r["body"]=body.Text;r["floats"]=back["floats"]?.DeepClone()??new JsonArray();
        }));
        var hues=new[]{"无色","杏黄","浅绿","天蓝","淡紫","珊瑚","灰青"};
        var hue=Choice(edit,hues,hues[Math.Clamp(r.N("hue",-1)+1,0,hues.Length-1)]);
        var group=Field(p,"分组",r.S("group"));var tags=Field(p,"标签",r.S("tags"));
        var view=new ListBox{Height=70};p.Children.Add(Label("附件引用   ·   将本地文件拖到这里，原文件保留在原路径"));p.Children.Add(view);
        void LoadFiles()=>view.ItemsSource=r.A("links").Select(x=>x.S("name")+"   "+x.S("url")).ToArray();
        LoadFiles();view.AllowDrop=true;view.Drop+=(_,e)=>Safe(()=>{
            if(e.Data.GetData(DataFormats.FileDrop) is not string[] files)return;
            foreach(string path in files){
                if(!Path.IsPathFullyQualified(path)||path.StartsWith(@"\")||r.A("links").Count>=100)continue;
                string url=new Uri(path).AbsoluteUri;
                if(!r.A("links").Any(x=>x.S("url")==url))r.A("links").Add(new JsonObject{["url"]=url,["name"]=Path.GetFileName(path),["image"]=Path.GetExtension(path).ToLowerInvariant() is ".png" or ".jpeg" or ".jpg" or ".bmp" or ".webp"});
            }
            LoadFiles();
        });
        var tools=Bar(p);tools.Children.Add(Button("复制地址",()=>{if(view.SelectedIndex>=0)app.Copy(r.A("links")[view.SelectedIndex].S("url"));}));
        tools.Children.Add(Button("打开附件",()=>{
            if(view.SelectedIndex<0)return;
            var url=new Uri(r.A("links")[view.SelectedIndex].S("url"));
            if(!(url.Scheme is "http" or "https")&&(!url.IsFile||url.IsUnc||(!File.Exists(url.LocalPath)&&!Directory.Exists(url.LocalPath))))throw new InvalidDataException("附件不存在或该地址不支持");
            if(Confirm("使用系统默认程序打开？\n"+url.AbsoluteUri))System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(url.IsFile?url.LocalPath:url.AbsoluteUri){UseShellExecute=true});
        }));
        tools.Children.Add(Button("移除引用",()=>{if(view.SelectedIndex>=0){r.A("links").RemoveAt(view.SelectedIndex);LoadFiles();}}));
        SaveBar(w,p,()=>{r["title"]=title.Text;if(hue.SelectedIndex>0||r.N("hue",-1)<6)r["hue"]=hue.SelectedIndex-1;if(!body.IsReadOnly)r["body"]=body.Text;r["group"]=group.Text;r["tags"]=tags.Text;SaveBook(r);},()=>!JsonNode.DeepEquals(initial,r));
        w.ShowDialog();Reload();
    }
    Dictionary<string,Window> cards=>app.Cards;
    void Pin(string value,string kind="text",string task=""){
        var list=Db.Cards();if(list.Count>=20)throw new InvalidDataException("贴签与分区合计最多 20 个");
        var row=new JsonObject{["id"]=J.Id(),["kind"]=kind,["text"]=value,["task"]=task,["top"]=kind!="zone",["w"]=kind=="zone"?430:320,["h"]=kind=="zone"?380:235,["x"]=120,["y"]=120};
        list.Add(row);J.Replace(Db.Asset("desktop-pins/cards.json"),list.ToJsonString());ShowCard(row);Reload();
    }
    internal void ShowCard(JsonObject row,bool restore=false){
        if(row.S("kind") is not ("text" or "task" or "image" or "zone")||row.S("id")=="")throw new InvalidDataException("无法识别的贴签");
        string id=row.S("id");if(cards.TryGetValue(id,out var existing)){existing.Activate();return;}
        var db=Db;
        var w=Dialog("桌面贴签",Math.Clamp(row.N("w",320),240,1200),Math.Clamp(row.N("h",220),150,850));w.ShowActivated=!restore;w.Topmost=row.B("top");w.Opacity=Math.Clamp(row.N("opacity",row.N("shade") switch{1=>84,2=>70,_=>96}),40,100)/100d;
        var area=new Rect(SystemParameters.VirtualScreenLeft,SystemParameters.VirtualScreenTop,SystemParameters.VirtualScreenWidth,SystemParameters.VirtualScreenHeight);w.WindowStartupLocation=WindowStartupLocation.Manual;w.Loaded+=(_,_)=>KeepOnScreen(w);
        w.Left=Math.Clamp(row.N("x"),area.Left,Math.Max(area.Left,area.Right-w.Width));w.Top=Math.Clamp(row.N("y"),area.Top,Math.Max(area.Top,area.Bottom-w.Height));
        var panel=Column(w);
        var controls=Bar(panel);
        controls.Children.Add(Button("置顶",()=>{w.Topmost=!w.Topmost;w.Title=w.Topmost?"桌面贴签 · 已置顶":"桌面贴签";}));
        var opacity=new Slider{Minimum=40,Maximum=100,Value=w.Opacity*100,Width=85,VerticalAlignment=VerticalAlignment.Center,ToolTip="透明度"};
        opacity.ValueChanged+=(_,_)=>w.Opacity=opacity.Value/100;controls.Children.Add(opacity);
        var body=Box(row.S("text"),Math.Max(75,w.Height-134));
        w.SizeChanged+=(_,_)=>body.Height=Math.Max(75,w.ActualHeight-134);
        string kind=row.S("kind");
        if(kind=="image"){
            string path=db.Asset("desktop-pins/"+id+".png");panel.Children.Add(new Image{Source=Program.Bitmap(path,1000),Stretch=Stretch.Uniform});
        }else if(kind=="zone"){
            Zone(w,panel,db,row);
        }else{
            if(kind=="task"){
                var task=row.S("task");body.IsReadOnly=true;
                Button done=null!;done=Button("完成",()=>{new Work(db).Toggle(task);Refresh();app.RefreshAlarms();if(IsVisible)Reload();});
                controls.Children.Add(done);
                void Refresh(){
                    var t=Work.Find(db.Load("tasks"),"tasks",task);
                    done.IsEnabled=t!=null;done.Content=t==null?"已移除":t.S("completed")==""?"完成":"重开";
                    body.Text=t.S("text",row.S("text"))+(t.S("due")==""?"":"\n"+t.S("due"));
                }
                Refresh();w.Activated+=(_,_)=>Safe(Refresh);
            }else controls.Children.Add(Button("收藏",()=>app.Star(body.Text)));
            panel.Children.Add(body);
        }
        bool removed=false;
        void Save(bool delete,bool hide=false){
            var list=db.Cards();var r=list.OfType<JsonObject>().First(x=>x.S("id")==id);
            if(delete)list.Remove(r);
            else{
                if(kind=="text")r["text"]=body.Text;
                r["hidden"]=hide;r["opacity"]=(int)Math.Round(w.Opacity*100);
                r["shade"]=w.Opacity<.78?2:w.Opacity<.91?1:0;
                r["top"]=w.Topmost;r["x"]=(int)w.Left;r["y"]=(int)w.Top;r["w"]=(int)w.ActualWidth;r["h"]=(int)w.ActualHeight;
            }
            J.Replace(db.Asset("desktop-pins/cards.json"),list.ToJsonString());
        }
        var tools=Bar(panel);tools.Children.Add(Button("保存",()=>Save(false)));
        tools.Children.Add(Button("删除",()=>{if(Confirm("仅移除这张贴签？")){Save(true);removed=true;w.Close();}}));
        w.Closing+=(_,e)=>{if(!removed)try{Save(false,!app.PreservingCards);}catch(Exception ex){e.Cancel=true;Error(ex);}};
        w.Closed+=(_,_)=>{cards.Remove(id);if(IsVisible&&db==app.Data&&section=="桌面贴签")Reload();};
        w.Show();cards[id]=w;if(row.B("hidden"))Save(false);
    }
    void Settings(){
        var p=Page();p.Children.Add(Label("主窗与剪贴板主题",17));
        p.Children.Add(Button("录屏   ·   画面、音频、保存与历史",()=>app.RecordAction()));
        var themes=Bar(p);
        foreach(var name in new[]{"青花","敦煌","松烟","杏茶","暮紫","跟随系统"})themes.Children.Add(Button(name,()=>{
            app.ApplyTheme(name=="青花"?"浅色":name=="敦煌"?"深色":name);Reload();
        },name==app.Theme));
        Typesetting(p);p.Children.Add(Button("导航排序",EditOrder));SceneOptions(p);Reminders(p);
        GlassControls(p);DockSettings(p);var dock=Bar(p);
        dock.Children.Add(Button("打开迷你速记",()=>app.OpenMini(),true));
        dock.Children.Add(Button(app.Prefs.B("p4_dock")?"关闭主窗后显示浮标 ✓":"关闭主窗后显示浮标",()=>{app.Preferences(x=>x["p4_dock"]=!x.B("p4_dock"));Reload();}));
        p.Children.Add(Label("剪贴板监听",17));var bar=Bar(p);
        foreach(int m in new[]{5,15,60,-1,0})bar.Children.Add(Button(m==0?"恢复":m<0?"手动暂停":"暂停 "+m+" 分钟",()=>{app.PauseFor(m);Reload();}));
        p.Children.Add(Label(app.Paused?"已暂停":"正在记录"));
        var rules=Field(p,"关键词规则   ·   每行写 关键词=标签，等号右侧留空则忽略",string.Join("\r\n",app.store.Rules.Select(x=>x.S("keyword")+"="+x.S("tag"))),155);
        p.Children.Add(Button("保存规则",()=>{
            var rows=new JsonArray();
            foreach(string line in rules.Text.Split('\n',StringSplitOptions.TrimEntries|StringSplitOptions.RemoveEmptyEntries)){
                var a=line.Split('=',2,StringSplitOptions.TrimEntries);if(a.Length!=2||a[0].Length is 0 or >80||a[1].Length>24||rows.Count>=32)throw new InvalidDataException("请核对规则，最多 32 条");
                rows.Add(new JsonObject{["keyword"]=a[0],["tag"]=a[1],["action"]=a[1]==""?"忽略":"添加标签"});
            }
            Db.Change(["clip_rules"],d=>d["clip_rules"]=rows);app.store.Rules=rows;status.Text="规则已保存";
        },true));
        p.Children.Add(Label("快捷键",17));p.Children.Add(Label(app.Hotkeys+"\n"+app.KeysWarning));
        if(!app.IsCheck)KeyOptions(p);
    }
}
