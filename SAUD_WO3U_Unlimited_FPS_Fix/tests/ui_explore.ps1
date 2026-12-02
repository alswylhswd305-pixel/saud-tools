# ui_explore.ps1 -- windowed sandbox (no in-between frames); run the given cmd.py steps (';' separated, 'grab:NAME'
# grabs the window) and stop the game afterwards.
param([string]$Steps = '', [string]$Ini = '')
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
& "$R\tests\run.ps1" -Stop
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running -- test not started' }
Copy-Item "$R\build\version.dll" $S -Force
Set-Content "$S\SAUD_WO3U.ini" ("[General]`r`nEnabled=1`r`nLogStats=1`r`n" + ($Ini -replace ';', "`r`n") + "`r`n[Dev]`r`nSandbox=1`r`nAutomation=1`r`n")
Remove-Item "$S\saud_cmd.txt", "$S\saud_cmd.done" -ErrorAction SilentlyContinue
$g = Start-Process "$S\WO3U.exe" -WorkingDirectory $S -PassThru; $g.Id | Set-Content "$R\tests\last_pid.txt"
try {
  Start-Sleep 3
  $batch = @()
  foreach ($s in ($Steps -split ';')) {
    if ($s -like 'grab:*') { if ($batch.Count) { python "$R\tests\cmd.py" @batch | Out-Null; $batch = @() }; python "$R\tests\grab_win.py" $s.Substring(5) | Out-Null }
    elseif ($s) { $batch += $s }
  }
  if ($batch.Count) { python "$R\tests\cmd.py" @batch | Out-Null }
} finally { if (-not $g.HasExited) { Stop-Process -Id $g.Id -Force; $g.WaitForExit(15000) | Out-Null } }
