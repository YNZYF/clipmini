$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Isolated runner only'}
$old=Join-Path $env:RUNNER_TEMP clipmini.exe
Invoke-WebRequest 'https://github.com/YNZYF/clipmini/releases/download/v3.0.38/clipmini.exe' -OutFile $old
if((Get-FileHash $old).Hash -ne '55352cf22485be84a7ea36e9a621667d05469c03515c60827201c1b11cd78380'){throw 'Legacy hash mismatch'}
$new=(Resolve-Path out/self/Qingyan-Preview.exe).Path
New-Item -Type Directory -Force out/diagnostics | Out-Null
$rows=foreach($mode in @("main","tray","legacy")){
    $file=if($mode -eq "legacy"){$old}else{$new}
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $p=if($mode -eq "tray"){Start-Process -FilePath $file -ArgumentList "--tray" -PassThru}else{Start-Process -FilePath $file -PassThru}
    try {
        do {
            Start-Sleep -Milliseconds 100
            $p.Refresh()
            if($p.HasExited){throw 'Unexpected startup exit'}
        }until($mode -eq "tray" -or $p.MainWindowHandle -ne 0 -or $timer.Elapsed.TotalSeconds -gt 45)
        $visible=$p.MainWindowHandle -ne 0
        $ms=if($visible){$timer.ElapsedMilliseconds}else{$null}
        & ./Tools/Measure.ps1 -RootProcessId $p.Id -IdleSeconds 20 -Samples 15 | Out-Host
        $csv=Get-ChildItem "$env:LOCALAPPDATA/Qingyan/Preview4-P1/Reports/*-$($p.Id).csv" | Select-Object -First 1
        $samples=Import-Csv $csv.FullName
        [pscustomobject]@{mode=$mode;name=$p.ProcessName;firstWindowMs=$ms;bytes=(Get-Item $file).Length;privateSetMiB=($samples|Measure-Object PrivateSetMiB -Average).Average}
        Copy-Item $csv.FullName "out/diagnostics/Memory-$mode.csv"
    }finally{if(!$p.HasExited){$p.Kill($true);$p.WaitForExit()}}
}
$rows|ConvertTo-Json|Tee-Object -FilePath out/Comparison.json
$desktop=$rows|Where-Object mode -eq 'main'
if(!$desktop.firstWindowMs -or $desktop.privateSetMiB -le 0 -or $desktop.privateSetMiB -gt 44.8175333333){throw 'Desktop window or private memory acceptance failed'}
