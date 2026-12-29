$ErrorActionPreference='Stop'
if($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:QY_PACKAGED_ENGINE -ne '1'){throw 'Isolated packaged-engine gate only'}
$p=(Resolve-Path out/candidate/EnginePayload.zip).Path
$m=Get-Content -Raw out/candidate/build.json | ConvertFrom-Json
if($m.commit -ne $env:GITHUB_SHA -or (Get-FileHash $p).Hash -ne $m.payload){throw 'Packaged recording engine does not match this build'}
New-Item -ItemType Directory -Force out/engine | Out-Null
Expand-Archive -LiteralPath $p -DestinationPath out/engine -Force
foreach($entry in $m.files.PSObject.Properties){
 $name=$entry.Name
 if($name -ne [IO.Path]::GetFileName($name) -or (Get-FileHash (Join-Path out/engine $name)).Hash -ne $entry.Value){throw 'Unexpected recorder file or hash'}
}
Write-Host "PASS exact recording payload $($m.payload), same bytes extracted by the desktop app and packed into the installer"
