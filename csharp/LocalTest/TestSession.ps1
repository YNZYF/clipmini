$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:CI -ne 'true'){throw 'Disposable CI host only'}
if($env:QY_PACKAGED_ENGINE -eq '1'){./LocalTest/ExactEngine.ps1}else{./Recorder/Build.ps1}
$devices=& ./out/engine/Engine.exe devices
if($LASTEXITCODE -ne 0){throw 'Device enumeration failed even without a default audio device'}
if($devices -match '^CAM '){throw 'Camera-free disposable VM is required'}
Write-Host "Device enumeration exited normally. Audio output found: $([bool]($devices -match '^SYS ')). No camera present."
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$sdk=Split-Path (Get-Command dotnet).Source
dotnet "$sdk/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -target:winexe -main:SessionEntry -out:out/SessionCheck.exe "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll LocalTest/Run.cs LocalTest/Decode.cs LocalTest/Events.cs LocalTest/SessionCheck.cs Desktop/InterruptionGuard.cs
if($LASTEXITCODE){throw 'Test compile failed'}
$env:QY_GENERATED_SESSION_TEST='1'
$p=Start-Process (Resolve-Path 'out/SessionCheck.exe') -PassThru
if(!$p.WaitForExit(90000)){$p.Kill();throw 'Lock check timed out'}
Get-Content out/session-results.log
if($p.ExitCode){throw "Missing camera or real lock not verified; see numeric outcomes above"}