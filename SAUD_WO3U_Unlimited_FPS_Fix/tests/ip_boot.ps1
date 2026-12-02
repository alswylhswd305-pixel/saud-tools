# ip_boot.ps1 -- start the sandbox game with in-between frames and extra ini lines; report whether it survives boot.
param([string]$Extra = '', [int]$Wait = 25)
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
& "$R\tests\run.ps1" -Stop
Copy-Item "$R\build\version.dll" $S -Force
$ini = "[General]`r`nEnabled=1`r`nLogStats=1`r`n[FrameRate]`r`nInBetweenFrames=1`r`n[Dev]`r`nSandbox=1`r`nAutomation=1`r`n" + ($Extra -replace ';', "`r`n") + "`r`n"
Set-Content "$S\SAUD_WO3U.ini" $ini
Remove-Item "$S\saud_cmd.txt", "$S\saud_cmd.done" -ErrorAction SilentlyContinue
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running (maybe the user is playing) -- test not started' }
$g = Start-Process "$S\WO3U.exe" -WorkingDirectory $S -PassThru; $g.Id | Set-Content "$R\tests\last_pid.txt"
Start-Sleep $Wait
$alive = [bool](Get-Process -Id $g.Id -ErrorAction SilentlyContinue)
"alive after $Wait s: $alive  ($Extra)"
Get-Content "$S\SAUD_WO3U.log" | Select-String 'in-between|stats:|SetFullscreen|exclusive' | Select -Last 5 | % { $_.Line }
