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
function Assert-Privacy($folder, $mode) {
    $check = @'
import json, sqlite3, sys
from pathlib import Path
path = Path(sys.argv[1]) / "clipmini-v3.sqlite"
assert path.is_file()
with sqlite3.connect(path.as_uri()+"?mode=ro", uri=True) as db:
    data = {k:json.loads(v) for k,v in db.execute("SELECT name,body FROM fields")}
    assert data["privacy_mode"] == sys.argv[2]
    assert data["qt_sync_enabled"] is (sys.argv[2]=="sync")
    if sys.argv[3]=="empty":
        assert not any(data[k] for k in ("notes", "tasks", "history", "pinned"))
    print("Privacy verified:", sys.argv[2])
'@
    $check | python - "$folder" "$mode" "$($args[0])"
    if ($LASTEXITCODE) { throw "Wrong installer privacy setting: $mode" }
}
$dir = "/DIR=`"$dest`""
New-Item -ItemType Directory $dest | Out-Null
Set-Content "$dest\unrelated.txt" 'retain'
Invoke-Wizard $setup $dir 'occupied' $true
if ((Test-Path $exe) -or !(Test-Path "$dest\unrelated.txt")) { throw 'Overwrote occupied folder' }
Remove-Item "$dest\unrelated.txt"
Invoke-Wizard $setup "$dir /TASKS=`"desktopicon,startmenuicon,autostart`"" 'install'
Assert-Privacy $dest 'local' 'empty'
if ((Get-FileHash $exe).Hash -ne (Get-FileHash dist/clipmini.exe).Hash) { throw 'Payload changed' }
if (Test-Path "dist/conversion_tools") {
    foreach ($group in @('conversion_tools','conversion_deps')) {
        $origin=(Resolve-Path "dist/$group").Path
        foreach ($file in (Get-ChildItem $origin -Recurse -File)) {
            $relative=$file.FullName.Substring($origin.Length+1)
            $installed=Join-Path (Join-Path $dest $group) $relative
            if (!(Test-Path -LiteralPath $installed) -or ((Get-FileHash -LiteralPath $file.FullName).Hash -ne (Get-FileHash -LiteralPath $installed).Hash)) { throw "Conversion sidecar changed: $group/$relative" }
        }
    }
}

if ((Get-ItemPropertyValue $key LennyQt) -ne "`"$exe`" --data-dir `"$dest`"") { throw 'Startup command mismatch' }
if (!(Test-Path (Join-Path ([Environment]::GetFolderPath('Desktop')) '轻延.lnk'))) { throw 'Missing shortcut' }
if ((Start-Process $exe -ArgumentList "--smoke --data-dir `"$dest`"" -Wait -PassThru).ExitCode) { throw 'Launch failed' }
Assert-Privacy $dest 'local' 'used'
$before = (Get-FileHash $db).Hash
Invoke-Wizard $setup "$dir /MERGETASKS=`"!autostart`"" 'reinstall'
if ((Get-ItemProperty $key).LennyQt) { throw 'Startup still enabled' }
$conversionMenu='HKCU:\Software\Classes\*\shell\QingyanConvert'
$menuKey=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\Classes\*\shell\QingyanConvert')
$menuKey.SetValue('QingyanOwner',$exe);$menuKey.CreateSubKey('shell\jpg\command').Dispose();$menuKey.Dispose()
Invoke-Wizard "$dest\unins000.exe" '' 'uninstall'
if(Test-Path -LiteralPath $conversionMenu){throw 'Uninstall retained its own Explorer conversion menu'}
if ((Test-Path $exe) -or ((Get-FileHash $db).Hash -ne $before)) { throw 'Uninstall failed or modified data' }

$old = $dest
$new = Join-Path $env:RUNNER_TEMP '新位置 轻延'
New-Item -ItemType Directory "$old\clipmini-memory" | Out-Null
Set-Content "$old\clipmini-memory\test.bmp" 'user-data'
Set-Content "$old\clipmini-v3.lock" 'busy'
$option = "/DIR=`"$new`""
Invoke-Wizard $setup $option 'blocked' $true
if (Test-Path "$new\clipmini-v3.sqlite") { throw 'Busy source copied' }
Remove-Item "$old\clipmini-v3.lock"
Invoke-Wizard $setup $option 'auto'
if ((Get-FileHash "$new\clipmini-v3.sqlite").Hash -ne $before -or (Get-FileHash $db).Hash -ne $before) { throw 'Migration changed data' }
if (!(Test-Path "$new\clipmini-memory\test.bmp")) { throw 'Missing images' }
$backups = Get-ChildItem "$env:LOCALAPPDATA\Qingyan\Backups" -Recurse -Filter clipmini-v3.sqlite
if (!($backups | Where-Object { (Get-FileHash $_.FullName).Hash -eq $before })) { throw 'Backup missing' }
Invoke-Wizard "$new\unins000.exe" '' 'cleanup'
$custom = Join-Path $env:RUNNER_TEMP '自选'
$bad = Join-Path $env:RUNNER_TEMP '损坏'
New-Item -ItemType Directory $bad | Out-Null
Set-Content "$bad\clipmini-v3.sqlite" 'broken'
Invoke-Wizard $setup "/DIR=`"$custom`" /MIGRATE=`"$bad`"" 'corrupt' $true
if (Test-Path "$custom\clipmini-v3.sqlite") { throw 'Corrupt copy published' }
Invoke-Wizard $setup "/DIR=`"$custom`" /MIGRATE=`"$old`"" 'custom'
if ((Get-FileHash "$custom\clipmini-v3.sqlite").Hash -ne $before) { throw 'Custom migration failed' }
Invoke-Wizard $setup "/DIR=`"$custom`" /PRIVACY=offline" 'offline-upgrade'
Assert-Privacy $custom 'offline' 'used'
if ((Start-Process "$custom\clipmini.exe" -ArgumentList "--smoke --data-dir `"$custom`"" -Wait -PassThru).ExitCode) { throw 'Offline launch failed' }
Assert-Privacy $custom 'offline' 'used'
Invoke-Wizard $setup "/DIR=`"$custom`" /PRIVACY=sync" 'sync-upgrade'
Assert-Privacy $custom 'sync' 'used'
Invoke-Wizard $setup "/DIR=`"$custom`"" 'local-upgrade'
Assert-Privacy $custom 'local' 'used'
$menuKey=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\Classes\*\shell\QingyanConvert')
$menuKey.SetValue('QingyanOwner','C:\Qingyan-other-install\clipmini.exe');$menuKey.Dispose()
Invoke-Wizard "$custom\unins000.exe" '' 'remove-custom'
if(!(Test-Path -LiteralPath $conversionMenu)){throw 'Uninstall removed another installation menu'}
Remove-Item -LiteralPath $conversionMenu -Recurse -Force
$fresh = Join-Path $env:RUNNER_TEMP '全新'
Invoke-Wizard $setup "/DIR=`"$fresh`" /FRESH=1" 'fresh'
Assert-Privacy $fresh 'local' 'empty'
if (Test-Path "$fresh\clipmini-memory\test.bmp") { throw 'Fresh copied data' }
Invoke-Wizard "$fresh\unins000.exe" '' 'remove-fresh'
