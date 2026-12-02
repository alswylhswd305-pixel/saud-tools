# sf_winkey.ps1 -- post key presses to OUR test game's window (by process id), no focus needed.
#   powershell -File sf_winkey.ps1 -ProcId 1234 -Keys "ESC,DOWN,RIGHT,RETURN" [-DelayMs 250]
# Keys: names of System.Windows.Forms.Keys (Escape/ESC, Up, Down, Left, Right, Return, Tab, Q, E, R, Back ...)
param([int]$ProcId, [string]$Keys, [int]$DelayMs = 250)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class SfWin {
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
"@
Add-Type -AssemblyName System.Windows.Forms
$p = Get-Process -Id $ProcId -ErrorAction Stop
$h = $p.MainWindowHandle
if ($h -eq [IntPtr]::Zero) { throw "no main window for pid $ProcId" }
foreach ($k in $Keys.Split(',')) {
  $n = $k.Trim(); if ($n -eq 'ESC') { $n = 'Escape' }
  $vk = [int][System.Windows.Forms.Keys]::$n
  [SfWin]::PostMessage($h, 0x0100, [IntPtr]$vk, [IntPtr]1) | Out-Null   # WM_KEYDOWN
  Start-Sleep -Milliseconds 40
  [SfWin]::PostMessage($h, 0x0101, [IntPtr]$vk, [IntPtr]0xC0000001) | Out-Null   # WM_KEYUP
  Start-Sleep -Milliseconds $DelayMs
}
"posted $Keys to pid $ProcId"
