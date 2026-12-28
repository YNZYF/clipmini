$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Isolated runner only'}
$old=Join-Path $env:RUNNER_TEMP clipmini.exe
Invoke-WebRequest 'https://github.com/YNZYF/clipmini/releases/download/v3.0.38/clipmini.exe' -OutFile $old
if((Get-FileHash $old).Hash -ne '55352cf22485be84a7ea36e9a621667d05469c03515c60827201c1b11cd78380'){throw 'Legacy hash mismatch'}
$new=(Resolve-Path out/self/Qingyan-Preview.exe).Path
$rows=foreach($file in @($old,$new)){
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $p=Start-Process -FilePath $file -PassThru
    try {
        do {
            Start-Sleep -Milliseconds 100
            $p.Refresh()
            if($p.HasExited){throw 'Unexpected startup exit'}
        }until($p.MainWindowHandle -ne 0 -or $timer.Elapsed.TotalSeconds -gt 45)
        $visible=$p.MainWindowHandle -ne 0
        $ms=if($visible){$timer.ElapsedMilliseconds}else{$null}
        & ./Tools/Measure.ps1 -RootProcessId $p.Id -IdleSeconds 15 -Samples 10 | Out-Host
        $csv=Get-ChildItem "$env:LOCALAPPDATA/Qingyan/Preview4-P1/Reports/*-$($p.Id).csv" | Select-Object -First 1
        $samples=Import-Csv $csv.FullName
        [pscustomobject]@{name=$p.ProcessName;firstWindowMs=$ms;bytes=(Get-Item $file).Length;privateSetMiB=($samples|Measure-Object PrivateSetMiB -Average).Average}
    }finally{if(!$p.HasExited){$p.Kill($true);$p.WaitForExit()}}
}
$rows|ConvertTo-Json|Tee-Object -FilePath out/Comparison.json
