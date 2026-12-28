using System.Text.RegularExpressions;
namespace Qingyan;

public sealed record Entry(string Text, DateTime Created, bool Pinned = false)
{
    public string Summary => Text.Length > 360 ? Text[..360].Trim() + "…" : Text.Trim();
    public string Stamp => Created==default?"已导入": Created.ToLocalTime().ToString(Created.ToLocalTime().Date == DateTime.Today ? "HH:mm" : "MM/dd HH:mm");
    public bool Link => Text.StartsWith("https://",StringComparison.OrdinalIgnoreCase) || Text.StartsWith("http://",StringComparison.OrdinalIgnoreCase);
    public string Kind {
        get{
            if(Link)return "链接";
            if(Text.StartsWith("[图片] "))return "图片";
            if(Text.Length>4096)return "文字";
            var s=Text.Trim();
            if(Regex.IsMatch(s,@"^[^\s@]+@[^\s@]+\.[^\s@]+$"))return "邮箱";
            if(Regex.IsMatch(s,@"^\+?\d[() \d-]{5,22}\d$")&&s.Count(char.IsDigit) is >=8 and <=15&&!Regex.IsMatch(s,@"^\d{4}-\d\d-\d\d$"))return "电话";
            if(Regex.IsMatch(s,@"^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{5})?$"))return "色值";
            if(Regex.IsMatch(s,@"^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\)"))return "路径";
            return "文字";
        }
    }
    public string PinLabel => Pinned ? "取消置顶" : "置顶";
}
public sealed record Snapshot(Entry[] Items, string Draft = "", bool Dark = false, bool Grid = false, bool Paused = false);
public sealed class History
{
    public const int Limit=200, TextLimit=2_000_000;
    private readonly List<Entry> rows = new();
    private (Entry[] before,HashSet<int> removed,DateTime until)? undo;
    private int[] slots=[];
    public IReadOnlyList<Entry> Rows {
        get {
            var pins=FirstRegular;
            if(slots.Length==0||slots.Length!=pins||slots[^1]>=rows.Count)return rows;
            var result=new Entry[rows.Count];int fixedIndex=0,normal=pins;
            for(int i=0;i<result.Length;i++)
                result[i]=fixedIndex<slots.Length&&slots[fixedIndex]==i?rows[fixedIndex++]:rows[normal++];
            return result;
        }
    }
    public void SetSlots(IEnumerable<int> values){
        int[] positions=values.Distinct().Where(x=>x>=0&&x<rows.Count).Order().ToArray();
        slots=positions.Length==FirstRegular?positions:[];
    }
    public bool Reorder(Entry row,int delta){
        var list=Rows.ToList();int index=list.IndexOf(row);
        if(index<0||index+delta<0||index+delta>=list.Count)return false;
        list.RemoveAt(index);list.Insert(index+delta,row);
        SetView(list);return true;
    }
    private static readonly Regex Secret = new(
        """(?:验证码|校验码|动态码|一次性密码|verification code|one.time (?:code|password)|\botp\b)[^\d\n]{0,24}\d{4,8}(?!\d)|(?<!\d)\d{4,8}[^\d\n]{0,24}(?:验证码|校验码|verification code|\botp\b)|(?:password|passwd|密码|api[_ -]?key|access[_ -]?token|client_secret|token|encryption)["']?\s*[:=：]\s*["']?\S+|(?:bearer\s+|sk-|gh[pousr]_|github_pat_)[a-z0-9_.\-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|^\s*[a-f\d]{64}\s*$""",
        RegexOptions.IgnoreCase|RegexOptions.CultureInvariant, TimeSpan.FromMilliseconds(80));
    public static bool Accept(string? text)
    {
        if (string.IsNullOrWhiteSpace(text) || text.Length>TextLimit || text.Contains('\0')) return false;
        try {return !Secret.IsMatch(text);}
        catch(RegexMatchTimeoutException){return false;}
    }
    private readonly int capacity=Limit;
    public History(IEnumerable<Entry>? seeds=null,bool preserve=false)
    {
        if (seeds==null) return;
        if(preserve){rows.AddRange(seeds.OrderByDescending(x=>x.Pinned));capacity=Math.Max(Limit,rows.Count-FirstRegular);return;}
        rows.AddRange(seeds.Where(x=>x!=null && !string.IsNullOrEmpty(x.Text)).DistinctBy(x=>x.Text).OrderByDescending(x=>x.Pinned));
        Cap();
    }
    private int FirstRegular => rows.FindIndex(x=>!x.Pinned) is int i && i>=0 ? i : rows.Count;
    private void Cap()
    {
        int limit=FirstRegular+capacity;
        if(rows.Count>limit)rows.RemoveRange(limit,rows.Count-limit);
    }
    public bool Capture(string? text,DateTime now)
    {
        if(!Accept(text))return false;
        int i=rows.FindIndex(x=>x.Text==text);
        if(i>=0 && (rows[i].Pinned||i==FirstRegular))return false;
        if(i>=0)rows.RemoveAt(i);
        rows.Insert(FirstRegular,new(text!,now));Cap();return true;
    }
    public bool Pin(Entry row)
    {
        if(!rows.Remove(row))return false;
        rows.Insert(row.Pinned?FirstRegular:0,row with{Pinned=!row.Pinned});Cap();return true;
    }
    private void SetView(List<Entry> view){
        rows.Clear();rows.AddRange(view.OrderByDescending(x=>x.Pinned));
        SetSlots(Enumerable.Range(0,view.Count).Where(i=>view[i].Pinned));
    }
    public bool Remove(Entry row, DateTime now)=>RemoveMany([row],now)>0;
    public int RemoveMany(IEnumerable<Entry> items,DateTime now){
        var view=Rows.ToArray();
        var selected=items.ToHashSet(ReferenceEqualityComparer.Instance);
        var indices=Enumerable.Range(0,view.Length).Where(i=>selected.Contains(view[i])).ToHashSet();
        if(indices.Count==0)return 0;
        undo=(view,indices,now.AddSeconds(8));
        SetView(view.Where((_,i)=>!indices.Contains(i)).ToList());
        return indices.Count;
    }
    public void Prune(string text){
        if(rows.Any(x=>!x.Pinned&&x.Text==text))SetView(Rows.Where(x=>x.Pinned||x.Text!=text).ToList());
        if(undo is { } s&&s.removed.Any(i=>s.before[i].Text==text))Forget();
    }
    public void Forget()=>undo=null;
    public int Restored{get;private set;}
    public bool Undo(DateTime now){
        Restored=0;var state=undo;undo=null;
        if(state is not { } s||now>s.until)return false;
        var current=Rows.ToList();
        var incoming=current.Where(x=>!s.before.Any(old=>ReferenceEquals(old,x))).Select(x=>x.Text).ToHashSet();
        int space=capacity-(rows.Count-FirstRegular);
        // Anchor to the next surviving item, including any adjacent restored items.
        int at=current.Count;
        for(int i=s.before.Length-1;i>=0;i--){
            var entry=s.before[i];
            if(!s.removed.Contains(i)){
                int pos=current.FindIndex(x=>ReferenceEquals(x,entry));
                if(pos>=0)at=pos;
            }else if(!incoming.Contains(entry.Text)&&(entry.Pinned||space>0)){
                current.Insert(at,entry);Restored++;
                if(!entry.Pinned)space--;
            }
        }
        if(Restored==0)return false;
        SetView(current);return true;
    }
    public Entry[] Search(string phrase,int filter,Func<string,string>? tags=null)
    {
        var words=phrase.Split((char[]?)null,StringSplitOptions.RemoveEmptyEntries|StringSplitOptions.TrimEntries);
        return Rows.Where(x=>(filter==0||filter==1&&x.Pinned||filter==2&&x.Link||filter==3&&x.Kind=="图片")
            && words.All(s=>x.Text.Contains(s,StringComparison.OrdinalIgnoreCase)||tags?.Invoke(x.Text).Contains(s,StringComparison.OrdinalIgnoreCase)==true)).ToArray();
    }
}
public static class Delivery
{
    public static bool Allowed(nint original,nint actual,uint oldPid,uint currentPid,uint self,
        uint savedSequence,uint sequence,bool keysReleased) =>
        original!=0&&original==actual&&oldPid!=0&&oldPid==currentPid&&self!=currentPid&&
        savedSequence==sequence&&keysReleased;
    public static (ushort modifier,ushort key,bool extended) Chord(bool grid) => grid
        ? ((ushort)0x2a,(ushort)0x52,true) : ((ushort)0x1d,(ushort)0x2f,false);
}
