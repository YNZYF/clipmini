# Install only in a disposable hosted runner. Never run against a personal desktop.
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Requires an isolated hosted Windows runner'}
Set-Location $PSScriptRoot
$setup=(Resolve-Path 'out/Qingyan-v4.1.0-Setup-x64.exe').Path
$folder=Join-Path $env:RUNNER_TEMP ('Qingyan-'+[guid]::NewGuid().ToString('N'))
$expected=(Get-FileHash 'out/self/Qingyan-Preview.exe').Hash
function Invoke-CheckedProgram([string] $Path,[string[]] $Options){
    $p=Start-Process -FilePath $Path -ArgumentList $Options -PassThru
    if(!$p.WaitForExit(240000) -or $p.ExitCode -ne 0){throw "Nonzero exit or timeout: $Path"}
}
$exe=Join-Path $folder 'Qingyan-Preview.exe'
$sample=Join-Path $folder 'keep-me.txt'
foreach($round in 1,2){
    Invoke-CheckedProgram $setup @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',('/DIR="'+$folder+'"'))
    if((Get-FileHash $exe).Hash -ne $expected){throw 'Installed file digest mismatch'}
    if(Get-ChildItem -LiteralPath $folder -File | Where-Object { $_.Extension -in ".ps1",".cmd" }){throw "Unexpected developer scripts in installer"}
    if($round -eq 1){'untouched' | Set-Content -LiteralPath $sample}
    Invoke-CheckedProgram $exe @('--preview-health')
}
Invoke-CheckedProgram (Join-Path $folder 'unins000.exe') @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
if((Test-Path $exe) -or (Get-Content $sample) -ne 'untouched'){throw 'Uninstall boundary failed'}
'PASS clean install, reinstallation, startup, uninstallation and unowned file retention' | Set-Content out/Inno-test.txt
