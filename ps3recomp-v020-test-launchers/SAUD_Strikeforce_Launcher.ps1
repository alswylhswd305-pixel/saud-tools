# SAUD Definitive Edition launcher -- Dynasty Warriors: Strikeforce (BLUS30471), native PC port.
# Windows Forms (built into Windows; nothing is installed). Settings: sfauto\settings\launcher_settings.json.
# Every option maps to a switch the engine actually implements (see DEFINITIVE_EDITION.md); nothing is cosmetic.
# Options a build does not support are disabled for that build ($Caps).
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$SetDir = Join-Path $Root 'sfauto\settings'; $SetFile = Join-Path $SetDir 'launcher_settings.json'
$Builds = [ordered]@{}
if (Test-Path (Join-Path $Root 'sfauto\exe_copies\rc1\MyGameRecomp.exe')) { $Builds['rc1 (release candidate: PC name entry, PC button prompts, key bindings, safe saves)'] = 'rc1' }
$Builds['native_n22 (stable: native 4K, no shader stutter, SDL3 pads)'] = 'native_n22'
$Builds['native_n21 (4K render scale + SDL3 pads)'] = 'native_n21'; $Builds['native_n19 (verified baseline)'] = 'native_n19'
# what each build supports: aniso = SF_ANISO, prompts = texture replacement + device switching, input = saud_input.ini, osk = native name entry
$Caps = @{ rc1 = @{ aniso = $true; prompts = $true; input = $true; osk = $true } }
$Defaults = [ordered]@{ build = 'native_n22'; scale = 3; display = 'fullscreen'; filter = 'point'; fpscap = 60; vsync = $true; sdl3 = $true; deadzone = 7849; backup = $true; aniso = 0; prompts = 'auto'; sens = 1.0; invert = $false }
$cfg = [ordered]@{}; foreach ($k in $Defaults.Keys) { $cfg[$k] = $Defaults[$k] }
if (Test-Path $SetFile) { try { $j = Get-Content $SetFile -Raw | ConvertFrom-Json; foreach ($p in $j.PSObject.Properties) { if ($cfg.Contains($p.Name)) { $cfg[$p.Name] = $p.Value } } } catch {} }
function Cap($build, $name) { return ($Caps.ContainsKey($build) -and $Caps[$build][$name]) }

# ---- saud_input.ini (the file the game reads) ----
$Actions = [ordered]@{ move_forward = 'Move forward'; move_back = 'Move back'; move_left = 'Move left'; move_right = 'Move right'; square = 'Attack (Square)'; triangle = 'Charge attack (Triangle)'; cross = 'Jump / confirm (Cross)'; circle = 'Musou / cancel (Circle)'; l1 = 'Guard (L1)'; r1 = 'R1'; l2 = 'L2'; r2 = 'R2'; start = 'Pause (Start)'; select = 'Select'; up = 'D-pad up'; down = 'D-pad down'; left = 'D-pad left'; right = 'D-pad right' }
function Read-Ini($path) { $h = [ordered]@{}; if (Test-Path $path) { foreach ($l in Get-Content $path) { $t = ($l -split '[;#]')[0]; if ($t -match '^\s*([A-Za-z_0-9]+)\s*=\s*(.*?)\s*$') { $h[$matches[1].ToLower()] = $matches[2] } } }; return $h }
function Write-Ini($path, $h) {
    $o = @('; Dynasty Warriors: Strikeforce -- keyboard and mouse bindings (written by the SAUD settings window)', '; Up to 3 keys per action, comma separated. Esc cannot be bound.')
    foreach ($k in $h.Keys) { $o += "$k = $($h[$k])" }; [IO.File]::WriteAllLines($path, [string[]]$o) }
function Compose-KbmPrompts($bdir, $ini) {
    # keyboard prompt icons follow the bindings: copy the pre-rendered icon of each action's first key (prompts\kbm_keys\<KEY>\<hash>.dds)
    $keys = Join-Path $bdir 'prompts\kbm_keys'; $out = Join-Path $bdir 'prompts\kbm'; if (-not (Test-Path $keys)) { return }
    $map = Get-Content (Join-Path $bdir 'prompts\icons.json') -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json
    if (-not $map) { return }
    foreach ($p in $map.PSObject.Properties) {
        $btn = $p.Value; $first = (($ini[$btn] -split ',')[0]).Trim().ToUpper(); $src = Join-Path $keys "$first\$($p.Name).dds"
        if ($first -and (Test-Path $src)) { Copy-Item $src (Join-Path $out "$($p.Name).dds") -Force } } }

