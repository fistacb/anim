# run_shoot.ps1 : one shoot through gpu-run (waits for free VRAM/RAM), nvidia-smi VRAM log -> <Work>\out\<Name>\
#   -Work <run folder> -Name <tag> -Clip <blend, relative to Work> -Shots <json, relative to Work>
#   [-MaxF 480 (0 = all)] [-Samples 32] [-Res 1920x1080] [-MinFree 5000] [-MinRam 4000]
# writes out\<Name>\shot_<start>-<end>.mp4 (no audio), result.json (exit, wall_sec, vram_base/peak, SPLATINFO), vram.csv, blender.log
param([string]$Work, [string]$Name, [string]$Clip, [string]$Shots, [int]$MaxF = 480, [int]$Samples = 32, [string]$Res = '1280x720',
      [int]$MinFree = 5000, [int]$MinRam = 4000,
      [string]$Blender = 'D:\claude\tools\blender-5.3\blender-5.3.0-windows-x64\blender.exe',
      [string]$GpuRun = 'D:\claude\tools\gpu-run.ps1')
$ErrorActionPreference = 'Continue'
$out = Join-Path $Work "out\$Name"; New-Item -ItemType Directory -Force $out | Out-Null
$wrap = Join-Path $PSScriptRoot 'shoot_wrap.py'
$vram = Join-Path $out 'vram.csv'
$mon = Start-Process -FilePath 'nvidia-smi' -ArgumentList '--query-gpu=timestamp,memory.used --format=csv,noheader,nounits -lms 250' -RedirectStandardOutput $vram -NoNewWindow -PassThru
$env:SPLAT_MAXF = "$MaxF"; $env:SPLAT_SAMPLES = "$Samples"; $env:SPLAT_RES = $Res
$t0 = Get-Date
& powershell -NoProfile -ExecutionPolicy Bypass -File $GpuRun -Name "splat_$Name" -MinFreeVramMB $MinFree -MinFreeRamMB $MinRam -- `
    $Blender -b (Join-Path $Work $Clip) --python $wrap -- (Join-Path $Work $Shots) --render (Join-Path $out 'shot_')
$code = $LASTEXITCODE; $wall = ((Get-Date) - $t0).TotalSeconds
Stop-Process -Id $mon.Id -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500
$vals = Get-Content $vram | ForEach-Object { [int](($_ -split ',')[1].Trim()) }
$base = $vals[0]; $peak = ($vals | Measure-Object -Maximum).Maximum
$log = Get-ChildItem D:\claude\logs\gpu-run\*"splat_$Name".log | Sort-Object LastWriteTime | Select-Object -Last 1
if ($log) { Copy-Item $log.FullName (Join-Path $out 'blender.log') }
$ri = $(if ($log) { Select-String -Path $log.FullName -Pattern '^SPLATINFO (.*)$' | Select-Object -Last 1 })
$res = [ordered]@{ name = $Name; exit = $code; wall_sec = [math]::Round($wall, 1); vram_base = $base; vram_peak = $peak; info = $(if ($ri) { $ri.Matches[0].Groups[1].Value } else { $null }) }
$res | ConvertTo-Json | Out-File -Encoding utf8 (Join-Path $out 'result.json')
"RESULT " + ($res | ConvertTo-Json -Compress)
