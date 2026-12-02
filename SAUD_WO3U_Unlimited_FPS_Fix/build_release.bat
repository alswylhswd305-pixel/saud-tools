@echo off
@call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d %~dp0
if not exist build\release mkdir build\release
set CL_EXE="C:\Users\souds\Documents\Codex\2026-10-28\task\llvm_portable\unpacked\clang+llvm-23.1.4-x86_64-pc-windows-msvc\bin\clang-cl.exe"
%CL_EXE% /nologo /O2 /MT /W3 /utf-8 /LD /DSAUD_DEV=0 src\saud_wo3u.c /Fo:build\release\ /Fe:build\release\version.dll /link /DEF:src\version.def user32.lib advapi32.lib dxguid.lib gdi32.lib /NOLOGO
