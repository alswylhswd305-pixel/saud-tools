$ErrorActionPreference = 'Stop'
# SAUD runtime layer: compile runtime_layer\src\saud_cellAudio.c (SAUD Audio Tool, 2026-12-02) into runtime_layer\saud_cellAudio.obj.
# Same compiler and the same flags/includes the stable build uses for libs\audio\cellAudio.c (port\bld\build.ninja).
# Each build goes to runtime_layer\build\saud_cellAudio_<timestamp>.obj first and is then copied to saud_cellAudio.obj, so every
# earlier build stays on disk. No other object is touched (cellAudio.obj, the AudioFollow object, stays as the fallback).
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File build_saud_cellAudio.ps1      (prints SHA256 of the new object)
$t   = 'C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
$RL  = Join-Path $t 'SAUD_Universal_Recomp\runtime_layer'
$src = Join-Path $RL 'src\saud_cellAudio.c'
$bd  = Join-Path $RL 'build'
New-Item -ItemType Directory -Force $bd | Out-Null
cmd /c '"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul && set' | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($matches[1])" $matches[2] } }
$cl = 'C:\Users\souds\Documents\Codex\2026-10-28\task\llvm_portable\unpacked\clang+llvm-23.1.4-x86_64-pc-windows-msvc\bin\clang-cl.exe'
$n2 = [IO.File]::ReadAllLines("$t\port\bld\build.ninja")
$ix = [Array]::FindIndex($n2, [Predicate[string]]{ param($x) $x -like 'build ps3recomp_sdk\CMakeFiles\ps3recomp_runtime.dir\libs\audio\cellAudio.c.obj:*' })
if ($ix -lt 0) { throw 'no ninja rule for libs\audio\cellAudio.c' }
$cf = (($n2[($ix+1)..($ix+8)] | Where-Object { $_ -match '^\s+FLAGS = ' }) -replace '^\s+FLAGS = ','').Split(' ') | Where-Object { $_ }
$ci = (($n2[($ix+1)..($ix+8)] | Where-Object { $_ -match '^\s+INCLUDES = ' }) -replace '^\s+INCLUDES = ','').Split(' ') | Where-Object { $_ }
$ts  = Get-Date -Format 'yyyyMMdd-HHmmss'
$obj = Join-Path $bd "saud_cellAudio_$ts.obj"
$o = & $cl /nologo -TC $cf $ci -w "/Fo$obj" -c -- $src 2>&1
$o | ForEach-Object { "$_" } | Where-Object { $_ -match 'error' } | Select-Object -First 30
if ($LASTEXITCODE) { throw 'compile failed' }
Copy-Item $obj (Join-Path $RL 'saud_cellAudio.obj') -Force
$h = (Get-FileHash (Join-Path $RL 'saud_cellAudio.obj') -Algorithm SHA256).Hash.ToLower()
"saud_cellAudio.obj $h (build copy: $obj)"
'EXIT_OK'
