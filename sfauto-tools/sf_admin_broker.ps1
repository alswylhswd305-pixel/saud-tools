# sf_admin_broker.ps1 -- [2026-12-01] the ONE elevated helper (the owner approved one UAC prompt). Fixed operations only,
# no free commands: (1) at start, enable NVIDIA Smooth Motion in a driver profile that holds ONLY the test exe (full path);
# (2) while running, serve PresentMon capture requests: a file req_<name>.txt in $Q containing a number of seconds ->
# presentmon on MyGameRecomp.exe -> $Q\<name>.csv, then done_<name>.txt; (3) on req_smooth_off.txt / req_smooth_on.txt
# toggle the setting; (4) exit on 'stop' or after 3 hours. Everything is logged to $Q\broker.log.
param([string]$Exe = 'C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto\exe_copies\rc15\MyGameRecomp.exe')
$T = 'C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto'; $Q = "$T\admin_queue"; New-Item -ItemType Directory -Force $Q | Out-Null
$nv = "$T\tools\sf_nvdrs.exe"
$pm = 'C:\Users\souds\AppData\Local\Microsoft\WinGet\Packages\Intel.PresentMon.Console_Microsoft.Winget.Source_8wekyb3d8bbwe\presentmon.exe'
function Log($s) { "$(Get-Date -Format HH:mm:ss) $s" | Add-Content "$Q\broker.log" }
function Smooth($on) {
    if ($on) { & $nv set $Exe 0xB0D384C0 1 'SAUD Strikeforce test' 2>&1 | % { Log "nvdrs: $_" }; & $nv set $Exe 0xB0CC0875 7 'SAUD Strikeforce test' 2>&1 | % { Log "nvdrs: $_" } }
    else { & $nv del $Exe 0xB0D384C0 2>&1 | % { Log "nvdrs: $_" }; & $nv del $Exe 0xB0CC0875 2>&1 | % { Log "nvdrs: $_" } }
    & $nv show $Exe 2>&1 | % { Log "show: $_" }
}
Log "broker started (admin: $(([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')))"
Smooth $true
Log 'ready'
$t0 = Get-Date
while (((Get-Date) - $t0).TotalHours -lt 3 -and -not (Test-Path "$Q\stop")) {
    foreach ($r in Get-ChildItem $Q -Filter 'req_*.txt') {
        $name = $r.BaseName.Substring(4); $arg = (Get-Content $r.FullName -Raw).Trim(); Remove-Item $r.FullName
        if ($name -eq 'smooth_on') { Smooth $true; 'ok' | Set-Content "$Q\done_$name.txt"; continue }
        if ($name -eq 'smooth_off') { Smooth $false; 'ok' | Set-Content "$Q\done_$name.txt"; continue }
        if ($name -notmatch '^[A-Za-z0-9_]+$') { Log "bad request name $name"; continue }
        $secs = [int]$arg; if ($secs -lt 1 -or $secs -gt 120) { $secs = 15 }
        Log "presentmon $name $secs s"
        & $pm --process_name MyGameRecomp.exe --output_file "$Q\$name.csv" --timed $secs --terminate_after_timed --no_console_stats --stop_existing_session 2>&1 | % { Log "pm: $_" }
        'ok' | Set-Content "$Q\done_$name.txt"
    }
    Start-Sleep -Milliseconds 500
}
Log 'broker exit'
