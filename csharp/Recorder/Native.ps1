$ErrorActionPreference='Stop'
$rev='7e8703c69dafc3e7c2e38b9de774c72a8e06ffca'
$src=Join-Path (Resolve-Path out) 'media-src'
if(!(Test-Path "$src/.git")){
 git init -q $src
 git -C $src fetch -q --depth 1 https://github.com/sskodje/ScreenRecorderLib.git $rev
 if($LASTEXITCODE){throw "Media source fetch failed"}
}
git -C $src checkout --detach -f $rev
if((git -C $src rev-parse HEAD) -ne $rev){throw "Unexpected media source revision"}
# A missing default endpoint is normal on a new PC or after unplugging the last device.
# The pinned SDK treats S_FALSE as a usable COM pointer. Keep active non-default devices.
$corePath="$src/ScreenRecorderLibNative/CoreAudio.util.cpp"
$core=[IO.File]::ReadAllText($corePath)
foreach($rule in @(
 @{before='defaultDevice->GetId(&defaultDeviceId);';after='if (defaultDevice) defaultDevice->GetId(&defaultDeviceId);'},
 @{before='bool isDefaultDevice = std::wstring(deviceID) == std::wstring(defaultDeviceId);';after='CoTaskMemFreeOnExit releaseDeviceId(deviceID); bool isDefaultDevice = defaultDeviceId && std::wstring(deviceID) == defaultDeviceId;'}
)){
 if(!$core.Contains($rule.before)){throw 'Unexpected pinned audio enumeration source'}
 $core=$core.Replace($rule.before,$rule.after)
}
[IO.File]::WriteAllText($corePath,$core)
$file="$src/ScreenRecorderLibNative/AudioManager.cpp"
$content=[IO.File]::ReadAllText($file)
$from=$content.IndexOf("UINT64 requestedDuration100Nanos = GetNextAudioSampleDuration();")
$to=$content.IndexOf("FRAME_AUDIO_DATA *audioData = MixAudioSamples",$from)
if($from -lt 0 -or $to -lt $from){throw 'Audio source layout changed'}
[IO.File]::WriteAllText($file,$content.Substring(0,$from)+(Get-Content -Raw Recorder/Align.inc)+"`n}`n"+$content.Substring($to))
# Stop the microphone as well as the clock during a pause. Discard any queued samples before resume.
$manager="$src/ScreenRecorderLibNative/RecordingManager.cpp"
$record=[IO.File]::ReadAllText($manager)
$pause=$record.IndexOf('m_TimelineManager->PauseMediaClock();',$record.IndexOf('void RecordingManager::PauseRecording()'))
$resume=$record.IndexOf('m_AudioManager->ResumeCapture();',$record.IndexOf('void RecordingManager::ResumeRecording()'))
if($pause -lt 0 -or $resume -lt $pause){throw 'Unexpected session code'}
$record=$record.Insert($resume,"m_AudioManager->ClearRecordedBytes(); ").Insert($pause,"if (m_AudioManager) m_AudioManager->PauseCapture(); ")
[IO.File]::WriteAllText($manager,$record)
# MF sink Flush discards pending encoded samples; only submit outstanding D3D work on idle frames.
# ResetDevice/teardown still use their genuine destructive MF flush at device-reset boundaries.
$record=[IO.File]::ReadAllText($manager)
$old='m_OutputManager->FlushSinkWriter();'
if(([regex]::Matches($record,[regex]::Escape($old))).Count -ne 1){throw 'Unexpected idle encoder handling in pinned source'}
$record=$record.Replace($old,'m_DxResources.Context->Flush();')
[IO.File]::WriteAllText($manager,$record)
python Recorder/ClockSync.py $src
if($LASTEXITCODE){throw 'Audio timestamp patch failed'}
python Recorder/QueueGuard.py $src
if($LASTEXITCODE){throw 'Capture queue synchronization patch failed'}
python Recorder/DeviceSafety.py $src
if($LASTEXITCODE){throw 'Endpoint cleanup patch failed'}
$vs=& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products '*' -property installationPath
$ms="$vs\MSBuild\Current\Bin\MSBuild.exe"
$env:CL="/D_SILENCE_EXPERIMENTAL_COROUTINE_DEPRECATION_WARNINGS"
& $ms "$src/ScreenRecorderLib/ScreenRecorderLib.vcxproj" /m:3 /p:Configuration=Release /p:Platform=x64 /p:PlatformToolset=v145 /p:WindowsTargetPlatformVersion=10.0 /p:TreatWarningAsError=false /v:minimal /nologo
if($LASTEXITCODE){throw "Native build failed"}
$dll=Get-ChildItem "$src/ScreenRecorderLib" -Filter ScreenRecorderLib.dll -Recurse | Sort-Object Length -Descending|Select-Object -First 1
if(!$dll){throw 'No recording library'}
Copy-Item $dll.FullName out/engine/ScreenRecorderLib.dll -Force
