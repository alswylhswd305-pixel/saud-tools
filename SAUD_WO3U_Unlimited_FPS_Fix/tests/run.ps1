# run.ps1 -- (re)start the SANDBOX copy of WO3U with the freshly built DLL and the given fix settings.
# Only ever starts/stops the sandbox WO3U.exe it launched itself (pid recorded in last_pid.txt).
param([int]$Flip = 0, [int]$RefreshFix = 1, [int]$Limiter = 1, [int]$FsRefresh = -1, [int]$Probe = 0, [int]$Wait = 15, [switch]$NoBuild, [switch]$Stop)
$Root = 'C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix'
$Sand = "$Root\sandbox_game"
$PidFile = "$Root\tests\last_pid.txt"
if (Test-Path $PidFile) {
  $old = Get-Content $PidFile
  $proc = Get-Process -Id $old -ErrorAction SilentlyContinue
  if ($proc -and $proc.Path -eq "$Sand\WO3U.exe") { Stop-Process -Id $old; Start-Sleep 3 }
}
if ($Stop) { return }
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw "another WO3U instance is running (not started by this script); not launching a second one" }
if (-not $NoBuild) {
  $b = cmd /c "$Root\build.bat" 2>&1 | Select-String -Pattern 'error'
  if ($b) { $b; throw 'build failed' }
}
Copy-Item "$Root\build\version.dll" $Sand -Force
@"
[General]
Enabled=1
LogStats=1
[Fixes]
RefreshRateFix=$RefreshFix
EfficientFrameLimiter=$Limiter
[Display]
FullscreenRefreshRate=$FsRefresh
FlipModel=$Flip
[Dev]
Probe=$Probe
Sandbox=1
Automation=1
"@ | Set-Content "$Sand\SAUD_WO3U.ini"
Remove-Item "$Sand\saud_cmd.txt", "$Sand\saud_cmd.done" -ErrorAction SilentlyContinue
if (Get-Process WO3U -ErrorAction SilentlyContinue) { throw 'WO3U is already running (maybe the user is playing) -- test not started' }
$gp = Start-Process "$Sand\WO3U.exe" -WorkingDirectory $Sand -PassThru
$gp.Id | Set-Content $PidFile
Start-Sleep $Wait
Get-Content "$Sand\SAUD_WO3U.log"
