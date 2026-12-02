# sf_live_quality2.ps1 -- [2026-11-30, rc14+] the owner's method on ONE running game: change settings through the PC Options
# menu (F10 always opens on Display; E -> Graphics: row 0 preset, 1 texture filtering, 2 anti-aliasing), Apply, close,
# screenshot the DISPLAYED window; D repeats A later in time = noise control. Starts from the defaults (AF 16x, FXAA).
param([string]$Out)
$t = 'C:\Users\souds\Documents\Codex\ps3recomp-v020-test'; $tools = "$t\sfauto\tools"
New-Item -ItemType Directory -Force $Out | Out-Null
$p = Get-Process MyGameRecomp -ErrorAction Stop
function Keys($k) { powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\sf_winkey.ps1" -ProcId $p.Id -Keys $k -DelayMs 350 | Out-Null }
function Grab($n) { python -I -B "$tools\sf_wingrab.py" $p.Id "$Out\$n.png" | Out-Null; Start-Sleep 1 }
Keys "F10,E,DOWN,LEFT,LEFT,LEFT,LEFT,DOWN,LEFT,RETURN,F10"; Start-Sleep 2; Grab "A_af0_aa0"
Keys "F10,E,DOWN,RIGHT,RIGHT,RIGHT,RIGHT,RETURN,F10"; Start-Sleep 2; Grab "B_af16_aa0"
Keys "F10,E,DOWN,DOWN,RIGHT,RETURN,F10"; Start-Sleep 2; Grab "C_af16_fxaa"
Keys "F10,E,DOWN,LEFT,LEFT,LEFT,LEFT,DOWN,LEFT,RETURN,F10"; Start-Sleep 2; Grab "D_af0_aa0_again"
"done $Out"
