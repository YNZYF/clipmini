using Microsoft.Data.Sqlite;
using System.Text.Json.Nodes;
using System.Text.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.IO.Compression;

namespace Qingyan;

public static class J
{
    public static string S(this JsonNode? row,string key,string fallback="")=>row?[key]?.ToString()??fallback;
    public static bool B(this JsonNode? row,string key,bool fallback=false)=>row?[key]?.ToString().Equals("true",StringComparison.OrdinalIgnoreCase)??fallback;
    public static int N(this JsonNode? row,string key,int fallback=0)=>int.TryParse(row.S(key),out var n)?n:fallback;
    public static JsonArray A(this JsonObject row,string key)=>(row[key]??=new JsonArray()).AsArray();
    public static JsonObject O(this JsonObject row,string key)=>(row[key]??=new JsonObject()).AsObject();
    public static string Id()=>Guid.NewGuid().ToString("N");
    public static string Day(DateTime date)=>date.ToString("yyyy-MM-dd",System.Globalization.CultureInfo.InvariantCulture);
    public static string Now=>Day(DateTime.Today);
    public static string Hex(byte[] bytes)=>Convert.ToHexStringLower(bytes);
    public static string Hash(string text)=>Hex(SHA256.HashData(Encoding.UTF8.GetBytes(text)));
    public static string HashFile(string p){using var f=File.OpenRead(p);return Hex(SHA256.HashData(f));}
    public static void Replace(string p,string data){
        Directory.CreateDirectory(Path.GetDirectoryName(p)!);
        string temp=p+"."+Id()+".tmp";
        try{
            using(var f=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){f.Write(Encoding.UTF8.GetBytes(data));f.Flush(true);}
            File.Move(temp,p,true);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
    // RFC 9562 name identifiers retain the same task successor IDs as the old client.
    public static string Named(string key){
        var ns=Guid.Parse("6ba7b811-9dad-11d1-80b4-00c04fd430c8").ToByteArray(true);
        byte[] h=SHA1.HashData([..ns,..Encoding.UTF8.GetBytes(key)]);
        h[6]=(byte)((h[6]&15)|80);h[8]=(byte)((h[8]&63)|128);return Hex(h[..16]);
    }
}

public sealed class Profile
{
    public const string DB="clipmini-v3.sqlite";
    public string Root{get;}
    public PageHistory UndoLog{get;}=new();
    public string DbFile=>Path.Combine(Root,DB);
    public static readonly Dictionary<string,string> Tables=new(){
        ["local_draft"]="page TEXT PRIMARY KEY,body TEXT NOT NULL",
        ["recovery"]="id INTEGER PRIMARY KEY AUTOINCREMENT,stamp INTEGER,page TEXT,day TEXT,kind TEXT,body TEXT",
        ["memory_entries"]="uid TEXT PRIMARY KEY,source TEXT NOT NULL,picture INTEGER NOT NULL,stamp TEXT NOT NULL,fingerprint TEXT NOT NULL UNIQUE",
        ["album_import"]="source TEXT PRIMARY KEY",
        ["focus_clock"]="id INTEGER PRIMARY KEY,task TEXT,duration INTEGER,remaining REAL,deadline REAL,rest INTEGER",
        ["focus_stats"]="day TEXT,task TEXT,seconds INTEGER,rounds INTEGER,PRIMARY KEY(day,task)",
        ["focus_plan"]="id INTEGER PRIMARY KEY,settings TEXT,seq INTEGER,task TEXT,stage TEXT",
        ["local_placement"]="scope TEXT PRIMARY KEY,layout TEXT NOT NULL",
        ["sheet_bounds"]="page TEXT PRIMARY KEY,x INTEGER,y INTEGER,w INTEGER,h INTEGER",
        ["ai_history"]="id TEXT PRIMARY KEY,updated TEXT NOT NULL,kind TEXT NOT NULL,model TEXT NOT NULL,turns TEXT NOT NULL",
        ["ai_usage"]="day TEXT,model TEXT,calls INTEGER,reported INTEGER,tokens INTEGER,PRIMARY KEY(day,model)"};
    public Profile(string root){Root=Path.GetFullPath(root);}
    public SqliteConnection Connect(bool create=false,bool read=false){
        var c=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=DbFile,Pooling=false,
            Mode=read?SqliteOpenMode.ReadOnly:create?SqliteOpenMode.ReadWriteCreate:SqliteOpenMode.ReadWrite,DefaultTimeout=3}.ToString());
        try{
            c.Open();Exec(c,"PRAGMA trusted_schema=OFF;PRAGMA busy_timeout=3000;PRAGMA synchronous=FULL;");return c;
        }catch{c.Dispose();throw;}
    }
    public static SqliteCommand Cmd(SqliteConnection c,string sql,params object?[] args){
        var q=c.CreateCommand();q.CommandText=sql;
        for(int i=0;i<args.Length;i++)q.Parameters.AddWithValue("$p"+i,args[i]??DBNull.Value);return q;
    }
    public static void Exec(SqliteConnection c,string sql,params object?[] args){using var q=Cmd(c,sql,args);q.ExecuteNonQuery();}
    public static object? One(SqliteConnection c,string sql,params object?[] args){using var q=Cmd(c,sql,args);return q.ExecuteScalar();}
    public static JsonObject Fields(SqliteConnection c){
        var obj=new JsonObject();
        using var q=Cmd(c,"SELECT name,body FROM fields");
        using var r=q.ExecuteReader();while(r.Read())obj.Add(r.GetString(0),JsonNode.Parse(r.GetString(1)));return obj;
    }
    public JsonObject Load(params string[] keys){
        using var c=Connect(read:true);
        if(keys.Length==0)return Fields(c);
        var obj=new JsonObject();
        string names=string.Join(",",keys.Select((_,i)=>"$p"+i));
        using var q=Cmd(c,"SELECT name,body FROM fields WHERE name IN ("+names+")",keys);
        using var r=q.ExecuteReader();
        while(r.Read())obj.Add(r.GetString(0),JsonNode.Parse(r.GetString(1)));
        return obj;
    }
    public static void Set(SqliteConnection c,string key,JsonNode? value)=>Exec(c,"INSERT OR REPLACE INTO fields VALUES($p0,$p1)",key,value?.ToJsonString()??"null");
    public void Transaction(Action<SqliteConnection> apply){
        using var c=Connect();Exec(c,"BEGIN IMMEDIATE");
        try{apply(c);Exec(c,"COMMIT");}catch{Exec(c,"ROLLBACK");throw;}
    }
    public void Change(string[] keys,Action<JsonObject> fn){
        Transaction(c=>{
            var data=new JsonObject();
            foreach(var k in keys)if(One(c,"SELECT body FROM fields WHERE name=$p0",k) is string v)data[k]=JsonNode.Parse(v);
            fn(data);foreach(var pair in data)Set(c,pair.Key,pair.Value);
        });
    }
    public static void CheckDb(SqliteConnection c){
        if(One(c,"PRAGMA integrity_check")?.ToString()!="ok")throw new InvalidDataException("数据库完整性检查未通过");
    }
    public JsonObject Pack(bool legacy=false){
        using var c=Connect(read:true);Exec(c,"BEGIN");CheckDb(c);
        var schema=new HashSet<string>();
        using(var q=Cmd(c,"SELECT name FROM sqlite_master WHERE type='table'"))using(var r=q.ExecuteReader())while(r.Read())schema.Add(r.GetString(0));
        var version=Convert.ToInt32(One(c,"PRAGMA user_version"));
        if(version is not (0 or 1))throw new InvalidDataException("不支持此数据库版本");
        JsonObject fields;
        if(version==1&&schema.Contains("fields")){
            fields=Fields(c);
            foreach(string k in new[]{"notes","tasks","pages","history","pinned"})
                if(fields[k] is not JsonArray)throw new InvalidDataException("缺少旧版字段 "+k);
        }else if(version==0&&schema.Contains("state")&&legacy)
            fields=JsonNode.Parse((string)One(c,"SELECT body FROM state WHERE id=1")!)!.AsObject();
        else throw new InvalidDataException("不是可识别的轻延数据库");
        if(schema.Any(k=>!Tables.ContainsKey(k)&&k is not ("state" or "fields")&&!k.StartsWith("sqlite_")))throw new InvalidDataException("数据库包含未识别的表，请保留原件");
        var tables=new JsonObject();
        foreach(var name in Tables.Keys.Where(schema.Contains)){
            var rows=tables.A(name);
            using var q=Cmd(c,"SELECT * FROM "+name+" ORDER BY rowid");
            using var r=q.ExecuteReader();
            while(r.Read()){
                var row=new JsonArray();
                for(int i=0;i<r.FieldCount;i++){
                    if(r.IsDBNull(i))row.Add((JsonNode?)null);
                    else if(r.GetValue(i) is byte[] blob)row.Add(new JsonObject{["blob"]=Convert.ToBase64String(blob)});
                    else row.Add(JsonSerializer.SerializeToNode(r.GetValue(i)));
                }
                rows.Add(row);
            }
        }
        return new JsonObject{["fields"]=fields,["tables"]=tables};
    }
    public void Create(JsonObject data){
        Directory.CreateDirectory(Root);
        if(File.Exists(DbFile))throw new IOException("目标已有数据库");
        using var db=Connect(true);
        Exec(db,"BEGIN IMMEDIATE");
        Exec(db,"CREATE TABLE fields(name TEXT PRIMARY KEY,body TEXT NOT NULL);CREATE VIEW state AS SELECT 1 AS id,json_group_object(name,json(body)) AS body FROM fields;PRAGMA user_version=1");
        foreach(var kv in data.O("fields"))Set(db,kv.Key,kv.Value);
        var tables=data.O("tables");
        if(tables.Any(pair=>!Tables.ContainsKey(pair.Key)))throw new InvalidDataException("未知的表");
        foreach(var (name,schema) in Tables){
            Exec(db,"CREATE TABLE "+name+"("+schema+")");
            if(tables[name] is null)continue;
            int n=Convert.ToInt32(One(db,"SELECT COUNT(*) FROM pragma_table_info($p0)",name));
            var statement="INSERT INTO "+name+" VALUES("+string.Join(",",Enumerable.Range(0,n).Select(i=>"$p"+i))+")";
            foreach(var item in tables[name]!.AsArray()){
                if(item is not JsonArray row||row.Count!=n)throw new InvalidDataException("表结构不符 "+name);
                var args=row.Select<JsonNode?,object?>(x=>x switch{
                    null=>null,JsonObject ob when ob.Count==1&&ob["blob"]!=null=>Convert.FromBase64String(ob.S("blob")),
                    JsonValue v when v.TryGetValue<string>(out var str)=>str,
                    JsonValue v when v.TryGetValue<long>(out var l)=>l,
                    JsonValue v when v.TryGetValue<int>(out var j)=>j,
                    JsonValue v when v.TryGetValue<double>(out var d)=>d,
                    _=>throw new InvalidDataException("不支持的列值")}).ToArray();
                Exec(db,statement,args);
            }
        }
        Exec(db,"CREATE INDEX recovery_age ON recovery(stamp);CREATE INDEX recovery_lookup ON recovery(page,day,stamp);COMMIT");CheckDb(db);
    }
    public string Asset(string relative){
        if(!Migration.Asset.IsMatch(relative))throw new InvalidDataException("无效资源名");
        string p=Path.Combine(Root,relative.Replace('/',Path.DirectorySeparatorChar));
        Migration.Plain(Root);Migration.Plain(Path.GetDirectoryName(p)!);Migration.Plain(p);return p;
    }
    public string? Image(string text){
        if(!Regex.IsMatch(text,@"^\[图片\] \d{8}-\d{6}(-\d{1,2})?\.bmp\z"))return null;
        var p=Asset("clipmini-v3-images/"+text[5..]);return File.Exists(p)?p:null;
    }
    public IEnumerable<string> Assets(){
        foreach(var name in new[]{"background-a.jpg","background-b.jpg","desktop-pins","qingyan-notebook","clipmini-v3-images","clipmini-memory"}){
            var path=Path.Combine(Root,name);Migration.Plain(path);
            if(File.Exists(path)&&Migration.Asset.IsMatch(name))yield return name;
            if(!Directory.Exists(path))continue;
            foreach(var file in Directory.EnumerateFiles(path)){
                Migration.Plain(file);string key=name+"/"+Path.GetFileName(file);
                if(Migration.Asset.IsMatch(key))yield return key;
            }
        }
    }
    public IEnumerable<JsonObject> Books(){
        foreach(string k in Assets().Where(s=>s.StartsWith("qingyan-notebook/")&&s.EndsWith(".json"))){
            var row=JsonNode.Parse(File.ReadAllText(Asset(k)))!.AsObject();
            if(row.S("uid")!=Path.GetFileNameWithoutExtension(k)||row["body"]==null)throw new InvalidDataException("无效的笔记索引");
            yield return row;
        }
    }
    public JsonArray Cards()=>File.Exists(Asset("desktop-pins/cards.json"))?JsonNode.Parse(File.ReadAllText(Asset("desktop-pins/cards.json")))!.AsArray():new();
}
