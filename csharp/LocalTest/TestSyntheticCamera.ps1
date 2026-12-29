$ErrorActionPreference='Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Ephemeral runner only' }
$vs=& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products '*' -property installationPath
$ms="$vs\MSBuild\Current\Bin\MSBuild.exe"
$vc=(Resolve-Path '../ms-camera/Samples/VirtualCamera').Path
$project="$vc\VirtualCameraMediaSource\VirtualCameraMediaSource.vcxproj"
nuget restore "$vc\VirtualCameraMediaSource\packages.config" -PackagesDirectory "$vc\packages" -Source https://api.nuget.org/v3/index.json -NonInteractive
if($LASTEXITCODE){throw 'Could not restore pinned Microsoft dependencies'}
& $ms $project /m:3 /p:Configuration=Release /p:Platform=x64 /p:PlatformToolset=v145 /p:WindowsTargetPlatformVersion=10.0 "/p:SolutionDir=$vc\" /v:minimal /nologo
if($LASTEXITCODE){throw 'Media source build failed'}
$dll=Get-ChildItem "$vc" -Recurse -Filter VirtualCameraMediaSource.dll|Select-Object -First 1
if(!$dll){throw 'Media source output absent'}
$dst=Join-Path $env:ProgramFiles 'QySyntheticCameraTest'
$key='HKLM:\SOFTWARE\Classes\CLSID\{7B89B92E-FE71-42D0-8A41-E137D06EA184}'
if((Test-Path $key) -or (Test-Path $dst)){throw 'Pre-existing installation; aborting'}
./Recorder/Build.ps1
$envbat="$vs\VC\Auxiliary\Build\vcvars64.bat"
cmd /d /c ('call "'+$envbat+'" && cl /nologo /EHsc /std:c++17 LocalTest\VirtualCamera.cpp /Fe:out\VCamControl.exe /link mfplat.lib mfsensorgroup.lib ole32.lib')
if($LASTEXITCODE){throw 'Could not build test lifetime controller'}
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$dotroot=Split-Path (Get-Command dotnet).Source
dotnet "$dotroot/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -target:exe -main:VirtualCameraEntry -out:out/CameraCheck.exe "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll LocalTest/Run.cs LocalTest/Decode.cs LocalTest/Events.cs LocalTest/VirtualCamera.cs Desktop/InterruptionGuard.cs
if($LASTEXITCODE){throw 'Could not build session-local camera check'}
$p=$null
try {
 New-Item $dst -ItemType Directory | Out-Null
 Copy-Item $dll.FullName "$dst\VirtualCameraMediaSource.dll"
 New-Item "$key\InProcServer32" -Force|Out-Null
 Set-Item "$key\InProcServer32" -Value "$dst\VirtualCameraMediaSource.dll"
 New-ItemProperty "$key\InProcServer32" -Name ThreadingModel -Value Both -PropertyType String|Out-Null
 $info=[Diagnostics.ProcessStartInfo]::new((Resolve-Path 'out/VCamControl.exe').Path)
 $info.UseShellExecute=$false;$info.RedirectStandardInput=$true;$info.RedirectStandardOutput=$true
 $p=[Diagnostics.Process]::Start($info)
 $ready=$false
 foreach($i in 1..2){$line=$p.StandardOutput.ReadLine();if($null -eq $line){break};Write-Host $line;if($line -eq 'READY'){$ready=$true;break}}
 if(!$ready){throw 'Media Foundation synthetic camera unavailable on this Windows runner'}
 Start-Sleep 5
 & ./out/CameraCheck.exe
 if($LASTEXITCODE){throw 'Synthetic camera frame check failed'}
 Write-Output 'PASS actual recorder enumerated generated camera and encoded a camera overlay on a synthetic window; no physical camera selected.'
} finally {
 if($p -and !$p.HasExited){$p.StandardInput.WriteLine('stop');[void]$p.WaitForExit(8000)}
 if(Test-Path $key){Remove-Item -LiteralPath $key -Recurse -Force}
 if(Test-Path $dst){Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction SilentlyContinue}
}
