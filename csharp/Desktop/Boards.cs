using System;
using System.Linq;
using System.Text.Json.Nodes;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Media;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    void Space(){
        var win=Dialog("新建工作空间",440,235);win.Owner=this;var p=Column(win);
        var field=Field(p,"名称   ·   同时创建记录页和待办页");
        SaveBar(win,p,()=>{
            string title=field.Text.Trim();
            Db.Change(["pages","page_spaces"],d=>{
                if(title.Length is <1 or >24||title=="默认空间"||d.O("page_spaces").Any(a=>a.Value?.ToString()==title))throw new InvalidDataException("名称重复或长度超过 24 个字符");
                foreach(var (k,t) in new[]{("notes","记录"),("tasks","待办")}){
                    string id=J.Id();
                    d.A("pages").Add(new JsonObject{["id"]=id,["kind"]=k,["title"]=title+" · "+t});d.O("page_spaces")[id]=title;
                }
            });
        });win.ShowDialog();Reload();
    }
    void Schedule(){
        var w=Dialog("日历与看板",1080,770);w.Owner=this;
        var surface=new DockPanel{Margin=new Thickness(15)};w.Content=surface;
        var tools=new WrapPanel();DockPanel.SetDock(tools,Dock.Top);surface.Children.Add(tools);
        var pane=new Grid();surface.Children.Add(pane);var view=Choice(tools,["周视图","月视图","任务看板"],"周视图");
        var caption=Label("",16);var start=day;
        JsonObject? before=null,after=null;
        JsonObject State(JsonObject d)=>new(){["tasks"]=d.A("tasks").DeepClone(),["task_options"]=d.O("task_options").DeepClone()};
        void Change(string id,string target){
            JsonObject? original=null,next=null;
            Db.Change(["tasks","task_options"],d=>{
                original=State(d);
                var t=Work.Find(d,"tasks",id)??throw new InvalidDataException("此项已移除");
                var o=d.O("task_options").O(id);
                if(target=="完成"){if(t.S("completed")=="")Work.Toggle(d,id,J.Now);}
                else{
                    if(t.S("completed")!="")Work.Toggle(d,id,J.Now);
                    if(target==""&&o.S("repeat","不重复")!="不重复")throw new InvalidDataException("请在详情中先取消重复");
                    if(t.S("due")!=target){
                        t["due"]=target;o.Remove("snooze_until");o["delivered"]="";
                        if(target==""){o["reminder"]="";o.Remove("lead_minutes");}
                        else if(o.S("repeat")=="每月")o["anchor"]=Work.Day(target).Day;
                    }
                }
                next=State(d);
            });
            before=original;after=next;app.RefreshAlarms();Draw();
        }
        void Undo(){
            if(before==null)return;
            Db.Change(["tasks","task_options"],d=>{
                if(!JsonNode.DeepEquals(State(d),after))throw new InvalidDataException("待办已变化，不能撤销覆盖新内容");
                foreach(var pair in before)d[pair.Key]=pair.Value?.DeepClone();
            });before=null;app.RefreshAlarms();Draw();
        }
        void Draw(){
            pane.Children.Clear();int v=view.SelectedIndex;var d=Db.Load();
            var first=v==1?new DateTime(start.Year,start.Month,1):start;
            first=first.AddDays(-(((int)first.DayOfWeek+6)%7));
            caption.Text=v==1?start.ToString("yyyy 年 M 月"):v==0?J.Day(first)+"  —  "+J.Day(first.AddDays(6)):"拖动到目标列";
            var grid=new UniformGrid{Columns=v==2?3:7,Rows=v==1?6:1};pane.Children.Add(grid);
            void Cell(string date,string label,Func<JsonObject,bool> match){
                var box=new StackPanel{Margin=new Thickness(7)};box.Children.Add(Label(label,14));
                var cell=new Border{CornerRadius=new CornerRadius(11),Margin=new Thickness(3),Background=date==J.Now?Pale:Brushes.White,AllowDrop=true,Child=new ScrollViewer{Content=box,VerticalScrollBarVisibility=ScrollBarVisibility.Auto}};
                grid.Children.Add(cell);
                cell.Drop+=(_,e)=>{if(e.Data.GetData("Qingyan.Task") is string id)Safe(()=>Change(id,date));};
                foreach(var task in d.A("tasks").OfType<JsonObject>().Where(x=>scope==""||x.S("page")==scope).Where(match)){
                    var title=task.S("text");var id=task.S("id");
                    var chip=new Border{Background=task.S("completed")==""?Color("#E6F2FC"):Color("#E2F4EA"),CornerRadius=new CornerRadius(7),Margin=new Thickness(0,3,0,1),Padding=new Thickness(5,0,5,1),Cursor=Cursors.Hand,ToolTip=title};
                    chip.Child=Label((task.S("completed")!=""?"✓ ":"")+(title.Length>56?title[..56]+"…":title));box.Children.Add(chip);
                    Point origin=default;
                    chip.MouseLeftButtonDown+=(_,e)=>{origin=e.GetPosition(w);if(e.ClickCount==2){Safe(()=>Edit("tasks",task));Draw();}};
                    chip.MouseMove+=(_,e)=>{if(e.LeftButton==MouseButtonState.Pressed&&(origin-e.GetPosition(w)).Length>6)DragDrop.DoDragDrop(chip,new DataObject("Qingyan.Task",id),DragDropEffects.Move);};
                }
            }
            if(v==2){
                Cell("","未排期",t=>t.S("completed")==""&&t.S("due")=="");
                Cell(J.Now,"已排期   ·   拖入即排今天",t=>t.S("completed")==""&&t.S("due")!="");
                Cell("完成","已完成",t=>t.S("completed")!="");
            }else for(int i=0;i<(v==1?42:7);i++){
                var date=first.AddDays(i);var key=J.Day(date);Cell(key,date.ToString("MM/dd")+"  周"+"一二三四五六日"[i%7],t=>t.S("due")==key);
            }
        }
        foreach(int n in new[]{-1,0,1})tools.Children.Add(Button(n==-1?"上一页":n==0?"今天":"下一页",()=>{start=n==0?DateTime.Today:view.SelectedIndex==1?start.AddMonths(n):start.AddDays(n*7);Draw();}));
        tools.Children.Add(Button("撤销上次拖动",Undo));tools.Children.Add(caption);view.SelectionChanged+=(_,_)=>Draw();Draw();w.ShowDialog();Reload();
    }
    internal void Layout(bool mini,Window? owner=null){
        var items=Rows().Where(r=>r.Kind is "今日记录" or "待办事项" or "灵机一动" or "备忘录").ToArray();
        string key=J.Hash((mini?"mini:":"main:")+(section switch{"今日记录"=>"notes:"+scope+":"+J.Day(day),"待办事项"=>"tasks:"+scope,"灵机一动"=>"ideas",_=>"memos"}));
        var profile=Db;var w=Dialog(mini?"迷你窗排布":"自由排布",mini?540:980,670);w.Owner=owner??this;
        var root=new DockPanel{Margin=new Thickness(15)};w.Content=root;
        var bar=new WrapPanel();DockPanel.SetDock(bar,Dock.Top);root.Children.Add(bar);
        var canvas=new Canvas{Width=1200,Height=Math.Max(780,items.Length*54),Background=Color("#EAF2FB")};
        root.Children.Add(new ScrollViewer{Content=canvas,HorizontalScrollBarVisibility=ScrollBarVisibility.Auto,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});
        JsonObject positions=new();JsonObject? previous=null;
        using(var db=profile.Connect(read:true))if(Profile.One(db,"SELECT layout FROM local_placement WHERE scope=$p0",key) is string raw)positions=JsonNode.Parse(raw)!.AsObject();
        int front=0;
        JsonObject Auto(int i)=>new(){["x"]=12+i%(mini?2:4)*218,["y"]=12+i/(mini?2:4)*123,["z"]=i+1};
        string Id(Item r)=>J.Hash(r.Row.S("id",r.Row.S("uid")));
        void Save(JsonObject next){
            profile.Transaction(db=>Profile.Exec(db,"INSERT OR REPLACE INTO local_placement VALUES($p0,$p1)",key,next.ToJsonString()));previous=positions;positions=next;
        }
        void Draw(){
            canvas.Children.Clear();int i=0;
            foreach(var r in items){
                var id=Id(r);var pos=positions[id] as JsonObject??Auto(i);i++;
                var card=new Border{Width=205,Height=110,CornerRadius=new CornerRadius(13),Background=Brushes.White,Padding=new Thickness(11,5,11,7),Cursor=Cursors.SizeAll};
                var inner=new StackPanel{ClipToBounds=true};inner.Children.Add(Label(r.Kind));inner.Children.Add(Label(r.Body.Length>70?r.Body[..70]+"…":r.Body,14));card.Child=inner;
                double Number(string name)=>double.TryParse(pos.S(name),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out var v)&&double.IsFinite(v)?Math.Clamp(v,0,100000):0;
                double x=Number("x"),y=Number("y");canvas.Width=Math.Max(canvas.Width,x+220);canvas.Height=Math.Max(canvas.Height,y+120);
                int z=(int)Number("z");front=Math.Max(front,z);Canvas.SetZIndex(card,z);Canvas.SetLeft(card,x);Canvas.SetTop(card,y);canvas.Children.Add(card);
                Point grab=default;bool moving=false;
                card.MouseLeftButtonDown+=(_,e)=>{grab=e.GetPosition(card);moving=true;card.CaptureMouse();Canvas.SetZIndex(card,++front);};
                card.MouseMove+=(_,e)=>{
                    if(!moving||e.LeftButton!=MouseButtonState.Pressed)return;
                    var point=e.GetPosition(canvas);Canvas.SetLeft(card,Math.Clamp(point.X-grab.X,0,canvas.Width-card.Width));Canvas.SetTop(card,Math.Clamp(point.Y-grab.Y,0,canvas.Height-card.Height));
                };
                card.MouseLeftButtonUp+=(_,_)=>{
                    if(!moving)return;moving=false;card.ReleaseMouseCapture();
                    Safe(()=>{var next=positions.DeepClone().AsObject();next[id]=new JsonObject{["x"]=Canvas.GetLeft(card),["y"]=Canvas.GetTop(card),["z"]=front};Save(next);});Draw();
                };
            }
        }
        bar.Children.Add(Button("自动排列",()=>{var next=positions.DeepClone().AsObject();int i=0;foreach(var r in items)next[Id(r)]=Auto(i++);Save(next);Draw();}));
        bar.Children.Add(Button("撤销",()=>{if(previous!=null){Save(previous);Draw();}}));
        bar.Children.Add(Label("拖动卡片自动保存。"));Draw();w.ShowDialog();
    }
}
