using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Markup;
namespace Qingyan;
internal static class UI
{
    public static SolidColorBrush Color(string hex)=>new((Color)ColorConverter.ConvertFromString(hex));
    public static readonly Brush Ink=Color("#19374F"),Muted=Color("#506F88"),Blue=Color("#1465A5"),Pale=Color("#E5F0FA");
    static readonly ControlTemplate Rounded=(ControlTemplate)XamlReader.Parse("""
    <ControlTemplate xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" TargetType="Button">
     <Border x:Name="Face" Background="{TemplateBinding Background}" CornerRadius="9" Padding="{TemplateBinding Padding}">
      <ContentPresenter VerticalAlignment="Center" HorizontalAlignment="Center"/>
     </Border>
     <ControlTemplate.Triggers>
      <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Face" Property="Opacity" Value=".75"/></Trigger>
      <Trigger Property="IsPressed" Value="True"><Setter TargetName="Face" Property="Opacity" Value=".55"/></Trigger>
      <Trigger Property="IsEnabled" Value="False"><Setter TargetName="Face" Property="Opacity" Value=".5"/></Trigger>
     </ControlTemplate.Triggers>
    </ControlTemplate>
    """);
    public static Window Dialog(string title,double width=520,double height=530)=>new(){
        Title="轻延  /  "+title,Width=Math.Min(width,SystemParameters.WorkArea.Width),Height=Math.Min(height,SystemParameters.WorkArea.Height),
        WindowStartupLocation=WindowStartupLocation.CenterScreen,Background=Color("#F4F8FD"),Foreground=Ink,
        FontFamily=new FontFamily("Microsoft YaHei UI"),FontSize=14,UseLayoutRounding=true};
    public static StackPanel Column(Window win){
        var panel=new StackPanel{Margin=new Thickness(22,14,22,20)};
        win.Content=new ScrollViewer{Content=panel,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};return panel;
    }
    public static WrapPanel Bar(Panel parent){
        var bar=new WrapPanel{Margin=new Thickness(0,6,0,6)};parent.Children.Add(bar);return bar;
    }
    public static TextBlock Label(string text,double size=13)=>new(){Text=text,TextWrapping=TextWrapping.Wrap,Foreground=size>=16?Ink:Muted,
        FontSize=size,FontWeight=size>=16?FontWeights.SemiBold:FontWeights.Normal,Margin=new Thickness(1,6,0,5),VerticalAlignment=VerticalAlignment.Center};
    public static Button Button(string name,Action click,bool primary=false){
        var b=new Button{Content=name,Template=Rounded,Foreground=primary?Brushes.White:Blue,Background=primary?Blue:Pale,
            FontSize=13,Padding=new Thickness(13,8,13,8),Margin=new Thickness(0,3,6,3),Cursor=Cursors.Hand};
        b.Click+=(_,_)=>Safe(click);return b;
    }
    public static void Safe(Action fn){try{fn();}catch(Exception ex){Error(ex);}}
    public static void Error(Exception ex)=>MessageBox.Show(ex is InvalidDataException or InvalidOperationException?ex.Message:
        ex is FormatException?"请核对日期、时间及数字格式。":"操作未完成，请检查文件和目录权限。\n"+ex.GetType().Name,"轻延",MessageBoxButton.OK,MessageBoxImage.Warning);
    public static TextBox Box(string text="",double height=36)=>new(){Text=text,Height=height,Padding=new Thickness(9,6,9,5),
        AcceptsReturn=height>40,TextWrapping=height>40?TextWrapping.Wrap:TextWrapping.NoWrap,VerticalScrollBarVisibility=height>40?ScrollBarVisibility.Auto:ScrollBarVisibility.Disabled,
        BorderBrush=Color("#CADCEB"),Foreground=Ink,FontSize=14,VerticalContentAlignment=height>40?VerticalAlignment.Top:VerticalAlignment.Center};
    public static TextBox Field(Panel panel,string label,string text="",double height=36){
        panel.Children.Add(Label(label));var b=Box(text,height);panel.Children.Add(b);return b;
    }
    public static ComboBox Choice(Panel box,string[] options,string selected){
        var ui=new ComboBox{ItemsSource=options,SelectedIndex=Math.Max(0,Array.IndexOf(options,selected)),MinWidth=108,Height=34,Padding=new Thickness(8,5,8,5),Margin=new Thickness(0,3,8,3)};
        box.Children.Add(ui);return ui;
    }
    public static bool Confirm(string msg)=>MessageBox.Show(msg,"轻延",MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)==MessageBoxResult.Yes;
    public static void SaveBar(Window w,StackPanel panel,Action save,Func<bool>? modified=null){
        bool dirty=false,accepted=false;
        panel.AddHandler(TextBox.TextChangedEvent,new TextChangedEventHandler((_,_)=>dirty=true));
        panel.AddHandler(System.Windows.Controls.Primitives.Selector.SelectionChangedEvent,new SelectionChangedEventHandler((_,_)=>dirty=true));
        foreach(var picker in panel.Children.OfType<Panel>().SelectMany(x=>x.Children.OfType<DatePicker>()))picker.SelectedDateChanged+=(_,_)=>dirty=true;
        void Commit(){save();accepted=true;w.Close();}
        w.Closing+=(_,e)=>{if(!accepted&&(dirty||modified?.Invoke()==true)&&!Confirm("放弃未保存的修改？"))e.Cancel=true;};
        var b=Bar(panel);b.Children.Add(Button("保存    Ctrl+S",Commit,true));b.Children.Add(Button("取消",w.Close));
        w.PreviewKeyDown+=(_,e)=>{if(e.Key==Key.S&&Keyboard.Modifiers==ModifierKeys.Control){e.Handled=true;Safe(Commit);}if(e.Key==Key.Escape)w.Close();};
    }
}
