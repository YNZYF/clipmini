$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Disposable OS only'}
$rootFolder=Join-Path $env:LOCALAPPDATA 'Qingyan/Preview4-P1'
if(Test-Path $rootFolder){throw 'Requires a new synthetic profile'}
$file=(Resolve-Path out/binary/Qingyan-Preview.exe).Path
$m=Get-Content -Raw out/proof/build.json|ConvertFrom-Json
if($m.commit -ne '3232adcddba73534358e79e7e9e0aa73af26c794' -or (Get-FileHash $file).Hash -ne $m.portable){throw 'Not the same frozen package'}
foreach($mode in @('tray','main','tray')){
 $proc=if($mode -eq 'tray'){Start-Process $file -ArgumentList '--tray' -PassThru}else{Start-Process $file -PassThru}
 try{
  $rootId=[int]$proc.Id;Start-Sleep -Seconds 20
  $rows=@();$ever=@{};$stale=@{}
  for($i=0;$i -lt 15;$i++){
   $proc.Refresh();if($proc.HasExited){throw 'Root stopped unexpectedly'}
   if($mode -eq 'tray' -and $proc.MainWindowHandle -ne 0){throw 'No tray available; fallback main window is not tray memory'}
   if($mode -eq 'main' -and $proc.MainWindowHandle -eq 0){throw 'Main window unavailable'}
   $meta=@{};foreach($p in Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,CreationDate,Name){$meta[[int]$p.ProcessId]=$p}
   $ids=@($rootId)
   do{
    $more=@()
    foreach($v in $meta.Values){
     $id0=[int]$v.ProcessId;$parent=[int]$v.ParentProcessId
     if($id0 -eq 0 -or $ids -contains $id0 -or $ids -notcontains $parent){continue}
     if($v.CreationDate -lt $meta[$parent].CreationDate){$stale[$v.Name]=$true;continue}
     $more+=$id0
    };$ids+=$more
   }while($more.Count -gt 0)
   $perf=@(Get-CimInstance Win32_PerfRawData_PerfProc_Process -Property IDProcess,WorkingSetPrivate | Where-Object{$ids -contains [int]$_.IDProcess})
   if(!($perf.IDProcess -contains $rootId)){throw 'Missing root measurement'}
   foreach($id0 in $ids){$ever[$meta[$id0].Name]=$true}
   $mem=(($perf|Measure-Object WorkingSetPrivate -Sum).Sum)/1MB;$rows+=$mem;Start-Sleep -Milliseconds 850
  }
  $avg=($rows|Measure-Object -Average).Average;$limit=if($mode -eq 'main'){44.8175333333}else{20.15}
  Write-Host ("Actual {0}: process-tree mean {1:F3} MiB, 15 valid samples; real process names [{2}], older PID-aliased processes excluded [{3}]" -f $mode,$avg,($ever.Keys -join ','),($stale.Keys -join ','))
  if($ever.Keys -contains 'Engine.exe'){throw 'Unexpected resident media engine'}
  if($avg -gt $limit){throw "Genuine process tree exceeds $limit MiB"}
 }finally{if(!$proc.HasExited){$proc.Kill();$proc.WaitForExit()}}
}
