$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted'){throw 'CI only'}
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$sdk=Split-Path (Get-Command dotnet).Source
dotnet "$sdk/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -target:winexe -out:out/engine/ExtraMedia.exe "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll,out/engine/ScreenRecorderLib.dll LocalTest/ExtraMedia.cs LocalTest/Decode.cs
if($LASTEXITCODE){throw 'Supplemental media test compilation failed'}
$p=Start-Process (Resolve-Path out/engine/ExtraMedia.exe) -PassThru
if(!$p.WaitForExit(155000)){$p.Kill();throw 'Supplemental media timed out'}
Get-Content out/engine/extra-results.txt
if($p.ExitCode){throw 'Supplemental media acceptance failed'}
