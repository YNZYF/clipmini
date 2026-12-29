$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot/.."
try{
  New-Item out/engine -ItemType Directory -Force | Out-Null
  ./Recorder/Native.ps1
  $refs="${env:ProgramFiles(x86)}\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8"
  $sdk=(dotnet --version)
  $root=Split-Path (Get-Command dotnet).Source
  dotnet "$root/sdk/$sdk/Roslyn/bincore/csc.dll" -nologo -nostdlib -platform:x64 -target:exe -out:out/engine/Engine.exe "-r:$refs/mscorlib.dll,$refs/System.dll,$refs/System.Core.dll,$refs/System.Drawing.dll,$refs/System.Web.Extensions.dll,out/engine/ScreenRecorderLib.dll" Recorder/Worker.cs
  if($LASTEXITCODE){throw 'Recording engine compilation failed'}
  $vs=& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products '*' -property installationPath
  $crt=Get-ChildItem "$vs/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT" -Directory | Sort-Object FullName -Descending |Select-Object -First 1
  if(!$crt){throw "VC++ redistributable not found"}
  foreach($dll in 'msvcp140.dll','vcruntime140.dll','vcruntime140_1.dll','concrt140.dll'){Copy-Item (Join-Path $crt.FullName $dll) out/engine/ -Force}
  Copy-Item licenses/ScreenRecorderLib.txt out/engine/
  Compress-Archive -Path out/engine/* -DestinationPath out/Recorder.zip.tmp.zip -Force
  Move-Item out/Recorder.zip.tmp.zip out/EnginePayload.zip -Force
}finally{Pop-Location}
