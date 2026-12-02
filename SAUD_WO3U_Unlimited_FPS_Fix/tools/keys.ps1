param([string]$keys,[int]$hold=60,[int]$gap=600)
Add-Type -Namespace K -Name I -MemberDefinition @"
[DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, uint fl, UIntPtr ex);
[DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
"@
$p=Get-Process WO3U -ErrorAction SilentlyContinue | select -First 1; if($p){[K.I]::SetForegroundWindow($p.MainWindowHandle)|Out-Null; Start-Sleep -m 150}
foreach($k in $keys.Split(',')){
  $parts=$k.Split(':'); $vk=[byte][int]$parts[0]; $h=$hold; if($parts.Count -gt 1){$h=[int]$parts[1]}
  $sc=[byte][K.I]::MapVirtualKey($vk,0)
  [K.I]::keybd_event($vk,$sc,8,[UIntPtr]::Zero); Start-Sleep -m $h; [K.I]::keybd_event($vk,$sc,10,[UIntPtr]::Zero); Start-Sleep -m $gap
}
"sent $keys $(Get-Date -f HH:mm:ss)"
