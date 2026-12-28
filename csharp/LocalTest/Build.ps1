$ErrorActionPreference="Stop"
$refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
$root=Split-Path (Get-Command dotnet).Source
dotnet "$root/sdk/$(dotnet --version)/Roslyn/bincore/csc.dll" -nologo -nostdlib -unsafe -platform:x64 -debug:portable -target:winexe -out:out/LocalTest.exe -win32icon:Desktop/qingyan.ico "-lib:$refs" -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll,System.Web.Extensions.dll LocalTest/Run.cs LocalTest/Decode.cs LocalTest/Events.cs Desktop/InterruptionGuard.cs
if($LASTEXITCODE){throw "Compile error"}
$p=Start-Process -FilePath ./out/LocalTest.exe -ArgumentList '--self','out/synthetic.partial.mp4' -NoNewWindow -PassThru
if(!$p.WaitForExit(120000)){$p.Kill();throw "Decoder timeout"}
if(Test-Path out/decoder-error.txt){Get-Content out/decoder-error.txt}
if($p.ExitCode){throw "Decoder failed $($p.ExitCode)"}
Write-Host "PASS Local decoder, drift gates, simulated lock and endpoint loss with stop, finalize and decode"
