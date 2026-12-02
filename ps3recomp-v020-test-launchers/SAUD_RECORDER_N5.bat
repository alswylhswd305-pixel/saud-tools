@echo off
rem SAUD Gameplay Recorder for the NATIVE N5 candidate (N3B + staged vertex writes, -9 % per draw; not golden).
rem Red click starts native_n5; play into a crowded battle; green click stops. Crowd profile, interpreter stats and any still-unconverted SPU code are saved automatically.
start "" "C:\Users\souds\AppData\Local\Programs\Python\Python312\pythonw.exe" -I -B "%~dp0sfauto\tools\saud_recorder.pyw" PLAY_Strikeforce_NATIVE_N5.bat
