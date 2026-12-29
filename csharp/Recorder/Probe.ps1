# This probe only targets the generated test window. No desktop, real audio or user files.
$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Disposable runner required'}
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$w=[Windows.Forms.Form]::new()
$w.Text='Qingyan generated window'
$w.Size=[Drawing.Size]::new(801,601)
$w.BackColor=[Drawing.Color]::Orange
$w.Show()
[Windows.Forms.Application]::DoEvents()
$info=[Diagnostics.ProcessStartInfo]::new()
$info.FileName=(Resolve-Path 'out/engine/Engine.exe').Path
$info.UseShellExecute=$false
$info.RedirectStandardInput=$true
$info.RedirectStandardOutput=$true
$info.RedirectStandardError=$true
$path="$pwd/out/window.partial.mp4"
$enumOK=$false
$report=[ordered]@{window='unavailable';reason='';audioEndpoint='not checked';display='not checked'}
try{
  $info.Arguments='devices'
  $probe=[Diagnostics.Process]::Start($info)
  $dev=$probe.StandardOutput.ReadToEndAsync()
  if(!$probe.WaitForExit(15000)){$probe.Kill();throw 'Device timeout'}
  if($probe.ExitCode -ne 0){throw "Device enumeration failed on this audio-free runner ($($probe.ExitCode))"}
  $enumOK=$true
  $report.audioEndpoint=[bool]($dev.Result -match '(?m)^SYS ')
  $report.display=[bool]($dev.Result -match '(?m)^DISPLAY ')
  $info.Arguments=''
  $p=[Diagnostics.Process]::Start($info)
  $read=$p.StandardOutput.ReadToEndAsync()
  $err=$p.StandardError.ReadToEndAsync()
  $p.StandardInput.WriteLine((@{path=$path;window=$w.Handle.ToInt64().ToString();soft='1';fps='30';quality='12'}|ConvertTo-Json -Compress))
  for($i=0;$i -lt 60 -and !$p.HasExited;$i++){
    $w.BackColor=if($i%2){[Drawing.Color]::Orange}else{[Drawing.Color]::Blue}
    if($i -eq 15){$w.Width=711;$w.Left+=12}
    [Windows.Forms.Application]::DoEvents()
    Start-Sleep -Milliseconds 100
  }
  if(!$p.HasExited){$p.StandardInput.WriteLine('stop')}
  if(!$p.WaitForExit(30000)){$p.Kill();throw 'Window timeout'}
  $report.reason=($read.Result -split "`n"|Where-Object {$_ -notmatch '^LEVEL'} ) -join ' '
  if($p.ExitCode -eq 0 -and $read.Result -match 'STATUS Recording' -and $read.Result -notmatch 'BLACK' -and (Get-Item $path).Length -gt 4096){$report.window='encoded'}
}catch{$report.reason=$_.Exception.Message}finally{
  $w.Close();$w.Dispose()
  $report|ConvertTo-Json|Tee-Object -FilePath out/windows-device-probe.json
}

if(!$enumOK){throw 'Recorder enumeration failed without a default audio device'}
