using Qingyan;
using System.Text.Json.Nodes;
using System.Security.Cryptography;
internal static class OfflineAudit
{
    [STAThread]
    static int Main(string[] args){
        ApplicationConfiguration.Initialize();
        if(args.Length==2 && args[0]=="--check"){
            try{return Verify(args[1]);}catch{return 2;}
        }
        var form=new Form{Text="轻延   /   旧版资料离线核验",ClientSize=new Size(540,296),StartPosition=FormStartPosition.CenterScreen,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,Font=new Font("Microsoft YaHei UI",10)};
        var title=new Label{Text="核对迁移前后的数据",Left=25,Top=25,Width=482,Height=45,Font=new Font("Microsoft YaHei UI",16,FontStyle.Bold)};
        var message=new Label{Left=28,Top=83,Width=485,Height=120,Text="请从托盘退出旧版，选择本机的 clipmini-v3.sqlite、clipmini.json 或完整备份。\n\n程序只读原件，在本机临时目录试迁移、备份和还原。结束时清理副本，不发送数据。"};
        var start=new Button{Text="选择旧版文件",Left=28,Top=218,Width=165,Height=46};
        form.Controls.AddRange([title,message,start]);
        form.FormClosing+=(_,e)=>{if(!start.Enabled)e.Cancel=true;};
        start.Click+=async (_,_)=>{
            using var pick=new OpenFileDialog{Filter="轻延旧数据|*.sqlite;*.json;*.json.bak;*.qybackup",AddToRecent=false};
            if(pick.ShowDialog()!=DialogResult.OK)return;
            string source=pick.FileName;start.Enabled=false;title.Text="正在本机核验";message.Text="正在检查原文件、旧版数据表、附件与还原结果。请勿启动旧版或中断核验。";
            int code=2;
            try{code=await Task.Run(()=>Verify(source));}catch{code=2;}
            finally{start.Enabled=true;}
            title.Text=code==0?"离线迁移核验通过":"核验未通过";
            message.Text=code switch{
                0=>"文件摘要、数据库回读、附件和完整备份还原核对一致。临时副本已清除。\n\n请仅反馈结果码 QY4-OK，无需发送资料文件、截图或路径。",
                4=>"未完成清理。请查看本机 %LOCALAPPDATA% 中的 QingyanAudit-* 临时目录。请勿共享该目录。结果码 QY4-04。",
                5=>"发现缺失的旧版图片引用，请确认源文件配套目录完整。结果码 QY4-05。",
                _=>"请确认文件位于本机磁盘、已退出旧版、目录完整且磁盘空间充足。原件未被替换。结果码 QY4-02。"};
        };
        Application.Run(form);return 0;
    }
    static int Verify(string source){
        source=Path.GetFullPath(source);
        if(new Uri(source).IsUnc||new DriveInfo(Path.GetPathRoot(source)!).DriveType!=DriveType.Fixed)return 2;
        for(string? p=source;p!=null;p=Path.GetDirectoryName(p))Migration.Plain(p);
        string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"QingyanAudit-"+J.Id());
        Directory.CreateDirectory(root);
        int code=2;
        try{
            using var read=File.OpenRead(source);
            var before=SHA256.HashData(read);
            var first=Migration.Import(source,Path.Combine(root,"a"),audit:true);
            string backup=Path.Combine(root,"roundtrip.qybackup");
            Migration.Backup(first.Profile,backup);
            var second=Migration.Import(backup,Path.Combine(root,"b"));
            if(!JsonNode.DeepEquals(first.Profile.Pack(),second.Profile.Pack())||first.Summary!=second.Summary)throw new InvalidDataException();
            Recovery.AuditAssets(first.Profile,second.Profile);
            read.Position=0;
            if(!before.SequenceEqual(SHA256.HashData(read)))throw new InvalidDataException();
            code=first.Summary.Contains("缺少源文件")?5:0;
        }catch{code=2;}
        finally{try{Directory.Delete(root,true);}catch{code=4;}}
        return code;
    }
}
