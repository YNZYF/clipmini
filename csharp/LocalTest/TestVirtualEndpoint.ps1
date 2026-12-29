$ErrorActionPreference="Stop"
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Disposable host only'}
if($env:QY_PACKAGED_ENGINE -eq '1'){./LocalTest/ExactEngine.ps1}else{./Recorder/Build.ps1}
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
Start-Sleep 5
$d= & ./out/engine/Engine.exe devices
if(!($d -match '^SYS ') -or !($d -match '^MIC ')){throw 'Virtual endpoints unavailable'}
$virtual=@(Get-PnpDevice -Class AudioEndpoint -PresentOnly)
if($virtual.Count -lt 2 -or ($virtual | Where-Object FriendlyName -notmatch 'CABLE')){throw 'Isolated cable endpoints required'}
# Only on a fresh GitHub-hosted disposable runner with exclusively generated sound.
$media=@(Get-PnpDevice -PresentOnly -Class Media | Where-Object FriendlyName -eq 'VB-Audio Virtual Cable')
if($media.Count -ne 1){throw 'Single test-only virtual cable required'}
$id=$media[0].InstanceId
$driver=@(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceID -eq $id -and $_.IsSigned -and $_.DriverProviderName -like "*VB-Audio*"})
if($driver.Count -ne 1){throw 'Only installed signed VB-Audio test device may be toggled'}
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$sdk=Split-Path (Get-Command dotnet).Source
dotnet "$sdk/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -target:exe -main:EndpointEntry -out:out/EndpointCheck.exe "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll LocalTest/Run.cs LocalTest/Decode.cs LocalTest/Events.cs LocalTest/Endpoint.cs Desktop/InterruptionGuard.cs
if($LASTEXITCODE){throw 'Test compile failed'}
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class VirtualPlaybackState{
 [ComImport,Guid("f8679f50-850a-41cf-9c72-430f290290c8"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
 interface IPolicy{
  void S0();void S1();void S2();void S3();void S4();void S5();void S6();void S7();void S8();void S9();
  [PreserveSig]int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)]string id,int role);
  [PreserveSig]int SetEndpointVisibility([MarshalAs(UnmanagedType.LPWStr)]string id,int enabled);
 }
 public static void Set(string id,bool enable){
  if(Environment.GetEnvironmentVariable("RUNNER_ENVIRONMENT")!="github-hosted"||!id.StartsWith("{0.0.0."))throw new InvalidOperationException();
  var o=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("870af99c-171d-4f9e-af0d-e63df40c2bc9")));
  try{var api=(IPolicy)o;Marshal.ThrowExceptionForHR(api.SetEndpointVisibility(id,enable?1:0));if(enable){Marshal.ThrowExceptionForHR(api.SetDefaultEndpoint(id,0));Marshal.ThrowExceptionForHR(api.SetDefaultEndpoint(id,1));}}
  finally{Marshal.FinalReleaseComObject(o);}
 }
}
'@

$env:QY_GENERATED_SESSION_TEST='1'
function Wait-Case($kind){
 Remove-Item out/endpoint-ready.txt -ErrorAction SilentlyContinue
 $log="out/case-$kind.log"
 $p=Start-Process (Resolve-Path 'out/EndpointCheck.exe') -PassThru -RedirectStandardOutput $log
 for($i=0;$i -lt 40 -and !(Test-Path 'out/endpoint-ready.txt') -and !$p.HasExited;$i++){Start-Sleep 1}
 if(!(Test-Path 'out/endpoint-ready.txt')){Get-Content $log;throw 'No start marker'}
 Start-Sleep 7
 $requested=$false
 try{
  if($kind -eq 'endpoint'){
   $selected=(Get-Content -Raw 'out/endpoint-ready.txt').Trim()
   $render=@(Get-PnpDevice -PresentOnly -Class AudioEndpoint | Where-Object { $_.InstanceId -eq ('SWD\MMDEVAPI\'+$selected) -and $_.FriendlyName -like '*CABLE*' })
   if($render.Count -ne 1){throw 'Unique synthetic playback endpoint required'}
   $epid=$render[0].InstanceId
   [VirtualPlaybackState]::Set($selected,$false)
  }else{Stop-Service AudioEndpointBuilder -Force -ErrorAction Stop}
  $requested=$true;Start-Sleep 9
 }catch{Write-Host "Windows could not perform $kind transition: $($_.Exception.Message)";Start-Sleep 3}
 finally{
  if($kind -eq 'endpoint' -and $epid){[VirtualPlaybackState]::Set($selected,$true)}
  if($kind -eq 'service'){Start-Service AudioEndpointBuilder;Start-Service Audiosrv}
 }
 if(!$p.WaitForExit(125000)){Stop-Process -Id $p.Id;Write-Host "$kind timed out";return $false}
 Get-Content $log | ForEach-Object {Write-Host $_}
 Write-Host "$kind requested=$requested rc=$($p.ExitCode)"
 return $requested -and $p.ExitCode -eq 0
}
$ep=Wait-Case 'endpoint'
Start-Sleep 4
$sub=Wait-Case 'service'
Write-Host "RESULT playback-endpoint-disable-and-reconnect=$ep audio-service-loss-and-reconnect=$sub"
if(!$ep -or !$sub){throw 'Not all scenarios passed'}