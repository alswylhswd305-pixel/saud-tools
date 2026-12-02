@echo off
rem SAUD Gameplay Recorder for the NATIVE N3B candidate (G9 + converted run-time SPU modules + neg-cache fix + no 1 Hz stutter; not golden).
rem Red click starts native_n3b; play into a crowded battle; green click stops. Crowd profile, interpreter stats and any still-unconverted SPU code are saved automatically.
start "" "C:\Users\souds\AppData\Local\Programs\Python\Python312\pythonw.exe" -I -B "%~dp0sfauto\tools\saud_recorder.pyw" PLAY_Strikeforce_NATIVE_N3B.bat
