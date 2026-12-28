using System;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.Threading;
using System.Threading.Tasks;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    string References(Window owner,string question){
        var w=Dialog("本地知识库",650,705);w.Owner=owner;
        var parent=Column(w);var d=Db.Load();var groups=d.O("page_spaces");
        var bar=Bar(parent);
        string[] names=["默认空间",..groups.Select(v=>v.Value!.ToString()).Distinct().Where(x=>x!="")];
        var space=Choice(bar,names,groups.S(scope=="@default"?"":scope));var time=Choice(bar,["7 天","30 天","90 天","全部"],"30 天");
        var keyword=Field(parent,"搜索当前空间的记录与待办");
        var scroll=new ScrollViewer{Height=238,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};var panel=new StackPanel();scroll.Content=panel;parent.Children.Add(scroll);
        var preview=Field(parent,"待发送文本，可删改。确认加入问题后仍需单独点击发送。",question,150);
        string result=question;
        void Render(){
            panel.Children.Clear();preview.Text=question;
            var selected=new Dictionary<string,string>();string group=space.SelectedIndex==0?"":space.SelectedItem.ToString()!;
            string since=time.SelectedIndex==3?"":J.Day(DateTime.Today.AddDays(1-new[]{7,30,90}[time.SelectedIndex]));
            foreach(string key in new[]{"notes","tasks"}){
                foreach(var row in d.A(key).OfType<JsonObject>().Reverse()){
                    if(groups.S(row.S("page"))!=group||!History.Accept(row.S("text")))continue;
                    string date=key=="tasks"?row.S("created"):row.S("date");
                    string title=(key=="tasks"?"待办":"记录")+"   "+date+"   "+row.S("text");
                    if(string.CompareOrdinal(date,since)<0||!keyword.Text.Split(' ',StringSplitOptions.RemoveEmptyEntries).All(t=>title.Contains(t,StringComparison.OrdinalIgnoreCase)))continue;
                    string id=key+row.S("id");
                    var check=new CheckBox{Content=new TextBlock{Text=title.Length>180?title[..180]+"…":title,TextWrapping=TextWrapping.Wrap},Margin=new Thickness(3,6,6,5)};
                    check.Click+=(_,_)=>{
                        if(check.IsChecked==true)selected[id]=title;else selected.Remove(id);
                        preview.Text=question+(selected.Count==0?"":"\n\n参考资料\n"+string.Join("\n",selected.Values));
                    };panel.Children.Add(check);
                }
            }
            if(panel.Children.Count==0)panel.Children.Add(Label("没有找到匹配内容。"));
        }
        space.SelectionChanged+=(_,_)=>Render();time.SelectionChanged+=(_,_)=>Render();keyword.TextChanged+=(_,_)=>Render();
        var actions=Bar(parent);actions.Children.Add(Button("加入问题",()=>{result=preview.Text;w.Close();},true));actions.Children.Add(Button("取消",w.Close));
        Render();w.ShowDialog();return result;
    }
    void Compare(Window owner,List<Model> models,string text,string? picture){
        if(models.Count<2)throw new System.IO.InvalidDataException("请先添加两个不同的模型");
        if(string.IsNullOrWhiteSpace(text))throw new System.IO.InvalidDataException("先填写需要比较的问题");
        var w=Dialog("模型对比",1050,710);w.Owner=owner;var p=Column(w);
        string? encoded=null;
        if(picture!=null){
            var image=Program.Bitmap(picture);
            var enc=new System.Windows.Media.Imaging.PngBitmapEncoder();enc.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(image));
            using var ms=new System.IO.MemoryStream();enc.Save(ms);if(ms.Length>8*1024*1024)throw new System.IO.InvalidDataException("图片超过 8 MiB");
            encoded=Convert.ToBase64String(ms.ToArray());p.Children.Add(new Image{Source=image,Height=104});
        }
        var question=Field(p,"只发送本页问题"+(encoded==null?"":"和上图")+"，不含历史。每个模型单独计费。",text,97);
        var selection=Bar(p);int n=0;
        var checks=models.Select(model=>{
            var b=new CheckBox{Content=model.ToString(),IsChecked=n++<2,Margin=new Thickness(3,4,15,6),ToolTip=model.Url.ToString()};
            selection.Children.Add(b);return b;
        }).ToList();
        var actions=Bar(p);var grid=new Grid();p.Children.Add(grid);
        CancellationTokenSource? source=null;
        async void Send(){
            if(source!=null)return;
            if(app.Privacy is not ("local" or "sync")){MessageBox.Show("离线模式禁止联网。");return;}
            var chosen=models.Where((_,i)=>checks[i].IsChecked==true).ToArray();
            if(chosen.Length is <2 or >3){MessageBox.Show("请选择两个或三个模型。");return;}
            var content=question.Text;
            if(!Confirm((encoded==null?"仅文字。":"包含一张图片。")+"确认分别发送至以下服务并承担各自的调用费用？\n"+string.Join("\n",chosen.Select(m=>m.Name+"    "+m.Url))))return;
            source=new CancellationTokenSource(TimeSpan.FromMinutes(2));var token=source.Token;
            selection.IsEnabled=question.IsEnabled=false;grid.Children.Clear();grid.ColumnDefinitions.Clear();
            async Task One(Model model){
                var col=new StackPanel{Margin=new Thickness(4)};grid.ColumnDefinitions.Add(new ColumnDefinition());Grid.SetColumn(col,grid.ColumnDefinitions.Count-1);grid.Children.Add(col);
                var answer=Field(col,model.Name,"",303);answer.IsReadOnly=true;var message=Label("接收中…");col.Children.Add(message);
                try{
                    var reply=await model.Ask(new JsonArray(),content,encoded,s=>answer.AppendText(s),token);
                    message.Text=reply.tokens<0?"完成":reply.tokens+" tokens";
                    Db.Transaction(c=>Profile.Exec(c,"INSERT INTO ai_usage VALUES($p0,$p1,1,$p2,$p3) ON CONFLICT(day,model) DO UPDATE SET calls=calls+1,reported=reported+excluded.reported,tokens=tokens+excluded.tokens",J.Now,model.Name,reply.tokens>=0?1:0,Math.Max(reply.tokens,0)));
                }catch(OperationCanceledException){message.Text="已取消或超时";}catch(Exception ex){message.Text="未完成 · "+ex.GetType().Name;}
                col.Children.Add(Button("复制结果",()=>app.Copy(answer.Text)));
            }
            try{await Task.WhenAll(chosen.Select(One));}
            catch(Exception ex){Error(ex);}
            finally{source.Dispose();source=null;selection.IsEnabled=question.IsEnabled=true;}
        }
        actions.Children.Add(Button("开始比较",Send,true));actions.Children.Add(Button("停止",()=>source?.Cancel()));
        w.Closing+=(_,e)=>{if(source!=null){source.Cancel();e.Cancel=true;}};w.ShowDialog();
    }
    void Usage(){
        var win=Dialog("本机用量",590,475);win.Owner=this;var p=Column(win);
        p.Children.Add(Label("按模型统计成功请求。未报告用量的请求仅计次数。"));
        using(var c=Db.Connect(read:true)){
            foreach(var days in new[]{1,7,30}){
                p.Children.Add(Label(days==1?"今天":"近 "+days+" 天",16));
                using var query=Profile.Cmd(c,"SELECT model,sum(calls),sum(reported),sum(tokens) FROM ai_usage WHERE day BETWEEN $p0 AND $p1 GROUP BY model",J.Day(DateTime.Today.AddDays(1-days)),J.Now);
                using var reader=query.ExecuteReader();bool any=false;
                while(reader.Read()){any=true;p.Children.Add(Label($"{reader.GetString(0)}    {reader.GetInt64(1)} 次   ·   {reader.GetInt64(2)} 次有用量   ·   {reader.GetInt64(3)} tokens"));}
                if(!any)p.Children.Add(Label("暂无调用"));
            }
        }
        p.Children.Add(Button("清空统计",()=>{if(Confirm("删除本机所有用量统计？不影响对话和服务商账单。")){Db.Transaction(c=>Profile.Exec(c,"DELETE FROM ai_usage"));win.Close();}}));
        win.ShowDialog();
    }
}
