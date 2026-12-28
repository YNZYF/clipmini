using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    void PromptLibrary(Window owner,TextBox ask,List<Model> models){
        var w=Dialog("我的提示词",550,608);w.Owner=owner;var p=Column(w);
        var list=new ListBox{Height=128};p.Children.Add(list);
        var name=Field(p,"名称  ·  最多 36 字");var body=Field(p,"提示词  ·  最多 600 字","",147);
        JsonObject[] rows=[];
        void ReloadList(){
            rows=Db.Load("ai_prompts").A("ai_prompts").OfType<JsonObject>().Where(x=>x.S("name")!="").ToArray();
            list.ItemsSource=rows.Select(x=>x.S("name")).ToArray();name.Clear();body.Clear();
        }
        list.SelectionChanged+=(_,_)=>{
            int i=list.SelectedIndex;if(i<0||i>=rows.Length)return;
            name.Text=rows[i].S("name");body.Text=rows[i].S("body");
        };
        ReloadList();
        var tools=Bar(p);tools.Children.Add(Button("放入提问框",()=>{
            if(body.Text.Trim()=="")return;
            ask.Text=body.Text.Trim()+"\r\n"+ask.Text;w.Close();ask.Focus();
        },true));
        tools.Children.Add(Button("新建",()=>{list.SelectedIndex=-1;name.Clear();body.Clear();name.Focus();}));
        tools.Children.Add(Button("保存",()=>{
            if(rows.Any(x=>x.S("name")==name.Text.Trim())&&!Confirm("更新同名提示词？"))return;
            Prompts.Save(Db,name.Text,body.Text,models);ReloadList();
        }));
        tools.Children.Add(Button("删除",()=>{
            if(list.SelectedIndex<0||!Confirm("删除选中的提示词？"))return;
            Prompts.Remove(Db,rows[list.SelectedIndex]);ReloadList();
        }));
        p.Children.Add(Label("保存在本机资料库，随完整备份导出。请勿写入密钥。更改名称另存为新条目。"));
        w.ShowDialog();
    }
    sealed record Conversation(string Key,string Stamp,string Name,JsonArray Turns,string Body){
        public override string ToString()=>Stamp.Replace('T',' ').Split('.')[0]+"  ·  "+Name+"  ·  "+Body[..Math.Min(65,Body.Length)].ReplaceLineEndings(" ");
    }
    void LocalHistory(Window owner,Action<Conversation> restore,Action<string> removed){
        var win=Dialog("本机对话",680,690);win.Owner=owner;var p=Column(win);
        var query=Field(p,"搜索时间、模型、问题或回复");
        var list=new ListBox{Height=170};p.Children.Add(list);
        var text=Field(p,"对话预览","",220);text.IsReadOnly=true;
        var rows=new List<Conversation>();int skipped=0;
        using(var db=Db.Connect(read:true)){
            using var q=Profile.Cmd(db,"SELECT id,updated,model,turns FROM ai_history ORDER BY updated DESC");
            using var rd=q.ExecuteReader();
            while(rd.Read()){
                try{
                    string model=rd.GetString(2);JsonArray turns;
                    if(rd.GetValue(3) is byte[] blob){
                        var pack=Unwrap(blob).AsArray();model=pack[1]!.ToString();turns=pack[2]!.AsArray();
                    }else turns=JsonNode.Parse(rd.GetString(3))!.AsArray();
                    if(turns.Count==0||turns.Any(t=>t.S("role") is not ("user" or "assistant")||t!["content"]?.GetValueKind()!=System.Text.Json.JsonValueKind.String))throw new InvalidDataException();
                    var body=string.Join("\n\n",turns.Select(x=>(x.S("role")=="user"?"我　":"助手　")+x.S("content")));
                    rows.Add(new(rd.GetString(0),rd.GetString(1),model,turns,body));
                }catch{skipped++;}
            }
        }
        var footer=Label("");p.Children.Add(footer);
        void ShowMatches(){
            var parts=query.Text.Split((char[]?)null,StringSplitOptions.RemoveEmptyEntries);
            var matches=rows.Where(x=>parts.All(k=>x.Name.Contains(k,StringComparison.OrdinalIgnoreCase)||x.Body.Contains(k,StringComparison.OrdinalIgnoreCase)||x.Stamp.Contains(k))).ToArray();
            list.ItemsSource=matches;list.SelectedIndex=matches.Length>0?0:-1;
            footer.Text=$"匹配 {matches.Length} / {rows.Count} 条"+(skipped>0?$"  ·  {skipped} 条无法解密或识别，保留原件":"");
        }
        list.SelectionChanged+=(_,_)=>{text.Text=(list.SelectedItem as Conversation)?.Body??"";text.ScrollToHome();};
        query.TextChanged+=(_,_)=>ShowMatches();ShowMatches();
        var bar=Bar(p);
        bar.Children.Add(Button("继续对话",()=>{if(list.SelectedItem is Conversation c){restore(c);win.Close();}},true));
        bar.Children.Add(Button("复制",()=>app.Copy(text.Text)));
        bar.Children.Add(Button("删除此条",()=>{
            if(list.SelectedItem is not Conversation c||!Confirm("从当前资料库永久删除此对话？已有备份不受影响。"))return;
            Db.Transaction(db=>{
                Profile.Exec(db,"PRAGMA secure_delete=ON");
                using var cmd=Profile.Cmd(db,"DELETE FROM ai_history WHERE id=$p0 AND updated=$p1",c.Key,c.Stamp);
                if(cmd.ExecuteNonQuery()!=1)throw new InvalidDataException("记录已改变，请重新打开");
            });
            removed(c.Key);rows.Remove(c);ShowMatches();
        }));
        win.ShowDialog();
    }
}
