using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using System.Text.Json.Nodes;
namespace Qingyan;

internal sealed partial class Program
{
    private Studio? desk;
    internal readonly Queue<Entry> Queue=new();
    private readonly DispatcherTimer clock=new(){Interval=TimeSpan.FromSeconds(1)};
    private List<Alert> alarms=new();
    private Window? ringing;
    private Alert? current;
    private readonly Dictionary<Alert,DateTime> retryAfter=new();
    internal Profile? Data=>store.Active;
    internal string Privacy="offline";
    internal void RefreshNotice()=>State?.Invoke();
    internal void StartWork(){
        ResetPrefs();EncryptHistory();Privacy=Data?.Load("privacy_mode").S("privacy_mode","offline")??"offline";
        clock.Tick+=(_,_)=>{
            if(ending||Busy||snipping)return;
            try{
                if(Paused&&store.Resume>0&&store.Resume<=DateTimeOffset.UtcNow.ToUnixTimeSeconds())TogglePause();
                if(Data==null)return;
                TickFocus();
                Maintain();DailyQuery();AutoSync();
                try{ScheduledReport();}catch{Message("日报预览未完成");}
                if(ringing!=null){
                    if(DateTime.UtcNow>=nagAt){ScheduleNag();Alarm();System.Media.SystemSounds.Exclamation.Play();}
                    return;
                }
                if(alarms.Count==0)return;
                var alarm=alarms.FirstOrDefault(a=>retryAfter.GetValueOrDefault(a)<=DateTime.UtcNow);
                if(alarm==null)return;
                if(string.CompareOrdinal(alarm.Stamp,DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"))>0)return;
                var p=Data;var w=UI.Dialog("待办提醒",410,300);w.Topmost=true;
                var box=UI.Column(w);
                box.Children.Add(UI.Label(alarm.Stamp.Replace("T","  "),14));
                box.Children.Add(UI.Label(alarm.Text,19));
                var bar=UI.Bar(box);
                void Act(int min){
                    if(Data!=p||ringing!=w)return;
                    if(min<0)new Work(p).Toggle(alarm.Id);else new Work(p).Acknowledge(alarm,min);
                    w.Close();RefreshAlarms();desk?.Reload();
                }
                foreach(int min in new[]{5,10,30,60})bar.Children.Add(UI.Button(min+" 分钟后",()=>Act(min)));
                bar.Children.Add(UI.Button("已读",()=>Act(0)));bar.Children.Add(UI.Button("完成",()=>Act(-1),true));
                w.Closed+=(_,_)=>{if(ringing==w){HideAlarm();ringing=null;current=null;retryAfter[alarm]=DateTime.UtcNow.AddMinutes(5);}};
                ringing=w;current=alarm;w.Show();ScheduleNag();Alarm();System.Media.SystemSounds.Exclamation.Play();
            }catch{clock.Stop();MessageBox.Show("提醒服务已暂停。请检查资料库是否可写并重启轻延。","轻延");}
        };
        RefreshAlarms();RestoreFocus();MemoryImport();RestoreCards();clock.Start();
    }
    internal readonly Dictionary<string,Window> Cards=new();
    internal bool PreservingCards;
    private Studio WorkspaceWindow(){
        if(desk==null){desk=new Studio(this);desk.Closed+=(_,_)=>desk=null;}
        return desk;
    }
    void RestoreCards(){
        if(diagnostic||Data==null)return;
        try{
            int failed=0;
            foreach(var row in Data.Cards().OfType<JsonObject>().Where(x=>!x.B("hidden")).Take(20)){
                try{WorkspaceWindow().ShowCard(row,true);}catch{failed++;}
            }
            if(failed>0)Message($"{failed} 个贴签未能打开，原数据已保留");
        }catch{Message("贴签文件不可读，已保留原件");}
    }
    private bool CloseCards(){
        PreservingCards=true;
        try{foreach(var card in Cards.Values.ToArray())card.Close();return Cards.Count==0;}
        finally{PreservingCards=false;}
    }
    internal void RefreshAlarms(){
        alarms=Data==null?new():Work.Alarms(Data.Load("tasks","task_options")).OrderBy(a=>a.Stamp).ToList();
        if(current!=null&&!alarms.Contains(current))ringing?.Close();
        foreach(var a in retryAfter.Keys.Where(a=>!alarms.Contains(a)).ToArray())retryAfter.Remove(a);
    }
    internal void Desk(string section="今日记录"){
        if(ending||diagnostic||Busy||EditingSecret)return;
        CloseQuick();
        var page=WorkspaceWindow();if(!page.IsVisible)page.Show();
        page.WindowState=WindowState.Normal;page.Activate();page.Go(Data==null?"资料库":section);
    }
    internal void SaveNow(){Flush();if(!lastWriteOk)throw new IOException("写入失败，请检查可用空间");}
    internal void Switch(string id){
        if(pasting||Busy||maintaining)throw new InvalidOperationException("请等待当前操作完成");
        if(!CloseCards())return;desk?.SheetsClose();mini?.Close();SaveNow();CloseQuick();saveDraft.Stop();++captureTicket;
        CancelSync();StopQuery();var s=store.Open(id,true);
        CanUndo=false;++undoId;Queue.Clear();Chosen.Clear();clipActions?.Close();ringing?.Close();
        History=new(s.Items,Data!=null);History.SetSlots(store.Slots);Draft=s.Draft;Dark=s.Dark;Grid=s.Grid;Paused=s.Paused;
        ResetPrefs();EncryptHistory();Privacy=Data?.Load("privacy_mode").S("privacy_mode","offline")??"offline";
        InstallKeys();main?.EndAssistant();main?.ResetDraft();Changed?.Invoke();State?.Invoke();RefreshAlarms();RestoreFocus();
        MemoryImport();RestoreCards();desk?.SortNav();desk?.Go(Data==null?"资料库":"今日记录");
    }
    internal void PauseFor(int minutes){
        store.Resume=minutes>0?DateTimeOffset.UtcNow.ToUnixTimeSeconds()+minutes*60+1:0;
        Paused=minutes!=0;captureTicket++;Persist();State?.Invoke();
    }
    internal void Shift(string value,int delta){
        if(History.Rows.FirstOrDefault(x=>x.Text==value) is Entry entry&&History.Reorder(entry,delta)){Update();desk?.Reload();}
    }
    internal void Star(string text){
        if(Data==null){Desk("资料库");return;}
        try{new Work(Data).Collect(text);Message("已存入记忆窗格");desk?.Reload();}
        catch{Message("未能收藏，请检查原图与可用空间");}
    }
    internal static BitmapImage Bitmap(string path,int width=0){
        using var s=File.OpenRead(path);
        var img=new BitmapImage();img.BeginInit();img.StreamSource=s;img.CacheOption=BitmapCacheOption.OnLoad;
        if(width>0)img.DecodePixelWidth=width;
        img.EndInit();img.Freeze();return img;
    }
    internal bool CopyImage(string path){
        try{Clipboard.SetImage(Bitmap(path));selfSequence=Native.GetClipboardSequenceNumber();++captureTicket;return true;}
        catch{return false;}
    }
    private void CaptureImage(uint seq){
        if(Data==null||Clipboard.GetImage() is not BitmapSource img||seq!=Native.GetClipboardSequenceNumber())return;
        if((long)img.PixelWidth*img.PixelHeight>40000000){Message("图片过大，未自动记录");return;}
        var clip=SaveBitmap(img);ClipTools(clip,Data.Image(clip));
    }
    internal string SaveBitmap(BitmapSource img){
        if(Data==null)throw new InvalidOperationException();
        var encoder=new BmpBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(img));
        string name=DateTime.Now.ToString("yyyyMMdd-HHmmss");
        for(int i=0;i<100;i++){
            string file=name+(i>0?"-"+i:"")+".bmp";
            string path=Data.Asset("clipmini-v3-images/"+file);
            if(File.Exists(path))continue;
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            try{
                using(var s=new FileStream(path+".tmp",FileMode.Create,FileAccess.Write,FileShare.None))encoder.Save(s);
                if(imageIndex.Duplicate(Data,path+".tmp",History.Rows) is string match){
                    if(History.Capture(match,DateTime.UtcNow))Update();return match;
                }
                File.Move(path+".tmp",path);
            }finally{if(File.Exists(path+".tmp"))File.Delete(path+".tmp");}
            if(History.Capture("[图片] "+file,DateTime.UtcNow))Update();
            return "[图片] "+file;
        }
        throw new IOException();
    }
    private async void NextPaste(){
        if(Queue.Count==0||pasting)return;
        Remember();var row=Queue.Peek();
        if(await Send(row,true)&&Queue.TryPeek(out var next)&&next==row){Queue.Dequeue();Message("队列剩余 "+Queue.Count+" 条");}
    }
    internal bool Busy;
    internal bool EditingSecret;
}
