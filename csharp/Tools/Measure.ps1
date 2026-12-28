# Reads only Windows process counters. Does not read the clipboard or launch/close programs.
[CmdletBinding()]
param([ValidateRange(0,2147483647)][int]$RootProcessId=0,
      [ValidateRange(1,600)][int]$IdleSeconds=60,
      [ValidateRange(3,600)][int]$Samples=120)
$ErrorActionPreference='Stop'
if(-not $RootProcessId){
    $possible = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessName -match '^(Qingyan|Clipmini|LennyCopy|轻延)' })
    $possible | Select-Object Id,ProcessName | Format-Table | Out-Host
    $RootProcessId=[int](Read-Host "PID of preview or previous version (choose the launcher for a multi-process app)")
}
$root=Get-Process -Id $RootProcessId
$started=$root.StartTime
$stem='Qingyan-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+$RootProcessId
$folder=Join-Path $env:LOCALAPPDATA 'Qingyan\Preview4-P1\Reports'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Write-Host "PID $RootProcessId. Leave the app in the tray for $IdleSeconds seconds."
Start-Sleep -Seconds $IdleSeconds
$timer=[Diagnostics.Stopwatch]::StartNew()
$data=for($i=0; $i -lt $Samples; $i++){
    if($root.HasExited){throw 'Process exited. No comparison generated.'}
    $processes = @(Get-CimInstance -ClassName Win32_PerfRawData_PerfProc_Process -Property IDProcess,CreatingProcessID,WorkingSetPrivate,PrivateBytes,WorkingSet)
    $ids=@($RootProcessId)
    do {
        $more=@($processes | Where-Object {
          $_.IDProcess -ne 0 -and $ids -contains [int]$_.CreatingProcessID -and $ids -notcontains [int]$_.IDProcess
        } | ForEach-Object {[int]$_.IDProcess})
        $ids += $more
    } while($more.Count -gt 0)
    $group=@($processes | Where-Object {$ids -contains [int]$_.IDProcess})
    if(!($group.IDProcess -contains $RootProcessId)){throw "PID missing from counter list"}
    $privateSet=($group | Measure-Object -Property WorkingSetPrivate -Sum).Sum
    if($privateSet -le 0){throw 'Private working set unavailable.'}
    [PSCustomObject]@{Sample=$i+1; ElapsedMs=$timer.ElapsedMilliseconds; Processes=$group.Count
        PrivateSetMiB=[math]::Round($privateSet/1MB,3)
        PrivateBytesMiB=[math]::Round(($group|Measure-Object -Property PrivateBytes -Sum).Sum/1MB,3)
        WorkingSetMiB=[math]::Round(($group|Measure-Object -Property WorkingSet -Sum).Sum/1MB,3)}
    Write-Progress -Activity 'Measuring process tree' -Status "$($i+1) / $Samples" -PercentComplete (100*($i+1)/$Samples)
    $remaining=($i+1)*1000-$timer.ElapsedMilliseconds
    if($remaining -gt 0){Start-Sleep -Milliseconds $remaining}
}
$data|Export-Csv -NoTypeInformation -Encoding UTF8 -Path (Join-Path $folder "$stem.csv")
$report=@("Process $($root.ProcessName)   ID $RootProcessId   start $started","Idle $IdleSeconds s, samples $Samples")
foreach($key in @('PrivateSetMiB','PrivateBytesMiB','WorkingSetMiB')){
    $values=@($data|ForEach-Object {$_.$key}|Sort-Object)
    $median=($values[[int][Math]::Floor(($values.Count-1)/2)]+$values[[int][Math]::Floor($values.Count/2)])/2
    $report+="$key    median $median    max $($values[-1])"
}
$report|Set-Content -Encoding UTF8 -Path (Join-Path $folder "$stem.txt")
$report|Out-Host
Write-Host "Report folder: $folder"
