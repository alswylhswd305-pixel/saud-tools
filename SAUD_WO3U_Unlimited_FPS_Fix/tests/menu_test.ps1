# menu_test.ps1 -- windowed sandbox, battle, drive the in-game menu with the virtual pad, grab the screen, read results.
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
& "$R\tests\run.ps1" -Stop
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running -- test not started' }
Copy-Item "$R\build\version.dll" $S -Force
Set-Content "$S\SAUD_WO3U.ini" "[General]`r`nEnabled=1`r`nLogStats=1`r`n[Dev]`r`nSandbox=1`r`nAutomation=1`r`n"
Remove-Item "$S\saud_cmd.txt", "$S\saud_cmd.done" -ErrorAction SilentlyContinue
$g = Start-Process "$S\WO3U.exe" -WorkingDirectory $S -PassThru; $g.Id | Set-Content "$R\tests\last_pid.txt"
try {
  Start-Sleep 3
  python "$R\tests\cmd.py" 'wait:8000' 'START' 'wait:3000' 'A' 'wait:4000' 'DOWN' 'wait:600' 'A' 'wait:3500' 'A' 'wait:2500' 'A' 'wait:2000' 'DOWN' 'wait:600' 'A' 'wait:1500' 'LEFT' 'wait:500' 'A' 'wait:22000' 'UP' 'wait:500' 'A' 'wait:15000' 'A' 'wait:9000' | Out-Null
  python "$R\tests\cmd.py" 'mark:MENU_OPEN' 'LS+RS' 'wait:800' | Out-Null
  python "$R\tests\grab_win.py" menu_open | Out-Null
  python "$R\tests\cmd.py" 'RIGHT' 'wait:6000' 'mark:AT30' 'wait:5500' 'DOWN' 'wait:300' 'RIGHT' 'wait:300' 'DOWN' 'wait:300' 'RIGHT' 'wait:800' | Out-Null
  python "$R\tests\grab_win.py" menu_changed | Out-Null
  python "$R\tests\cmd.py" 'B' 'wait:300' 'mark:MENU_CLOSED' 'stick:0:3000' 'wait:5500' | Out-Null
  python "$R\tests\grab_win.py" counter | Out-Null
  python "$R\tests\cmd.py" 'LS+RS' 'wait:500' 'LEFT' 'wait:300' 'UP' 'wait:300' 'RIGHT' 'wait:300' 'DOWN' 'wait:300' 'RIGHT' 'wait:300' 'B' 'wait:6000' | Out-Null
  Get-Content "$S\SAUD_WO3U.log" | Select-String 'menu:|MARK|stats:|FAULT' | % { $_.Line.Substring(0, [math]::Min(110, $_.Line.Length)) } | Select -Last 40
  "--- ini after test:"; Get-Content "$S\SAUD_WO3U.ini"
} finally { if (-not $g.HasExited) { Stop-Process -Id $g.Id -Force; $g.WaitForExit(15000) | Out-Null } }
