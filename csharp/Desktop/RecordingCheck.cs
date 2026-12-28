using System;
using System.IO;
using System.Threading.Tasks;
using System.Text.Json;
using System.Windows;
namespace Qingyan;
internal sealed partial class RecordingPanel {
    internal static async Task CheckPackage(){
        string path=Path.Combine(Path.GetTempPath(),J.Id()+".partial.mp4");
        try{
            var exe=await Task.Run(Engine);
            using var child=Spawn(exe,false);
            var log=child.StandardOutput.ReadToEndAsync();
            var error=child.StandardError.ReadToEndAsync();
            var probe=new {image=Path.Combine(Vault.Folder,"Diagnostics","Porcelain.png"),test="1",soft="1",path,maxW="401",maxH="301",fps="15"};
            await child.StandardInput.WriteLineAsync(JsonSerializer.Serialize(probe));
            try{await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(32));}catch{child.Kill(true);throw;}
            var lines=await log;
            if(child.ExitCode!=0||!lines.Contains("STATUS Recording")||!File.Exists(path)||new FileInfo(path).Length<512)throw new InvalidDataException("录屏自检失败 "+child.ExitCode+" "+lines);
            foreach(var line in lines.Split('\n'))if(line.StartsWith("SIZE ")){
                foreach(var axis in line[5..].Split('×'))if(int.Parse(axis)%2!=0)throw new InvalidDataException("录屏输出尺寸必须为偶数");
            }
            File.WriteAllText(Path.Combine(Vault.Folder,"Diagnostics","Recording.json"),JsonSerializer.Serialize(new{lines,bytes=new FileInfo(path).Length}));
        }finally{File.Delete(path);}
    }
}
