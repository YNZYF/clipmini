using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    internal static byte[] Protect(JsonNode value){
        byte[] raw=System.Text.Encoding.UTF8.GetBytes(value.ToJsonString());
        try{return ProtectedData.Protect(raw,null,DataProtectionScope.CurrentUser);}finally{CryptographicOperations.ZeroMemory(raw);}
    }
    internal static JsonNode Unwrap(byte[] blob){
        var raw=ProtectedData.Unprotect(blob,null,DataProtectionScope.CurrentUser);
        try{return JsonNode.Parse(raw)!;}finally{CryptographicOperations.ZeroMemory(raw);}
    }
    static void Secret(string path,JsonNode value){
        var tmp=path+"."+J.Id()+".tmp";
        try{File.WriteAllBytes(tmp,Protect(value));File.Move(tmp,path,true);}finally{if(File.Exists(tmp))File.Delete(tmp);}
    }
    static string Local(string sub)=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),sub);
    static string? Choose(string title,string filter,string start){
        var picker=new OpenFileDialog{Title=title,Filter=filter,InitialDirectory=Path.GetDirectoryName(start),FileName=Path.GetFileName(start)};
        return picker.ShowDialog()==true?picker.FileName:null;
    }
    void Network(){
        var p=Page();var file=Path.Combine(Db.Root,"pair.bin");
        p.Children.Add(Label("联网权限",18));
        p.Children.Add(Button("检查正式版更新",CheckRelease));
        var modes=Bar(p);
        foreach(var (value,title) in new[]{("offline","离线"),("local","本机"),("sync","同步")}){
            modes.Children.Add(Button(title,()=>{
                Db.Change(["privacy_mode"],d=>{d["privacy_mode"]=value;d["qt_sync_enabled"]=false;});
                app.StopQuery();app.CancelSync();app.Preferences(x=>x.Remove("p4_auto_sync"));app.Privacy=value;app.RefreshNotice();Reload();
            },app.Privacy==value));
        }
        p.Children.Add(Label("离线禁用所有联网操作。本机可手动请求 AI 和检查更新。同步模式还可手动合并。"));
        p.Children.Add(Button(app.Prefs.B("p4_check_updates")?"关闭每日更新检查":"开启每日更新检查",()=>{
            if(!app.Prefs.B("p4_check_updates")&&!Confirm("允许轻延在非离线模式每天查询正式版？只检查版本，不会自动下载。"))return;
            app.StopQuery();app.Preferences(x=>x["p4_check_updates"]=!x.B("p4_check_updates"));Reload();
        }));
        p.Children.Add(Label("手动同步",18));
        p.Children.Add(Button(app.Prefs.B("p4_pause_sync")?"恢复同步":"暂停同步",()=>{app.CancelSync();app.Preferences(x=>x["p4_pause_sync"]=!x.B("p4_pause_sync"));Reload();}));
        var last=Db.Load("preview_sync").O("preview_sync");
        p.Children.Add(Label($"本机上次确认版本   {last.N("rev")}   ·   "+(File.Exists(file)?"已配对":"未配对")));
        p.Children.Add(Label("只同步记录、标签、页面与待办基础字段。提醒细节、剪贴板、图片和 AI 配置保留在本机。每次手动同步会先保存独立快照，然后预览合并数量。"));
        var bar=Bar(p);
        bar.Children.Add(Button("导入配对文件",()=>{
            string? src=Choose("选择旧版配对文件","配对文件|*.json;*.bin;*.txt;*.pair|所有文件|*.*",Local(@"Lennycopy\pair.bin"));
            if(src==null)return;
            if(new FileInfo(src).Length>131072)throw new InvalidDataException("配对文件过大");
            var srcBytes=File.ReadAllBytes(src);JsonNode? node;
            try{node=JsonNode.Parse(srcBytes);}catch(System.Text.Json.JsonException){node=Unwrap(srcBytes);}
            var pair=Sync.Pair(node!.AsObject());
            if(Confirm("在当前副本使用以下同步服务？\n"+pair.S("url")+"\n凭据仅用 Windows 用户加密保存。此操作不会联网。")){
                app.CancelSync();app.Preferences(x=>x.Remove("p4_auto_sync"));Secret(file,pair);Reload();
            }
        }));
        if(File.Exists(file)){
            var pair=Sync.Pair(Unwrap(File.ReadAllBytes(file)).AsObject());
            bar.Children.Add(Button("只读诊断",()=>DiagnosePair(pair)));
            bar.Children.Add(Button("检查并合并",()=>Synchronize(pair),true));
            bar.Children.Add(Button("解除配对",()=>{if(Confirm("仅清除此副本的配对？")){app.CancelSync();app.Preferences(x=>x.Remove("p4_auto_sync"));File.Delete(file);Reload();}}));
            p.Children.Add(Label(pair.S("url")));
            string service=J.Hash(pair.S("url")+pair.S("encryption"));
            bool automatic=app.Prefs.S("p4_auto_sync")==service;
            bar.Children.Add(Button(automatic?"关闭自动同步":"开启自动同步",()=>{
                if(!automatic){
                    if(app.Privacy!="sync"||Db.Load("preview_sync").O("preview_sync").S("service")!=service)throw new InvalidDataException("请切到同步模式，先手动完成一次核对。");
                    if(!Confirm("每 5 分钟自动收发记录、标签、页面和待办基础字段？冲突和删除仍需手动核对。变更前保存含剪贴板的未加密备份，保留最近 7 份自动同步备份。"))return;
                }
                app.CancelSync();app.Preferences(x=>x["p4_auto_sync"]=automatic?"":service);Reload();
            }));
            p.Children.Add(Label(app.SyncInfo));bar.Children.Add(Button("刷新状态",Reload));
        }
        p.Children.Add(Label("AI 助手",18));p.Children.Add(Label("仅在你确认发送后连接模型。可导入同一 Windows 账户下的旧版加密配置。"));
        p.Children.Add(Button("打开 AI 助手",()=>Chat(""),true));
        p.Children.Add(Label("离线操作",18));p.Children.Add(Button("按行提取待办",()=>SplitTasks("")));
    }
    async void Synchronize(JsonObject pair){
        if(app.Privacy!="sync"||app.Prefs.B("p4_pause_sync")){status.Text="请先切换到同步模式并恢复同步。";return;}
        if(app.Syncing){status.Text="自动同步正在进行，请稍后再检查。";return;}
        if(app.Busy||!Confirm("连接配对服务并读取加密快照？会在本地保存一份包含剪贴板的未加密备份。"))return;
        try{
            app.Busy=true;IsEnabled=false;app.SaveNow();var db=Db;status.Text="核对云端版本…";
            var d=db.Load();string service=J.Hash(pair.S("url")+pair.S("encryption"));
            var prior=d.O("preview_sync");if(prior.S("service")!=service)prior=new();
            var local=Sync.Journal(d);
            using var limit=new CancellationTokenSource(TimeSpan.FromMinutes(5));
            var remote=await Sync.Exchange(pair,null,limit.Token);
            int rev=remote["rev"]!.GetValue<int>();if(rev<prior.N("rev")||rev<0)throw new InvalidDataException("云端版本回退，已停止");
            var cloud=rev==0?new JsonObject{["notes"]=new JsonArray(),["tasks"]=new JsonArray()}:Sync.Open(remote.S("payload"),pair);
            var (update,conflicts)=Sync.Merge(prior.O("base"),local,cloud,ResolveConflict);
            bool push=!JsonNode.DeepEquals(update,cloud);
            string count(JsonObject x)=>$"记录 {x.A("notes").Count}   待办 {x.A("tasks").Count}   页面 {(x["pages"] as JsonArray)?.Count??0}";
            if(!Confirm($"本地    {count(local)}\n云端    {count(cloud)}\n合并    {count(update)}\n冲突 {conflicts} 项，按刚才的选择处理。\n\n"+(push?"将合并结果写入本机并上传到云端？":"应用到当前本机副本？"))){status.Text="已取消，本次未上传。";return;}
            string folder=Path.Combine(db.Root,"lenny-backups");Directory.CreateDirectory(folder);
            await Task.Run(()=>Migration.Backup(db,Path.Combine(folder,"before-sync-"+J.Id()+".qybackup")));
            if(!JsonNode.DeepEquals(local,Sync.Journal(db.Load())))throw new InvalidDataException("本机记录有变化，请重新同步");
            if(push){
                var receipt=await Sync.Exchange(pair,new JsonObject{["rev"]=rev,["payload"]=Sync.Seal(update,pair)},limit.Token);
                if(receipt.N("rev",-1)!=rev+1)throw new InvalidDataException("未收到版本确认，请重新检查");rev++;
            }
            Sync.Apply(db,local,update,service,rev);app.CancelSync();app.RefreshAlarms();status.Text="同步已确认    ·    版本 "+rev;
        }catch(OperationCanceledException){status.Text="同步已取消或超时，请重新核对版本。";}catch(Exception ex){status.Text="未确认同步完成。请重新检查云端版本。";Error(ex);}
        finally{app.Busy=false;IsEnabled=true;}
    }
    string ResolveConflict(string kind,JsonObject? a,JsonObject? b){
        var window=Dialog("同步冲突 · "+(kind=="notes"?"记录":kind=="tasks"?"待办":"页面"),690,516);
        var parent=Column(window);string answer="cancel";
        foreach(var (name,item) in new[]{("本机",a),("云端",b)}){
            Field(parent,name,item?.ToJsonString(new System.Text.Json.JsonSerializerOptions{WriteIndented=true,Encoder=System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping})??"这一端已删除",145).IsReadOnly=true;
        }
        var actions=Bar(parent);
        void Pick(string v){answer=v;window.Close();}
        actions.Children.Add(Button(a==null||b==null?"保留内容":"保留双方",()=>Pick("both"),true));
        actions.Children.Add(Button(a==null?"按本机删除":"仅保留本机",()=>Pick("local")));
        actions.Children.Add(Button(b==null?"按云端删除":"仅保留云端",()=>Pick("cloud")));
        actions.Children.Add(Button("取消同步",window.Close));window.ShowDialog();return answer;
    }
    void SplitTasks(string seed){
        var w=Dialog("按行拆分待办",680,690);w.Owner=this;var p=Column(w);
        var contents=Field(p,"每行一项。修改原文后重新预览，预览中的修改会重置。",seed,104);
        var pages=Db.Load("pages").A("pages").Where(x=>x.S("kind")=="tasks").ToList();
        var bar=Bar(p);bar.Children.Add(Label("目标页  "));
        var page=Choice(bar,["默认页",..pages.Select(x=>x.S("title"))],"默认页");
        page.SelectedIndex=pages.FindIndex(x=>x.S("id")==scope)+1;
        var rows=new List<(CheckBox chosen,TextBox name,DatePicker due,TextBox time,TextBox lead)>();
        var host=new StackPanel();string? source=null;
        void Build(bool recognize){
            string[] lines=contents.Text.Split('\n',StringSplitOptions.RemoveEmptyEntries|StringSplitOptions.TrimEntries);
            if(lines.Length>200)throw new InvalidDataException("一次最多预览 200 行，请分批添加。");
            host.Children.Clear();rows.Clear();source=null;
            foreach(var raw in lines){
                var text=raw.TrimStart('-','*','•',' ');if(text.Length==0)continue;
                var date=recognize?Work.ParseTime(text,DateTime.Now):null;
                var a=Bar(host);var yes=new CheckBox{IsChecked=true,VerticalAlignment=VerticalAlignment.Center};a.Children.Add(yes);
                var title=Box(text);title.Width=518;a.Children.Add(title);
                var b=Bar(host);var day=new DatePicker{Width=147,SelectedDate=date?.day};b.Children.Add(day);
                var time=Box(date?.clock??"");time.Width=100;b.Children.Add(time);b.Children.Add(Label("   提前分钟 "));
                var lead=Box("0");lead.Width=69;b.Children.Add(lead);b.Children.Add(Button("不排期",()=>{day.SelectedDate=null;time.Clear();lead.Text="0";}));
                rows.Add((yes,title,day,time,lead));
            }
            source=contents.Text;
        }
        bar.Children.Add(Button("识别时间并预览",()=>Build(true)));bar.Children.Add(Button("按原文预览",()=>Build(false)));
        p.Children.Add(new ScrollViewer{Height=345,Content=host,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});
        if(seed!="")Build(true);
        SaveBar(w,p,()=>{
            if(source!=contents.Text)throw new InvalidDataException("请先重新预览修改后的原文。");
            int added=0;string target=page.SelectedIndex<=0?"":pages[page.SelectedIndex-1].S("id");
            Db.Change(["tasks","task_options","pages"],d=>{
                if(target!=""&&Work.Find(d,"pages",target)==null)throw new InvalidDataException("目标页已失效");
                var list=d.A("tasks");var seen=list.Where(x=>x.S("completed")=="").Select(x=>x.S("text")).ToHashSet(StringComparer.OrdinalIgnoreCase);
                foreach(var r in rows.Where(r=>r.chosen.IsChecked==true)){
                    string text=r.name.Text.Trim();if(text==""||!seen.Add(text))continue;
                    string due=r.due.SelectedDate is DateTime t?J.Day(t):"",id=J.Id();
                    var opt=Work.Options(new(),"",due,r.time.Text.Trim(),r.lead.Text.Trim(),"普通","不重复","");
                    var item=new JsonObject{["id"]=id,["created"]=J.Now,["due"]=due,["completed"]="",["text"]=text};
                    if(target!="")item["page"]=target;list.Add(item);d.O("task_options")[id]=opt;added++;
                }
                if(added==0)throw new InvalidDataException("没有可新增的内容。已跳过空行、未勾选项和重复待办。");
            });app.RefreshAlarms();Reload();status.Text="已新增 "+added+" 条待办";
        });w.ShowDialog();
    }
    void Chat(string seed,string? imagePath=null){
        string path=Path.Combine(Db.Root,"clipmini-ai.bin");
        var w=Dialog("AI 助手",680,760);w.Owner=this;var p=Column(w);
        List<Model> models=new();
        var bar=Bar(p);var modelChoice=new ComboBox{MinWidth=218,Height=34};bar.Children.Add(modelChoice);
        void BindModels(){modelChoice.ItemsSource=models.ToArray();modelChoice.SelectedIndex=models.Count>0?0:-1;}
        void LoadModels(string source){
            var loaded=ReadModels(source);models=loaded;BindModels();
        }
        void SaveModels(){
            if(models.Count==0){if(File.Exists(path))File.Delete(path);BindModels();return;}
            var a=models[0].Config();Secret(path,new JsonObject{["format"]="clipmini.ai.2",["endpoint"]=a[0]!.ToString(),["model"]=a[1]!.ToString(),["key"]=a[2]!.ToString(),["others"]=new JsonArray(models.Skip(1).Select(x=>(JsonNode)x.Config()).ToArray())});BindModels();
        }
        if(File.Exists(path))Safe(()=>LoadModels(path));
        bar.Children.Add(Button("导入旧版",()=>{
            string? src=Choose("选择旧版加密 AI 配置","AI 配置|*.bin",Local(@"Qingyan\clipmini-ai.bin"));
            if(src!=null&&Confirm("用该文件替换本副本中的模型配置？")){LoadModels(src);SaveModels();}
        }));
        bar.Children.Add(Button("添加模型",()=>{
            if(models.Count>=16)throw new InvalidDataException("最多可配置 16 个模型");
            var editor=Dialog("添加模型",480,410);editor.Owner=w;var form=Column(editor);
            var host=Field(form,"HTTPS 地址","https://api.openai.com/v1");var name=Field(form,"模型名称");
            form.Children.Add(Label("API 密钥   ·   使用 Windows 用户加密保存"));var pwd=new PasswordBox{Height=34};form.Children.Add(pwd);
            SaveBar(editor,form,()=>{var m=new Model(host.Text,name.Text,pwd.Password);models.Insert(0,m);SaveModels();pwd.Clear();});
            app.EditingSecret=true;try{editor.ShowDialog();}finally{app.EditingSecret=false;}
        }));
        bar.Children.Add(Button("移除",()=>{if(modelChoice.SelectedItem is Model m&&Confirm("从当前资料库移除此模型？")){models.Remove(m);SaveModels();}}));
        var prompts=Bar(p);var prompt=Choice(prompts,["直接提问","提取图片中的文字","翻译为智利西班牙语","翻译为简体中文","润色","概括重点","整理会议纪要","整理日报","整理周报","提取待办，每行一项"],imagePath==null?"直接提问":"提取图片中的文字");
        var keep=new CheckBox{Content="在本机加密保存文字对话",IsChecked=app.Prefs.B("ai_history"),VerticalAlignment=VerticalAlignment.Center};prompts.Children.Add(keep);
        keep.Click+=(_,_)=>Safe(()=>app.Preferences(x=>x["ai_history"]=keep.IsChecked==true));
        string id=J.Id();JsonArray turns=new();
        var output=Field(p,"回复   ·   可编辑、复制或提取待办","",176);var ask=Field(p,"问题或追问",seed,92);
        var hint=Label("");p.Children.Add(hint);
        var control=Bar(p);var sendbar=Bar(p);CancellationTokenSource? pending=null;
        string? picture=imagePath;
        void Picture(){hint.Text=picture==null?"没有附图":"将附带 "+Path.GetFileName(picture);}
        Picture();
        control.Children.Add(Button("附图",()=>{var file=Choose("选择要发送的图片","图片|*.jpg;*.jpeg;*.png;*.bmp","");if(file!=null)picture=file;Picture();}));
        control.Children.Add(Button("移除图片",()=>{picture=null;Picture();}));
        control.Children.Add(Button("新对话",()=>{turns=new();id=J.Id();ask.Clear();output.Clear();picture=null;Picture();}));
        control.Children.Add(Button("复制",()=>app.Copy(output.Text)));
        control.Children.Add(Button("拆成待办",()=>SplitTasks(output.Text)));
        async void Test(){
            if(pending!=null||modelChoice.SelectedItem is not Model m){hint.Text="请先选定模型。";return;}
            if(app.Privacy is not ("local" or "sync")){hint.Text="离线模式禁止联网。";return;}
            if(!Confirm($"向 {m.Name} · {m.Url} 发送一次「请仅回复 OK」？可能产生服务费用。"))return;
            pending=new CancellationTokenSource(TimeSpan.FromSeconds(40));hint.Text="正在测试…";
            control.IsEnabled=bar.IsEnabled=prompts.IsEnabled=ask.IsEnabled=false;
            try{
                var r=await m.Ask(new JsonArray(),"请仅回复 OK",null,_=>{},pending.Token);
                hint.Text=r.text.Length==0?"服务未返回文字。":"连接成功，已收到文字回复。";
                Db.Transaction(c=>Profile.Exec(c,"INSERT INTO ai_usage VALUES($p0,$p1,1,$p2,$p3) ON CONFLICT(day,model) DO UPDATE SET calls=calls+1,reported=reported+excluded.reported,tokens=tokens+excluded.tokens",J.Now,m.Name,r.tokens>=0?1:0,Math.Max(0,r.tokens)));
            }catch(OperationCanceledException){hint.Text="已取消或超时。";}catch{hint.Text="测试或用量保存失败，请检查服务和本地存储。";}
            finally{pending.Dispose();pending=null;bar.IsEnabled=control.IsEnabled=prompts.IsEnabled=ask.IsEnabled=true;}
        }
        bar.Children.Add(Button("测试连接",Test));
        async void Send(){
            if(app.Privacy is not ("sync" or "local")){hint.Text="离线模式禁止联网，请在「同步与 AI」切换模式。";return;}
            if(pending!=null||modelChoice.SelectedItem is not Model model){hint.Text="请先配置模型";return;}
            string text=(prompt.SelectedIndex==0?"":prompt.SelectedItem+"\n")+ask.Text.Trim();
            if(string.IsNullOrWhiteSpace(text)){hint.Text="请填写问题";return;}
            if(!Confirm($"发送到 {model.Url}  ·  {model.Name}\n本次包含问题、最近 {Math.Min(12,turns.Count)} 条上下文和 {(picture==null?0:1)} 张图片。可能产生服务费用。"))return;
            pending=new CancellationTokenSource(TimeSpan.FromMinutes(2));
            control.IsEnabled=bar.IsEnabled=prompts.IsEnabled=ask.IsEnabled=false;
            try{
                string? encoded=null;
                if(picture!=null){
                    var enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(Program.Bitmap(picture)));
                    using var ms=new MemoryStream();enc.Save(ms);if(ms.Length>8*1024*1024)throw new InvalidDataException("图片超过 8 MiB");encoded=Convert.ToBase64String(ms.ToArray());
                }
                output.Clear();output.IsReadOnly=true;hint.Text="正在接收…";
                var reply=await model.Ask(turns,text,encoded,s=>{output.AppendText(s);output.ScrollToEnd();},pending.Token);
                turns.Add(Model.Message("user",text));turns.Add(Model.Message("assistant",reply.text));while(turns.Count>60)turns.RemoveAt(0);
                ask.Clear();picture=null;prompt.SelectedIndex=0;
                Db.Transaction(c=>{
                    if(keep.IsChecked==true)Profile.Exec(c,"INSERT OR REPLACE INTO ai_history VALUES($p0,$p1,'','',$p2)",id,DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss.ffffff"),Protect(new JsonArray("对话",model.Name,turns.DeepClone())));
                    Profile.Exec(c,"INSERT INTO ai_usage VALUES($p0,$p1,1,$p2,$p3) ON CONFLICT(day,model) DO UPDATE SET calls=calls+1,reported=reported+excluded.reported,tokens=tokens+excluded.tokens",J.Now,model.Name,reply.tokens>=0?1:0,Math.Max(0,reply.tokens));
                });
                hint.Text=reply.tokens<0?"已完成，服务未返回用量。":"已完成   ·   "+reply.tokens+" tokens";
            }catch(OperationCanceledException){hint.Text="已停止或超时。";}catch(Exception ex){hint.Text="请求或保存未完成。请核对接口和本机存储。 "+ex.GetType().Name;}
            finally{pending.Dispose();pending=null;output.IsReadOnly=false;bar.IsEnabled=control.IsEnabled=prompts.IsEnabled=ask.IsEnabled=true;}
        }
        sendbar.Children.Add(Button("确认发送",Send,true));sendbar.Children.Add(Button("停止",()=>pending?.Cancel()));
        w.Closing+=(_,e)=>{if(pending!=null){e.Cancel=true;pending.Cancel();}};
        control.Children.Add(Button("引用本机资料",()=>ask.Text=References(w,ask.Text)));
        control.Children.Add(Button("多模型对比",()=>Compare(w,models,ask.Text,picture)));
        control.Children.Add(Button("本机用量",Usage));
        prompts.Children.Add(Button("提示词库",()=>PromptLibrary(w,ask,models)));
        control.Children.Add(Button("本机对话",()=>LocalHistory(w,c=>{
            turns=c.Turns.DeepClone().AsArray();id=c.Key;output.Text=c.Body;picture=null;Picture();
            hint.Text="已恢复文字上下文，发出前请核对模型。";
        },key=>{
            if(id==key){turns=new();id=J.Id();output.Clear();hint.Text="已移除当前历史。";}
        })));
        w.ShowDialog();
    }
}
