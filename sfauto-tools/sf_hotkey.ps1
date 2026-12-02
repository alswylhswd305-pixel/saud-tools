# sf_hotkey.ps1 -- focus OUR test game's window and press a key chord with real keyboard input (keybd_event)
#   powershell -File sf_hotkey.ps1 -ProcId 1234 -Mods "Alt" -Key F3
param([int]$ProcId, [string]$Mods = "", [string]$Key)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class SfKey {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, uint fl, UIntPtr ex);
}
"@
Add-Type -AssemblyName System.Windows.Forms
$p = Get-Process -Id $ProcId -ErrorAction Stop
[SfKey]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [SfKey]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
[SfKey]::SetForegroundWindow($p.MainWindowHandle) | Out-Null; Start-Sleep -Milliseconds 400
$mv = @{ Alt = 0x12; Ctrl = 0x11; Shift = 0x10 }
$ms = @($Mods.Split(',') | ? { $_ } | % { $mv[$_.Trim()] })
$k = [byte][int][System.Windows.Forms.Keys]::$Key
foreach ($m in $ms) { [SfKey]::keybd_event([byte]$m, 0, 0, [UIntPtr]::Zero) }
[SfKey]::keybd_event($k, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 60; [SfKey]::keybd_event($k, 0, 2, [UIntPtr]::Zero)
foreach ($m in $ms) { [SfKey]::keybd_event([byte]$m, 0, 2, [UIntPtr]::Zero) }
"pressed $Mods+$Key"