# monitor size -> highest render scale that fits (the engine clamps too)
$scr = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$maxScale = [Math]::Max(1, [Math]::Min(4, [Math]::Min([int][Math]::Floor($scr.Width / 1280), [int][Math]::Floor($scr.Height / 720))))

$f = New-Object Windows.Forms.Form
$f.Text = 'Dynasty Warriors: Strikeforce - SAUD native PC edition'; $f.Size = New-Object Drawing.Size(560, 790); $f.StartPosition = 'CenterScreen'
$f.FormBorderStyle = 'FixedDialog'; $f.MaximizeBox = $false; $f.BackColor = [Drawing.Color]::FromArgb(24, 26, 32); $f.ForeColor = [Drawing.Color]::Gainsboro
$font = New-Object Drawing.Font('Segoe UI', 10); $f.Font = $font
$y = 16
function Add-Label($text, $x, $yy, $w = 220) { $l = New-Object Windows.Forms.Label; $l.Text = $text; $l.Location = New-Object Drawing.Point($x, $yy); $l.Size = New-Object Drawing.Size($w, 24); $f.Controls.Add($l); $l }
function Add-Combo($items, $sel, $yy) { $c = New-Object Windows.Forms.ComboBox; $c.DropDownStyle = 'DropDownList'; $c.Location = New-Object Drawing.Point(250, $yy); $c.Size = New-Object Drawing.Size(280, 26); [void]$c.Items.AddRange([object[]]$items); $c.SelectedItem = $sel; if ($c.SelectedIndex -lt 0) { $c.SelectedIndex = 0 }; $f.Controls.Add($c); $c }
function Add-Check($text, $val, $yy) { $c = New-Object Windows.Forms.CheckBox; $c.Text = $text; $c.Checked = [bool]$val; $c.Location = New-Object Drawing.Point(20, $yy); $c.Size = New-Object Drawing.Size(510, 26); $f.Controls.Add($c); $c }

