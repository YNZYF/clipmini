$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'CI only'}
$sha=(Get-FileHash out/EnginePayload.zip).Hash
$local=Join-Path $env:LOCALAPPDATA ('Qingyan/Preview4-P1/Recorder/'+$sha.Substring(0,24))
if(!(Test-Path (Join-Path $local Engine.exe))){throw 'Desktop executable did not extract this payload'}
$files=[ordered]@{}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path out/EnginePayload.zip))
try{foreach($e in $zip.Entries){
 if(!$e.Name -or $e.FullName -ne $e.Name){throw 'Unexpected payload member'}
 $s=$e.Open()
 try{$h=(Get-FileHash -InputStream $s).Hash}finally{$s.Dispose()}
 if((Get-FileHash (Join-Path $local $e.Name)).Hash -ne $h){throw "Installed recorder does not match embedded resource"}
 $files[$e.Name]=$h
}}finally{$zip.Dispose()}
New-Item out/candidate -ItemType Directory -Force | Out-Null
Copy-Item out/EnginePayload.zip out/candidate/
[ordered]@{commit=$env:GITHUB_SHA;payload=$sha;files=$files;portable=(Get-FileHash out/self/Qingyan-Preview.exe).Hash;installer=(Get-FileHash out/Qingyan-v4.1.0-Setup-x64.exe).Hash} | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 out/candidate/build.json
Write-Host "PASS recorder payload byte-for-byte match against app-extracted files, sha256=$sha"
