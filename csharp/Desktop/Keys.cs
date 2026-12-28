using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Win32;
using static Qingyan.UI;
namespace Qingyan;
internal sealed partial class Program
{
    internal static readonly (int id,string label,string field,string fallback)[] Keys=[
        (1,"主窗口","p4_main_hotkey","Ctrl+Alt+V"),(2,"直贴面板","clip_hotkey","Alt+V"),(3,"迷你速记","mini_hotkey","Ctrl+Alt+M"),
        (7,"全局搜索","p4_find_hotkey","Ctrl+Alt+K"),(8,"下一条","p4_next_hotkey","Ctrl+Alt+N"),(9,"灵机一动","spark_hotkey","Ctrl+Alt+I"),
        (10,"截图","screenshot_hotkey","Ctrl+Alt+S"),(11,"截图提字","p4_ocr_hotkey","Ctrl+Alt+X"),
        (12,"选词翻译","p4_translate","Ctrl+Alt+T"),(13,"AI 助手","p4_ai","Ctrl+Alt+J"),
        (14,"开始录屏","rec_start","Ctrl+Alt+F6"),(15,"暂停或继续录屏","rec_pause","Ctrl+Alt+F7"),
        (16,"停止录屏","rec_stop","Ctrl+Alt+F8"),(17,"取消录屏","rec_cancel","Ctrl+Alt+F9")];
    static (uint mods,uint code) ParseKey(string spec){
        var parts=spec.Split('+',StringSplitOptions.TrimEntries);
        uint mask=0;
        foreach(var mod in parts[..^1])mask|=mod switch{"Ctrl"=>2u,"Alt"=>1u,"Shift"=>4u,"Win"=>8u,_=>0u};
        if(mask==0||!Enum.TryParse<Key>(parts[^1],true,out var key)||
            !(key is >=Key.A and <=Key.Z or >=Key.F1 and <=Key.F24 or >=Key.D0 and <=Key.D9))throw new System.IO.InvalidDataException("请使用组合键和字母、数字或功能键。");
        return (mask,(uint)KeyInterop.VirtualKeyFromKey(key));
    }
    internal void InstallKeys(){
        foreach(var item in Keys)Native.UnregisterHotKey(Handle,item.id);
        Hotkeys="";KeysWarning=listener?"":"监听未能启动  ";
        foreach(var item in Keys){
            string spec=Prefs.S(item.field,item.fallback);
            bool Register(string value){
                try{var (mask,code)=ParseKey(value);return Native.RegisterHotKey(Handle,item.id,mask|0x4000,code);}catch{return false;}
            }
            if(Register(spec))Hotkeys+=item.label+" "+spec+"   ";
            else if(spec!=item.fallback&&Register(item.fallback)){
                Hotkeys+=item.label+" "+item.fallback+"   ";KeysWarning+=item.label+"已回退至 "+item.fallback+"  ";
            }else KeysWarning+=spec+" 不可用  ";
        }
        State?.Invoke();
    }
    internal void RecordKeys(Window owner){
        var w=Dialog("快捷键",480,620);w.Owner=owner;var p=Column(w);p.Children.Add(Label("点击输入框后按组合键。其他程序占用时会尝试回退到默认键。"));
        var boxes=new Dictionary<string,TextBox>();
        foreach(var item in Keys){
            var b=Field(p,item.label,Prefs.S(item.field,item.fallback));boxes[item.field]=b;b.IsReadOnly=true;
            b.PreviewKeyDown+=(_,e)=>{
                var k=e.Key==Key.System?e.SystemKey:e.Key;
                if(k==Key.Tab||k==Key.Escape)return;
                e.Handled=true;
                var m=Keyboard.Modifiers;
                if(m==0||k is not (>=Key.A and <=Key.Z or >=Key.F1 and <=Key.F24 or >=Key.D0 and <=Key.D9))return;
                b.Text=(m.HasFlag(ModifierKeys.Control)?"Ctrl+":"")+(m.HasFlag(ModifierKeys.Alt)?"Alt+":"")+(m.HasFlag(ModifierKeys.Shift)?"Shift+":"")+(m.HasFlag(ModifierKeys.Windows)?"Win+":"")+k;
            };
        }
        p.Children.Add(Button("恢复默认",()=>{foreach(var entry in Keys)boxes[entry.field].Text=entry.fallback;}));
        SaveBar(w,p,()=>{
            if(boxes.Values.Select(b=>ParseKey(b.Text)).Distinct().Count()!=boxes.Count)throw new System.IO.InvalidDataException("组合键不能重复");
            Preferences(x=>{foreach(var pair in boxes)x[pair.Key]=pair.Value.Text;});
        });
        foreach(var item in Keys)Native.UnregisterHotKey(Handle,item.id);
        try{w.ShowDialog();}finally{InstallKeys();}
    }
}
internal sealed partial class Studio
{
    void KeyOptions(StackPanel p){
        var bar=Bar(p);bar.Children.Add(Button("录制快捷键",()=>{app.RecordKeys(this);Reload();}));
        const string path=@"Software\Microsoft\Windows\CurrentVersion\Run",name="QingyanPrivatePreview4";
        using var current=Registry.CurrentUser.OpenSubKey(path);
        bool enabled=current?.GetValue(name) is string;
        bar.Children.Add(Button(enabled?"关闭轻延 4.0开机启动":"开机启动轻延 4.0",()=>{
            if(!Confirm(enabled?"关闭当前账户下的轻延 4.0开机启动？":"下次登录后自动在托盘启动当前路径下的轻延 4.0？"))return;
            using var reg=Registry.CurrentUser.CreateSubKey(path);
            if(enabled)reg.DeleteValue(name,false);else reg.SetValue(name,"\""+Environment.ProcessPath+"\" --tray");Reload();
        }));
    }
}