$t = Add-Label 'SAUD native PC edition  -  settings' 20 $y 500; $t.Font = New-Object Drawing.Font('Segoe UI', 13, [Drawing.FontStyle]::Bold); $y += 40
Add-Label 'Build' 20 $y | Out-Null
$selB = ($Builds.GetEnumerator() | ? { $_.Value -eq $cfg.build } | Select -First 1).Key
$cBuild = Add-Combo @($Builds.Keys) $selB $y; $y += 36
Add-Label 'Render resolution (native)' 20 $y | Out-Null
$res = @(); for ($s = 1; $s -le $maxScale; $s++) { $res += ('{0} x {1}  (x{2})' -f (1280 * $s), (720 * $s), $s) }
$cRes = Add-Combo $res ($res | ? { $_ -like "*(x$($cfg.scale))" } | Select -First 1) $y; $y += 36
Add-Label 'Display' 20 $y | Out-Null
$cDisp = Add-Combo @('fullscreen (borderless)', 'windowed 1280x720') ($(if ($cfg.display -eq 'windowed') { 'windowed 1280x720' } else { 'fullscreen (borderless)' })) $y; $y += 36
Add-Label 'Upscale filter (to the monitor)' 20 $y | Out-Null
$cFilt = Add-Combo @('point (sharp)', 'bilinear (smooth)') ($(if ($cfg.filter -eq 'bilinear') { 'bilinear (smooth)' } else { 'point (sharp)' })) $y; $y += 36
Add-Label 'Anisotropic filtering' 20 $y | Out-Null
$anisoItems = @('off (original)', '2x', '4x', '8x', '16x'); $cAniso = Add-Combo $anisoItems ($(if ([int]$cfg.aniso -ge 2) { "$($cfg.aniso)x" } else { 'off (original)' })) $y; $y += 36
Add-Label 'Frame rate' 20 $y | Out-Null
# Only 60: the game's logic advances once per presented frame (limiter counts vblanks), so a lower cap would slow
# the game itself down, and higher rates need render/logic decoupling that is not implemented (DEFINITIVE_EDITION.md).
$cFps = Add-Combo @('60 (original game speed)') '60 (original game speed)' $y; $y += 36
$chV = Add-Check 'VSync on (60 Hz monitors). Off = VRR mode: smooth 60 on 120/144/240 Hz G-Sync/FreeSync' $cfg.vsync $y; $y += 30
$chS = Add-Check 'SDL3 controllers: Xbox, DualSense, DualShock 4 (off = XInput only)' $cfg.sdl3 $y; $y += 30
Add-Label 'Stick dead zone (0-16000)' 20 $y | Out-Null
$nDz = New-Object Windows.Forms.NumericUpDown; $nDz.Minimum = 0; $nDz.Maximum = 16000; $nDz.Increment = 500; $nDz.Value = [int]$cfg.deadzone; $nDz.Location = New-Object Drawing.Point(250, $y); $nDz.Size = New-Object Drawing.Size(120, 26); $f.Controls.Add($nDz); $y += 36
Add-Label 'Button prompts' 20 $y | Out-Null
$promptItems = [ordered]@{ 'automatic (follows the device you use)' = 'auto'; 'Xbox' = 'xbox'; 'PlayStation 5' = 'ps5'; 'keyboard + mouse' = 'kbm'; 'original (PS3)' = 'original' }
$cPrompt = Add-Combo @($promptItems.Keys) (($promptItems.GetEnumerator() | ? { $_.Value -eq $cfg.prompts } | Select -First 1).Key) $y; $y += 36
Add-Label 'Mouse sensitivity' 20 $y | Out-Null
$nSens = New-Object Windows.Forms.NumericUpDown; $nSens.DecimalPlaces = 2; $nSens.Minimum = 0.1; $nSens.Maximum = 10; $nSens.Increment = 0.1; $nSens.Value = [decimal]$cfg.sens; $nSens.Location = New-Object Drawing.Point(250, $y); $nSens.Size = New-Object Drawing.Size(120, 26); $f.Controls.Add($nSens)
$chInv = New-Object Windows.Forms.CheckBox; $chInv.Text = 'invert Y'; $chInv.Checked = [bool]$cfg.invert; $chInv.Location = New-Object Drawing.Point(390, $y); $chInv.Size = New-Object Drawing.Size(140, 26); $f.Controls.Add($chInv); $y += 36
$bKeys = New-Object Windows.Forms.Button; $bKeys.Text = 'Keyboard + mouse bindings...'; $bKeys.Location = New-Object Drawing.Point(250, $y); $bKeys.Size = New-Object Drawing.Size(280, 30); $f.Controls.Add($bKeys); $y += 40
$chB = Add-Check 'Back up the save before every launch (recommended)' $cfg.backup $y; $y += 34
$note = Add-Label ("Monitor {0}x{1}: up to x{2}. Game speed is 60 fps by design; on high-refresh monitors use VRR mode (see DEFINITIVE_EDITION.md)." -f $scr.Width, $scr.Height, $maxScale) 20 $y 510; $note.Size = New-Object Drawing.Size(510, 44); $note.ForeColor = [Drawing.Color]::DarkGray; $y += 54

$bPlay = New-Object Windows.Forms.Button; $bPlay.Text = 'PLAY'; $bPlay.Location = New-Object Drawing.Point(20, $y); $bPlay.Size = New-Object Drawing.Size(120, 40); $bPlay.BackColor = [Drawing.Color]::FromArgb(176, 40, 40); $bPlay.ForeColor = [Drawing.Color]::White; $f.Controls.Add($bPlay)
$bSave = New-Object Windows.Forms.Button; $bSave.Text = 'Save backups'; $bSave.Location = New-Object Drawing.Point(150, $y); $bSave.Size = New-Object Drawing.Size(120, 40); $f.Controls.Add($bSave)
$bRest = New-Object Windows.Forms.Button; $bRest.Text = 'Restore backup...'; $bRest.Location = New-Object Drawing.Point(280, $y); $bRest.Size = New-Object Drawing.Size(140, 40); $f.Controls.Add($bRest)
$bQuit = New-Object Windows.Forms.Button; $bQuit.Text = 'Quit'; $bQuit.Location = New-Object Drawing.Point(430, $y); $bQuit.Size = New-Object Drawing.Size(100, 40); $f.Controls.Add($bQuit)

