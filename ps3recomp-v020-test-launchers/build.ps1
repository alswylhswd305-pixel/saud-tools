$ErrorActionPreference='Continue'
$d='C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
cmd /c '"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul && set' | % { if($_ -match '^([^=]+)=(.*)$'){ Set-Item "env:$($matches[1])" $matches[2] } }
$env:PATH='C:\Users\souds\Documents\Codex\2026-10-28\task\llvm_portable\unpacked\clang+llvm-23.1.4-x86_64-pc-windows-msvc\bin;C:\Users\souds\Documents\Codex\2026-11-01\aldad-1-2-3-timeout-4-3\outputs\PS3AIWorkbench\tools\native\cmake\bin;C:\Users\souds\Documents\Codex\2026-11-01\aldad-1-2-3-timeout-4-3\outputs\PS3AIWorkbench\tools\native\ninja;C:\Users\souds\AppData\Local\Programs\Python\Python312;'+$env:PATH
$env:PYTHONDONTWRITEBYTECODE='1'
$t=Get-Date
cmake -S "$d\port" -B "$d\port\bld" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl -DPS3RECOMP_DIR="$d\ps3recomp" -DPython3_EXECUTABLE="C:\Users\souds\AppData\Local\Programs\Python\Python312\python.exe" *> "$d\logs\03_configure.log"
"configure exit=$LASTEXITCODE" | Out-File "$d\logs\status.txt"
if($LASTEXITCODE -eq 0){ cmake --build "$d\port\bld" -j 8 *> "$d\logs\04_build.log"; "build exit=$LASTEXITCODE minutes=$([int]((Get-Date)-$t).TotalMinutes)" | Out-File "$d\logs\status.txt" -Append }
"DONE" | Out-File "$d\logs\status.txt" -Append

try { if (-not $BuildTag) { $BuildTag = Get-Date -Format 'yyyyMMdd-HHmm' }; & "$PSScriptRoot\sfauto\skipaudit\run_after_build.ps1" -Tag $BuildTag } catch { Write-Host "skipaudit skipped: $_" }
