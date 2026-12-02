# Based on PLAY_Strikeforce_1806voice.bat. With no switch this only checks inputs.
# Use -Launch only after the operator approves a game session.
[CmdletBinding()]
param([switch]$Launch)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$exe = Join-Path $root 'sfauto\exe_copies\1806voice\MyGameRecomp.exe'
$disc = Join-Path $root 'vfs\dev_bdvd'
$elf = Join-Path $disc 'PS3_GAME\USRDIR\EBOOT.elf'
$flash = Join-Path $root 'vfs\dev_flash'
$codec = Join-Path $flash 'sys\external\flashATRAC.pic'
$seed = Join-Path $root 'sfauto\state_ringwatch'
$ready = $true
Write-Output "1806voice | SF_ATRAC_ONMEM_OK=1  SF_ATRAC_LOG=1  SF_VOICE_ZLOG=1"
foreach ($inputPath in @($exe, $elf, $codec)) {
    $current = $root
    foreach ($component in $inputPath.Substring($root.Length + 1).Split('\')) {
        $current = Join-Path $current $component
        if (-not (Test-Path -LiteralPath $current)) { break }
        if ((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Input redirects outside its declared location: $current"
        }
    }
    if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
        Write-Output "Missing local input: $inputPath"
        $ready = $false
    }
}
if (Test-Path -LiteralPath $exe -PathType Leaf) {
    $md5 = (Get-FileHash -Algorithm MD5 -LiteralPath $exe).Hash
    if ($md5 -ne '90E7F31189A4EEFF3D9496639812619D') { throw "Unexpected 1806voice executable: $md5" }
    Write-Output "Verified 1806voice executable $md5"
}
if (Test-Path -LiteralPath $elf -PathType Leaf) {
    $image = [IO.File]::ReadAllBytes($elf)
    $retail = [IO.File]::ReadAllBytes((Join-Path $disc 'PS3_GAME\USRDIR\EBOOT.BIN'))
    # This title's retail SELF carries the matching PPU ELF header at 0x90.
    if ($image.Length -ne 8627024 -or [BitConverter]::ToString($image, 0, 64) -ne [BitConverter]::ToString($retail, 0x90, 64)) {
        throw "ELF length or PPU header differs from the project's disc"
    }
}
if (Test-Path -LiteralPath $codec -PathType Leaf) {
    $raw = [IO.File]::ReadAllBytes($codec)
    # The known-good voice trace read 35131 bytes starting with the ELF magic.
    if ($raw.Length -ne 35131 -or [BitConverter]::ToString($raw, 0, 4) -ne '7F-45-4C-46') {
        throw "Local ATRAC firmware differs in size or signature from the recorded session"
    }
}
if (-not $ready) { exit 2 }
if (-not $Launch) { Write-Output 'Preflight passed. No game started.'; return }

$lock = [Threading.Mutex]::new($false, 'Local\Strikeforce1806VoiceCheck')
$owned = $false
$saved = @{}
try {
    try { $owned = $lock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $owned = $true }
    if (-not $owned -or (Get-Process -Name 'MyGameRecomp*' -ErrorAction SilentlyContinue)) {
        throw 'A Strikeforce session is already active'
    }
    $runName = 'b1806voice_check_' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
    $run = (New-Item -ItemType Directory -Path (Join-Path (Join-Path $root 'play_logs') $runName)).FullName
    # Give the game its own copy of the five save/trophy files and current cache.
    # The game writes to its own state and working directory during the check.
    foreach ($name in @('hdd0', 'gamedata')) {
        Copy-Item -LiteralPath (Join-Path $seed $name) -Destination (Join-Path $run $name) -Recurse
    }
    $cache = (New-Item -ItemType Directory -Path (Join-Path $run 'hdd1\cache') -Force).FullName
    $liveCache = Join-Path $seed 'hdd1\cache\BLUS30471'
    if (Test-Path -LiteralPath $liveCache) { Copy-Item -LiteralPath $liveCache -Destination $cache -Recurse }
    Copy-Item -LiteralPath (Join-Path $root 'sfauto\ringwatch_work\pad.txt') -Destination (Join-Path $run 'pad.txt')

    $settings = @{
        SF_ATRAC_ONMEM_OK='1'; SF_ATRAC_LOG='1'; SF_VOICE_ZLOG='1'
        PS3_VFS_ROOT=$disc; PS3_DEV_FLASH=$flash
        PS3_HDD0_ROOT=(Join-Path $run 'hdd0'); PS3_HDD1_ROOT=(Join-Path $run 'hdd1')
        PS3_GAMEDATA_ROOT=(Join-Path $run 'gamedata'); PS3_TITLE='[TEST-1806voice] voice check'
        PS3_HLE_TOP='0'; SPU_INTERP_UNLIFTED='1'; SPU_INTERP_MISS='1'; OSK_AUTO_TEXT='Saud'
        SF_PADMAP=(Join-Path $root 'Strikeforce_buttons.ini'); PAD_FILE=(Join-Path $run 'pad.txt')
        SF_HLE_LRLOG='1'; SF_HLE_LRLOG_DUMP='5'; PS3_FSLOG='1'; SF_SPURSFIX='1'
        SF_GATEFIX='1'; SF_HIDPI='1'; D3D12_DROP_STATS_EVERY='300'; RSX_CENSUS='60,2'
        FPS_CAP='0'; SF_SHLOG='1'; SF_LWCOND='1'; AUDIO_WAV=$null
    }
    foreach ($key in $settings.Keys) {
        $saved[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process')
    }
    $errLog = Join-Path $run 'stderr.log'
    $outLog = Join-Path $run 'stdout.log'
    Write-Output "Voice log: $errLog"
    $game = Start-Process -FilePath $exe -ArgumentList ('"' + $elf + '"') -WorkingDirectory $run -RedirectStandardError $errLog -RedirectStandardOutput $outLog -PassThru -Wait
    Write-Output "Game exit code $($game.ExitCode)"
    & python -I -B (Join-Path $root 'sfauto\tools\voice_check.py') $errLog
    & python -I -B (Join-Path $root 'sfauto\tools\saud_recovery\saud_audio_adapter.py') $errLog --summary
}
finally {
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key], 'Process') }
    if ($owned) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
