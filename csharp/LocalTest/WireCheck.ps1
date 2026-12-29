$ErrorActionPreference="Stop"
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Disposable host only'}
if($env:QY_PACKAGED_ENGINE -eq '1'){./LocalTest/ExactEngine.ps1}else{./Recorder/Build.ps1}
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$root=Split-Path (Get-Command dotnet).Source
dotnet "$root/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -unsafe -define:HOSTED -debug:portable -target:winexe -out:out/Hosted.exe "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll LocalTest/Run.cs LocalTest/Decode.cs LocalTest/Events.cs LocalTest/Hosted.cs LocalTest/Clock.cs LocalTest/WireReference.cs Desktop/InterruptionGuard.cs
if($LASTEXITCODE){throw 'Compile error'}
# Only on the disposable Windows machine. No driver files in the product or artifacts.
$dir="$env:RUNNER_TEMP\cable"
Invoke-WebRequest 'https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip' -OutFile "$dir.zip"
if((Get-FileHash "$dir.zip").Hash -ne 'b950e39f01af1d04ea623c8f6d8eb9b6ea5c477c637295fabf20631c85116bfb'){throw 'Cable hash'}
Expand-Archive "$dir.zip" $dir
$installer="$dir\VBCABLE_Setup_x64.exe"
if((Get-AuthenticodeSignature "$dir\vbaudio_cable64_win10.cat").Status -ne 'Valid'){throw 'Cable signature'}
foreach($s in 'AudioEndpointBuilder','Audiosrv'){Set-Service $s -StartupType Automatic;Start-Service $s}
$p=Start-Process $installer -WorkingDirectory $dir -ArgumentList '-i','-h' -PassThru
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class Button {
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr parent,IntPtr after,string cls,string name);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr w,uint msg,IntPtr a,IntPtr b);
}
'@
for($i=0;$i -lt 30;$i++){
 Start-Sleep 2
 $p.Refresh()
 if(!$p.HasExited -and $p.MainWindowHandle -ne 0){
  $b=[Button]::FindWindowEx($p.MainWindowHandle,[IntPtr]::Zero,'Button','Install Driver')
  if($b -ne 0){[Button]::PostMessage($b,245,[IntPtr]::Zero,[IntPtr]::Zero)}
 }
 if(Get-PnpDevice -PresentOnly -Class AudioEndpoint -ErrorAction SilentlyContinue | Where-Object FriendlyName -like '*CABLE*'){break}
}
Get-PnpDevice -PresentOnly -Class Media -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName
Restart-Service Audiosrv -Force
foreach($name in "camsvc","MMCSS"){if(Get-Service $name -ErrorAction SilentlyContinue){Start-Service $name -ErrorAction Continue}}
Get-Service Audiosrv,AudioEndpointBuilder,camsvc -ErrorAction SilentlyContinue | Select-Object Status,Name
foreach($key in "HKCU:","HKLM:"){Get-ItemPropertyValue "$key\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone" -Name Value -ErrorAction SilentlyContinue}
Start-Sleep 5
$d= & ./out/engine/Engine.exe devices
if(!($d -match '^SYS ') -or !($d -match '^MIC ')){throw 'Virtual endpoints unavailable'}
$virtual=@(Get-PnpDevice -Class AudioEndpoint -PresentOnly)
if($virtual.Count -lt 2 -or ($virtual | Where-Object FriendlyName -notmatch 'CABLE')){throw 'Isolated cable endpoints required'}
# Only on a fresh GitHub-hosted disposable runner with exclusively generated sound.
$privacy="HKCU:\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
if(!(Test-Path $privacy)){New-Item -Path $privacy -Force | Out-Null}
if(!(Get-Item -LiteralPath $privacy).GetValue("Value")){
 New-ItemProperty -Path $privacy -Name Value -Value Allow -PropertyType String | Out-Null
}
$desktopPath=Join-Path $privacy NonPackaged
if(!(Test-Path $desktopPath)){New-Item -Path $desktopPath | Out-Null}
if(!(Get-Item -LiteralPath $desktopPath).GetValue("Value")){ New-ItemProperty -Path $desktopPath -Name Value -Value Allow -PropertyType String | Out-Null }
$virtual | Select-Object FriendlyName | Format-List
Write-Host 'Virtual render and capture available'
$test=Start-Process ./out/Hosted.exe -ArgumentList '--hosted' -PassThru
Start-Sleep 40
if(Test-Path out/metrics.txt){Get-Content out/metrics.txt}
if(!$test.WaitForExit(2700000)){$test.Kill();throw 'Independent clock measurement timed out'}
Get-Content out/metrics.txt
if($test.ExitCode){throw 'No acceptable independent clock observation'}
