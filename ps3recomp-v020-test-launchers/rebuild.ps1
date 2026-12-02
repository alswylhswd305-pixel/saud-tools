$ErrorActionPreference='Continue'
$d='C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
cmd /c '"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul && set' | % { if($_ -match '^([^=]+)=(.*)$'){ Set-Item "env:$($matches[1])" $matches[2] } }
$env:PATH='C:\Users\souds\Documents\Codex\2026-10-28\task\llvm_portable\unpacked\clang+llvm-23.1.4-x86_64-pc-windows-msvc\bin;C:\Users\souds\Documents\Codex\2026-11-01\aldad-1-2-3-timeout-4-3\outputs\PS3AIWorkbench\tools\native\cmake\bin;C:\Users\souds\Documents\Codex\2026-11-01\aldad-1-2-3-timeout-4-3\outputs\PS3AIWorkbench\tools\native\ninja;C:\Users\souds\AppData\Local\Programs\Python\Python312;'+$env:PATH
$env:PYTHONDONTWRITEBYTECODE='1'
$t=Get-Date
$t=Get-Date
cmake --build "$d\port\bld" -j 8 *> "$d\logs\08_rebuild.log"
"rebuild exit=$LASTEXITCODE sec=$([int]((Get-Date)-$t).TotalSeconds)" | Out-File "$d\logs\status8.txt"
