# Local Windows validation with temporary file deployment. No publishing, registration or personal data imports.
[CmdletBinding()]
param([switch] $SkipBuild)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    if(!$SkipBuild) { & "$PSScriptRoot\Build.ps1" }
    $app = (Resolve-Path 'out/self/Qingyan-Preview.exe').Path
    $report = [ordered]@{
        platform=[Environment]::OSVersion.VersionString
        exeBytes=(Get-Item $app).Length
        exeSha256=(Get-FileHash -LiteralPath $app -Algorithm SHA256).Hash
        uiExitCode=$null
        elapsedUiSuiteMs=$null
        setupBytes=$null
        setupSha256=$null
    }
    $wizard=(Resolve-Path 'out/Qingyan-Setup-v4.0.0-x64.exe').Path
    if((Get-FileHash -LiteralPath $wizard -Algorithm SHA256).Hash -ne $report.exeSha256){throw 'Wizard binary mismatch'}
    $probe=Start-Process -FilePath $wizard -ArgumentList '--preview-health' -PassThru
    if(!$probe.WaitForExit(70000) -or $probe.ExitCode -ne 0){throw 'Staged startup check failed'}
    $report['probeExitCode']=$probe.ExitCode
    $audit=Start-Process -FilePath $app -ArgumentList '--windows-audit' -PassThru
    if(!$audit.WaitForExit(270000) -or $audit.ExitCode -ne 0){throw 'Temporary deployment test failed'}
    $auditPath=Join-Path $env:LOCALAPPDATA 'Qingyan/Preview4-P1/Reports'
    $log=Get-ChildItem $auditPath -Filter 'Windows-*.json' | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    $auditData=Get-Content -Raw -Encoding UTF8 $log.FullName | ConvertFrom-Json
    if(!$auditData.passed -or $auditData.sha256 -ne $report.exeSha256){throw 'Wrong Windows validation report'}
    Copy-Item $log.FullName out/Windows-audit.json
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $proc=Start-Process -FilePath $app -ArgumentList '--ui-check' -PassThru
    if(!$proc.WaitForExit(120000)){throw 'UI check did not finish. Inspect the local desktop.'}
    $report.uiExitCode=$proc.ExitCode
    $report.elapsedUiSuiteMs=$timer.ElapsedMilliseconds
    if($report.uiExitCode -ne 0){throw "UI smoke check failed with code $($report.uiExitCode)"}
    $setup = 'out/Qingyan-v4.0.0-Setup-x64.exe'
    if(Test-Path $setup){
        $report.setupBytes=(Get-Item $setup).Length
        $report.setupSha256=(Get-FileHash $setup -Algorithm SHA256).Hash
    }
    $report | ConvertTo-Json | Set-Content -Encoding UTF8 out/Windows-local.json
    Write-Host 'UI checks complete. Elapsed suite time is not application startup time.'
} finally { Pop-Location }
