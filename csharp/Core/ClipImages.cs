using System.Security.Cryptography;
namespace Qingyan;
public sealed class ClipImages
{
    readonly Dictionary<string,(long size,long ticks,string? hash)> signatures=new(StringComparer.OrdinalIgnoreCase);
    // v3 uses uncompressed Windows bitmaps. Compare visible pixels, without padding or reserved bytes.
    public static string? Pixels(Stream stream){
        if(!stream.CanSeek||stream.Length<54)return null;
        using var reader=new BinaryReader(stream,System.Text.Encoding.UTF8,true);
        stream.Position=0;if(reader.ReadUInt16()!=0x4d42)return null;
        stream.Position=10;uint offset=reader.ReadUInt32(),header=reader.ReadUInt32();
        int width=reader.ReadInt32(),height=reader.ReadInt32();
        if(header<40||offset<14L+header||width<=0||width>100000||height is 0 or <-100000 or >100000||width*(long)Math.Abs(height)>40000000||reader.ReadUInt16()!=1)return null;
        int bits=reader.ReadUInt16();if(bits is not (24 or 32)||reader.ReadInt32()!=0)return null;
        int pitch=((width*bits+31)/32)*4;
        if(offset+(long)pitch*Math.Abs(height)>stream.Length)return null;
        using var hash=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        hash.AppendData(BitConverter.GetBytes(width));hash.AppendData(BitConverter.GetBytes(Math.Abs(height)));
        var row=new byte[pitch];
        for(int i=0;i<Math.Abs(height);i++){
            stream.Position=offset+(long)(height>0?i:-height-1-i)*pitch;stream.ReadExactly(row);
            if(bits==32)for(int x=0;x<width;x++){
                row[x*3]=row[x*4];row[x*3+1]=row[x*4+1];row[x*3+2]=row[x*4+2];
            }
            hash.AppendData(row.AsSpan(0,width*3));
        }
        return J.Hex(hash.GetHashAndReset());
    }
    string? Signature(string path){
        var f=new FileInfo(path);
        if(!signatures.TryGetValue(path,out var known)||known.size!=f.Length||known.ticks!=f.LastWriteTimeUtc.Ticks){
            using var stream=f.OpenRead();known=(f.Length,f.LastWriteTimeUtc.Ticks,Pixels(stream));
            if(signatures.Count>=512)signatures.Clear();signatures[path]=known;
        }
        return known.hash;
    }
    public string? Duplicate(Profile db,string file,IEnumerable<Entry> rows){
        string? hash=Signature(file);if(hash==null)return null;
        foreach(var row in rows.Where(x=>x.Text.StartsWith("[图片] "))){
            try{if(db.Image(row.Text) is string path&&Signature(path)==hash)return row.Text;}
            catch(IOException){}catch(UnauthorizedAccessException){}
        }
        return null;
    }
}
