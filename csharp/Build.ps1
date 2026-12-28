$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    & "$PSScriptRoot/Recorder/Build.ps1"
    dotnet run --project Checks -c Release
    if($LASTEXITCODE){throw 'Tests failed'}
    dotnet publish Desktop -r win-x64 -c Release --self-contained true -warnaserror -o out/self
    if($LASTEXITCODE){throw 'Build failed'}
    Copy-Item out/self/Qingyan-Preview.exe -Destination out/Qingyan-Setup-v4.1.0-x64.exe
    Copy-Item Tools/* -Destination out/self/
    dotnet publish Desktop -r win-x64 -c Release --no-self-contained -warnaserror -o out/fdd
    if($LASTEXITCODE){throw 'Build failed'}
    Write-Host 'Output: out/self/Qingyan-Preview.exe'
} finally {Pop-Location}
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) {
    & $compiler.Source (Join-Path $PSScriptRoot 'Installer/preview.iss')
    if ($LASTEXITCODE) { throw 'Inno Setup build failed' }
} else { Write-Warning 'Install Inno Setup 6.5+ and add ISCC to PATH for the optional setup package.' }
