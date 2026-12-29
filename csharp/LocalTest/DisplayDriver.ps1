$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'Disposable virtual machine required'}
$dir=Join-Path $env:RUNNER_TEMP qy-display
Invoke-WebRequest 'https://github.com/VirtualDrivers/Virtual-Display-Driver/releases/download/26.12.3/VirtualDisplayDriver-x64.Driver.Only.zip' -OutFile "$dir.zip"
if((Get-FileHash "$dir.zip").Hash -ne '9238068c6288e05445381e7bfb111d71e1a554d44f5f9293d5156d181c83c066'){throw 'Driver package hash mismatch'}
Expand-Archive "$dir.zip" $dir
$signature=Get-AuthenticodeSignature (Join-Path $dir MttVDD.cat)
if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Windows Hardware Compatibility Publisher'){throw 'Trusted Microsoft hardware catalog signature required; no trust changes will be made'}
if(Test-Path 'C:\VirtualDisplay'){throw 'Non-fresh display configuration found'}
New-Item 'C:\VirtualDisplay' -ItemType Directory | Out-Null
[xml]$xml=Get-Content -Raw "$dir\vdd_settings.xml"
$node=$xml.SelectSingleNode('//monitors/count');if(!$node){throw 'Unknown configuration schema'};$node.InnerText='2';$xml.Save('C:\VirtualDisplay\vdd_settings.xml')
$vs=& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products '*' -property installationPath
$cmd='call "'+$vs+'\VC\Auxiliary\Build\vcvars64.bat" >nul && cl /nologo /EHsc /std:c++17 LocalTest\DisplayHost.cpp /Fe:DisplayHost.exe'
& cmd.exe /d /c $cmd
if($LASTEXITCODE){throw 'Display test compile failed'}
& ./DisplayHost.exe (Join-Path $dir MttVDD.inf)
if($LASTEXITCODE){throw "Hosted system did not provide two distinct displays, rc=$LASTEXITCODE"}
