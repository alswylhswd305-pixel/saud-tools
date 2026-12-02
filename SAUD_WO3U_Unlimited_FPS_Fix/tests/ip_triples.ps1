# ip_triples.ps1 -- windowed sandbox game, in-between frames on (+extra ini lines, ';' = new line), battle, then 18
# captures of (previous real frame P, in-between frame I, real frame N) while running into the fence. Reports image
# differences; a good in-between frame is never further from P or N than P and N are from each other.
param([string]$Extra = '', [string]$Tag = 'tri')
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'
& "$R\tests\run.ps1" -Stop
Remove-Item "$R\sandbox_game\shots\pair*" -ErrorAction SilentlyContinue
& "$R\tests\ip_visual.ps1" -Tag $Tag -Extra $Extra | Out-Null
$job = Start-Job { python 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix\tests\cmd.py' 'stick:60:9000' }
foreach ($i in 1..18) { Set-Content "$R\sandbox_game\saud_ipdump.txt" 'x'; Start-Sleep -Milliseconds 550 }
Wait-Job $job | Out-Null
python "$R\tests\triples_eval.py" $Tag
Get-Content "$R\sandbox_game\SAUD_WO3U.log" | Select-String 'camera cuts' | Select-Object -Last 2 | ForEach-Object { $_.Line.Substring(13) }
