using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using System.Windows.Controls;

namespace Qingyan;
internal sealed partial class Studio
{
    // Called only from --ui-check, inside its disposable profile.
    internal void VerifyWorkspace(){
        if(!app.IsCheck)throw new InvalidOperationException();
        static void Require(bool condition,string feature){
            if(!condition)throw new InvalidDataException(feature);
        }
        foreach(int minutes in new[]{5,15,60,-1,0}){
            long start=DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            app.PauseFor(minutes);
            Require(app.Paused==(minutes!=0)&&(minutes>0?Math.Abs(app.store.Resume-start-60*minutes)<=3:app.store.Resume==0),"暂停与恢复");
        }
        app.store.Rules.Add(new JsonObject{["keyword"]="skip",["action"]="忽略"});
        app.store.Rules.Add(new JsonObject{["keyword"]="TAGME",["tag"]="样本"});
        Require(!app.store.Allowed("Skip this")&&app.store.Allowed("tagme")&&app.store.Labels("tagme")=="样本","自动标签和忽略");
        Require(app.MatchKind(new Entry("tagme",DateTime.UtcNow,true),"置顶 · 样本"),"置顶分组");
        app.store.Rules.Clear();app.store.Tags.Clear();
        var preview=new StackPanel();
        DockSettings(preview);
        var strip=(WrapPanel)preview.Children[0];
        var sizes=strip.Children.OfType<Slider>().Single();
        var faces=strip.Children.OfType<ComboBox>().Single();
        var visual=strip.Children.OfType<System.Windows.Controls.Border>().Single();
        for(int i=0;i<DockFace.Faces.Length;i++){
            faces.SelectedIndex=i;sizes.Value=i%2==0?75:200;
            Require(visual.Child is DockFace&&visual.Width==sizes.Value*.44,"浮标实时预览");
        }
        var box=new TextBox();
        var guides=new Guides(box);
        var prefs=new JsonObject{["journal_size"]=21,["mini_size"]=14,["mini_numbers"]=false};
        guides.Apply(prefs,false);
        Require(box.FontSize==21&&box.Padding.Left==40,"主窗行号");
        guides.Apply(prefs,true);
        Require(box.FontSize==14&&box.Padding.Left==8,"迷你排版");
        Go("今日记录");
        Require(Rows().Any(r=>r.Body=="验收样例"),"当日记录");
        day=day.AddDays(-1);
        Require(!Rows().Any(r=>r.Body=="验收样例"),"跨日隔离");
        Go("待办事项");
        filter="今天";
        Require(Rows().Any(r=>r.Body=="验证任务"),"今日待办");
        filter="未排期";
        Require(!Rows().Any(r=>r.Body=="验证任务"),"未排期待办");
        Require(Work.Report(data,J.Now,J.Now,"记录").Contains("验收样例")&&Work.Report(data,J.Now,J.Now,"到期待办").Contains("验证任务"),"回顾筛选");
        var book=new JsonObject{["uid"]=J.Id(),["book"]=true,["title"]="图文",["body"]="测试内容",["group"]="临时",["star"]=true,["tags"]="标签",["links"]=new JsonArray(new JsonObject{["name"]="附件",["url"]="https://example.invalid"})};
        SaveBook(book);
        SaveBook(new JsonObject{["uid"]=J.Id(),["book"]=false,["body"]="临时灵感"});
        Go("备忘录");filter="有附件";
        Require(Rows().Single().Extra.Contains("附件"),"笔记附件");
        book["trash"]=true;SaveBook(book);
        Require(!Rows().Any(),"删除筛选");
        filter="最近删除";Require(Rows().Single().Body=="测试内容","回收站");
        book["trash"]=false;SaveBook(book);
        Work.Collect("单独收藏");Work.Collect("单独收藏");
        var cards=new JsonArray();
        foreach(string kind in new[]{"zone","text","task"}){
            cards.Add(new JsonObject{["id"]=J.Id(),["text"]="贴签"+kind,["kind"]=kind,["hidden"]=true});
        }
        J.Replace(Db.Asset("desktop-pins/cards.json"),cards.ToJsonString());
        Go("桌面贴签");filter="已隐藏";Require(Rows().Count()==3,"隐藏贴签管理");
        filter="分区";Require(Rows().Single().Body=="贴签zone","分区筛选");
        Go("全局搜索");
        data.A("snippets").Add(new JsonObject{["id"]=J.Id(),["text"]="短语"});
        var items=Rows().ToArray();
        foreach(var type in new[]{"今日记录","待办事项","灵机一动","备忘录","常用语","记忆窗格","桌面贴签","剪贴板"})
            Require(items.Any(r=>r.Kind==type),"全局检索 "+type);
        Require(items.Count(r=>r.Kind=="记忆窗格"&&r.Body=="单独收藏")==1,"收藏去重");
        Require(Identity(items.First(r=>r.Kind=="备忘录"))[1]!.ToString()==book.S("uid"),"笔记关联");
        Require(Identity(items.First(r=>r.Kind=="今日记录"))[0]!.ToString()=="记录","记录关联");
        var models=new JsonObject{["format"]="clipmini.ai.2",["endpoint"]="https://example.invalid",["model"]="test",["key"]=J.Id(),["others"]=new JsonArray(new JsonArray("https://example.invalid","second",J.Id()))};
        string config=Path.Combine(Db.Root,"sample.dpapi");Secret(config,models);
        Require(ReadModels(config).Select(m=>m.Name).SequenceEqual(new[]{"test","second"}),"多模型配置");
        var conversation=new JsonArray(Model.Message("user","你好"),Model.Message("assistant","回复"));
        Require(JsonNode.DeepEquals(conversation,Unwrap(Protect(conversation))),"对话加密回读");
        File.Delete(config);
    }
}
