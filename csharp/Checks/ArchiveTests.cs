using Qingyan;
using System.Text.Json.Nodes;
internal static class ArchiveTests
{
    internal static void Run(Action<bool,string> test){
        var dir=Directory.CreateTempSubdirectory();
        try{
            string root=dir.FullName;
            string src=Path.Combine(root,"clipmini.json");
            File.WriteAllText(src,"""{"pinned":["[图片] 20260101-123455.bmp"],"history":["[图片] 20260101-123456.bmp"],"notes":[{"text":"原文","date":"2026-12-27"}],"snippets":[],"task_options":{}}""");
            J.Replace(Path.Combine(root,"lenny-backups","old.json"),"old data");
            string img=Path.Combine(root,"clipmini-images");Directory.CreateDirectory(img);
            foreach(var n in new[]{"123455","123456","123457"}){
                var path=Path.Combine(img,"20260101-"+n+".bmp");
                using(var f=new BinaryWriter(File.Create(path))){
                    f.Write((ushort)0x4d42);f.Write(58);f.Write(0);f.Write(54);f.Write(40);f.Write(1);f.Write(1);f.Write((ushort)1);f.Write((ushort)24);f.Write(0);f.Write(4);
                    f.Write(new byte[20]);
                }
                if(n=="123457")File.WriteAllText(path,"invalid");
                File.SetLastWriteTime(path,new DateTime(2026,1,1));
            }
            var p=Migration.Import(src,Path.Combine(root,"copy")).Profile;
            test(File.ReadAllText(Path.Combine(p.Root,"legacy-backups","old.json"))=="old data","Retain old backup directory");
            var expired=LocalArchive.Expired(p,p.Load(),7,new DateTime(2026,2,1));
            test(expired.SequenceEqual(new[]{"[图片] 20260101-123456.bmp"}),"Old BMP eligible, pinned and unrelated files protected");
            test(LocalArchive.Expired(p,p.Load(),0,new DateTime(2026,2,1)).Count==0,"Disable retention");
            new Work(p).Collect(expired[0]);File.Delete(p.Image(expired[0])!);
            test(Directory.GetFiles(Path.Combine(p.Root,"clipmini-memory")).Length==1,"Saved image survives source removal");
            string dest=Path.Combine(root,"record.json");LocalArchive.Export(p,dest);
            var json=JsonNode.Parse(File.ReadAllBytes(dest))!.AsObject();
            test(!json.ToJsonString().Contains(".bmp")&&LocalArchive.Append(p,json)==0,"Journal export excludes clipboard and merge is idempotent");
            json.O("journal").A("notes")[0]!["text"]="新内容";
            test(LocalArchive.Append(p,json)==0&&p.Load().A("notes")[0].S("text")=="原文","Merge preserves existing ID");
            json.O("journal").A("notes")[0]!["id"]=J.Id();
            test(LocalArchive.Append(p,json)==1&&p.Load().A("notes").Count==2,"Merge appends missing rows");
        }finally{dir.Delete(true);}
    }
}
