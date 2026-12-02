# ip_visual.ps1 -- windowed sandbox game with in-between frames (+extra dev ini lines), go into the Yiling battle,
# then grab what is on screen while the character runs. Usage: ip_visual.ps1 -Tag name [-Extra 'IpT100=100']
param([string]$Tag = 'ipv', [string]$Extra = '')
$R = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'
& "$R\tests\ip_boot.ps1" -Extra $Extra -Wait 3 | Select-Object -First 1
python "$R\tests\cmd.py" 'wait:8000' 'START' 'wait:3000' 'A' 'wait:4000' 'DOWN' 'wait:600' 'A' 'wait:3500' 'A' 'wait:2500' 'A' 'wait:2000' 'DOWN' 'wait:600' 'A' 'wait:1500' 'LEFT' 'wait:500' 'A' 'wait:22000' 'UP' 'wait:500' 'A' 'wait:15000' 'A' 'wait:7000' | Out-Null
python "$R\tests\win_grab.py" $Tag 6
