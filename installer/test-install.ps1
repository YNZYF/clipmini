$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Run only on disposable GitHub-hosted Windows runners' }
$setup = (Get-Item dist/*Setup.exe).FullName
$dest = Join-Path $env:RUNNER_TEMP '轻延 安装测试'
$exe = "$dest\clipmini.exe"
$db = "$dest\clipmini-v3.sqlite"
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
function Invoke-Wizard($file, $options, $step, $reject = $false) {
    $log = "$env:RUNNER_TEMP\$step.log"
    $code = (Start-Process $file -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /LOG=`"$log`" $options" -Wait -PassThru).ExitCode
    Write-Host "$step exit $code"
    if (($code -ne 0) -ne $reject) { Get-Content $log -Tail 35; throw "$step failed" }
}
$dir = "/DIR=`"$dest`""
New-Item -ItemType Directory $dest | Out-Null
Set-Content "$dest\unrelated.txt" 'retain'
Invoke-Wizard $setup $dir 'occupied' $true
if ((Test-Path $exe) -or !(Test-Path "$dest\unrelated.txt")) { throw 'Overwrote occupied folder' }
Remove-Item "$dest\unrelated.txt"
Invoke-Wizard $setup "$dir /TASKS=`"desktopicon,startmenuicon,autostart`"" 'install'
if ((Get-FileHash $exe).Hash -ne (Get-FileHash dist/clipmini.exe).Hash) { throw 'Payload changed' }
if ((Get-ItemPropertyValue $key LennyQt) -ne "`"$exe`" --data-dir `"$dest`"") { throw 'Startup command mismatch' }
if (!(Test-Path (Join-Path ([Environment]::GetFolderPath('Desktop')) '轻延.lnk'))) { throw 'Missing shortcut' }
if ((Start-Process $exe -ArgumentList "--smoke --data-dir `"$dest`"" -Wait -PassThru).ExitCode) { throw 'Launch failed' }
$before = (Get-FileHash $db).Hash
Invoke-Wizard $setup "$dir /MERGETASKS=`"!autostart`"" 'reinstall'
if ((Get-ItemProperty $key).LennyQt) { throw 'Startup still enabled' }
Invoke-Wizard "$dest\unins000.exe" '' 'uninstall'
if ((Test-Path $exe) -or ((Get-FileHash $db).Hash -ne $before)) { throw 'Uninstall failed or modified data' }
