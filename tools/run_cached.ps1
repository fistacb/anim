param([string]$Out, [string]$PromptFile, [string]$Duration="10", [string]$Seed="0", [string]$Constraints="")
$Prompt=(Get-Content $PromptFile -Raw -Encoding UTF8).Trim()
. "$PSScriptRoot\paths.ps1"  # settings: tools\paths.ps1 (same as paths.py)
$env:HF_HOME=$AnimHfHome; $env:TEXT_ENCODER_DEVICE='cpu'; $env:PYTHONIOENCODING='utf-8'
$env:PATH="$AnimMingwBin;"+$env:PATH
$log="$Out.log"
"== start $(Get-Date -Format s)" | Out-File $log -Encoding utf8
$kargs = @("$AnimTools\kgen_cached.py","`"$Prompt`"",'--model','Kimodo-SOMA-RP-v1.1','--duration',"`"$Duration`"",'--output',$Out,'--bvh','--bvh_standard_tpose','--seed',$Seed)
if($Constraints){ $kargs += @('--constraints',"`"$Constraints`"") }  # Kimodo root2d etc. (tools\hold_root.py)
$p = Start-Process -FilePath $AnimVenvPy -ArgumentList $kargs -RedirectStandardOutput "$Out.out.txt" -RedirectStandardError "$Out.err.txt" -PassThru -WindowStyle Hidden
$low=0; $minFree=99
while(-not $p.HasExited){ Start-Sleep 2; $free=[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,2); if($free -lt $minFree){$minFree=$free}; if($free -lt 0.4){$low++}else{$low=0}; if($low -ge 15){ "== ABORT low memory" | Out-File $log -Append; Stop-Process -Id $p.Id -Force; break } }
$p.WaitForExit()
"== exit $($p.ExitCode) $(Get-Date -Format s) minFreeGB=$minFree" | Out-File $log -Append

