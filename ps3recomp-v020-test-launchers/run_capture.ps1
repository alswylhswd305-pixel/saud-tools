param([int]$Secs=120,[string]$Tag="11_run4")
$d='C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
public struct RECT { public int L,T,R,B; } }
"@
$env:PS3_VFS_ROOT="$d\vfs"; $env:PS3_DEV_FLASH='C:\Users\souds\Downloads\rpcs3-v0.0.40-19155-ec989781_win64_msvc\dev_flash'
New-Item -ItemType Directory -Force "$d\run4","$d\screens" | Out-Null
$p=Start-Process "$d\port\bld\MyGameRecomp.exe" -ArgumentList 'C:\Users\souds\Documents\Codex\2026-10-28\task\strikeforce_elf_probe\EBOOT.elf' -WorkingDirectory "$d\run4" -RedirectStandardOutput "$d\logs\$Tag.stdout.log" -RedirectStandardError "$d\logs\$Tag.stderr.log" -PassThru
foreach($t in 20,45,70,95,$Secs){ while(((Get-Date)-$p.StartTime).TotalSeconds -lt $t -and -not $p.HasExited){ Start-Sleep 1 }
  if($p.HasExited){break}; $p.Refresh(); $h=$p.MainWindowHandle
  if($h -ne [IntPtr]::Zero){ $r=New-Object W+RECT; [W]::GetWindowRect($h,[ref]$r)|Out-Null; $w=$r.R-$r.L; $hh=$r.B-$r.T
    if($w -gt 0){ $bmp=New-Object Drawing.Bitmap $w,$hh; $g=[Drawing.Graphics]::FromImage($bmp); $hdc=$g.GetHdc(); [W]::PrintWindow($h,$hdc,2)|Out-Null; $g.ReleaseHdc($hdc); $g.Dispose(); $bmp.Save("$d\screens\${Tag}_${t}s_pw.png"); $bmp.Dispose()
      [W]::SetForegroundWindow($h)|Out-Null; Start-Sleep -Milliseconds 300; $bmp=New-Object Drawing.Bitmap $w,$hh; $g=[Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r.L,$r.T,0,0,$bmp.Size); $g.Dispose(); $bmp.Save("$d\screens\${Tag}_${t}s_screen.png"); $bmp.Dispose() } } }
$alive=-not $p.HasExited; if($alive){Stop-Process -Id $p.Id -Force}; "alive=$alive exit=$($p.ExitCode)" | Out-File "$d\logs\$Tag.status.txt"
