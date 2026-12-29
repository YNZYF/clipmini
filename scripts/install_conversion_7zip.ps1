$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Only disposable CI may prepare engine downloads'}
$base=Join-Path $PWD 'conversion_tools/7zip'
$folder=Join-Path $env:RUNNER_TEMP 'qy-sevenzip'
New-Item -Force -Type Directory $base,$folder|Out-Null
$file=Join-Path $folder '7z2606-x64.exe'
curl.exe -fsSL --retry 3 'https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe' -o $file
if($LASTEXITCODE -or (Get-FileHash $file).Hash -ne '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'){throw '7-Zip official installer fingerprint mismatch'}
$extractor=(Get-Command 7z.exe -ErrorAction SilentlyContinue).Source
if(!$extractor){$extractor="$env:ProgramFiles\7-Zip\7z.exe"}
if(!(Test-Path $extractor)){throw 'CI archive extractor missing'}
& $extractor x -y "-o$folder/extract" $file
if($LASTEXITCODE){throw 'Cannot unpack trusted 7-Zip distribution'}
foreach($name in '7z.exe','7z.dll','License.txt'){
  $f=Get-ChildItem "$folder/extract" -Recurse -Filter $name | Select-Object -First 1
  if(!$f){throw "Missing engine file $name"};Copy-Item $f.FullName $base
}
@'
7-Zip 26.06 is an independent local CLI. Portions are LGPL/BSD; unRAR decompression is subject to its specific restriction (do not develop a RAR compressor).
Source: https://github.com/ip7z/7zip/releases/tag/26.06
Corresponding source archive: https://github.com/ip7z/7zip/releases/download/26.06/7z2606-src.tar.xz
SHA256 a4e374c8f864f51df48c2cfd0e1413ec3b2ea030deae852d6a655402ebb61ac4
'@ | Set-Content -Encoding UTF8 (Join-Path $base 'SOURCES.txt')
$m=@{}
Get-ChildItem $base -File|ForEach-Object{$m[$_.Name]=(Get-FileHash $_.FullName).Hash.ToLowerInvariant()}
$m|ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $base 'manifest.json')
& (Join-Path $base '7z.exe') i
if($LASTEXITCODE){throw 'Bundled 7-Zip cannot start'}
