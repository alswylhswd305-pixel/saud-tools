# speed_test.ps1 -- windowed sandbox, given [FrameRate] lines, Yiling battle, screenshot, run straight 4 s, screenshot.
# Same inputs at different frame rates must end at the same place if game speed is preserved.
param([string]$Ini = '', [string]$Tag = 'spd')
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
& "$R\tests\run.ps1" -Stop
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running -- test not started' }
Copy-Item "$R\build\version.dll" $S -Force
Set-Content "$S\SAUD_WO3U.ini" ("[General]`r`nEnabled=1`r`nLogStats=1`r`n" + ($Ini -replace ';', "`r`n") + "`r`n[Dev]`r`nSandbox=1`r`nAutomation=1`r`n")
Remove-Item "$S\saud_cmd.txt", "$S\saud_cmd.done", "$S\shots\$Tag*" -ErrorAction SilentlyContinue
$g = Start-Process "$S\WO3U.exe" -WorkingDirectory $S -PassThru; $g.Id | Set-Content "$R\tests\last_pid.txt"
try {
  Start-Sleep 3
  python "$R\tests\cmd.py" 'wait:8000' 'START' 'wait:3000' 'A' 'wait:4000' 'DOWN' 'wait:600' 'A' 'wait:3500' 'A' 'wait:2500' 'A' 'wait:2000' 'DOWN' 'wait:600' 'A' 'wait:1500' 'LEFT' 'wait:500' 'A' 'wait:22000' 'UP' 'wait:500' 'A' 'wait:15000' 'A' 'wait:7000' | Out-Null
  python "$R\tests\cmd.py" 'wait:6000' 'mark:SPEED_START' "shot:$($Tag)_a" 'wait:300' 'stick:0:4000' 'wait:1500' "shot:$($Tag)_b" 'mark:SPEED_END' 'wait:3000' | Out-Null
  $log = Get-Content "$S\SAUD_WO3U.log"; $log | Select-String 'stats:|logic ticks' | Select -Last 6 | % { $_.Line.Substring(13, [math]::Min(70, $_.Line.Length - 13)) }
} finally { if (-not $g.HasExited) { Stop-Process -Id $g.Id -Force }; $g.WaitForExit(15000) | Out-Null }
