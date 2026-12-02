# fs_focus.ps1 -- sandbox game in exclusive fullscreen 4K (like the user's own settings), into battle, then N Alt+Tab
# cycles. Always restores the sandbox to windowed and stops only the game it started.
param([string]$Ini = '', [int]$Cycles = 6)
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
$K = 'HKCU:\Software\SAUD_WO3U_Sandbox\KoeiTecmo\WARRIORS OROCHI 3 Ultimate\Graphic Setting'
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running -- test not started' }
$g = $null
try {
  Set-ItemProperty $K WindowMode 2; Set-ItemProperty $K Resolution 8
  Copy-Item "$R\build\version.dll" $S -Force
  Set-Content "$S\SAUD_WO3U.ini" ("[General]`r`nEnabled=1`r`nLogStats=1`r`n" + ($Ini -replace ';', "`r`n") + "`r`n[FrameRate]`r`nInBetweenFrames=0`r`n[Dev]`r`nSandbox=1`r`nAutomation=1`r`n")
  Remove-Item "$S\saud_cmd.txt", "$S\saud_cmd.done" -ErrorAction SilentlyContinue
  $g = Start-Process "$S\WO3U.exe" -WorkingDirectory $S -PassThru; $g.Id | Set-Content "$R\tests\last_pid.txt"
  Start-Sleep 3
  python "$R\tests\cmd.py" 'wait:8000' 'START' 'wait:3000' 'A' 'wait:4000' 'DOWN' 'wait:600' 'A' 'wait:3500' 'A' 'wait:2500' 'A' 'wait:2000' 'DOWN' 'wait:600' 'A' 'wait:1500' 'LEFT' 'wait:500' 'A' 'wait:22000' 'UP' 'wait:500' 'A' 'wait:15000' 'A' 'wait:7000' | Out-Null
  python "$R\tests\focus_cycle.py" $g.Id $Cycles
} finally {
  if ($g -and -not $g.HasExited) { Stop-Process -Id $g.Id -Force }
  Set-ItemProperty $K WindowMode 0; Set-ItemProperty $K Resolution 6
  Start-Sleep 2
  "sandbox back to windowed; WO3U running: " + [bool](Get-Process WO3U -ErrorAction SilentlyContinue)
  Get-Content "$S\SAUD_WO3U.log" | Select-String 'SetFullscreenState|exclusive fullscreen|ResizeBuffers|FAULT' | Measure-Object | % { "log: $($_.Count) fullscreen/resize events" }
}