function Update-Caps { $b = $Builds[$cBuild.SelectedItem]; $cAniso.Enabled = Cap $b 'aniso'; $cPrompt.Enabled = Cap $b 'prompts'; $nSens.Enabled = Cap $b 'input'; $chInv.Enabled = Cap $b 'input'; $bKeys.Enabled = Cap $b 'input' }
$cBuild.Add_SelectedIndexChanged({ Update-Caps }); Update-Caps
$GameData = Join-Path $Root 'sfauto\state_ringwatch\gamedata'; $SaveDir = Join-Path $GameData 'dev_hdd0\home\00000001\savedata'

$bKeys.Add_Click({
    $b = $Builds[$cBuild.SelectedItem]; $bdir = Join-Path $Root "sfauto\exe_copies\$b"; $iniPath = Join-Path $bdir 'saud_input.ini'; $ini = Read-Ini $iniPath
    $d = New-Object Windows.Forms.Form; $d.Text = 'Keyboard + mouse bindings'; $d.Size = New-Object Drawing.Size(520, 700); $d.StartPosition = 'CenterParent'; $d.BackColor = $f.BackColor; $d.ForeColor = $f.ForeColor; $d.Font = $font
    $hint = New-Object Windows.Forms.Label; $hint.Text = 'Click a box, then press a key or a mouse button. Esc is not bindable. Up to 3 keys: edit as "F, MMB".'; $hint.Location = New-Object Drawing.Point(16, 10); $hint.Size = New-Object Drawing.Size(480, 40); $d.Controls.Add($hint)
    $boxes = @{}; $yy = 56
    foreach ($a in $Actions.Keys) {
        $l = New-Object Windows.Forms.Label; $l.Text = $Actions[$a]; $l.Location = New-Object Drawing.Point(16, $yy); $l.Size = New-Object Drawing.Size(220, 24); $d.Controls.Add($l)
        $tb = New-Object Windows.Forms.TextBox; $tb.Text = $ini[$a]; $tb.Location = New-Object Drawing.Point(250, $yy); $tb.Size = New-Object Drawing.Size(230, 24); $tb.Tag = $a
        $tb.Add_KeyDown({ param($s, $ev) $k = "$($ev.KeyCode)"; $names = @{ Return = 'Enter'; Back = 'Backspace'; ShiftKey = 'Shift'; ControlKey = 'Ctrl'; Menu = 'Alt'; Prior = 'PageUp'; Next = 'PageDown' }
            if ($names.ContainsKey($k)) { $k = $names[$k] } elseif ($k -match '^D(\d)$') { $k = $matches[1] } elseif ($k -match '^NumPad(\d)$') { $k = "Numpad$($matches[1])" }
            if ($k -ne 'Escape') { $s.Text = $k }; $ev.SuppressKeyPress = $true })
        $tb.Add_MouseDown({ param($s, $ev) $m = @{ Left = 'LMB'; Right = 'RMB'; Middle = 'MMB'; XButton1 = 'Mouse4'; XButton2 = 'Mouse5' }; if ($s.Focused -and $m.ContainsKey("$($ev.Button)") -and "$($ev.Button)" -ne 'Left') { $s.Text = $m["$($ev.Button)"] } })
        $tb.Add_DoubleClick({ param($s, $ev) $s.Text = 'LMB' })
        $d.Controls.Add($tb); $boxes[$a] = $tb; $yy += 30 }
    $ok = New-Object Windows.Forms.Button; $ok.Text = 'Save'; $ok.Location = New-Object Drawing.Point(250, $yy + 10); $ok.Size = New-Object Drawing.Size(110, 34); $d.Controls.Add($ok)
    $def = New-Object Windows.Forms.Button; $def.Text = 'Defaults'; $def.Location = New-Object Drawing.Point(370, $yy + 10); $def.Size = New-Object Drawing.Size(110, 34); $d.Controls.Add($def)
    $hint2 = New-Object Windows.Forms.Label; $hint2.Text = '(double-click a box = left mouse button)'; $hint2.Location = New-Object Drawing.Point(16, $yy + 16); $hint2.Size = New-Object Drawing.Size(230, 40); $hint2.ForeColor = [Drawing.Color]::DarkGray; $d.Controls.Add($hint2)
    $def.Add_Click({ $dflt = Read-Ini (Join-Path $Root 'SAUD_Universal_Recomp\profiles\strikeforce\saud_input.ini'); foreach ($a in $boxes.Keys) { $boxes[$a].Text = $dflt[$a] } })
    $ok.Add_Click({ foreach ($a in $boxes.Keys) { if ($boxes[$a].Text.Trim()) { $ini[$a] = $boxes[$a].Text.Trim() } }
        $ini['mouse_sensitivity'] = '{0:0.00}' -f [double]$nSens.Value; $ini['invert_y'] = $(if ($chInv.Checked) { '1' } else { '0' })
        Write-Ini $iniPath $ini; Compose-KbmPrompts $bdir $ini; $d.Close() })
    [void]$d.ShowDialog($f) })
