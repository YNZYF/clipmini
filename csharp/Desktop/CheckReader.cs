using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace Qingyan;
internal static class CheckReader
{
    // Only generated demonstration entries are rendered in --ui-check.
    internal static void VerifyVault(){
        byte[] sample=Encoding.UTF8.GetBytes("演示文字 · abc");
        byte[] encoded=ProtectedData.Protect(sample,null,DataProtectionScope.CurrentUser);
        if(!ProtectedData.Unprotect(encoded,null,DataProtectionScope.CurrentUser).AsSpan().SequenceEqual(sample))throw new InvalidDataException();
    }
    internal static string Render(Window w,string name){
        if(w.Content is not FrameworkElement v)throw new InvalidOperationException();
        v.UpdateLayout();
        var image=new RenderTargetBitmap((int)Math.Ceiling(v.ActualWidth),(int)Math.Ceiling(v.ActualHeight),96,96,PixelFormats.Pbgra32);
        image.Render(v);
        var dir=Path.Combine(Vault.Folder,"Diagnostics");Directory.CreateDirectory(dir);
        using var fs=File.Create(Path.Combine(dir,name+".png"));
        var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(image));png.Save(fs);
        fs.Position=0;
        return Convert.ToHexString(SHA256.HashData(fs));
    }
}
