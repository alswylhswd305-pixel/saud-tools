# sf_mousemove.ps1 -- bring OUR test game's window to the front and send relative mouse motion (SendInput, so raw input sees it)
#   powershell -File sf_mousemove.ps1 -ProcId 1234 [-Steps 40] [-Dx 15] [-Dy 0] [-DelayMs 10]
param([int]$ProcId, [int]$Steps = 40, [int]$Dx = 15, [int]$Dy = 0, [int]$DelayMs = 10)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class SfMouse {
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint data, flags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public MOUSEINPUT mi; }
  [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] i, int size);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, uint fl, UIntPtr ex);
  public static void Move(int dx, int dy) { var i = new INPUT[1]; i[0].type = 0; i[0].mi.dx = dx; i[0].mi.dy = dy; i[0].mi.flags = 1; uint r = SendInput(1, i, Marshal.SizeOf(typeof(INPUT))); if (r == 0) throw new Exception("SendInput failed, size " + Marshal.SizeOf(typeof(INPUT))); }
}
"@
$p = Get-Process -Id $ProcId -ErrorAction Stop
[SfMouse]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [SfMouse]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)   # Alt tap: lets SetForegroundWindow succeed
[SfMouse]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 400
$fg = [SfMouse]::GetForegroundWindow() -eq $p.MainWindowHandle; "foreground: $fg"
for ($i = 0; $i -lt $Steps; $i++) { [SfMouse]::Move($Dx, $Dy); Start-Sleep -Milliseconds $DelayMs }
"moved $Steps x ($Dx,$Dy)"
