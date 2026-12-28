using System.Text.Json.Nodes;
using System.IO.Compression;
using System.Text.RegularExpressions;
using System.Security.Cryptography;
using System.Text;

namespace Qingyan;

public sealed record MigrationResult(Profile Profile,string Summary,string Fingerprint);
public static class Migration
{
    public static readonly Regex Asset=new(@"\A(?:background-[ab]\.jpg|qingyan-notebook/[0-9a-f]{32}\.(?:png|json)|desktop-pins/(?:cards\.json|[0-9a-f]{32}\.png)|clipmini-memory/[0-9a-f]{32}\.bmp|clipmini-v3-images/[0-9]{8}-[0-9]{6}(?:-[0-9]{1,2})?\.bmp)\z",RegexOptions.CultureInvariant);
    public static void Plain(string path){
        if((File.Exists(path)||Directory.Exists(path))&&File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidDataException("资料包含链接，请使用普通本地文件");
    }
    // Match Python json.dumps(sort_keys=True,ensure_ascii=False,separators=(",",":")).
    static string Quote(string input){
        var sb=new StringBuilder("\"");
        foreach(var c in input)sb.Append(c switch{
            '\n'=>"\\n",'\r'=>"\\r",'\t'=>"\\t",'\b'=>"\\b",'\f'=>"\\f",'"'=>"\\\"", '\\'=>"\\\\",
            <' '=>"\\u"+((int)c).ToString("x4"), _=>c.ToString()});
        return sb.Append('"').ToString();
    }
    public static string Canonical(JsonNode? v)=>v switch{
        null=>"null",JsonObject o=>"{"+string.Join(",",o.OrderBy(x=>x.Key,StringComparer.Ordinal).Select(x=>Quote(x.Key)+":"+Canonical(x.Value)))+"}",
        JsonArray a=>"["+string.Join(",",a.Select(Canonical))+"]",
        JsonValue j when j.TryGetValue<string>(out var str)=>Quote(str),_=>v.ToJsonString()};
    internal static void Rebase(Profile profile,string dest,JsonObject row,bool write=true){
        bool changed=false;
        void Fix(JsonNode? n){
            if(n is JsonObject o){foreach(var key in o.Select(x=>x.Key).ToArray())Fix(o[key]);}
            if(n is JsonArray a){foreach(var element in a.ToArray())Fix(element);}
            if(n is JsonValue val&&val.TryGetValue<string>(out var str)&&str.Contains("qingyan-notebook/")){
                var next=Regex.Replace(str,"file:/[^\"<>\\r\\n]*?/qingyan-notebook/([0-9a-f]{32}\\.png)",m=>{
                    string name="qingyan-notebook/"+m.Groups[1].Value;
                    return File.Exists(profile.Asset(name))?new Uri(Path.Combine(dest,name)).AbsoluteUri:m.Value;},
                    RegexOptions.CultureInvariant,TimeSpan.FromSeconds(3));
                if(next!=str){val.ReplaceWith(next);changed=true;}
            }
        }
        foreach(string key in new[]{"rich","links","floats"}){
            Fix(row[key]);
            if(row["p4_original"] is JsonObject saved)Fix(saved[key]);
        }
        if(write&&changed)J.Replace(profile.Asset("qingyan-notebook/"+row.S("uid")+".json"),row.ToJsonString());
    }
    public static JsonObject Normalize(JsonObject input,bool clean=true){
        var data=(JsonObject)input.DeepClone();
        if(data.S("format")=="lenny-backup-1"){
            var doc=data["journal"]!.DeepClone().AsObject();
            foreach(var key in new[]{"task_options","snippets"})doc[key]=data[key]?.DeepClone();
            data=doc;
        }
        if(!new[]{"notes","history","tasks","pinned","pages","snippets"}.Any(k=>data[k] is JsonArray))throw new InvalidDataException("未找到轻延数据");
        foreach(var k in new[]{"notes","history","tasks","pinned","pages"})data.A(k);
        foreach(var item in data.A("history").Concat(data.A("pinned")))if(item is not JsonValue v||!v.TryGetValue<string>(out _))throw new InvalidDataException("剪贴板内容无效");
        foreach(var key in new[]{"notes","tasks","pages"}){
            var ids=new HashSet<string>();int index=0;var counts=new Dictionary<string,int>();
            foreach(var x in data.A(key).OfType<JsonObject>()){
                var field=key=="pages"?"title":"text";
                if(x[field] is not JsonValue v||!v.TryGetValue<string>(out _))throw new InvalidDataException("缺少正文");
                if(key=="notes"){
                    x["date"]??="";x["time"]??="";x.A("tags");
                    if(x.A("tags").Any(tag=>tag is not JsonValue t||!t.TryGetValue<string>(out _)))throw new InvalidDataException("标签格式不正确");
                }
                if(key=="pages"&&x.S("kind") is not ("notes" or "tasks"))throw new InvalidDataException("页面类型不正确");
                if(string.IsNullOrEmpty(x.S("id"))||!ids.Add(x.S("id"))){
                    if(key!="notes"&&x.S("id")!="")throw new InvalidDataException("页面或待办编号重复");
                    string hash=J.Hash(Canonical(x));
                    int ordinal=counts[hash]=counts.GetValueOrDefault(hash)+1;
                    x["id"]=J.Named(key=="notes"?$"clipmini/{hash}/{ordinal}":key+index+hash);
                    if(!ids.Add(x.S("id")))throw new InvalidDataException("编号冲突");
                }
                
                if(key=="tasks"){x["created"]??=J.Now;x["due"]??="";x["completed"]??="";}
                index++;
            }
            if(index!=data.A(key).Count)throw new InvalidDataException("记录格式不完整");
        }
        if(clean){
            foreach(var k in data.Select(x=>x.Key).ToArray())if(new[]{"sync","qt_pair","qt_sync","pairing","token","api_key","cloud_"}.Any(p=>k.StartsWith(p,StringComparison.OrdinalIgnoreCase)))data.Remove(k);
            if(data["floating"] is JsonObject prefs){
                foreach(string key in new[]{"p5_live","p5_direct","p5_mini_direct","p4_auto_sync","p4_check_updates","p4_glass_allowed","p4_clean_history","p4_last_query","p4_last_mode"})prefs.Remove(key);
            }
            data.Remove("preview_sync");data["privacy_mode"]="offline";data["auto_archive"]=false;data["qt_sync_enabled"]=false;data["sync"]=new JsonObject();
        }
        return data;
    }
    static string StreamHash(Stream read,Stream? write,long len){
        using var digest=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] buf=new byte[81920];int n;long actual=0;
        while((n=read.Read(buf))>0){
            if((actual+=n)>len)throw new InvalidDataException("文件大小已变化");
            digest.AppendData(buf,0,n);write?.Write(buf,0,n);
        }
        if(actual!=len)throw new InvalidDataException("文件不完整");
        return J.Hex(digest.GetHashAndReset());
    }
    static JsonObject Unpack(string file,Profile output){
        using var z=ZipFile.OpenRead(file);
        var m=z.GetEntry("manifest.json")??throw new InvalidDataException("备份没有清单");
        if(m.Length>32*1024*1024 || z.Entries.Count>100000 || z.Entries.Sum(e=>e.Length)>64L*1024*1024*1024)throw new InvalidDataException("备份超出容量上限");
        JsonObject meta;
        using(var reader=m.Open())meta=JsonNode.Parse(reader)!.AsObject();
        if(meta.S("format")!="qingyan.profile.1"||meta["clips"]?.GetValueKind() is not (System.Text.Json.JsonValueKind.True or System.Text.Json.JsonValueKind.False))throw new InvalidDataException("备份版本不支持");
        var hashes=meta.O("hashes");
        if(new DriveInfo(Path.GetPathRoot(output.Root)!).AvailableFreeSpace < z.Entries.Sum(e=>e.Length)+ (z.GetEntry("profile.json")?.Length??0))throw new IOException("可用空间不足");
        if(hashes.Count+1!=z.Entries.Count||z.Entries.Select(e=>e.FullName).Distinct(StringComparer.OrdinalIgnoreCase).Count()!=z.Entries.Count)throw new InvalidDataException("备份清单不一致");
        JsonObject? doc=null;
        foreach(var entry in z.Entries){
            string k=entry.FullName;
            if(k=="manifest.json")continue;
            if(!hashes.ContainsKey(k))throw new InvalidDataException("多余的备份条目");
            using var input=entry.Open();string digest;
            if(k=="profile.json"){
                if(entry.Length>512L*1024*1024)throw new InvalidDataException("资料索引过大");
                using var memory=new MemoryStream();digest=StreamHash(input,memory,entry.Length);memory.Position=0;
                doc=JsonNode.Parse(memory)!.AsObject();
            }else{
                string path=output.Asset(k);Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                using var target=new FileStream(path,FileMode.CreateNew,FileAccess.Write);
                digest=StreamHash(input,target,entry.Length);
            }
            if(digest!=hashes.S(k))throw new InvalidDataException("备份校验失败");
        }
        if(doc?["fields"] is not JsonObject fields||doc["tables"] is not JsonObject)throw new InvalidDataException("备份缺少内容");
        if(!meta.B("clips")){
            if(hashes.Any(x=>x.Key.StartsWith("clipmini-v3-images/")))throw new InvalidDataException("备份中有未声明的剪贴板图片");
            RemoveClips(fields,doc.O("tables"));
        }
        return doc;
    }
    static void RemoveClips(JsonObject f,JsonObject tables){
        foreach(string k in new[]{"pinned","history","clip_slots"})f[k]=new JsonArray();
        f["clip_tags"]=new JsonObject();(f["preview4"] as JsonObject)?.Remove("dates");tables["album_import"]=new JsonArray();
        if(f["content_links"] is JsonArray links)
            for(int i=links.Count-1;i>=0;i--)if(links[i] is JsonArray pair&&pair.Any(x=>x?[0]?.ToString()=="剪贴板"))links.RemoveAt(i);
    }
    static void CopySafe(string source,string target,Dictionary<string,string> seen,bool sqlite=false){
        Plain(source);Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        using var src=new FileStream(source,FileMode.Open,FileAccess.Read,sqlite?FileShare.ReadWrite:FileShare.Read);
        string hash;
        using(var dst=new FileStream(target,FileMode.CreateNew,FileAccess.Write))hash=StreamHash(src,dst,src.Length);
        if(J.HashFile(target)!=hash)throw new InvalidDataException("复制核验失败");
        seen[source]=hash;File.SetLastWriteTimeUtc(target,File.GetLastWriteTimeUtc(source));
    }
    public static MigrationResult Import(string file,string destination,bool audit=false){
        string source=Path.GetFullPath(file), dest=Path.GetFullPath(destination);
        Plain(source);Plain(dest);
        if(!File.Exists(source)||Directory.Exists(dest)||File.Exists(dest))throw new IOException("来源不存在或目标已存在");
        string temp=dest+"."+J.Id()+".partial";
        Directory.CreateDirectory(temp);
        var proposed=new Profile(temp);var note="";string signature;
        try{
            JsonObject doc;
            if(source.EndsWith(".qybackup",StringComparison.OrdinalIgnoreCase)){
                signature=J.HashFile(source);doc=Unpack(source,proposed);if(signature!=J.HashFile(source))throw new IOException("备份已被改动");
            }else{
                var seen=new Dictionary<string,string>();string root=Path.GetDirectoryName(source)!;Plain(root);
                bool sql=source.EndsWith(".sqlite",StringComparison.OrdinalIgnoreCase);
                bool standard=sql||Path.GetFileName(source) is "clipmini.json" or "clipmini.json.bak";
                if(standard&&File.Exists(Path.Combine(root,"clipmini-v3.lock")))throw new IOException("请从托盘退出旧版后再导入，旧版数据目录仍被锁定");
                if(sql){
                    if(File.Exists(source+"-journal"))throw new IOException("发现未完成事务，请用旧版正常退出后再导入");
                    var scratch=new Profile(Path.Combine(temp,"read"));bool wal=File.Exists(source+"-wal");
                    CopySafe(source,scratch.DbFile,seen,true);
                    if(wal)CopySafe(source+"-wal",scratch.DbFile+"-wal",seen,true);
                    doc=scratch.Pack(true);Directory.Delete(scratch.Root,true);
                    if(wal!=File.Exists(source+"-wal"))throw new IOException("数据库状态已变化");
                }else{
                    if(!source.EndsWith(".json",StringComparison.OrdinalIgnoreCase)&&!source.EndsWith(".json.bak",StringComparison.OrdinalIgnoreCase))throw new InvalidDataException("请选择数据库、JSON 或完整备份");
                    seen[source]=J.HashFile(source);
                    var legacy=JsonNode.Parse(File.ReadAllText(source))!.AsObject();
                    doc=new JsonObject{["fields"]=legacy,["tables"]=new JsonObject()};
                }
                if(standard){
                    var src=new Profile(root);var paths=src.Assets().Order().ToArray();
                    foreach(string name in paths)CopySafe(src.Asset(name),proposed.Asset(name),seen);
                    var archiveDir=Path.Combine(root,"lenny-backups");Plain(archiveDir);
                    if(Directory.Exists(archiveDir)){
                        foreach(string path in Directory.EnumerateFiles(archiveDir)){
                            string name=Path.GetFileName(path);
                            if(name.EndsWith(".json",StringComparison.OrdinalIgnoreCase)||name.EndsWith(".qybackup",StringComparison.OrdinalIgnoreCase)){
                                CopySafe(path,Path.Combine(temp,"legacy-backups",name),seen);
                            }
                        }
                    }
                    var older=Path.Combine(root,"clipmini-images");Plain(older);
                    if(Directory.Exists(older)){
                        foreach(var p in Directory.EnumerateFiles(older)){
                            string name="clipmini-v3-images/"+Path.GetFileName(p);
                            if(!Asset.IsMatch(name))continue;
                            string target=proposed.Asset(name);
                            if(!File.Exists(target))CopySafe(p,target,seen);
                            else if(J.HashFile(p)!=J.HashFile(target))CopySafe(p,Path.Combine(temp,"legacy-images",Path.GetFileName(p)),seen);
                        }
                    }
                    if(!paths.SequenceEqual(src.Assets().Order()))throw new IOException("附件列表已变化");
                }
                if(standard&&File.Exists(Path.Combine(root,"clipmini-v3.lock")))throw new IOException("旧版已重新打开");
                // Windows SQLite keeps writable handles even when no writer is active.
                // Recheck both source digests and sidecar state before accepting the snapshot.
                string Recheck(string path){
                    if(!sql || (path!=source && path!=source+"-wal"))return J.HashFile(path);
                    using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite);
                    return J.Hex(SHA256.HashData(stream));
                }
                if(sql && (File.Exists(source+"-journal") || seen.ContainsKey(source+"-wal")!=File.Exists(source+"-wal")))throw new IOException("数据库状态已变化");
                if(seen.Any(pair=>Recheck(pair.Key)!=pair.Value))throw new IOException("导入期间源文件已变化");
                signature=J.Hash(string.Join("\n",seen.OrderBy(x=>x.Key).Select(x=>Path.GetRelativePath(root,x.Key)+":"+x.Value)));
            }
            var f=Normalize(doc.O("fields"));(f["image_cleanup"] as JsonObject)?.Remove("preview_enabled");doc["fields"]=f;
            _=Sync.Journal(f);
            if(f["clip_tags"] is not null and not JsonObject||f["task_options"] is not null and not JsonObject||
                f["floating"] is not null and not JsonObject||f["clip_rules"] is not null and not JsonArray||
                f["preview4"] is not null and not JsonObject)throw new InvalidDataException("旧版设置格式无效");
            var tables=doc.O("tables");
            if(!tables.ContainsKey("album_import"))foreach(var value in f.A("pinned"))if(value!.ToString().StartsWith("[图片] "))tables.A("album_import").Add(new JsonArray(value.DeepClone()));
            proposed.Create(doc);
            var disk=proposed.Pack();
            if(!JsonNode.DeepEquals(f,disk["fields"]))throw new InvalidDataException("写入后的字段不一致");
            foreach(var (name,rows) in tables)if(!JsonNode.DeepEquals(rows,disk["tables"]![name]))throw new InvalidDataException("写入核对失败 "+name);
            var cards=proposed.Cards();var books=proposed.Books().ToArray();
            foreach(var book in books)Rebase(proposed,dest,book);
            if(cards.Any(c=>c is not JsonObject))throw new InvalidDataException("贴签数据无效");
            int missing=f.A("pinned").Concat(f.A("history")).Count(v=>v!.ToString().StartsWith("[图片] ")&&proposed.Image(v.ToString())==null);
            missing+=tables.A("memory_entries").OfType<JsonArray>().Count(a=>a[2]?.ToString()=="1"&&!File.Exists(proposed.Asset("clipmini-memory/"+a[0]+".bmp")));
            missing+=cards.OfType<JsonObject>().Count(c=>c.S("kind")=="image"&&!File.Exists(proposed.Asset("desktop-pins/"+c.S("id")+".png")));
            if(missing>0)note=$"\n有 {missing} 个截图引用缺少源文件，保留引用。";
            string summary=$"记录 {f.A("notes").Count}  ·  待办 {f.A("tasks").Count}  ·  页面 {f.A("pages").Count}\n普通历史 {f.A("history").Count}  ·  置顶 {f.A("pinned").Count}  ·  收藏 {tables.A("memory_entries").Count}\n灵感与备忘录 {books.Length}  ·  贴签 {cards.Count}  ·  草稿 {tables.A("local_draft").Count}"+note;
            if(audit){
                string auditDir=dest+"."+J.Id()+".verify";
                Directory.CreateDirectory(auditDir);
                try{
                    string backup=Path.Combine(auditDir,"roundtrip.qybackup");
                    Backup(proposed,backup);
                    var restored=Import(backup,Path.Combine(auditDir,"restored"));
                    if(!JsonNode.DeepEquals(disk,restored.Profile.Pack())||summary!=restored.Summary)
                        throw new InvalidDataException("完整备份还原后的字段或数量不一致，已停止切换");
                    Recovery.AuditAssets(proposed,restored.Profile);
                }finally{Directory.Delete(auditDir,true);}
            }
            File.WriteAllText(Path.Combine(temp,"import.id"),signature);
            Directory.Move(temp,dest);
            return new(new Profile(dest),summary,signature);
        }finally{if(Directory.Exists(temp))Directory.Delete(temp,true);}
    }
    public static void Backup(Profile profile,string target,bool clips=true){
        if(File.Exists(target))throw new IOException("目标文件已存在，不会覆盖");
        string work=target+"."+J.Id()+".tmp";
        var doc=profile.Pack();var f=Normalize(doc.O("fields"));(f["image_cleanup"] as JsonObject)?.Remove("preview_enabled");doc["fields"]=f;
        if(!clips)RemoveClips(f,doc.O("tables"));
        var hashes=new JsonObject();var books=profile.Books().ToArray();
        var counts=new JsonObject{["记录"]=f.A("notes").Count,["待办"]=f.A("tasks").Count,["灵感"]=books.Count(x=>!x.B("book")),["备忘录"]=books.Count(x=>x.B("book")),["记忆"]=doc.O("tables").A("memory_entries").Count,["剪贴板"]=f.A("history").Count+f.A("pinned").Count,["图片"]=0,["外部引用"]=books.Sum(x=>x.A("links").Count(a=>a.S("url").StartsWith("file:")&&!a.S("url").Contains("qingyan-notebook/")))};
        var meta=new JsonObject{["format"]="qingyan.profile.1",["created"]=DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"),["clips"]=clips,["hashes"]=hashes,["counts"]=counts};
        var verify=new Profile(work+".check");
        try{
            using(var z=ZipFile.Open(work,ZipArchiveMode.Create)){
                void Text(string name,JsonObject node){
                    var bytes=Encoding.UTF8.GetBytes(node.ToJsonString());
                    using var dst=z.CreateEntry(name).Open();dst.Write(bytes);
                    if(name!="manifest.json")hashes[name]=J.Hex(SHA256.HashData(bytes));
                }
                Text("profile.json",doc);
                foreach(string name in profile.Assets()){
                    if(!clips&&name.StartsWith("clipmini-v3-images/"))continue;
                    using var input=File.OpenRead(profile.Asset(name));using var dst=z.CreateEntry(name,CompressionLevel.Fastest).Open();
                    hashes[name]=StreamHash(input,dst,input.Length);
                    if(!name.EndsWith(".json"))counts["图片"]=counts.N("图片")+1;
                }
                Text("manifest.json",meta);
            }
            Directory.CreateDirectory(verify.Root);Unpack(work,verify);File.Move(work,target);
        }finally{if(Directory.Exists(verify.Root))Directory.Delete(verify.Root,true);if(File.Exists(work))File.Delete(work);}
    }
}
