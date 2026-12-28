using System;
using System.Linq;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Text.Json.Nodes;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Studio
{
    void BatchPanel(Item[] items){
        var w=Dialog("批量处理当前筛选中的待办",620,605);w.Owner=this;
        var panel=Column(w);var controls=Bar(panel);
        var boxes=items.Select(i=>new CheckBox{Content=i.Body.ReplaceLineEndings(" "),ToolTip=i.Extra,Margin=new Thickness(8),Tag=i.Row.S("id")}).ToArray();
        controls.Children.Add(Button("全选",()=>{foreach(var x in boxes)x.IsChecked=true;}));
        controls.Children.Add(Button("反选",()=>{foreach(var x in boxes)x.IsChecked=x.IsChecked!=true;}));
        controls.Children.Add(Label($"当前筛选共 {items.Length} 项"));
        var rows=new ListBox{ItemsSource=boxes,Height=298};panel.Children.Add(rows);
        var toolbar=Bar(panel);
        var selector=Choice(toolbar,["完成","重开","改期","记入今天","删除"],"完成");
        var picker=new DatePicker{SelectedDate=DateTime.Today,Height=33,Width=150,Visibility=Visibility.Collapsed};
        toolbar.Children.Add(picker);selector.SelectionChanged+=(_,_)=>picker.Visibility=selector.SelectedIndex==2?Visibility.Visible:Visibility.Collapsed;
        var batch=new TaskBatch(Db);var message=Label("同一批次一起保存，期间可以撤销。");panel.Children.Add(message);
        var actionBar=Bar(panel);var undo=Button("撤销本次操作",()=>{batch.Undo();app.RefreshAlarms();w.Close();});
        undo.IsEnabled=false;
        var apply=Button("执行",()=>{
            var ids=boxes.Where(x=>x.IsChecked==true).Select(x=>(string)x.Tag).ToArray();
            string act=(string)selector.SelectedItem;
            if(ids.Length==0)throw new InvalidDataException("请先选择待办");
            if(act=="改期"&&picker.SelectedDate==null)throw new InvalidDataException("请先选择日期");
            if(!Confirm($"将对 {ids.Length} 项执行「{act}」，是否继续？"))return;
            batch.Apply(data,ids,act,J.Day(picker.SelectedDate??DateTime.Today));
            rows.IsEnabled=controls.IsEnabled=toolbar.IsEnabled=actionBar.Children[0].IsEnabled=false;
            undo.IsEnabled=true;app.RefreshAlarms();message.Text="本批已保存。可撤销或关闭窗口查看结果。";
        },true);
        actionBar.Children.Add(apply);actionBar.Children.Add(undo);actionBar.Children.Add(Button("关闭",w.Close));
        w.ShowDialog();Reload();
    }
}
