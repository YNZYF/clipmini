$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$png="$pwd/out/input.png"
$bmp=[Drawing.Bitmap]::new(1920,1080)
$g=[Drawing.Graphics]::FromImage($bmp)
$g.Clear([Drawing.Color]::RoyalBlue)
$g.FillEllipse([Drawing.Brushes]::Orange,30,50,660,660)
$bmp.Save($png,[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
$path="$pwd/out/synthetic.partial.mp4"
if(Test-Path $path){Remove-Item $path}
$cfg=@{image=$png;path=$path;test='1';cycle='1';soft='1';fps='30';quality='12'}|ConvertTo-Json -Compress
$timer=[Diagnostics.Stopwatch]::StartNew()
$log=$cfg | & ./out/engine/Engine.exe
$log | Write-Host
if($log -notcontains "STATUS Paused" -or @($log | Where-Object {$_ -eq "STATUS Recording"}).Count -lt 2){throw "Pause/resume check failed"}
if($LASTEXITCODE -ne 0){throw "Engine test failed $LASTEXITCODE"}
$raw=[Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($path))
foreach($box in 'ftyp','moov','moof','mdat','avc1'){if(!$raw.Contains($box)){throw "No $box"}}
Write-Host "1080p30 test seconds $($timer.Elapsed.TotalSeconds)"
Write-Host "PASS Native H264 fragmented stream with static image"
