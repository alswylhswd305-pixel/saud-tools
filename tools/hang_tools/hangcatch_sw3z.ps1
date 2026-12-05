# hangcatch_sw3z.ps1 -- T-135 SW3Z copy of sfauto\hangcatch.ps1 (Saud's "mouse-tail catcher"; original untouched).
# DIAGNOSE-ONLY: watches one SW3Z process; stall = the FRAMELOG csv stops growing for -stallSecs (the SW3Z window title
# has no 'draws' field). Then: PrintWindow shot, -nDumps full dumps -gap s apart with per-thread CPU samples, and
# hangreport_sw3z.py with the slot ring read from the Empty-Tail Catcher DIAG line. Never stops, presses or fixes anything.
param([int]$procId,[string]$framesCsv,[string]$outRoot,[string]$map,[string]$module,[string]$tcLogDir,[string]$runLog,
      [int]$stallSecs=10,[int]$gap=4,[int]$nDumps=2,[int]$maxMin=10)
$sf='C:\Users\souds\Documents\Codex\ps3recomp-v020-test\sfauto'
$out="$outRoot\hangcatch_${procId}_$(Get-Date -Format HHmmss)"; mkdir $out -Force | out-null
$log="$out\hangcatch.log"; function L($m){ "$(Get-Date -Format HH:mm:ss) $m" | Tee-Object -Append $log }
function Rows(){ $f=Get-Item $framesCsv -EA 0; if($f){ $f.Length } else { 0 } }   # file size: the game keeps the csv open for writing
L "watching pid $procId (stall=${stallSecs}s gap=${gap}s dumps=$nDumps) frames=$framesCsv"
$last=-1; $since=Get-Date; $t0=Get-Date
while ($true) {
  $p=Get-Process -Id $procId -EA 0; if(-not $p){ L "process gone - no hang caught"; exit 0 }
  if(((Get-Date)-$t0).TotalMinutes -gt $maxMin){ L "max time reached - no hang caught"; exit 0 }
  $r=Rows
  if($r -ne $last){ $last=$r; $since=Get-Date } elseif($r -gt 1 -and ((Get-Date)-$since).TotalSeconds -ge $stallSecs){ break }
  Start-Sleep 1
}
L "STALL: frame log unchanged ${stallSecs}s at $last bytes; title: $($p.MainWindowTitle)"
Start-Sleep 3   # let the tail catcher write its DIAG lines
$ring=""
$tc=Get-ChildItem $tcLogDir -Filter 'watchdog_*.txt' | sort LastWriteTime | select -last 1
if($tc){ $m=Select-String -Path $tc.FullName -Pattern 'DIAG object 0x([0-9A-F]{8})' | select -last 1; if($m){ $ring=$m.Matches[0].Groups[1].Value; L "slot ring object 0x$ring (from $($tc.Name))" } }
powershell -NoProfile -File "$sf\shot.ps1" -ProcId $procId -Out "$out\window.png" | out-null
$cpu="$out\threads_cpu.txt"; $dumps=@()
foreach($k in 1..$nDumps){
  $free=(Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").FreeSpace/1GB
  $p=Get-Process -Id $procId -EA 0; if(-not $p){ L "process gone before dump $k"; break }
  $need=$p.PrivateMemorySize64/1GB + 20
  if($free -lt $need){ L ("disk: {0:N1} GB free < {1:N1} GB needed - dump {2} skipped" -f $free,$need,$k); break }
  $s1=@{}; foreach($th in $p.Threads){ $s1[$th.Id]=$th.TotalProcessorTime.TotalMilliseconds }
  Start-Sleep 2; $p.Refresh()
  ($p.Threads | % { "{0}:{1}" -f $_.Id,[int]($_.TotalProcessorTime.TotalMilliseconds-$s1[$_.Id]) }) -join ' ' | Add-Content $cpu
  $d="$out\dump$k.dmp"; powershell -NoProfile -File "$sf\livedump.ps1" -procId $procId -out $d -full 1 | % { L $_ }; $dumps+=$d
  L ("free after dump {0}: {1:N1} GB" -f $k,((Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").FreeSpace/1GB))
  if($k -lt $nDumps){ Start-Sleep $gap }
}
$rd="$out\run"; mkdir $rd -Force | out-null; if($runLog -and (Test-Path $runLog)){ Get-Content $runLog -Tail 3000 | Set-Content "$rd\stderr.log" }
$py='C:\Users\souds\AppData\Local\Programs\Python\Python312\python.exe'
$ra=@(); if($ring){ $ra=@('--ring',"0x$ring") }
& $py "$sf\hangreport_sw3z.py" --map $map --module $module --toc 0x725640 --run $rd --cpu $cpu @ra --out "$out\report.md" @dumps 2>&1 | % { L $_ }
L "DONE report=$out\report.md (process left running; the harness closes the game it started)"
