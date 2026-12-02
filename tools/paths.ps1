# Where things are on this PC, for PowerShell scripts (same settings and order as tools\paths.py).
# Use:  . "$PSScriptRoot\paths.ps1"   (from tools\)   or   . "$PSScriptRoot\tools\paths.ps1"   (from anim\)
# Order: environment variable > anim.config.json (or $env:ANIM_CONFIG) > default (this PC's value).
# Keep the defaults here the same as DEFAULTS in paths.py.
$AnimTools = $PSScriptRoot
$AnimRoot = Split-Path $AnimTools -Parent
$AnimConfigFile = if ($env:ANIM_CONFIG) { $env:ANIM_CONFIG } else { Join-Path $AnimRoot 'anim.config.json' }
$AnimConfig = $null
if (Test-Path $AnimConfigFile) { $AnimConfig = Get-Content -Raw -Encoding UTF8 $AnimConfigFile | ConvertFrom-Json }
function Get-AnimSetting([string]$Key, [string]$Default) {
    $v = [Environment]::GetEnvironmentVariable($Key)
    if ($v) { return $v }
    if ($AnimConfig -and $AnimConfig.$Key) { return [string]$AnimConfig.$Key }
    return $Default
}
$AnimHfHome = Get-AnimSetting 'HF_HOME' 'D:\claude\work\hf-home'
$AnimMingwBin = Get-AnimSetting 'MINGW_BIN' 'D:\claude\tools\mingw64\bin'
$AnimKimodoVenv = Get-AnimSetting 'KIMODO_VENV' (Join-Path $AnimRoot 'kimodo-venv')
$AnimVenvPy = Join-Path $AnimKimodoVenv 'Scripts\python.exe'
$AnimLogs = Join-Path $AnimRoot 'logs'
