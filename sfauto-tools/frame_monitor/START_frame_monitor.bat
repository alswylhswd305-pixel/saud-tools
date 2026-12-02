@echo off
rem Strikeforce live frame monitor. Read-only: tails play_logs\*_frames.csv (+ *_stderr.log). Does not start or touch the game.
rem Start the game with PLAY_Strikeforce_1810frametimec.bat (FRAMELOG=1), then double-click this file (before or after; it auto-picks the newest log).
rem Keys: M = compact/full, Esc = close. Spike log: sfauto\tools\frame_monitor\logs\spikes_<run>.csv
rem Replay an old run:  START_frame_monitor.bat --replay --frames <file>_frames.csv --speed 20
cd /d "%~dp0"
where python >nul 2>nul && (python frame_monitor.py %* & goto :eof)
py -3 frame_monitor.py %*
