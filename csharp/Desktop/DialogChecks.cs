using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
using System.Windows.Media;
namespace Qingyan;

internal sealed partial class Studio
{
    static IEnumerable<T> Widgets<T>(DependencyObject parent) where T:DependencyObject{
        for(int i=0;i<VisualTreeHelper.GetChildrenCount(parent);i++){
            var child=VisualTreeHelper.GetChild(parent,i);
            if(child is T match)yield return match;
            foreach(var nested in Widgets<T>(child))yield return nested;
        }
    }
    void Exercise(string title,Action open,Action<Window>? inspect=null){
        if(!app.IsCheck)throw new InvalidOperationException();
        Exception? fault=null;bool observed=false;
        var pending=Dispatcher.InvokeAsync(()=>{
            Window? dialog=null;
            try{
                dialog=OwnedWindows.OfType<Window>().Single(x=>x.IsVisible);
                dialog.UpdateLayout();
                if(!dialog.Title.EndsWith(title,StringComparison.Ordinal)||dialog.ActualWidth<200)
                    throw new InvalidDataException("弹窗不匹配 "+title);
                inspect?.Invoke(dialog);
                if(dialog.IsVisible){dialog.UpdateLayout();CheckReader.Render(dialog,"Dialog-"+title);}
                observed=true;
            }catch(Exception ex){fault=ex;}
            finally{if(dialog?.IsVisible==true)dialog.Close();}
        },DispatcherPriority.ApplicationIdle);
        try{open();}finally{pending.Abort();}
        if(fault!=null)throw new InvalidDataException(title,fault);
        if(!observed)throw new InvalidDataException("未打开 "+title);
    }
    internal void VerifyDialogs(){
        static void Click(Window w,string name){
            var button=Widgets<Button>(w).Single(b=>b.Content?.ToString()==name);
            button.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
        }
        Exercise("快捷指令",Commands,w=>{
            var list=Widgets<ListBox>(w).Single();
            Widgets<TextBox>(w).First().Text="新建备忘录";
            if(list.Items.Count!=1||list.SelectedIndex!=0)throw new InvalidDataException("快捷指令选择异常");
        });
        Exercise("记录预览",()=>PreviewNote(this,"# 标题\n- 文本 **粗体**\n> 引用\n```\ncode\n```"));
        Go("待办事项");
        Exercise("日历与看板",Schedule,w=>{
            var mode=Widgets<ComboBox>(w).First();
            for(int i=0;i<3;i++){
                mode.SelectedIndex=i;w.UpdateLayout();
                if(mode.SelectedIndex!=i)throw new InvalidDataException("看板切换异常");
                CheckReader.Render(w,"Schedule-"+i);
            }
        });
        Exercise("跨页提醒",Inbox);
        Go("今日记录");
        foreach(bool compact in new[]{false,true}){
            Exercise(compact?"迷你窗排布":"自由排布",()=>Layout(compact),w=>{
                Click(w,"自动排列");Click(w,"撤销");
            });
        }
        using(var db=Db.Connect(read:true)){
            if(Convert.ToInt32(Profile.One(db,"SELECT COUNT(*) FROM local_placement"))!=2)
                throw new InvalidDataException("主窗和迷你排布未隔离");
        }
        var configs=new List<Model>{new("https://example.invalid","one",J.Id()),new("https://example.invalid","two",J.Id())};
        Exercise("模型对比",()=>Compare(this,configs,"比较样例",null),w=>{
            if(Widgets<CheckBox>(w).Count(c=>c.IsChecked==true)!=2)throw new InvalidDataException("模型列表异常");
        });
        Exercise("本地知识库",()=>References(this,"本地测试"),w=>{
            var check=Widgets<CheckBox>(w).First();
            check.IsChecked=true;check.RaiseEvent(new RoutedEventArgs(CheckBox.ClickEvent));
            if(!Widgets<TextBox>(w).Any(b=>b.Text.Contains("参考资料")))throw new InvalidDataException("未展示引用");
        });
        string picture=Path.Combine(Vault.Folder,"Diagnostics","Porcelain.png");
        Exercise("AI 助手",()=>Chat("界面测试",picture),w=>{
            var prompts=Widgets<ComboBox>(w).Single(b=>b.Items.Contains("提取图片中的文字"));
            if(prompts.SelectedItem?.ToString()!="提取图片中的文字")throw new InvalidDataException("图片识别默认动作");
            foreach(string label in new[]{"翻译为智利西班牙语","翻译为简体中文","整理日报","整理周报","润色"}){
                prompts.SelectedItem=label;
                if(prompts.SelectedItem?.ToString()!=label)throw new InvalidDataException("提示词切换");
            }
            Click(w,"移除图片");
            if(!Widgets<TextBlock>(w).Any(t=>t.Text=="没有附图"))throw new InvalidDataException("移除图片后提示异常");
        });
        Exercise("我的提示词",()=>PromptLibrary(this,new TextBox(),configs));
        Exercise("本机用量",Usage);
        Exercise("本机对话",()=>LocalHistory(this,_=>{},_=>{}));
    }
}
