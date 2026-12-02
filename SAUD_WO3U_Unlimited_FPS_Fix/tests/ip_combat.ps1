# ip_combat.ps1 -- windowed sandbox game, in-between frames on (+extra ini lines, ';' = new line), Yiling battle, then
# ~40 s of running and attacking. Prints the in-between stats lines from the combat stretch.
param([string]$Extra = '', [string]$Tag = 'combat')
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'; $S = "$R\sandbox_game"
& "$R\tests\run.ps1" -Stop
Remove-Item "$S\shots\rej*" -ErrorAction SilentlyContinue
& "$R\tests\ip_boot.ps1" -Extra $Extra -Wait 3 | Select-Object -First 1
python "$R\tests\cmd.py" 'wait:8000' 'START' 'wait:3000' 'A' 'wait:4000' 'DOWN' 'wait:600' 'A' 'wait:3500' 'A' 'wait:2500' 'A' 'wait:2000' 'DOWN' 'wait:600' 'A' 'wait:1500' 'LEFT' 'wait:500' 'A' 'wait:22000' 'UP' 'wait:500' 'A' 'wait:15000' 'A' 'wait:7000' | Out-Null
python "$R	ests\grab_win.py" "$($Tag)_start" | Out-Null
$steps = @('mark:COMBAT_START')
foreach ($a in 0, 45, 90, 135, 180, 225, 270, 315, 0, 90, 180, 270) { $steps += "stick:$($a):1500"; $steps += 'X'; $steps += 'wait:150'; $steps += 'X'; $steps += 'wait:150'; $steps += 'X'; $steps += 'wait:150'; $steps += 'Y'; $steps += 'wait:600' }
$steps += 'mark:COMBAT_END'
python "$R\tests\cmd.py" @steps | Out-Null
$log = Get-Content "$S\SAUD_WO3U.log"; $i0 = ($log | Select-String 'COMBAT_START' | Select -Last 1).LineNumber; $i1 = ($log | Select-String 'COMBAT_END' | Select -Last 1).LineNumber
$seg = $log[$i0..($i1 + 3)]
$seg | Select-String 'in-between \(interp' | % { $_.Line.Substring(13) }
$tot = 0; $rej = 0; $seg | Select-String 'in-between \(interp' | % { if ($_.Line -match '(\d+) rendered.*safety check (\d+)') { $tot += [int]$Matches[1]; $rej += [int]$Matches[2] } }
"TOTAL in-between $tot, rejected $rej ($([math]::Round(100.0 * $rej / [math]::Max(1,$tot),1))%)  [$Extra]"
