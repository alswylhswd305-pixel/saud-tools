@echo off
rem SAUD Gameplay Recorder for the DIAG MTC build (native_n5 + Mouse Tail Catcher wait tracer; diagnostic, same game behaviour).
rem Red click starts diag_mtc; play into a crowded battle; green click stops. Per-thread wait summaries land in the session stderr log.
start "" "C:\Users\souds\AppData\Local\Programs\Python\Python312\pythonw.exe" -I -B "%~dp0sfauto\tools\saud_recorder.pyw" PLAY_Strikeforce_DIAG_MTC.bat
