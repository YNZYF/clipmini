using System;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Media;
using System.Windows.Threading;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    Action ProtectDraft(Window window,StackPanel panel,TextBox box,string kind,string page,string day,Func<System.Text.Json.Nodes.JsonObject> snapshot){
        var profile=Db;
        var id=J.Id();
        var info=Label("正文暂停输入后保留临时草稿 · 异常退出后可在恢复中心找到");
        panel.Children.Add(info);
        bool stored=false,accepted=false;
        var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(750)};
        timer.Tick+=(_,_)=>{
            timer.Stop();
            try{
                var form=snapshot();Recovery.Draft(profile,id,kind,box.Text,form.S("page",page),form.S("day",day),form);
                stored=true;info.Text="正文草稿已存于本机  ·  "+DateTime.Now.ToString("HH:mm:ss");info.Foreground=Muted;
            }catch{
                info.Text="草稿保存失败，请保留窗口并复制正文";info.Foreground=Brushes.Firebrick;
            }
        };
        void Mark(){if(!accepted){timer.Stop();timer.Start();info.Text="正在编辑…";}}
        panel.AddHandler(TextBox.TextChangedEvent,new TextChangedEventHandler((_,_)=>Mark()),true);
        panel.AddHandler(System.Windows.Controls.Primitives.Selector.SelectionChangedEvent,new SelectionChangedEventHandler((_,_)=>Mark()),true);
        foreach(var field in panel.Children.OfType<Panel>().SelectMany(x=>x.Children.OfType<DatePicker>()))field.SelectedDateChanged+=(_,_)=>Mark();
        window.Closed+=(_,_)=>{
            timer.Stop();
            if(stored&&(accepted||!app.Ending))try{Recovery.Clear(profile,id);}catch{status.Text="恢复中心保留了临时副本。";}
        };
        return ()=>{timer.Stop();accepted=true;};
    }
    void PreviewNote(Window owner,string body){
        var w=Dialog("记录预览",640,530);w.Owner=owner;
        var p=Column(w);
        bool code=false;
        var inline=new Regex(@"(\*\*[^*]+\*\*|`[^`]+`)",RegexOptions.CultureInvariant,TimeSpan.FromMilliseconds(80));
        foreach(string line in body.ReplaceLineEndings("\n").Split('\n')){
            if(line.StartsWith("```")){code=!code;continue;}
            int prefix=code?0:line.TakeWhile(x=>x=='#').Count();
            bool header=prefix is >=1 and <=6&&line.Length>prefix&&line[prefix]==' ';
            bool quote=!code&&line.StartsWith("> ");
            string value=header?line[(prefix+1)..]:quote?line[2..]:!code&&(line.StartsWith("- ")||line.StartsWith("* "))?"•   "+line[2..]:line;
            var text=Label("",header?Math.Max(16,26-prefix*2):15);
            text.Foreground=quote?Blue:Ink;text.Margin=new Thickness(quote?16:0,header?12:4,0,4);
            if(code){text.FontFamily=new FontFamily("Consolas");text.Background=Pale;text.Text=value;}
            else foreach(string span in inline.Split(value)){
                if(span.Length>=5&&span.StartsWith("**")&&span.EndsWith("**"))text.Inlines.Add(new Bold(new Run(span[2..^2])));
                else if(span.Length>=3&&span.StartsWith('`')&&span.EndsWith('`'))text.Inlines.Add(new Run(span[1..^1]){FontFamily=new FontFamily("Consolas"),Background=Pale});
                else text.Inlines.Add(new Run(span));
            }
            p.Children.Add(text);
        }
        p.Children.Add(Button("返回编辑",w.Close,true));w.ShowDialog();
    }
}
