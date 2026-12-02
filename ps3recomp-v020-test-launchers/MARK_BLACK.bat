@echo off
rem [TEST-SALEM] MARK_BLACK: Saud double-clicks this when the game picture goes black.
rem Turns on NV3089 copy logging (gate file) for 120 s and writes a time mark. Does not touch the game. Closes itself.
setlocal
set "SF=%~dp0"
if "%SF:~-1%"=="\" set "SF=%SF:~0,-1%"
set "GATE=%SF%\sfauto\stage3_freeze\blackdiag\NV3089_GATE.on"
if not exist "%SF%\sfauto\stage3_freeze\blackdiag" mkdir "%SF%\sfauto\stage3_freeze\blackdiag"
if not exist "%SF%\play_logs" mkdir "%SF%\play_logs"
echo %date% %time% >"%GATE%"
echo %date% %time% MARK_BLACK pressed (gate on 120 s) >>"%SF%\play_logs\blackdiag1794_marks.txt"
start "" /b powershell -NoProfile -NonInteractive -WindowStyle Hidden -Command "Start-Sleep -Seconds 120; Remove-Item -LiteralPath '%GATE%' -ErrorAction SilentlyContinue; Add-Content -LiteralPath '%SF%\play_logs\blackdiag1794_marks.txt' ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' gate off (auto, 120 s)')"
endlocal
exit