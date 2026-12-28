using System.Text.Json.Nodes;
namespace Qingyan;

public static class Recovery
{
    public static void Prune(Profile db,long now){
        db.Transaction(c=>Profile.Exec(c,"DELETE FROM recovery WHERE stamp<$p0 OR id IN (SELECT id FROM recovery ORDER BY id DESC LIMIT -1 OFFSET 300)",now-30L*86400));
    }
    public static void Draft(Profile db,string session,string kind,string text,string page,string date,JsonObject? form=null){
        if(!Guid.TryParseExact(session,"N",out _)||kind is not ("notes" or "tasks"))throw new InvalidDataException("草稿标识错误");
        var draft=new JsonObject{["text"]=text,["kind"]=kind,["page"]=page,["day"]=date,["updated"]=DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")};
        if(form!=null)draft["form"]=form.DeepClone();
        db.Transaction(c=>Profile.Exec(c,"INSERT OR REPLACE INTO local_draft(page,body) VALUES($p0,$p1)","preview-editor/"+session,draft.ToJsonString()));
    }
    public static void Clear(Profile db,string session){
        if(!Guid.TryParseExact(session,"N",out _))throw new InvalidDataException();
        db.Transaction(c=>Profile.Exec(c,"DELETE FROM local_draft WHERE page=$p0","preview-editor/"+session));
    }
    public static void ForgetVersion(Profile db,long version,string digest){
        db.Transaction(c=>{
            string? body=Profile.One(c,"SELECT body FROM recovery WHERE id=$p0",version) as string;
            if(body==null||J.Hash(body)!=digest)throw new InvalidDataException("版本已变化，请刷新再试");
            Profile.Exec(c,"DELETE FROM recovery WHERE id=$p0",version);
        });
    }
    public static void AuditAssets(Profile left,Profile right){
        var assets=left.Assets().Order(StringComparer.Ordinal).ToArray();
        if(!assets.SequenceEqual(right.Assets().Order(StringComparer.Ordinal)))throw new InvalidDataException("恢复前后的附件清单不一致");
        foreach(string name in assets){
            if(name.StartsWith("qingyan-notebook/")&&name.EndsWith(".json")){
                var before=JsonNode.Parse(File.ReadAllBytes(left.Asset(name)))!.AsObject();
                var after=JsonNode.Parse(File.ReadAllBytes(right.Asset(name)))!.AsObject();
                // Rebase only file links in the same fields as import. Never mask edits to body text.
                Migration.Rebase(left,right.Root,before,false);
                if(!JsonNode.DeepEquals(before,after))throw new InvalidDataException("笔记正文、附件或排版核验失败");
            }else if(J.HashFile(left.Asset(name))!=J.HashFile(right.Asset(name)))throw new InvalidDataException("附件往返摘要不一致");
        }
    }
}