$bSave.Add_Click({ $p = Join-Path $Root 'sfauto\save_backups'; New-Item -ItemType Directory -Force $p | Out-Null; Start-Process explorer.exe $p })
$bRest.Add_Click({
    $fb = New-Object Windows.Forms.FolderBrowserDialog; $fb.Description = 'Choose a backup folder that contains "savedata"'; $fb.SelectedPath = Join-Path $Root 'sfauto\save_backups'
    if ($fb.ShowDialog() -ne 'OK') { return }
    $src = $fb.SelectedPath; if (Test-Path (Join-Path $src 'savedata')) { $src = Join-Path $src 'savedata' }
    if (-not (Get-ChildItem $src -Directory -ErrorAction SilentlyContinue)) { [Windows.Forms.MessageBox]::Show('That folder holds no save data.') | Out-Null; return }
    if ([Windows.Forms.MessageBox]::Show("Restore the save from`n$src`n`nYour current save is copied to a safety backup first.", 'Restore save', 'OKCancel') -ne 'OK') { return }
    $ts = Get-Date -f 'yyyyMMdd-HHmmss'
    if (Test-Path $SaveDir) { Copy-Item $SaveDir (Join-Path $Root "sfauto\save_backups\before_restore_$ts\savedata") -Recurse; Remove-Item $SaveDir -Recurse -Force }
    Copy-Item $src $SaveDir -Recurse; [Windows.Forms.MessageBox]::Show("Restored. The previous save is in save_backups\before_restore_$ts.") | Out-Null })
