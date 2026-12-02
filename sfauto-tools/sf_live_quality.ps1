# sf_live_quality.ps1 -- the owner's test method, automated: ONE running game, same camera; change settings through the
# PC Options menu (F10 -> Graphics page), Apply, close, screenshot the DISPLAYED screen at full size; repeat.
#   powershell -File sf_live_quality.ps1 -Out DIR
param([string]$Out)
$t = 'C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
$tools = "$t\sfauto\tools"
New-Item -ItemType Directory -Force $Out | Out-Null
$p = Get-Process MyGameRecomp -ErrorAction Stop
function Keys($k) { powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\sf_winkey.ps1" -ProcId $p.Id -Keys $k -DelayMs 350 | Out-Null }
function Grab($n) { python -I -B "$tools\sf_wingrab.py" $p.Id "$Out\$n.png" | Out-Null; Start-Sleep 1 }
# Graphics page rows: 0 preset, 1 texture filtering, 2 anti-aliasing
# A: lowest live quality -- filtering Original, AA off
Keys "F10,E,DOWN,DOWN,LEFT,RETURN,F10"; Start-Sleep 2; Grab "A_af0_aa0"   # start: AF Original (index 0), AA FXAA (1) -> AA off
# B: filtering 16x
Keys "F10,DOWN,RIGHT,RIGHT,RIGHT,RIGHT,RETURN,F10"; Start-Sleep 2; Grab "B_af16_aa0"
# C: + FXAA
Keys "F10,DOWN,DOWN,RIGHT,RETURN,F10"; Start-Sleep 2; Grab "C_af16_fxaa"
# back to A for a noise control (same settings as A, later in time)
Keys "F10,DOWN,LEFT,LEFT,LEFT,LEFT,DOWN,LEFT,RETURN,F10"; Start-Sleep 2; Grab "D_af0_aa0_again"   # AF 16x -> Original, AA FXAA -> off
"done $Out"