$bQuit.Add_Click({ $f.Close() })
$bPlay.Add_Click({
    $cfg.build = $Builds[$cBuild.SelectedItem]; $cfg.scale = [int]($cRes.SelectedItem -replace '.*\(x(\d)\).*', '$1')
    $cfg.display = $(if ($cDisp.SelectedIndex -eq 1) { 'windowed' } else { 'fullscreen' }); $cfg.filter = $(if ($cFilt.SelectedIndex -eq 1) { 'bilinear' } else { 'point' })
    $cfg.fpscap = 60; $cfg.vsync = $chV.Checked; $cfg.sdl3 = $chS.Checked; $cfg.deadzone = [int]$nDz.Value; $cfg.backup = $chB.Checked
    $cfg.aniso = $(if ($cAniso.SelectedIndex -le 0) { 0 } else { [int]($cAniso.SelectedItem -replace 'x', '') }); $cfg.prompts = $promptItems[$cPrompt.SelectedItem]
    $cfg.sens = [double]$nSens.Value; $cfg.invert = $chInv.Checked
    New-Item -ItemType Directory -Force $SetDir | Out-Null; $cfg | ConvertTo-Json | Set-Content $SetFile -Encoding UTF8
    $bdir = Join-Path $Root "sfauto\exe_copies\$($cfg.build)"; $exe = Join-Path $bdir 'MyGameRecomp.exe'
    if (-not (Test-Path $exe)) { [Windows.Forms.MessageBox]::Show("Build not found: $exe") | Out-Null; return }
    $e = @{}
    $e.PS3_VFS_ROOT = Join-Path $Root 'vfs\dev_bdvd'; $e.PS3_HDD0_ROOT = Join-Path $Root 'sfauto\state_ringwatch\hdd0'; $e.PS3_HDD1_ROOT = Join-Path $Root 'sfauto\state_ringwatch\hdd1'
    $e.PS3_GAMEDATA_ROOT = $GameData
    $e.PS3_DEV_FLASH = 'C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash'
    $e.PS3_TITLE = 'Dynasty Warriors: Strikeforce (SAUD native PC edition)'; $e.PS3_HLE_TOP = '0'; $e.SPU_INTERP_UNLIFTED = '1'; $e.SPU_INTERP_MISS = '1'
    if (-not (Cap $cfg.build 'osk')) { $e.OSK_AUTO_TEXT = 'Saud' }   # builds without the native name entry answer it automatically
    $e.SF_PADMAP = Join-Path $Root 'Strikeforce_buttons.ini'; $e.SF_SPURSFIX = '1'; $e.SF_GATEFIX = '1'
    $e.SF_SHADERCACHE_DIR = Join-Path $Root 'sfauto\shadercache_shared'; $e.SF_ATTR1_SCOPED = '1'; $e.SF_SHLOG = '0'; $e.SF_GPUTIME_OFF = '1'; $e.PACE_LOG_OFF = '1'; $e.FRAMELOG_THREADS = '0'
    $e.SF_HIDPI = $(if ($cfg.display -eq 'fullscreen') { '1' } else { '0' }); $e.SF_RENDER_SCALE = "$($cfg.scale)"
    $e.SF1806_HIDPI_BILINEAR = $(if ($cfg.filter -eq 'bilinear') { '1' } else { '0' }); $e.FPS_CAP = '0'
    if (-not $cfg.vsync) { $e.D3D12_VSYNC = '0' }; if (-not $cfg.sdl3) { $e.SF_SDL3_OFF = '1' }; $e.SF_PAD_DEADZONE = "$($cfg.deadzone)"
    if ((Cap $cfg.build 'aniso') -and $cfg.aniso -ge 2) { $e.SF_ANISO = "$($cfg.aniso)" }
    if ((Cap $cfg.build 'prompts') -and $cfg.prompts -ne 'original') { $e.SF_TEXREPLACE = Join-Path $bdir 'prompts'; if ($cfg.prompts -ne 'auto') { $e.SF_PROMPTS = $cfg.prompts } }
    if (Cap $cfg.build 'input') {   # sensitivity/invert live in the build's saud_input.ini (the game reads it)
        $iniPath = Join-Path $bdir 'saud_input.ini'; $ini = Read-Ini $iniPath; $ini['mouse_sensitivity'] = '{0:0.00}' -f $cfg.sens; $ini['invert_y'] = $(if ($cfg.invert) { '1' } else { '0' }); Write-Ini $iniPath $ini }
    $ts = Get-Date -f 'yyyyMMdd-HHmmss'
    if ($cfg.backup -and (Test-Path $SaveDir)) { Copy-Item $SaveDir (Join-Path $Root "sfauto\save_backups\auto_$ts\savedata") -Recurse }
    $cwd = Join-Path $Root 'play_cwd'; $logs = Join-Path $Root 'play_logs'; New-Item -ItemType Directory -Force $cwd, $logs | Out-Null
    $psi = New-Object Diagnostics.ProcessStartInfo; $psi.FileName = $exe; $psi.Arguments = '"C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf"'
    $psi.WorkingDirectory = $cwd; $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
    foreach ($k in $e.Keys) { $psi.EnvironmentVariables[$k] = $e[$k] }
    $p = [Diagnostics.Process]::Start($psi)
    $so = Join-Path $logs "release_$($cfg.build)_${ts}_stdout.log"; $se = Join-Path $logs "release_$($cfg.build)_${ts}_stderr.log"
    $null = $p.StandardOutput.BaseStream.CopyToAsync([IO.File]::Create($so)); $null = $p.StandardError.BaseStream.CopyToAsync([IO.File]::Create($se))
    $f.Close()
})
[void]$f.ShowDialog()
